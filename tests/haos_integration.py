"""Test discovery and the shared web client in the disposable HAOS guest."""
import hashlib
import json
import secrets
import shutil
import subprocess
import time
from contextlib import closing
from urllib.parse import parse_qs, urlsplit

import requests
import websocket
from meshtastic.protobuf import channel_pb2, config_pb2, mesh_pb2

# Manual setup uses the published release. Discovery combines the two proposed fixes.
RELEASE = "https://github.com/meshtastic/home-assistant/releases/download/v0.9.0/homeassistant-meshtastic.zip"
RELEASE_SHA256 = "7f084afb7ed839463b1d1550f08a47c6186fd2986149f769ed708003f6157959"
INTEGRATION = "1713e27edcf9b3a62afcbeccd1a80e9dbd94d1fc"  # #329
WEB = "e3a5c0971911ce1639bf5a7fb255b066ca0f6a17"  # #328
COMPONENT = "custom_components/meshtastic"
CONFIG = "/mnt/data/supervisor/homeassistant"


def install_release(g):
    archive = g.directory / "release.zip"
    subprocess.run(["curl", "-fsSL", "--retry", "3", "--max-time", "120", "-o", archive, RELEASE], check=True)
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == RELEASE_SHA256
    root = g.directory / "stable"
    shutil.unpack_archive(archive, root / COMPONENT)
    files = subprocess.check_output(["tar", "-C", root, "-cf", "-", COMPONENT])
    g.run(f"cd {CONFIG} && tar -xf -", files)


def install_candidate(g):
    repo = g.directory / "integration"
    subprocess.run(["git", "init", "-q", repo], check=True)
    subprocess.run(["git", "-C", repo, "fetch", "-q", "--depth=1",
                    "https://github.com/meshtastic/home-assistant.git", INTEGRATION, WEB],
                   check=True, timeout=120)
    # Replace both directories completely. Leaving stale hashed assets can hide a missing file.
    for revision, path in [(INTEGRATION, COMPONENT), (WEB, COMPONENT + "/meshtastic_web")]:
        files = subprocess.check_output(["git", "-C", repo, "archive", revision, path])
        g.run(f"cd {CONFIG} && rm -rf {path} && tar -xf -", files)


def restart_core(g, wait):
    g.run("ha core restart")
    port = g.api("core/info")["port"]
    # The root redirects with an empty body before onboarding. The onboarding API
    # disappears afterward. Both states have a working HTTP server.
    check = f"docker exec homeassistant curl -fsS -o /dev/null --max-time 5 http://127.0.0.1:{port}/ && echo ready"
    wait(lambda: g.run(check, optional=True), "Core web server", 180)
    return port


class Core:
    def __init__(self, port):
        self.url = f"http://127.0.0.1:{port}"
        self.session = requests.Session()
        self.session.trust_env = False

    def request(self, path, **kwargs):
        method = "POST" if kwargs else "GET"
        response = self.session.request(method, self.url + path, timeout=90, allow_redirects=False, **kwargs)
        assert response.status_code in (200, 201), (path, response.status_code)
        return response.json()

    def onboard(self):
        client = self.url + "/"
        users = self.request("/api/onboarding/users", json={
            "name": "Lab", "username": "lab", "password": secrets.token_urlsafe(32),
            "client_id": client, "language": "en",
        })
        token = self.request("/auth/token", data={
            "grant_type": "authorization_code", "code": users["auth_code"], "client_id": client,
        })["access_token"]
        self.session.headers["Authorization"] = "Bearer " + token
        self.request("/api/onboarding/core_config", json={})
        self.request("/api/onboarding/analytics", json={})
        self.request("/api/onboarding/integration", json={
            "client_id": client, "redirect_uri": client + "auth_callback",
        })

    def rpc(self, command, **args):
        reply = self.rpc_reply(command, **args)
        assert reply["success"], command
        return reply["result"]

    def rpc_reply(self, command, **args):
        url = self.url.replace("http:", "ws:") + "/api/websocket"
        with closing(websocket.create_connection(url, suppress_origin=True, timeout=15,
                                                 http_no_proxy=["127.0.0.1"])) as ws:
            assert json.loads(ws.recv())["type"] == "auth_required"
            token = self.session.headers["Authorization"].removeprefix("Bearer ")
            ws.send(json.dumps({"type": "auth", "access_token": token}))
            assert json.loads(ws.recv())["type"] == "auth_ok"
            ws.send(json.dumps({"id": 1, "type": command, **args}))
            return json.loads(ws.recv())

    def flows(self):
        return [f for f in self.rpc("config_entries/flow/progress") if f["handler"] == "meshtastic"]

    def enroll_manual(self, node):
        step = self.request("/api/config/config_entries/flow", json={"handler": "meshtastic"})
        assert step["step_id"] == "user"
        path = "/api/config/config_entries/flow/" + step["flow_id"]
        step = self.request(path, json={"next_step_id": "manual_tcp"})
        assert step["step_id"] == "manual_tcp"
        step = self.request(path, json={"tcp_host": "local-meshtasticd", "tcp_port": 4403})
        self.finish_setup(path, step, node)

    def enroll(self, node, wait):
        flow, = wait(self.flows, "Meshtastic discovery card", 120)
        assert flow["context"]["source"] == "hassio"
        path = "/api/config/config_entries/flow/" + flow["flow_id"]
        step = self.request(path)
        assert step["step_id"] == "hassio_confirm"
        target = step["description_placeholders"]
        assert target["host"] == "local-meshtasticd" and target["port"] == "4403"
        step = self.request(path, json={})
        self.finish_setup(path, step, node)

    def finish_setup(self, path, step, node):
        assert step["step_id"] == "node"
        field = next(item for item in step["data_schema"] if item["name"] == "node")
        choice, = field["selector"]["select"]["options"]
        assert int(choice["value"]) == node
        step = self.request(path, json={"node": choice["value"]})
        for name in ("notify_platform", "web_client", "tcp_proxy", "chat"):
            assert step.get("step_id") == name, name
            data = {item["name"]: item["default"] for item in step["data_schema"] if "default" in item}
            if name in ("web_client", "tcp_proxy"):
                data["enable"] = name == "web_client"
            step = self.request(path, json=data)
        assert step["type"] == "create_entry"

    def gateway(self, source="hassio"):
        entries = self.request("/api/config/config_entries/entry")
        entry, = [e for e in entries if e["domain"] == "meshtastic"]
        assert entry["source"] == source
        if entry["state"] != "loaded":
            return None
        gateways = [s for s in self.rpc("get_states") if s["entity_id"].startswith("meshtastic.")
                    and s["attributes"].get("device_class") == "gateway"]
        if not gateways:
            return None
        gateway, = gateways
        if gateway["state"] == "Connected":
            return entry["entry_id"], gateway["entity_id"]
        return None

    def check_web(self, entity, node, *, bundle=None, region=config_pb2.Config.LoRaConfig.US, channel="Test"):
        link = self.rpc("meshtastic/web_client/open", entity_id=entity)["url"]
        assert link.startswith("/meshtastic/web/index.html?")
        # Use only the browser grant, never the administrator's bearer token.
        with requests.Session() as browser:
            browser.trust_env = False
            try:
                page = browser.get(self.url + link, timeout=10, allow_redirects=False)
                assert page.status_code == 200 and "text/html" in page.headers["Content-Type"]
                if bundle:
                    script, digest = bundle
                    assert f'src="/meshtastic/web/{script}"' in page.text
                    asset = browser.get(self.url + "/meshtastic/web/" + script, timeout=15, allow_redirects=False)
                    assert asset.status_code == 200 and hashlib.sha256(asset.content).hexdigest() == digest
                path, = parse_qs(urlsplit(link).query)["path"]
                assert path.startswith("/meshtastic/web/")
                check_config(browser, self.url + path + "/api/v1/", node, region, channel)
            except requests.RequestException:
                raise RuntimeError("Web client request failed") from None


def check_config(browser, api, node, region, channel):
    request_id = secrets.randbelow(2**31 - 1) + 1
    payload = mesh_pb2.ToRadio(want_config_id=request_id).SerializeToString()
    result = browser.put(api + "toradio", data=payload, timeout=15, allow_redirects=False,
                         headers={"Content-Type": "application/x-protobuf"})
    assert result.status_code == 200, result.status_code
    seen = set()
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        response = browser.get(api + "fromradio", timeout=35, allow_redirects=False)
        assert response.status_code == 200, response.status_code
        msg = mesh_pb2.FromRadio.FromString(response.content)
        if msg.HasField("my_info"):
            assert msg.my_info.my_node_num == node
            seen.add("node")
        if msg.config.HasField("lora"):
            assert msg.config.lora.region == region
            seen.add("region")
        if msg.channel.index == 1:
            assert msg.channel.role == channel_pb2.Channel.SECONDARY
            assert msg.channel.settings.name == channel and msg.channel.settings.psk == bytes(range(16))
            seen.add("channel")
        if msg.config_complete_id == request_id:
            assert seen == {"node", "region", "channel"}, seen
            return
    raise TimeoutError("Web client configuration")


def test_integration(g, node, container, wait, *, browser=False):
    def connected():
        # The gateway entity can still say Connected during a reconnect.
        # Inspect the socket without opening a second radio connection.
        sockets = g.run(f"docker exec {container} cat /proc/net/tcp /proc/net/tcp6")
        return any(row[1].endswith(f":{4403:04X}") and row[3] == "01"
                   for row in map(str.split, sockets.splitlines()) if len(row) >= 4)

    def completed_reconnects():
        # Count only the pinned integration's completion event inside the VM.
        return int(g.run("docker logs homeassistant 2>&1 | grep -c 'Reconnect finished' || true"))

    def reconnect(offline_seconds):
        completed = completed_reconnects()
        removals = g.logs().count("Waiting for MeshTadpole")
        g.run(f"docker exec {container} mv /sim/usb/radio /sim/offline")
        wait(lambda: g.logs().count("Waiting for MeshTadpole") > removals and not connected(),
             "USB removal and TCP disconnect")
        if offline_seconds:
            time.sleep(offline_seconds)
            assert not connected()
        g.run(f"docker exec {container} mv /sim/offline /sim/usb/radio")
        wait(lambda: "Announced Meshtastic gateway" in g.logs().rsplit("Waiting for MeshTadpole", 1)[-1],
             "USB reconnect with HA connected")
        wait(connected, "HA TCP reconnect", 180)
        # Core requests the radio configuration after opening the socket.
        # A competing web request can interrupt that exchange.
        wait(lambda: completed_reconnects() > completed, "HA radio configuration after reconnect", 180)

    install_release(g)
    port = restart_core(g, wait)
    with g.tunnel("127.0.0.1", port) as local:
        core = Core(local)
        core.onboard()
        core.enroll_manual(node)
        manual = wait(lambda: core.gateway("user"), "manual TCP gateway")
        core.check_web(manual[1], node, bundle=(
            "index-D2h7hMdQ.js", "c56af04f706b3eee96eb6f85e2054a698ef7ef4ce07813c954db7d270694bdae",
        ))
        print("PASS: manual TCP setup and web client on the published v0.9.0 integration")
        # Only the disposable guest has this entry. Discovery must create its own.
        deleted = core.session.delete(core.url + "/api/config/config_entries/entry/" + manual[0], timeout=60)
        assert deleted.status_code == 200 and not deleted.json()["require_restart"]
        wait(lambda: not connected(), "manual TCP disconnect")
        install_candidate(g)
        restarted_port = restart_core(g, wait)
        assert restarted_port == port
        core.enroll(node, wait)
        gateway = wait(core.gateway, "HA gateway")
        assert connected()
        core.check_web(gateway[1], node, bundle=(
            "index-BW0eFjtC.js", "2ce4be32934a338ddea7c9767413d68636fe5ca016f76adab9aad24ddd1bce40",
        ))
        print("PASS: Supervisor discovery, setup, Web 2.8.2 bundle and radio configuration")

        def track_reconnects():
            core.request("/api/services/logger/set_level", json={
                "custom_components.meshtastic.aiomeshtastic.MeshInterface": "debug",
            })

        def verify_recovery(event):
            wait(connected, "gateway TCP connection")
            assert wait(core.gateway, "HA gateway reconnect", 180) == gateway
            core.check_web(gateway[1], node)
            assert not core.flows() and len(g.discovery()) == 1
            print(f"PASS: {event}, same gateway and web client, no duplicate card")

        track_reconnects()
        for attempt in range(1, 6):
            reconnect(20 if attempt == 5 else 0)
            verify_recovery(f"USB reconnect {attempt}")

        completed = completed_reconnects()
        g.app("restart")
        wait(lambda: completed_reconnects() > completed, "configuration after app restart", 180)
        verify_recovery("app restart")
        restarted_port = restart_core(g, wait)
        assert restarted_port == port
        verify_recovery("Core restart")

        # Supervisor restarts its service inside the existing container.
        started = ("docker logs --timestamps hassio_supervisor 2>&1 | "
                   "grep -F 'Supervisor is up and running' | tail -1 | cut -d' ' -f1")
        previous = g.run(started)
        assert previous, "Supervisor startup log missing"
        g.run("ha supervisor restart")
        wait(lambda: g.run(started, optional=True) not in ("", previous) and g.ready(),
             "new Supervisor startup", 240)
        verify_recovery("Supervisor restart")

        if browser:
            from haos_browser import check_browser

            track_reconnects()  # Core restarted and cleared the temporary log level.
            check_browser(g, core, node, gateway, reconnect)
            assert wait(core.gateway, "gateway after browser setup") == gateway
            assert not core.flows() and len(g.discovery()) == 1
