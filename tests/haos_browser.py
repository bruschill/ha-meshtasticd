"""Exercise the bundled web client only on the disposable HAOS simulator."""
import re
import secrets
from urllib.parse import urlsplit

import yaml
from haos_integration import Core
from meshtastic.protobuf import config_pb2
from playwright.sync_api import Error, expect, sync_playwright


def check_member_access(owner, entity):
    username = "member" + secrets.token_hex(4)
    password = secrets.token_urlsafe(24)
    user = owner.rpc("config/auth/create", name=username, group_ids=["system-users"])["user"]
    owner.rpc("config/auth_provider/homeassistant/create", user_id=user["id"], username=username, password=password)
    member = Core(urlsplit(owner.url).port)
    client = member.url + "/"
    flow = member.request("/auth/login_flow", json={
        "client_id": client, "handler": ["homeassistant", None], "redirect_uri": client + "auth_callback",
    })
    login = member.request("/auth/login_flow/" + flow["flow_id"], json={
        "client_id": client, "username": username, "password": password,
    })
    token = member.request("/auth/token", data={
        "client_id": client, "grant_type": "authorization_code", "code": login["result"],
    })
    member.session.headers["Authorization"] = "Bearer " + token["access_token"]
    assert not member.rpc("auth/current_user")["is_admin"]
    reply = member.rpc_reply("meshtastic/web_client/open", entity_id=entity)
    assert not reply["success"] and reply["error"]["code"] == "unauthorized"
    print("PASS: signed-in non-admin denied a web client grant")


def settings(page, section):
    page.evaluate('section => { location.hash = "/settings/" + section; }', section)


def check_settings(page, region, channel):
    settings(page, "lora")
    expect(page.get_by_role("combobox").first).to_have_text(region, timeout=30000)
    settings(page, "channels")
    slot = page.get_by_role("button", name=re.compile(rf"^1 {channel} Secondary"))
    slot.click()
    expect(page.get_by_role("textbox", name="Name", exact=True)).to_have_value(channel)


def check_browser(g, core, node, gateway, reconnect):
    # These edits would affect RF operation on hardware. Require the simulated profile.
    profile = g.run("docker exec app_local_meshtasticd cat /etc/meshtasticd/config.yaml")
    assert yaml.safe_load(profile)["Lora"]["Module"] == "sim"
    entity = gateway[1]
    check_member_access(core, entity)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        context = browser.new_context(locale="en-US", service_workers="block")
        context.route("**/*", lambda r: r.continue_() if r.request.url.startswith(core.url + "/") else r.abort())
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda _: errors.append(True))

        def open_client():
            grant = core.rpc("meshtastic/web_client/open", entity_id=entity)["url"]
            assert grant.startswith("/meshtastic/web/index.html?")
            page.goto(core.url + grant)

        def wait_for_channel(channel):
            # The client connects asynchronously and may redirect during startup.
            page.get_by_text(channel, exact=True).first.wait_for(timeout=120000)

        stage = "open the administrator web client"
        try:
            open_client()
            wait_for_channel("Test")
            stage = "verify the original settings"
            check_settings(page, "US", "Test")
            stage = "edit and save a simulated channel and region"
            page.get_by_role("textbox", name="Name", exact=True).fill("LabRC")
            settings(page, "lora")
            page.get_by_role("combobox").first.click()
            page.get_by_role("option", name="EU_868", exact=True).click()
            page.get_by_role("button", name="Save changes", exact=True).click()
            page.get_by_text("Saved", exact=True).first.wait_for(timeout=120000)
            stage = "load the saved channel after reload"
            # Reload the same grant at the landing page, as on the initial visit.
            page.evaluate("history.replaceState(history.state, '', location.pathname + location.search)")
            page.reload()
            wait_for_channel("LabRC")
            stage = "verify saved settings after reload"
            check_settings(page, "EU_868", "LabRC")
            print("PASS: administrator saved region and secondary channel in Chromium and reloaded")
            page.close()
            reconnect(0)
            stage = "verify saved settings after USB reconnect"
            page = context.new_page()
            page.on("pageerror", lambda _: errors.append(True))
            open_client()
            wait_for_channel("LabRC")
            check_settings(page, "EU_868", "LabRC")
            assert not errors
        except (Error, AssertionError):
            # Browser exceptions can include a grant URL or radio settings.
            raise RuntimeError(f"Browser test could not {stage}") from None
        finally:
            browser.close()
    core.check_web(entity, node, region=config_pb2.Config.LoRaConfig.EU_868, channel="LabRC")
    print("PASS: fresh browser grant after USB recovery and independent channel key verification")
