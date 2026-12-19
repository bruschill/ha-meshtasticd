# MeshTadpole for Home Assistant OS

Run a USB MeshTadpole on the same Raspberry Pi as Home Assistant OS. This app runs `meshtasticd`. The separate [Meshtastic integration](https://github.com/meshtastic/home-assistant) connects to it over TCP to provide devices, sensors, messages and automations.

**Plug in after boot.** Enable **Start on boot** and confirm the discovered gateway once. The app waits for the USB stick and restarts the daemon when you reconnect it. Home Assistant may take longer to reconnect. The app keeps its settings when the stick is removed.

## Install from GitHub

[![Add this repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fbruschill%2Fha-meshtasticd)

Use the button above or follow these steps in Home Assistant OS.

1. Open **Settings → Apps → Install app → ⋮ → Repositories**.
2. Paste `https://github.com/bruschill/ha-meshtasticd` and select **Add**. Use this exact URL without a trailing slash, `.git` or a branch suffix.
3. Close the dialog. Find **Meshtasticd for MeshTadpole** under **MeshTadpole for Home Assistant** and select **Install**. The Pi downloads the base image and builds the app.
4. Attach the antenna before plugging in the Tadpole. Leave the host port blank, keep protection mode enabled and start the app. Check **Log** for radio detection. Enable **Start on boot**.
5. Install the [Meshtastic integration](https://github.com/meshtastic/home-assistant) separately and restart Home Assistant. With [Supervisor discovery support](https://github.com/meshtastic/home-assistant/pull/326), go to **Settings → Devices & services** and confirm the discovered gateway. Older integration versions require manual TCP setup using the hostname in the app's Info tab and port `4403`.

[Set up your region and channels, verify the connection and troubleshoot](meshtasticd/DOCS.md).

## Scope

- One factory-configured [MeshTadpole](https://www.elecrow.com/meshtadpole-sx1262-usb-stick.html). The monitor matches USB ID `1a86:5512`. The daemon reads the USB product information to select a radio profile. This ID is shared with other CH341 SPI devices. Use only one matching adapter and keep unrelated SPI programmers disconnected.
- Raspberry Pi with 64-bit Home Assistant OS (`aarch64`). The image also provides `amd64` for x86 hosts.
- The [upstream Debian image](https://hub.docker.com/r/meshtastic/meshtasticd) is pinned to the multi-architecture digest for version `2.7.26.54e0d8d`. The Pi builds a small wrapper locally.
- The [Supervisor USB setting](https://developers.home-assistant.io/docs/apps/configuration/) exposes the raw USB bus. The app needs no privileged mode, host networking, general Supervisor API access or access to your Home Assistant configuration.
- For the default GitHub installation, the TCP endpoint is `23305127-meshtasticd:4403` on the [internal network](https://developers.home-assistant.io/docs/apps/communication/). Other trusted apps on that network can also reach the node. No host port is published by default.

## Development

With Docker and [uv](https://docs.astral.sh/uv/) installed, run from the project root:

```sh
uv run tests/smoke.py
```

The test builds the app, mounts a simulated USB inventory and a simulator profile, then checks device insertion, removal, reconnection, ambiguous devices and daemon recovery. It connects with the Meshtastic Python client on a random loopback port, changes a simulated node name and checks that the second container restores it. A temporary HTTP server checks announcements on attach and reconnect. The test never attaches USB hardware.

Tested on ARM64 Docker with the simulator. The Home Assistant Supervisor install, physical Tadpole, radio traffic and x86 build still need verification. Follow the hardware checklist in the [guide](meshtasticd/DOCS.md).

For an update, review the upstream release and radio profiles, change the digest and version check in the Dockerfile, run the tests and bump the app version in `config.yaml`. Back up the installed app before upgrading.
