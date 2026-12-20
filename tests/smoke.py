# /// script
# requires-python = ">=3.11"
# dependencies = ["meshtastic==2.7.11", "pyyaml==6.0.3"]
# ///
"""Run with uv run tests/smoke.py. No USB access or physical radio required."""
import os
import subprocess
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

APP = Path(__file__).resolve().parents[1] / "meshtasticd"
IMAGE = "ha-meshtasticd:test"


def docker(*args, check=True, timeout=30):
    return subprocess.run(["docker", *args], text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE if args[0] == "logs" else None,
                          check=check, timeout=timeout)


def wait_for_log(cid, message, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if message in docker("logs", cid).stdout:
            return
        time.sleep(0.25)
    raise TimeoutError(message)


def wait_for_port(cid, expected):
    for _ in range(50):
        sockets = docker("exec", cid, "cat", "/proc/net/tcp", "/proc/net/tcp6").stdout
        listening = any(row[1].endswith(f":{4403:04X}") and row[3] == "0A"
                        for row in map(str.split, sockets.splitlines()) if len(row) >= 4)
        if listening == expected:
            return
        time.sleep(0.25)
    raise TimeoutError(f"Expected listening={expected}")


def attach(usb, name, pid="5512"):
    path = usb / name
    path.mkdir()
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
def simulator(folder, hotplug=False, discovery=None):
    # Only a temporary inventory and simulated profile, never host USB devices.
    usb = folder / "usb"
    args = ["--network", discovery[0], "-e", "SUPERVISOR_TOKEN=fixture"] if discovery else []
    # Keep the private node directory readable and removable by the Linux test runner.
    cid = docker("run", "-d", "--init", "--user", f"{os.getuid()}:{os.getgid()}",
                 *args, "--publish", "127.0.0.1::4403",
                 "-e", "USB_SYSFS=/fixture", "-v", f"{usb}:/fixture:ro",
                 "-v", f"{folder}/data:/data",
                 "-v", f"{folder}/sim.yaml:/etc/meshtasticd/config.yaml:ro",
                 IMAGE).stdout.strip()
    try:
        port = int(docker("port", cid, "4403/tcp").stdout.strip().rsplit(":", 1)[1])
        if hotplug:
            wait_for_log(cid, "Waiting for MeshTadpole")
            wait_for_port(cid, False)
            assert "valid announcement" not in docker("logs", discovery[1]).stdout
            attach(usb, "radio")
        wait_for_port(cid, True)
        wait_for_log(cid, "USB radio product: MESHSTICK 1262")
        wait_for_log(cid, "Meshtastic TCP gateway listening")
        if discovery:
            wait_for_log(cid, "Supervisor discovery failed")
            assert "test redirect" in docker("logs", discovery[1]).stdout
            assert "Announced Meshtastic gateway" not in docker("logs", cid).stdout
            docker("exec", cid, "bash", "-c",
                   'for f in /proc/[0-9]*/comm; do '
                   'if [[ $(cat "$f") == meshtasticd ]]; then '
                   'envfile=${f%/comm}/environ; '
                   '[[ -r "$envfile" ]] && ! grep -aq "SUPERVISOR_TOKEN=" "$envfile"; exit $?; fi; done; exit 1')
            wait_for_log(cid, "Announced Meshtastic gateway", timeout=45)
            print("PASS: redirect rejected, retry succeeded and daemon has no Supervisor token")
            assert docker("logs", discovery[1]).stdout.count("valid announcement") == 1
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
        if hotplug:
            assert docker("logs", discovery[1]).stdout.count("valid announcement") == 1
            (usb / "radio" / "idVendor").unlink()
            wait_for_port(cid, False)
            (usb / "radio" / "idVendor").write_text("1a86\n")
            wait_for_port(cid, True)
            wait_for_log(discovery[1], "valid announcement\nvalid announcement")
            print("PASS: Supervisor discovery on attach and reconnect")
            extra = attach(usb, "another")
            wait_for_log(cid, "Multiple CH341")
            wait_for_port(cid, False)
            (extra / "idVendor").unlink()
            wait_for_port(cid, True)
            print("PASS: attach, unplug, reattach and multiple-device guard")
            # Simulate a daemon exit while the radio remains attached.
            docker("exec", cid, "bash", "-c",
                   'for f in /proc/[0-9]*/comm; do '
                   'if [[ $(cat "$f") == meshtasticd ]]; then '
                   'pid=${f%/comm}; kill -TERM "${pid##*/}"; exit 0; fi; done; exit 1')
            wait_for_log(cid, "Retrying in 10 seconds")
            wait_for_port(cid, False)
            wait_for_port(cid, True)
            print("PASS: daemon restart")
    except Exception:
        print(docker("logs", "--tail", "25", cid, check=False).stdout)
        raise
    finally:
        docker("stop", "-t", "9", cid, check=False)
        docker("rm", "-v", cid, check=False)


def main():
    manifest = yaml.safe_load((APP / "config.yaml").read_text())
    assert manifest["discovery"] == ["meshtastic"]
    assert manifest["usb"] and manifest["ports"] == {"4403/tcp": None}
    assert not any(manifest.get(k) for k in ("host_network", "full_access", "privileged"))
    assert manifest["slug"] == "meshtasticd" and set(manifest["arch"]) == {"aarch64", "amd64"}
    profile = yaml.safe_load((APP / "meshtasticd.yaml").read_text())
    assert profile["Lora"]["Module"] == "auto"
    assert profile["General"]["APIPort"] == 4403
    docker("build", "--provenance=false", "-q", "-t", IMAGE, str(APP), timeout=600)
    print("PASS: manifest and build")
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
        with supervisor() as discovery, simulator(folder, hotplug=True, discovery=discovery) as client:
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
            # Exercise the same radio settings the HA web client edits, on the simulator only.
            node = client.localNode
            channel = node.channels[1]
            channel.role = channel_pb2.Channel.SECONDARY
            channel.settings.name = "Test"
            channel.settings.psk = bytes(range(16))
            node.writeChannel(1)
            node.localConfig.lora.region = config_pb2.Config.LoRaConfig.US
            node.writeConfig("lora")
            time.sleep(2)
        print("PASS: owner and node ID survived container replacement")
        with simulator(folder) as client:
            assert client.myInfo.my_node_num == node_id
            assert client.localNode.localConfig.lora.region == config_pb2.Config.LoRaConfig.US
            restored = client.localNode.channels[1]
            assert restored.role == channel_pb2.Channel.SECONDARY
            assert restored.settings.name == "Test"
            assert restored.settings.psk == bytes(range(16))
        assert (data / "options.json").read_text() == "{}"
        print("PASS: region and secondary channel survived container replacement")


if __name__ == "__main__":
    main()
