# /// script
# requires-python = ">=3.11"
# dependencies = ["meshtastic==2.7.11", "pyyaml==6.0.3"]
# ///
"""Run with uv run tests/smoke.py. No USB access or physical radio required."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from threading import Event
from uuid import uuid4

import yaml
from meshtastic.protobuf import channel_pb2, config_pb2
from meshtastic.tcp_interface import TCPInterface
from pubsub import pub

if not __debug__:
    raise RuntimeError("Run without Python optimization to enable assertions")

APP = Path(__file__).resolve().parents[1] / "meshtasticd"
IMAGE = "ha-meshtasticd:test"


def docker(*args, check=True, timeout=30):
    return subprocess.run(["docker", *args], text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT if args[0] == "logs" else None,
                          check=check, timeout=timeout)


def wait_for_log(cid, message, timeout=15, count=1):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if docker("logs", cid).stdout.count(message) >= count:
            return
        time.sleep(0.25)
    raise TimeoutError(message)


def wait_for_port(cid, expected):
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        sockets = docker("exec", cid, "sh", "-c", "cat /proc/net/tcp*").stdout
        listening = any(row[1].endswith(f":{4403:04X}") and row[3] == "0A"
                        for row in map(str.split, sockets.splitlines()) if len(row) >= 4)
        if listening == expected:
            return
        time.sleep(0.25)
    raise TimeoutError(f"Expected listening={expected}")


def daemon_pid(cid):
    return docker("exec", cid, "bash", "-c",
                  'for file in /proc/[0-9]*/comm; do if [[ $(< "$file") == meshtasticd ]]; then '
                  'dir=${file%/comm}; echo "${dir##*/}"; exit 0; fi; done; exit 1').stdout.strip()


def attach(usb, name, pid="5512"):
    path = usb / name
    path.mkdir()
    (path / "serial").write_text("1234ABCD\n")
    (path / "product").write_text("MESHSTICK 1262\n")
    (path / "devnum").write_text("3\n")
    (path / "idProduct").write_text(pid + "\n")
    (path / "idVendor").write_text("1a86\n")
    return path


@contextmanager
def supervisor():
    network = f"tadpole-{uuid4().hex}"
    docker("network", "create", network)
    try:
        script = Path(__file__).resolve().with_name("supervisor.py")
        cid = docker("run", "-d", "--network", network, "--network-alias", "supervisor",
                     "-v", f"{script}:/server.py:ro", "python:3.14-alpine", "python", "/server.py",
                     timeout=180).stdout.strip()
        try:
            yield network, cid
        finally:
            docker("rm", "-f", cid, check=False)
    finally:
        docker("network", "rm", network, check=False)


@contextmanager
def simulator(folder, discovery=None, image=IMAGE):
    # Only a temporary inventory and simulated profile, never host USB devices.
    usb = folder / "usb"
    args = []
    if discovery:
        args = ["--network", discovery[0], "-e", "SUPERVISOR_TOKEN=fixture",
                "-e", "HASSIO_TOKEN=legacy", "-e", "DISCOVERY_RETRY_SECONDS=2",
                "-e", "DISCOVERY_REFRESH_SECONDS=6", "-e", "STALL_TIMEOUT_SECONDS=12"]
    for tool in ("awk", "protoc"):
        if (folder / tool).exists():
            args += ["-v", f"{folder}/{tool}:/usr/local/bin/{tool}:ro"]
    # Keep the private node directory readable and removable by the Linux test runner.
    cid = docker("run", "-d", "--init", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                 "--user", f"{os.getuid()}:{os.getgid()}",
                 *args, "--publish", "127.0.0.1::4403",
                 "-e", "USB_SYSFS=/fixture", "-v", f"{usb}:/fixture:ro",
                 "-v", f"{folder}/data:/data",
                 "-v", f"{folder}/sim.yaml:/etc/meshtasticd/config.yaml:ro",
                 image).stdout.strip()
    try:
        port = int(docker("port", cid, "4403/tcp").stdout.strip().rsplit(":", 1)[1])
        yield cid, port
    except Exception:
        if image == IMAGE:
            print(docker("logs", "--tail", "25", cid, check=False).stdout)
        raise
    finally:
        docker("stop", "-t", "9", cid, check=False)
        docker("rm", "-v", cid, check=False)


@contextmanager
def connect(port):
    # TCPInterface can return before its reader sends the initial heartbeat.
    ready = Event()

    def connected(interface):
        ready.set()

    topic = "meshtastic.connection.established"
    pub.subscribe(connected, topic)
    try:
        with TCPInterface("127.0.0.1", portNumber=port, timeout=12) as client:
            assert ready.wait(5), "Meshtastic configuration did not finish"
            yield client
    finally:
        pub.unsubscribe(connected, topic)


def request_count(server):
    return docker("logs", server).stdout.count("discovery request")


def check_diagnostics(folder):
    radio = attach(folder / "usb", "programmer")
    (radio / "product").write_text("CH341 Programmer SECRET\n")
    options = folder / "data/options.json"
    options.write_text('{"log_level":"warn"}')
    with simulator(folder) as (cid, _):
        wait_for_log(cid, "Unsupported CH341")
        wait_for_port(cid, False)
        logs = docker("logs", cid).stdout
        assert "SECRET" not in logs and "USB monitor" not in logs and "detected" not in logs
        assert not (folder / "data/radio.sha256").exists()

    # A bridge without a readable label must never become the saved radio.
    (radio / "product").unlink()
    (radio / "busnum").write_text("1\n")
    with simulator(folder) as (cid, _):
        wait_for_log(cid, "Cannot identify this USB radio")
        assert not (folder / "data/radio.sha256").exists()

    # Exercise the default Docker capability set with isolated, disposable data.
    probe = folder / "tadpole-product"
    probe.write_text("""#!/bin/bash
[[ $1 == /dev/bus/usb/001/003 ]] || exit 1
if [[ ! -e /tmp/tried ]]; then touch /tmp/tried; exit 2; fi
if [[ ! -e /tmp/retried ]]; then touch /tmp/retried; exit 2; fi
if [[ ! -e /tmp/released ]]; then
    echo "Waiting for second adapter" >&2
    until [[ -e /fixture/extra/idVendor ]]; do sleep 0.1; done
    touch /tmp/released
fi
echo MESHTOAD
""")
    probe.chmod(0o755)
    options.write_text('{"log_level":"debug"}')
    fake = folder / "fake-daemon"
    fake.write_text("""#!/bin/bash
if [[ $1 == --version ]]; then echo 2.7.26.54e0d8d; exit; fi
cat /proc/$$/status > /tmp/daemon-status
echo "CH341 Serial 1234ABCD"
echo "cb_out: error: LIBUSB_TRANSFER_STALL SECRET" >&2
echo "cb_in: error: LIBUSB_TRANSFER_STALL SECRET" >&2
echo "autoconf: Using lora-usb-meshtoad-e22.yaml as config file for SECRET"
echo "channel PSK=SECRET MESSAGE=SECRET" >&2
echo "autoconf: Unable to use SECRET" >&2
exec sleep 60
""")
    fake.chmod(0o755)
    cid = docker("run", "-d", "--network=none", "--init", "--tmpfs", "/data",
                 "-v", f"{options}:/data/options.json:ro",
                 "-v", f"{fake}:/usr/bin/meshtasticd:ro",
                 "-v", f"{probe}:/usr/local/bin/tadpole-product:ro",
                 "-e", "USB_SYSFS=/fixture", "-v", f"{folder}/usb:/fixture:ro", IMAGE).stdout.strip()
    try:
        # Two transient failures, then success on the same device number.
        wait_for_log(cid, "Retrying every 10 seconds")
        wait_for_log(cid, "Waiting for second adapter", timeout=20)
        extra = attach(folder / "usb", "extra")
        wait_for_log(cid, "Multiple CH341")
        assert "Starting meshtasticd" not in docker("logs", cid).stdout
        shutil.rmtree(extra)
        wait_for_log(cid, "USB radio profile unavailable")
        logs = docker("logs", cid).stdout
        assert "USB radio product: MESHTOAD." in logs
        assert logs.count("Retrying every 10 seconds") == logs.count("Starting meshtasticd") == 1
        assert logs.count("USB transfer stalled") == 1
        assert "Loaded MeshToad E22" in logs and "USB identity check passed" in logs
        assert "SECRET" not in logs and "1234ABCD" not in logs
        status = docker("exec", cid, "cat", "/tmp/daemon-status").stdout
        fields = dict(line.split(":", 1) for line in status.splitlines() if ":" in line)
        assert int(fields["CapEff"], 16) == 0 and int(fields["NoNewPrivs"]) == 1
    finally:
        docker("rm", "-fv", cid, check=False)
    shutil.rmtree(radio)
    options.write_text("{}")
    print("PASS: unsupported USB, probe retry, adapter change, sanitized logs, restricted daemon")


def check_first_start(folder):
    usb = folder / "usb"
    radio = attach(usb, "radio")
    data = folder / "data"
    pending = data / "radio.pending"
    saved = data / "radio.sha256"
    # A launch that never wrote preferences must not lock out a new stick.
    pending.write_text("unused\n")
    (data / "node/prefs").mkdir(parents=True)
    (radio / "serial").unlink()
    # Keep the monitor from seeing the listener until after the first unplug.
    shim = folder / "awk"
    shim.write_text("""#!/bin/bash
if [[ "$*" == *"/proc/net/tcp"* ]]; then exit 2; fi
exec /usr/bin/awk "$@"
""")
    shim.chmod(0o755)
    with simulator(folder) as (cid, _):
        wait_for_log(cid, "Retrying every 10 seconds")
        (radio / "serial").write_text("1234ABCD\n")
        wait_for_port(cid, True)
        assert docker("logs", cid).stdout.count("Starting meshtasticd") == 1
        (radio / "idVendor").unlink()
        wait_for_log(cid, "Waiting for MeshTadpole")
        wait_for_port(cid, False)
    shim.unlink()
    assert not saved.exists() and (data / "node/prefs/device.proto").is_file()
    first = pending.read_bytes()
    assert len(first.strip()) == 64
    (radio / "serial").write_text("ABCD1234\n")
    (radio / "idVendor").write_text("1a86\n")
    with simulator(folder) as (cid, _):
        wait_for_log(cid, "Different USB radio")
        assert "Starting meshtasticd" not in docker("logs", cid).stdout
        assert pending.read_bytes() == first and not saved.exists()
    (radio / "serial").write_text("1234ABCD\n")
    with simulator(folder) as (cid, _):
        wait_for_log(cid, "Meshtastic TCP gateway listening")
        assert saved.read_bytes() == first and not pending.exists()
    shutil.rmtree(radio)
    data.rename(folder / "first-start")
    data.mkdir()
    (data / "options.json").write_text("{}")
    print("PASS: delayed serial, interrupted first start, replacement refused and original recovered")


def check_discovery(cid, server, folder, port):
    wait_for_log(cid, "Waiting for MeshTadpole")
    # No radio is a healthy state. HEALTHCHECK NONE used to strand
    # Supervisor in startup even though the monitor was running.
    deadline = time.monotonic() + 20
    while docker("inspect", "--format", "{{.State.Health.Status}}", cid).stdout.strip() != "healthy":
        if time.monotonic() >= deadline:
            raise TimeoutError("USB monitor health check")
        time.sleep(1)
    wait_for_port(cid, False)
    assert request_count(server) == 0
    attach(folder / "usb", "radio")
    wait_for_port(cid, True)
    wait_for_log(cid, "USB radio product: MESHSTICK 1262")
    wait_for_log(cid, "Meshtastic TCP gateway listening")
    pid = daemon_pid(cid)
    docker("exec", cid, "bash", "-c",
           f'file=/proc/{pid}/environ; [[ -r "$file" ]] && ! grep -aEq "(SUPERVISOR|HASSIO)_TOKEN=" "$file"')
    wait_for_log(cid, "Announced Meshtastic gateway", timeout=30)
    logs = docker("logs", cid).stdout
    before_success = logs.split("Announced Meshtastic gateway", 1)[0]
    assert before_success.count("Supervisor discovery failed") == 4
    assert "replaced stale record" in docker("logs", server).stdout
    assert "fixture" not in logs and "legacy" not in logs
    print("PASS: redirect, error and malformed replies rejected, stale record refreshed and tokens isolated")
    with connect(port) as client:
        docker("restart", "-t", "1", server)
        wait_for_log(server, "replaced stale record", count=2, timeout=40)
        assert daemon_pid(cid) == pid
        assert "Restarting meshtasticd" not in docker("logs", cid).stdout
        node_id = client.myInfo.my_node_num
        assert node_id and client.getMyNodeInfo()["user"]["longName"] != "Tadpole test"
        client.localNode.setOwner(long_name="Tadpole test", short_name="TEST")
        time.sleep(2)
    with connect(port) as again:
        assert again.myInfo.my_node_num == node_id
        assert daemon_pid(cid) == pid
    print("PASS: Supervisor restart and client reconnect without a daemon restart")
    return node_id


def check_recovery(cid, server, usb):
    # Same USB path but a new device number between two scans.
    previous = daemon_pid(cid)
    new = usb / "radio" / "next"
    new.write_text("4\n")
    new.replace(usb / "radio" / "devnum")
    wait_for_log(cid, "Starting meshtasticd", count=2)
    wait_for_port(cid, True)
    assert daemon_pid(cid) != previous
    print("PASS: quick same-port reconnect")
    (usb / "radio" / "idVendor").unlink()
    wait_for_port(cid, False)
    sent = request_count(server)
    time.sleep(10)  # longer than the accelerated discovery refresh
    assert request_count(server) == sent
    (usb / "radio" / "idVendor").write_text("1a86\n")
    wait_for_port(cid, True)
    wait_for_log(server, "discovery request", count=sent + 1)
    print("PASS: Supervisor discovery on attach and reconnect")
    extra = attach(usb, "another")
    wait_for_log(cid, "Multiple CH341")
    wait_for_port(cid, False)
    sent = request_count(server)
    (extra / "idVendor").unlink()
    wait_for_port(cid, True)
    print("PASS: attach, unplug, reattach and multiple-device guard")
    # STOP leaves the TCP listener open. A port-only watchdog misses this.
    wait_for_log(server, "discovery request", count=sent + 1)
    frozen = daemon_pid(cid)
    docker("exec", cid, "bash", "-c", f"kill -STOP {frozen}")
    sent = request_count(server)
    wait_for_log(cid, "No daemon scheduling progress", timeout=24)
    assert request_count(server) == sent, "A frozen gateway was advertised"
    wait_for_port(cid, False)
    wait_for_port(cid, True)
    assert daemon_pid(cid) != frozen
    print("PASS: frozen daemon recovered while USB stayed connected")
    docker("exec", cid, "bash", "-c", f"kill -TERM {daemon_pid(cid)}")
    wait_for_log(cid, "Retrying in 10 seconds")
    wait_for_port(cid, False)
    wait_for_port(cid, True)
    print("PASS: daemon restart")


def check_missing_listener(folder, profile):
    # Exercise discovery with credentials so an accidental POST is observable.
    profile["General"]["APIPort"] = 4404
    (folder / "sim.yaml").write_text(yaml.safe_dump(profile))
    # First simulate a failed socket-table read. Then let the real scan see the closed port.
    marker = folder / "usb" / "unreadable"
    marker.touch()
    shim = folder / "awk"
    shim.write_text("""#!/bin/bash
if [[ -e /fixture/unreadable && "$*" == *"/proc/net/tcp"* ]]; then exit 2; fi
exec /usr/bin/awk "$@"
""")
    shim.chmod(0o755)
    with supervisor() as discovery, simulator(folder, discovery) as (cid, _):
        wait_for_log(cid, "Cannot inspect TCP listeners")
        time.sleep(15)
        assert "Restarting meshtasticd" not in docker("logs", cid).stdout
        marker.unlink()
        wait_for_log(cid, "TCP port 4403 has not been listening", timeout=20)
        wait_for_log(cid, "Starting meshtasticd", count=2, timeout=20)
        assert request_count(discovery[1]) == 0
        print("PASS: missing TCP listener triggers recovery without discovery")


def configure_test_radio(client):
    client.localNode.setOwner(long_name="Tadpole test", short_name="TEST")
    # The old daemon can lose the owner when four writes arrive together.
    # Give it time to persist the name before the channel and config changes.
    time.sleep(2)
    node = client.localNode
    channel = node.channels[1]
    channel.role = channel_pb2.Channel.SECONDARY
    channel.settings.name = "Test"
    channel.settings.psk = bytes(range(16))
    node.writeChannel(1)
    node.moduleConfig.telemetry.device_update_interval = 3600
    node.writeConfig("telemetry")
    node.localConfig.lora.region = config_pb2.Config.LoRaConfig.US
    node.writeConfig("lora")
    time.sleep(2)


def verify_settings(client, node_id):
    assert client.myInfo.my_node_num == node_id
    assert client.getMyNodeInfo()["user"]["longName"] == "Tadpole test"
    assert client.localNode.localConfig.lora.region == config_pb2.Config.LoRaConfig.US
    assert client.localNode.moduleConfig.telemetry.device_update_interval == 3600
    restored = client.localNode.channels[1]
    assert restored.role == channel_pb2.Channel.SECONDARY
    assert restored.settings.name == "Test"
    assert restored.settings.psk == bytes(range(16))
    key = client.localNode.localConfig.security.public_key
    assert len(key) == 32
    return key


def check_storage(folder):
    data = folder / "data"
    serial = folder / "usb/radio/serial"
    previous = "ha-meshtasticd:legacy-051"
    # Always build the actual old release, not a copy of the code under test.
    source = subprocess.check_output(["git", "archive", "63cfddd32174fc4d2e5e075573180f34e0879108:meshtasticd"])
    subprocess.run(["docker", "build", "--provenance=false", "-q", "-t", previous, "-"],
                   input=source, check=True, timeout=600)
    with simulator(folder, image=previous) as (cid, port):
        wait_for_port(cid, True)
        with connect(port) as client:
            node_id = client.myInfo.my_node_num
            configure_test_radio(client)
    with simulator(folder, image=previous) as (cid, port):
        wait_for_port(cid, True)
        with connect(port) as client:
            original_key = verify_settings(client, node_id)
    # Preserve a cold copy before each migration so rollback uses the old data.
    shutil.copytree(data, folder / "previous")
    with simulator(folder) as (cid, port):
        wait_for_log(cid, "Meshtastic TCP gateway listening")
        with connect(port) as client:
            assert verify_settings(client, node_id) == original_key
    print("PASS: 0.5.1 upgrade preserved identity, owner, region, channel and keys")
    assert (data / "radio.sha256").is_file() and (data / "config.saved").is_file()
    assert (data / "module.saved").is_file()
    shutil.copytree(data, folder / "backup")
    with simulator(folder) as (cid, port):
        wait_for_port(cid, True)
        docker("kill", cid)
    with simulator(folder) as (cid, port):
        wait_for_port(cid, True)
        with connect(port) as client:
            assert verify_settings(client, node_id) == original_key
    print("PASS: abrupt container stop and restart")

    def expect_blocked(message):
        def snapshot():
            return {f.relative_to(data): f.read_bytes() for f in data.rglob("*") if f.is_file()}
        before = snapshot()
        with simulator(folder) as (cid, _):
            wait_for_log(cid, message)
            wait_for_port(cid, False)
            assert "Starting meshtasticd" not in docker("logs", cid).stdout
        assert snapshot() == before

    serial.write_text("ABCD1234\n")
    expect_blocked("Different USB radio")
    serial.write_text("1234ABCD\n")
    decoder = folder / "protoc"
    decoder.write_text("#!/bin/sh\nkill -ILL $$\n")
    decoder.chmod(0o755)
    expect_blocked("Settings checker failed")
    decoder.unlink()
    print("PASS: decoder crash pauses startup without changing preferences")
    for name, payload in [("device", b""), ("channels", b"corrupt"), ("config", None), ("module", None)]:
        path = data / "node/prefs" / f"{name}.proto"
        saved = path.read_bytes()
        if payload is None:
            path.unlink()
        else:
            path.write_bytes(payload)
        expect_blocked("Missing or invalid saved preferences")
        path.write_bytes(saved)
    print("PASS: replacement radio and damaged preferences leave stored files untouched")
    data.rename(folder / "damaged")
    shutil.copytree(folder / "backup", data)
    with simulator(folder) as (cid, port):
        wait_for_port(cid, True)
        with connect(port) as client:
            assert verify_settings(client, node_id) == original_key
    data.rename(folder / "restored")
    shutil.copytree(folder / "previous", data)
    with simulator(folder, image=previous) as (cid, port):
        wait_for_port(cid, True)
        with connect(port) as client:
            assert verify_settings(client, node_id) == original_key
    print("PASS: cold data restore and rollback to 0.5.1")


def check_test_guards(version):
    # Both entry points load smoke before building images or booting a VM.
    for module in ("smoke", "haos"):
        result = subprocess.run([sys.executable, "-B", "-O", "-c", f"import {module}"],
                                cwd=APP.parent / "tests", capture_output=True, timeout=15, check=False)
        assert result.returncode and b"without Python optimization" in result.stderr

    # Exercise the same local build and scan on branches and tags.
    workflow = yaml.safe_load((APP.parent / ".github/workflows/test.yml").read_text())
    # PyYAML reads the unquoted workflow key "on" as True.
    triggers = workflow.get("on", workflow.get(True))
    assert "v*" in triggers["push"]["tags"], "Version tags must run the release checks"
    heading = (APP / "CHANGELOG.md").read_text().splitlines()[0]
    assert heading == f"# {version}", "Changelog and app version disagree"
    ref = os.environ.get("GITHUB_REF", "")
    if ref.startswith("refs/tags/"):
        assert ref == f"refs/tags/v{version}", "Release tag and app version disagree"
    assert workflow["permissions"] == {"contents": "read"}
    jobs = workflow["jobs"]
    assert "if" not in jobs["haos"] and "if" not in jobs["test"]
    steps = jobs["test"]["steps"]
    scan = next(step for step in steps if step.get("uses", "").startswith("anchore/scan-action@"))
    assert "if" not in scan and not scan.get("continue-on-error")
    assert scan["with"]["fail-build"] is True and scan["with"]["severity-cutoff"] == "high"
    print("PASS: optimized Python rejected, HAOS and image scans required")


def main():
    manifest = yaml.safe_load((APP / "config.yaml").read_text())
    check_test_guards(manifest["version"])
    assert manifest["options"]["log_level"] == "info"
    assert manifest["schema"]["log_level"] == "list(warn|info|debug)"
    assert manifest.get("apparmor", True)
    assert manifest["backup"] == "cold"
    assert manifest["discovery"] == ["meshtastic"]
    assert manifest["usb"] and manifest["ports"] == {"4403/tcp": None}
    assert not any(manifest.get(k) for k in ("host_network", "full_access", "privileged", "hassio_api",
                                              "homeassistant_api", "docker_api", "map", "devices", "uart"))
    assert "image" not in manifest
    for guide in (APP.parent / "README.md", APP / "DOCS.md"):
        assert manifest["name"] in guide.read_text()
    assert manifest["slug"] == "meshtasticd" and set(manifest["arch"]) == {"aarch64", "amd64"}
    profile = yaml.safe_load((APP / "meshtasticd.yaml").read_text())
    assert profile["Lora"]["Module"] == "auto"
    assert profile["General"]["APIPort"] == 4403
    docker("build", "--provenance=false", "-q", "-t", IMAGE, str(APP), timeout=600)
    print("PASS: manifest and build")
    assert (APP / "LICENSE").read_bytes() == (APP.parent / "LICENSE").read_bytes()
    for name in ("LICENSE", "NOTICE.md"):
        installed = docker("run", "--rm", "--network=none", IMAGE, "cat", "/usr/share/doc/ha-meshtasticd/" + name)
        assert installed.stdout and installed.stdout == (APP / name).read_text()
    # Check the local build, including libraries that the daemon loads indirectly.
    runtime = docker("run", "--rm", "--network=none", IMAGE, "bash", "-ec", """
        apk info -e libcurl-minimal
        curl --version | grep -w UnixSockets
        libs=$(LD_TRACE_LOADED_OBJECTS=1 /usr/bin/meshtasticd)
        grep -F 'libcurl.so.4 => /usr/lib/libcurl.so.4 ' <<< "$libs"
        if grep -Eq 'not found|libcurl-gnutls|libkrb5|libsqlite3|libxml2' <<< "$libs"; then exit 1; fi
        grep -q 'GNU GENERAL PUBLIC LICENSE' /usr/share/doc/meshtasticd/LICENSE
        grep -q 'GNU LESSER GENERAL PUBLIC LICENSE' /usr/share/common-licenses/LGPL-3
        for pkg in libgpiod3 libi2c0 protobuf-compiler libprotobuf32t64 libprotoc32t64; do
            test -s /var/lib/dpkg/status.d/$pkg
            test -s /usr/share/doc/$pkg/copyright
        done
        for pkg in orcania yder ulfius; do
            test -s /usr/share/doc/$pkg/copyright
            cat /usr/share/doc/$pkg/version
        done
        # Debian copyright files reference license texts outside their own packages.
        refs=$(grep -hoE '/usr/share/common-licenses/[-A-Za-z0-9.]+[A-Za-z0-9]' /usr/share/doc/*/copyright)
        for license in $refs; do
            test -s "$license" || { echo "Missing license text: $license"; exit 1; }
        done
        apk info -v | grep -E '^(glibc-[0-9]+[.][0-9]+-|libcurl-minimal-)'
    """)
    print(runtime.stdout.strip())
    print("PASS: minimal curl, Supervisor socket support and firmware library inventory")
    compiler = docker("build", "--provenance=false", "-q", "--target", "probe", str(APP), timeout=600).stdout.strip()
    script = Path(__file__).resolve().with_name("usb-probe.sh")
    print(docker("run", "--rm", "--network=none", "-v", f"{script}:/check.sh:ro",
                 "--entrypoint", "bash", compiler, "/check.sh").stdout.strip())
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        usb = folder / "usb"
        usb.mkdir()
        attach(usb, "unrelated", "7523")
        data = folder / "data"
        data.mkdir()
        (data / "options.json").write_text("{}")
        profile["Lora"]["Module"] = "sim"
        profile["General"]["MACAddress"] = "02:12:34:56:78:9A"
        (folder / "sim.yaml").write_text(yaml.safe_dump(profile))
        check_diagnostics(folder)
        check_first_start(folder)
        with supervisor() as discovery, simulator(folder, discovery) as (cid, port):
            node_id = check_discovery(cid, discovery[1], folder, port)
            check_recovery(cid, discovery[1], usb)
        assert (data / "options.json").read_text() == "{}"
        assert any(p.is_file() for p in (data / "node").rglob("*"))
        print("PASS: TCP handshake and simulated owner write")
        with simulator(folder) as (cid, port):
            wait_for_port(cid, True)
            wait_for_log(cid, "Supervisor discovery unavailable")
            with connect(port) as client:
                assert client.myInfo.my_node_num == node_id
                assert client.getMyNodeInfo()["user"]["longName"] == "Tadpole test"
                configure_test_radio(client)
        with simulator(folder) as (cid, port):
            wait_for_port(cid, True)
            with connect(port) as client:
                verify_settings(client, node_id)
            logs = docker("logs", cid).stdout.lower()
            for private in ("1234abcd", "02:12:34:56:78:9a", "tadpole test", f"{node_id:08x}",
                            str(node_id), "aaecawqfbgcicqolda0odw=="):
                assert private not in logs
        assert (data / "options.json").read_text() == "{}"
        print("PASS: region and secondary channel survived container replacement")
        data.rename(folder / "smoke-data")
        data.mkdir()
        (data / "options.json").write_text("{}")
        check_storage(folder)
        check_missing_listener(folder, profile)


if __name__ == "__main__":
    main()
