"""Test discovery and the shared web client in the disposable HAOS guest."""
import json
import secrets
import subprocess
import time
from contextlib import closing
from urllib.parse import parse_qs, urlsplit

import requests
import websocket
from meshtastic.protobuf import channel_pb2, config_pb2, mesh_pb2

# meshtastic/home-assistant#329 includes discovery and serializes reconnects across retries.
INTEGRATION = "1713e27edcf9b3a62afcbeccd1a80e9dbd94d1fc"


def install(g, wait):
    repo = g.directory / "integration"
    subprocess.run(["git", "init", "-q", repo], check=True)
    subprocess.run(["git", "-C", repo, "fetch", "-q", "--depth=1",
                    "https://github.com/meshtastic/home-assistant.git", INTEGRATION],
                   check=True, timeout=120)
    files = subprocess.check_output(["git", "-C", repo, "archive", INTEGRATION,
                                     "custom_components/meshtastic"])
    g.run("cd /mnt/data/supervisor/homeassistant && tar -xf -", files)
    g.run("ha core restart")
    port = g.api("core/info")["port"]
    wait(lambda: g.run(f"docker exec homeassistant curl -fsS --max-time 5 http://127.0.0.1:{port}/api/onboarding", optional=True),
         "Core onboarding", 180)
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
        url = self.url.replace("http:", "ws:") + "/api/websocket"
        with closing(websocket.create_connection(url, suppress_origin=True, timeout=15,
                                                 http_no_proxy=["127.0.0.1"])) as ws:
            assert json.loads(ws.recv())["type"] == "auth_required"
            token = self.session.headers["Authorization"].removeprefix("Bearer ")
            ws.send(json.dumps({"type": "auth", "access_token": token}))
            assert json.loads(ws.recv())["type"] == "auth_ok"
            ws.send(json.dumps({"id": 1, "type": command, **args}))
            reply = json.loads(ws.recv())
            assert reply["success"], command
            return reply["result"]

    def flows(self):
        return [f for f in self.rpc("config_entries/flow/progress") if f["handler"] == "meshtastic"]

    def enroll(self, node, wait):
        flow, = wait(self.flows, "Meshtastic discovery card", 120)
        assert flow["context"]["source"] == "hassio"
        path = "/api/config/config_entries/flow/" + flow["flow_id"]
        step = self.request(path)
        assert step["step_id"] == "hassio_confirm"
        target = step["description_placeholders"]
        assert target["host"] == "local-meshtasticd" and target["port"] == "4403"
        step = self.request(path, json={})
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

    def gateway(self):
        entries = self.request("/api/config/config_entries/entry")
        entry, = [e for e in entries if e["domain"] == "meshtastic"]
        assert entry["source"] == "hassio"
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

    def check_web(self, entity, node):
        link = self.rpc("meshtastic/web_client/open", entity_id=entity)["url"]
        assert link.startswith("/meshtastic/web/index.html?")
        # Use only the browser grant, never the administrator's bearer token.
        with requests.Session() as browser:
            browser.trust_env = False
            try:
                page = browser.get(self.url + link, timeout=10, allow_redirects=False)
                assert page.status_code == 200 and "text/html" in page.headers["Content-Type"]
                path, = parse_qs(urlsplit(link).query)["path"]
                assert path.startswith("/meshtastic/web/")
                check_config(browser, self.url + path + "/api/v1/", node)
            except requests.RequestException:
                raise RuntimeError("Web client request failed") from None


def check_config(browser, api, node):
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
            assert msg.config.lora.region == config_pb2.Config.LoRaConfig.US
            seen.add("region")
        if msg.channel.index == 1:
            assert msg.channel.role == channel_pb2.Channel.SECONDARY
            assert msg.channel.settings.name == "Test" and msg.channel.settings.psk == bytes(range(16))
            seen.add("channel")
        if msg.config_complete_id == request_id:
            assert seen == {"node", "region", "channel"}, seen
            return
    raise TimeoutError("Web client configuration")


def test_integration(g, node, container, wait):
    def connected():
        # The gateway entity can still say Connected during a reconnect.
        # Inspect the socket without opening a second radio connection.
        sockets = g.run(f"docker exec {container} cat /proc/net/tcp /proc/net/tcp6")
        return any(row[1].endswith(f":{4403:04X}") and row[3] == "01"
                   for row in map(str.split, sockets.splitlines()) if len(row) >= 4)

    def completed_reconnects():
        # Count only the pinned integration's completion event inside the VM.
        return int(g.run("docker logs homeassistant 2>&1 | grep -c 'Reconnect finished' || true"))

    def reconnect():
        completed = completed_reconnects()
        removals = g.logs().count("Waiting for MeshTadpole")
        g.run(f"docker exec {container} mv /sim/usb/radio /sim/offline")
        wait(lambda: g.logs().count("Waiting for MeshTadpole") > removals and not connected(),
             "USB removal and TCP disconnect")
        g.run(f"docker exec {container} mv /sim/offline /sim/usb/radio")
        wait(lambda: "Announced Meshtastic gateway" in g.logs().rsplit("Waiting for MeshTadpole", 1)[-1],
             "USB reconnect with HA connected")
        wait(connected, "HA TCP reconnect", 180)
        # Core requests the radio configuration after opening the socket.
        # A competing web request can interrupt that exchange.
        wait(lambda: completed_reconnects() > completed, "HA radio configuration after reconnect", 180)

    port = install(g, wait)
    with g.tunnel("127.0.0.1", port) as local:
        core = Core(local)
        core.onboard()
        core.enroll(node, wait)
        gateway = wait(core.gateway, "HA gateway")
        assert connected()
        core.check_web(gateway[1], node)
        print("PASS: Supervisor discovery card, setup and web client configuration")
        core.request("/api/services/logger/set_level", json={
            "custom_components.meshtastic.aiomeshtastic.MeshInterface": "debug",
        })
        for attempt in range(1, 6):
            reconnect()
            assert wait(core.gateway, "HA gateway reconnect") == gateway
            core.check_web(gateway[1], node)
            assert not core.flows() and len(g.discovery()) == 1
            print(f"PASS: USB reconnect {attempt}, same gateway and web client, no duplicate card")
