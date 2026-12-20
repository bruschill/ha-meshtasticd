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

**Set the region and channels in Home Assistant.** Enable **Web Client** in the Meshtastic integration options. As an administrator, open **Meshtastic → Open** in the sidebar. Use **Radio Config → LoRa → Region** and **Channels → Import**. The web client shares the integration's radio connection. Keep the host port blank.

[Set up the radio, verify the connection and troubleshoot](meshtasticd/DOCS.md).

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

The test builds the app, simulates USB insertion, removal, reconnection and multiple adapters, and checks daemon recovery. A temporary HTTP server checks discovery and retries. The Meshtastic Python client connects on a random loopback port and verifies that the node identity, region and secondary channel survive container replacement. No USB hardware is attached.

[GitHub Actions](https://github.com/bruschill/ha-meshtasticd/actions/workflows/images.yml) runs the simulator on native ARM64 and AMD64 runners for pull requests and pushes to main. The [hardware checklist](meshtasticd/DOCS.md) covers the separate Supervisor install, physical Tadpole and radio tests.

### Prebuilt images

Until the 1.0 release, the registry package stays private and Home Assistant builds from source. No registry login is needed on the Pi.

- Run **Test and build Tadpole** manually on `main` for a private snapshot tagged `sha-<commit>`.
- For a release, tag the candidate commit `vX.Y.Z` matching `version` in `meshtasticd/config.yaml`. The workflow publishes the tested images as one multi-architecture image at `ghcr.io/bruschill/ha-meshtasticd:X.Y.Z`. Use a new version for each release.
- At 1.0, review the package contents and visibility before making it public. Verify that both platforms can pull the release without credentials before adding `image: ghcr.io/bruschill/ha-meshtasticd` to the default branch. For later releases, publish and verify the tagged image before merging the version bump.

For a daemon update, review the upstream release and radio profiles, change the digest and version check in the Dockerfile, run the tests and bump the app version in `config.yaml`. Back up the installed app before upgrading.
