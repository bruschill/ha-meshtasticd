# /// script
# requires-python = ">=3.11"
# dependencies = ["meshtastic==2.7.11", "pyyaml==6.0.3", "requests==2.34.2", "websocket-client==1.9.2"]
# ///
"""Exercise a disposable HAOS guest. Never takes a host, token, or existing VM."""
import argparse
import hashlib
import io
import json
import lzma
import platform
import select
import shlex
import shutil
import socket
import subprocess
import tarfile
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import yaml
from smoke import APP, configure_test_radio, connect, verify_settings

V070 = "196b91b4bf5d1c3e6555c2e0953630ddfc7b4cf9"
V080 = "11ac81eda28188936790579699298db9e9ab627e"
V090 = "f3cfbf80ccc8a825472e7d1f6245962d05926833"
V091 = "8b55b4a89a19e7c41dc327051997821f82ad92c2"
V092 = "b31aefddf2de0523f1ae465d81af8b815ef08ccc"
SLUG = "local_meshtasticd"
APP_DIR = "/mnt/data/supervisor/apps/local/meshtasticd"
DATA = f"/mnt/data/supervisor/apps/data/{SLUG}"
CONTAINER = f"app_{SLUG}"
REPO = "https://github.com/bruschill/ha-meshtasticd"
DISKS = {
    ("Darwin", "arm64"): ("generic-aarch64", "1616dd368542591f7b144fc4b21fae51c8d1d23b4545a5b3904011d11ed724a3"),
    ("Linux", "x86_64"): ("ova", "756ec485b1b153099ca53e88a5eebd63a801d56b791afe5c6d63ef94a35dc02d"),
}


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait(check, description, timeout=60):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if result := check():
            return result
        time.sleep(2)
    raise TimeoutError(description)


class Guest:
    def __init__(self, directory, ssh_port):
        self.directory = directory
        self.ssh = ["ssh", "-F", "/dev/null", "-i", "key", "-p", str(ssh_port),
                    "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
                    "-o", "StrictHostKeyChecking=accept-new", "-o", "UserKnownHostsFile=known_hosts",
                    "-o", "LogLevel=ERROR", "root@127.0.0.1"]

    def run(self, command, payload=b"", *, optional=False):
        result = subprocess.run([*self.ssh, command], input=payload, cwd=self.directory,
                                capture_output=True, timeout=660, check=False)
        if result.returncode:
            if optional:
                return ""
            raise RuntimeError(f"Guest command failed ({result.returncode}): {command[:100]}")
        return result.stdout.decode().strip()

    def ready(self):
        info = self.run("ha info --raw-json", optional=True)
        status = info and json.loads(info).get("data")
        if not status or status["state"] != "running" or status["homeassistant"] == "landingpage":
            return None
        if self.run("docker exec homeassistant test -S /run/supervisor/api/supervisor.sock && echo ok", optional=True):
            return status
        return None

    def api(self, path, body=None):
        # Core's Unix socket authenticates the request inside the guest.
        args = ["docker", "exec", "-i", "homeassistant", "curl", "-sS", "--max-time", "600",
                "--unix-socket", "/run/supervisor/api/supervisor.sock", "http://supervisor/" + path]
        if body is not None:
            args += ["-H", "Content-Type: application/json", "--data-binary", "@-"]
        response = json.loads(self.run(shlex.join(args), json.dumps(body).encode()))
        if response["result"] != "ok":
            raise RuntimeError(f"{path}: {response.get('message', 'Supervisor failed')}")
        return response["data"]

    def app(self, action, body=None):
        return self.api(f"addons/{SLUG}/{action}", None if action == "info" else body or {})

    def deploy(self, *, revision=None, simulate=False):
        # Keep local edits to tracked files. Never send ignored files or
        # untracked backups to the VM. Each version gets a clean build directory.
        if revision:
            files = subprocess.check_output(["git", "-C", APP.parent, "archive", revision + ":meshtasticd"])
        else:
            tracked = subprocess.check_output(["git", "-C", APP, "ls-files", "-z"])
            stream = io.BytesIO()
            with tarfile.open(fileobj=stream, mode="w") as archive:
                for name in tracked.decode().split("\0"):
                    path = APP / name
                    if path.is_file() and not path.is_symlink():
                        archive.add(path, arcname=name)
            files = stream.getvalue()
        self.run(f"rm -rf {APP_DIR} && mkdir -p {APP_DIR} && cd {APP_DIR} && tar -xf -", files)
        if simulate:
            # The simulator needs our modified Dockerfile even if a release pulls an image.
            manifest = yaml.safe_load(self.run(f"cat {APP_DIR}/config.yaml"))
            if manifest.pop("image", None):
                self.run(f"cat > {APP_DIR}/config.yaml", yaml.safe_dump(manifest).encode())
            profile = yaml.safe_load(self.run(f"cat {APP_DIR}/meshtasticd.yaml"))
            profile["Lora"]["Module"] = "sim"
            profile["General"]["MACAddress"] = "02:12:34:56:78:9A"
            self.run(f"cat > {APP_DIR}/meshtasticd.yaml", yaml.safe_dump(profile).encode())
            self.run(f"cat >> {APP_DIR}/Dockerfile", b"""
ENV USB_SYSFS=/sim/usb DISCOVERY_REFRESH_SECONDS=8
RUN mkdir -p /sim/usb/radio && cd /sim/usb/radio && echo 1a86 > idVendor && echo 5512 > idProduct && echo 3 > devnum && echo 1234ABCD > serial && echo 'MESHSTICK 1262' > product
""")
        self.api("store/reload", {})

    def discovery(self):
        return [item for item in self.api("discovery")["discovery"] if item["service"] == "meshtastic"]

    def logs(self):
        # A restarted container can still have logs from its previous run.
        return self.run(
            f"since=$(docker inspect --format '{{{{.State.StartedAt}}}}' {CONTAINER}) && "
            f'docker logs --since "$since" {CONTAINER} 2>&1', optional=True,
        )

    @contextmanager
    def tunnel(self, address, remote_port):
        local = port()
        # Wait for SSH to bind the local port before the single radio client
        # connects. A second TCP connection for probing can evict that client.
        command = [*self.ssh[:-1], "-o", "ExitOnForwardFailure=yes", "-T",
                   "-L", f"127.0.0.1:{local}:{address}:{remote_port}", self.ssh[-1], "echo ready; read -r done"]
        with subprocess.Popen(command, cwd=self.directory, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as tunnel:
            try:
                if not select.select([tunnel.stdout], [], [], 15)[0] or tunnel.stdout.readline() != b"ready\n":
                    raise RuntimeError("SSH could not open the guest tunnel")
                yield local
            finally:
                tunnel.terminate()

    @contextmanager
    def client(self):
        with self.tunnel(self.app("info")["ip_address"], 4403) as local, connect(local) as client:
            yield client


def exercise(g, *, browser=False):
    version = yaml.safe_load((APP / "config.yaml").read_text())["version"]
    g.deploy()
    g.app("install")
    g.app("start")
    info = g.app("info")
    assert info["version"] == version and info["state"] == "started"
    assert info["protected"] and info["apparmor"] == "default"
    assert info["network"] == {"4403/tcp": None}
    assert "Waiting for MeshTadpole" in g.logs() and not g.discovery()
    g.app("options", {"options": {"log_level": "debug"}})
    g.app("restart")
    assert "Using the Supervisor API socket" in g.logs()
    g.app("uninstall")
    print("PASS: fresh candidate install, no USB, protection, options, restart and uninstall")

    g.deploy(revision=V070, simulate=True)
    g.app("install")
    assert g.app("info")["version"] == "0.7.0"
    # 0.7.0's inherited HEALTHCHECK NONE keeps Supervisor waiting for a health
    # event. Let it start asynchronously and stop it after configuring the node.
    def start_previous():
        g.run(f"ha apps start {SLUG} >/dev/null 2>&1 </dev/null &")
        wait(lambda: "Meshtastic TCP gateway listening" in g.logs(), "0.7.0 gateway")

    start_previous()
    with g.client() as client:
        node = client.myInfo.my_node_num
        configure_test_radio(client)
    g.app("stop")
    # Firmware generates the public key after the first region configuration.
    start_previous()
    with g.client() as client:
        public = verify_settings(client, node)
    g.app("stop")
    for revision, expected in [(V080, "0.8.0"), (V090, "0.9.0"), (V091, "0.9.1"), (V092, "0.9.2")]:
        g.deploy(revision=revision, simulate=True)
        g.app("update")
        g.app("start")
        assert g.app("info")["version"] == expected
        wait(lambda: "Meshtastic TCP gateway listening" in g.logs(), f"{expected} gateway")
        with g.client() as client:
            assert verify_settings(client, node) == public
        g.app("stop")
        print(f"PASS: upgrade to {expected} preserves identity and settings")
    previous = g.api("backups/new/partial", {"addons": [SLUG]})["slug"]
    g.deploy(simulate=True)

    def upgrade():
        g.app("update")
        g.app("options", {"options": {"log_level": "debug"}})
        g.app("start")
        assert g.app("info")["version"] == version
        verify()

    def verify():
        wait(lambda: "Announced Meshtastic gateway" in g.logs(), "Supervisor announcement")
        assert "Using the Supervisor API socket" in g.logs()
        with g.client() as client:
            assert verify_settings(client, node) == public
        records = g.discovery()
        assert len(records) == 1 and records[0]["addon"] == SLUG
        assert records[0]["config"] == {"port": 4403}

    upgrade()
    print("PASS: upgrade from 0.9.2 preserves identity, region, owner, channel, key and telemetry")
    g.app("stop")
    g.api(f"backups/{previous}/restore/partial", {"addons": [SLUG]})
    assert g.app("info")["version"] == "0.9.2"
    if g.app("info")["state"] == "stopped":
        g.app("start")
    wait(lambda: "Meshtastic TCP gateway listening" in g.logs(), "rolled-back gateway")
    with g.client() as client:
        assert verify_settings(client, node) == public
    g.app("stop")
    upgrade()
    print("PASS: rollback to the 0.9.2 backup and a second upgrade preserve identity and settings")
    g.run(f"docker exec {CONTAINER} mv /sim/usb/radio /sim/offline")
    wait(lambda: "Waiting for MeshTadpole" in g.logs(), "USB removal")
    g.run(f"docker exec {CONTAINER} mv /sim/offline /sim/usb/radio")
    wait(lambda: "Announced Meshtastic gateway" in g.logs().partition("Waiting for MeshTadpole")[2],
         "USB reconnect")
    verify()
    print("PASS: simulated unplug and reconnect, single real Supervisor discovery record")
    instance = f"docker inspect --format '{{{{.Id}}}}' {CONTAINER}"
    before = g.run(instance)
    backup = g.api("backups/new/partial", {"addons": [SLUG]})["slug"]
    assert g.app("info")["state"] == "started" and g.run(instance) != before
    verify()
    g.app("stop")
    g.run(f"printf corrupt > {DATA}/node/prefs/channels.proto")
    g.app("start")
    assert "Missing or invalid saved preferences" in g.logs()
    assert "Starting meshtasticd" not in g.logs()
    g.api(f"backups/{backup}/restore/partial", {"addons": [SLUG]})
    if g.app("info")["state"] == "stopped":
        g.app("start")
    verify()
    print("PASS: cold Supervisor backup, damaged preferences blocked and real restore")

    boot_id = "cat /proc/sys/kernel/random/boot_id"
    old = g.run(boot_id)
    g.run("systemctl reboot", optional=True)

    def rebooted():
        current = g.run(boot_id, optional=True)
        return current and current != old and g.ready()

    wait(rebooted, "HAOS reboot", 360)
    verify()
    print("PASS: automatic startup, settings and discovery after a guest reboot")

    # Keep the VM-only HTTP dependencies out of the smoke runner's import check.
    from haos_integration import test_integration

    # From here on the integration owns the only TCP connection.
    test_integration(g, node, CONTAINER, wait, browser=browser)


def main(*, browser=False):
    board, digest = DISKS[platform.system(), platform.machine()]
    image = f"haos_{board}-18.4.qcow2.xz"
    with tempfile.TemporaryDirectory(prefix="tadpole-haos-") as tmp:
        directory = Path(tmp)
        print(f"Downloading and verifying {image}")
        archive = directory / image
        subprocess.run(["curl", "-fLsS", "--retry", "3", "--max-time", "420", "-o", archive,
                        f"https://github.com/home-assistant/operating-system/releases/download/18.4/{image}"],
                       check=True)
        with archive.open("rb") as data:
            if hashlib.file_digest(data, "sha256").hexdigest() != digest:
                raise RuntimeError("Unexpected HAOS image checksum")
        base = directory / "base.qcow2"
        with lzma.open(archive) as disk, base.open("wb") as target:
            shutil.copyfileobj(disk, target)
        base.chmod(0o400)
        archive.unlink()
        ssh_port = port()
        g = Guest(directory, ssh_port)
        boot = Path(__file__).resolve().with_name("boot-haos.sh")
        with subprocess.Popen(["bash", boot, base, str(ssh_port)], cwd=directory) as vm:
            try:
                def ready():
                    if vm.poll() is not None:
                        raise RuntimeError("QEMU failed to boot")
                    return g.ready()

                status = wait(ready, "Supervisor and Core startup", 900)
                assert status["hassos"] == "18.4" and status["supported"]
                print("PASS: HAOS", status["hassos"], status["arch"], "Supervisor",
                      status["supervisor"], "Core", status["homeassistant"])
                g.run("ha store add " + REPO)
                assert any(a["slug"] == "23305127_meshtasticd" for a in g.api("store")["addons"])
                print("PASS: GitHub repository recognized by the app store")
                exercise(g, browser=browser)
            finally:
                vm.terminate()
                vm.wait(timeout=30)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true", help="also exercise the Web 2.8.2 UI in Chromium")
    main(browser=parser.parse_args().browser)
