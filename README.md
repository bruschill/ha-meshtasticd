# USB Gateway for MeshTadpole

Connect one MeshTadpole USB radio to a Raspberry Pi or x86-64 computer running 64-bit Home Assistant OS. This app runs `meshtasticd`, detects the stick and restarts the radio software when you reconnect it. The separate [Meshtastic® integration](https://github.com/meshtastic/home-assistant) adds devices, sensors, messages and automations to Home Assistant.

| Component | Version and purpose |
| --- | --- |
| [USB Gateway for MeshTadpole](meshtasticd/CHANGELOG.md) | 1.0.0 runs the radio and stores its settings and keys on the host. |
| [Meshtastic integration](https://github.com/meshtastic/home-assistant/releases/tag/v0.10.0) | Use v0.10.0 or later for automatic discovery. Version 0.10.0 includes Web 2.8.3 and improved reconnect handling. |
| Home Assistant Core | Integration v0.10.0 [requires Core 2026.12.2 or later](https://github.com/meshtastic/home-assistant/blob/v0.10.0/hacs.json). |

You need an administrator account, internet access, a factory-configured MeshTadpole and its antenna. Home Assistant downloads dependencies and builds the app on your host during installation and updates. Allow several minutes. You can complete setup without SSH.

## Install from GitHub

[![Add this repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fbruschill%2Fha-meshtasticd)

1. Add the repository with the button above or paste `https://github.com/bruschill/ha-meshtasticd` into **Settings → Apps → Install app → ⋮ → Repositories**. Install **USB Gateway for MeshTadpole**.
2. Keep protection mode on and the host port blank. Turn on **Start on boot** and start the app. Attach the antenna, then plug in the stick. Check **Log** for `Meshtastic TCP gateway listening`.
3. Install **Meshtastic** from **Settings → Marketplace** or HACS. If Marketplace still lists v0.9.0, refresh the Meshtastic repository listing and check the version again. Restart Home Assistant.
4. Open **Settings → Devices & services** and confirm the discovered gateway. If no card appears, [check discovery](meshtasticd/DOCS.md#no-discovery-card) or add **Meshtastic → TCP/IP** manually using host `23305127-meshtasticd` and port `4403`.
5. Select your node, turn on **Enable Web Client** and leave the TCP proxy off. As an administrator, open **Meshtastic → Open** from the sidebar to [set the region and channels](meshtasticd/DOCS.md#3-set-the-region-and-channels-in-home-assistant).

## Upgrade to 1.0.0

[Back up the app and its data](meshtasticd/DOCS.md#5-backup-and-recovery) before updating. Older versions may appear as **Meshtasticd for MeshTadpole**. Keep the original stick and integration entry. Update the app in place, then check that the same gateway shows **Connected** and your region and channels are intact.

Update the integration separately. After an integration update, restart Home Assistant and reopen the web client from the sidebar. An existing gateway reconnects without another discovery card.

[Installation guide](meshtasticd/DOCS.md) · [No discovery card?](meshtasticd/DOCS.md#no-discovery-card) · [Troubleshooting](meshtasticd/DOCS.md#troubleshooting)

## Scope

- One factory-configured [MeshTadpole](https://www.elecrow.com/meshtadpole-sx1262-usb-stick.html). The monitor checks USB ID `1a86:5512` and a [recognized product family](meshtasticd/DOCS.md#troubleshooting). If Linux omits the product, a small helper reads the USB descriptor from that device and accepts only the factory `MESHTOAD` label. The daemon reads the USB product information to select a radio profile. This ID is shared with other CH341 SPI devices. Use only one matching adapter and keep unrelated SPI programmers disconnected.
- Raspberry Pi with 64-bit Home Assistant OS (`aarch64`). 64-bit x86 hosts (`amd64`) are also supported.
- The [upstream Debian image](https://hub.docker.com/r/meshtastic/meshtasticd) is pinned to the multi-architecture digest for version `2.7.26.54e0d8d`. The app copies the daemon and its radio profiles into a separate [Wolfi](https://github.com/wolfi-dev/os) runtime. The image includes the [firmware’s GPLv3 license](https://github.com/meshtastic/firmware/blob/54e0d8d0ab2ff56b3a9ce967e53f79e49af560fb/LICENSE) at `/usr/share/doc/meshtasticd/LICENSE`. The C compiler stays in the build stages.
- The [Supervisor USB setting](https://developers.home-assistant.io/docs/apps/configuration/) exposes the raw USB bus. The app needs no privileged mode, host networking, general Supervisor API access or access to your Home Assistant configuration.
- For the default GitHub installation, the TCP endpoint is `23305127-meshtasticd:4403` on the [internal network](https://contributors.home-assistant.io/apps/guides/communication/#the-internal-network). Other apps on that network can control the radio without a login. Leave the host port blank. Only one direct client can connect at a time. The web client shares the integration’s connection.

## Development

[Contributing](CONTRIBUTING.md) covers local checks, the optional 48-hour Pi test and how to boot a disposable Home Assistant OS guest. [GitHub Actions](https://github.com/bruschill/ha-meshtasticd/actions/workflows/test.yml) tests ARM64 and AMD64 images. The VM tests manual TCP setup, discovery and five simulated USB reconnects on the published v0.10.0 integration. It checks upgrades, rollback, backup restore, service restarts and reboot. Chromium verifies that an administrator can change the region and secondary channel and read them after a reload and USB reconnect. The integration must deny a standard user access to the radio web client. Verify physical radio traffic separately using the [Pi checklist](meshtasticd/DOCS.md#4-verify-on-the-pi).

Dependabot checks Docker and GitHub Actions weekly. Review upstream radio profiles and the pinned daemon version together before accepting an image change.

### Runtime permissions and scanning

The daemon runs with `no_new_privs`. When Linux allows it, the launcher also removes all capabilities from the daemon’s bounding set. The monitor keeps the container’s existing permissions to read USB and process state, check files and stop the daemon. The simulator checks the launcher with Docker’s default permissions and runs the radio tests as a restricted user. Verify USB access on the Pi with protection mode enabled.

Keep [Home Assistant’s default AppArmor profile](https://contributors.home-assistant.io/apps/guides/security/#apparmor) until a narrower profile has been tested on Home Assistant OS. A custom profile replaces the default. On a dedicated test host, check audit logs during USB reconnects, preference checks, configuration writes, watchdog recovery, Supervisor discovery and backup restores. Test enforcement before shipping a profile. Docker Desktop cannot verify these host rules.

The runtime uses signed Wolfi packages and the minimal curl library for Supervisor discovery. The Dockerfile sets minimum versions for curl and glibc. It rebuilds Orcania, Yder and Ulfius from Debian’s signed source repositories so Ulfius uses the same curl library as the launcher. The app uses Debian’s `protoc` to check saved settings on CPUs such as the Raspberry Pi 4. The decoder, its two libraries, libgpiod and libi2c retain their package records under `/var/lib/dpkg/status.d`. The runtime stores the dependency notices under `/usr/share/doc` and their referenced license texts under `/usr/share/common-licenses`. Scanners may miss libraries outside the main package database.

For glibc 2.44-r38, the [Wolfi recipe](https://github.com/wolfi-dev/os/blob/50d938dfe0aeb0e90d016c88f772262eb5b5d020/glibc-2.44.yaml) uses [the GNU 2.44 branch at ee48e27](https://sourceware.org/git/?p=glibc.git;a=shortlog;h=ee48e27846ae649d15d995b2acd74449ee697138). That revision includes the fixes for [CVE-2026-145112](https://sourceware.org/git/?p=glibc.git;a=commit;h=7a7432bf063144d8b581fb62b64bbb13daa12ddd) and [CVE-2026-146837](https://sourceware.org/git/?p=glibc.git;a=commit;h=cea36da5af2b359541efc2401dc256b8458af2ef). Verify the installed package revision if a scanner still flags either ID.

On every tested build and each Thursday, [Grype](https://github.com/anchore/scan-action) scans the local image on each architecture. Open the **Report known vulnerabilities** step in each simulator job for the findings. A scanner error or an unreviewed high or critical finding fails the job. The [reviewed exception](.github/grype.yaml) applies only to CVE-2026-146837 in the exact glibc APK revision above. Any new revision needs a fresh review. To see all matches locally, run `grype docker:ha-meshtasticd:test` after the simulator.

See the [release checklist](RELEASE.md) for installation, upgrade and rollback checks.

## License and attribution

Copyright (c) 2026 bruschill. The [MIT license](LICENSE) covers the original app code. See the [third-party notices](meshtasticd/NOTICE.md) and the [QEMU USB file notice](tests/macos/QEMU-USB-notice.txt) for the optional Mac test patch.

This is an independent community project. Meshtastic LLC and the Open Home Foundation do not sponsor or endorse it.

[Meshtastic®](https://meshtastic.org/) is a registered trademark of Meshtastic LLC. The [upstream projects](https://github.com/meshtastic) use several licenses. The software comes without warranty. Use it at your own risk.
