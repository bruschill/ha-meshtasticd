# /// script
# requires-python = ">=3.11"
# dependencies = ["meshtastic==2.7.11", "pyyaml==6.0.3"]
# ///
"""Run with uv run tests/smoke.py. No USB access or physical radio required."""
import subprocess
import tempfile
import time
from threading import Event
from contextlib import contextmanager
from pathlib import Path

import yaml
from meshtastic.tcp_interface import TCPInterface
from pubsub import pub

APP = Path(__file__).resolve().parents[1] / "meshtasticd"
IMAGE = "ha-meshtasticd:test"


def docker(*args, check=True, timeout=30):
    return subprocess.run(["docker", *args], text=True, stdout=subprocess.PIPE,
                          check=check, timeout=timeout)


@contextmanager
def simulator(folder):
    # Replace only the hardware profile. Use the production startup script.
    cid = docker("run", "-d", "--init", "--publish", "127.0.0.1::4403",
                 "-v", f"{folder}/data:/data",
                 "-v", f"{folder}/sim.yaml:/etc/meshtasticd/config.yaml:ro",
                 IMAGE).stdout.strip()
    try:
        port = int(docker("port", cid, "4403/tcp").stdout.strip().rsplit(":", 1)[1])
        for _ in range(60):
            if docker("inspect", "-f", "{{.State.Running}}", cid).stdout.strip() != "true":
                raise RuntimeError("Simulator exited")
            # Do not probe with a second TCP connection. It can displace the client.
            sockets = docker("exec", cid, "cat", "/proc/net/tcp", "/proc/net/tcp6").stdout
            if any(row[1].endswith(f":{4403:04X}") and row[3] == "0A"
                   for row in map(str.split, sockets.splitlines()) if len(row) >= 4):
                break
            time.sleep(0.25)
        else:
            raise TimeoutError("Simulator did not listen on port 4403")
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
    except Exception:
        print(docker("logs", "--tail", "25", cid, check=False).stdout)
        raise
    finally:
        docker("stop", "-t", "4", cid, check=False)
        docker("rm", "-v", cid, check=False)


def main():
    manifest = yaml.safe_load((APP / "config.yaml").read_text())
    assert manifest["usb"] and manifest["ports"] == {"4403/tcp": None}
    assert not any(manifest.get(k) for k in ("host_network", "full_access", "privileged"))
    assert manifest["slug"] == "meshtasticd" and "aarch64" in manifest["arch"]
    profile = yaml.safe_load((APP / "meshtasticd.yaml").read_text())
    assert profile["Lora"]["Module"] == "auto"
    assert profile["General"]["APIPort"] == 4403
    docker("build", "-q", "-t", IMAGE, str(APP), timeout=300)
    result = docker("run", "--rm", "--network", "none", IMAGE, check=False, timeout=15)
    assert result.returncode == 1 and "Could not locate CH341" in result.stdout
    print("PASS: manifest, build, missing radio")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        data = folder / "data"
        data.mkdir()
        (data / "options.json").write_text("{}")
        profile["Lora"]["Module"] = "sim"
        profile["General"]["MACAddress"] = "02:12:34:56:78:9A"
        (folder / "sim.yaml").write_text(yaml.safe_dump(profile))
        with simulator(folder) as client:
            node_id = client.myInfo.my_node_num
            assert node_id and client.getMyNodeInfo()["user"]["longName"] != "Tadpole test"
            client.localNode.setOwner(long_name="Tadpole test", short_name="TEST")
            time.sleep(2)
        assert (data / "options.json").read_text() == "{}"
        assert any(p.is_file() for p in (data / "node").rglob("*"))
        print("PASS: TCP handshake and simulated owner write")
        with simulator(folder) as client:
            assert client.myInfo.my_node_num == node_id
            assert client.getMyNodeInfo()["user"]["longName"] == "Tadpole test"
        print("PASS: owner and node ID survived container replacement")


if __name__ == "__main__":
    main()
