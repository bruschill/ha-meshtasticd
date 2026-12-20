# MeshTadpole for Home Assistant OS

Run a USB MeshTadpole on the same Raspberry Pi as Home Assistant OS. This app runs `meshtasticd`. The separate [Meshtastic integration](https://github.com/meshtastic/home-assistant) connects to it over TCP to provide devices, sensors, messages and automations.

**Plug in after boot.** Enable **Start on boot**. Confirm the gateway once if your integration supports [Supervisor discovery](https://github.com/meshtastic/home-assistant/pull/326). Otherwise use manual TCP setup. The app waits for the USB stick and restarts the daemon when you reconnect it. Home Assistant may take longer to reconnect. The app keeps its settings when the stick is removed.

**Before upgrading**, [back up the app](meshtasticd/DOCS.md#5-backup-and-recovery) and connect your original radio. The app remembers the USB product and serial. From 0.9.1, it also protects settings written during an interrupted first start. Home Assistant briefly stops the radio during app backups.

## Install from GitHub

[![Add this repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fbruschill%2Fha-meshtasticd)

Use the button above or follow these steps in Home Assistant OS.

1. Open **Settings → Apps → Install app → ⋮ → Repositories**.
2. Paste `https://github.com/bruschill/ha-meshtasticd` and select **Add**. Use this exact URL without a trailing slash, `.git` or a branch suffix.
3. Close the dialog. Find **Meshtasticd for MeshTadpole** under **MeshTadpole for Home Assistant** and select **Install**. The Pi downloads the firmware and runtime images and builds the app. The first build also compiles three support libraries.
4. Attach the antenna before plugging in the Tadpole. Leave the host port blank, keep protection mode enabled and start the app. Check **Log** for radio detection. Enable **Start on boot**.
5. Install the [Meshtastic integration](https://github.com/meshtastic/home-assistant) separately and restart Home Assistant. With [Supervisor discovery support](https://github.com/meshtastic/home-assistant/pull/326), go to **Settings → Devices & services** and confirm the discovered gateway. Older integration versions require manual TCP setup using the hostname in the app's Info tab and port `4403`.

**Set the region and channels in Home Assistant.** Enable **Web Client** in the Meshtastic integration options. As an administrator, open **Meshtastic → Open** in the sidebar. Use **Radio Config → LoRa → Region** and **Channels → Import**. The web client shares the integration's radio connection. Keep the host port blank.

[Set up the radio, verify the connection and troubleshoot](meshtasticd/DOCS.md).

## Scope

- One factory-configured [MeshTadpole](https://www.elecrow.com/meshtadpole-sx1262-usb-stick.html). The monitor checks USB ID `1a86:5512` and a [recognized product family](meshtasticd/DOCS.md#troubleshooting). If Linux omits the product, a small helper reads the USB descriptor from that device and accepts only the factory `MESHTOAD` label. The daemon reads the USB product information to select a radio profile. This ID is shared with other CH341 SPI devices. Use only one matching adapter and keep unrelated SPI programmers disconnected.
- Raspberry Pi with 64-bit Home Assistant OS (`aarch64`). The image also provides `amd64` for x86 hosts.
- The [upstream Debian image](https://hub.docker.com/r/meshtastic/meshtasticd) is pinned to the multi-architecture digest for version `2.7.26.54e0d8d`. The app copies the daemon and its radio profiles into a separate [Wolfi](https://github.com/wolfi-dev/os) runtime. The C compiler stays in the build stages.
- The [Supervisor USB setting](https://developers.home-assistant.io/docs/apps/configuration/) exposes the raw USB bus. The app needs no privileged mode, host networking, general Supervisor API access or access to your Home Assistant configuration.
- For the default GitHub installation, the TCP endpoint is `23305127-meshtasticd:4403` on the [internal network](https://developers.home-assistant.io/docs/apps/communication/). Other trusted apps on that network can also reach the node. No host port is published by default.

## Development

With Docker and [uv](https://docs.astral.sh/uv/) installed, run from the root of a Git clone that includes the 0.5.1 commit:

```sh
uv run tests/smoke.py
```

The test builds the app, simulates USB insertion, removal, reconnection and multiple adapters, and checks daemon recovery. A temporary HTTP server simulates stale records, redirects, errors and Supervisor restarts. Tests stop the daemon mid-run, remove the listener and reconnect a client without restarting the app. The Meshtastic Python client connects on a random loopback port and verifies that the node identity, region and secondary channel survive container replacement. The test builds the actual 0.5.1 source and exercises upgrades, backup copies, rollback and damaged data on temporary directories. This checks the app data, not Supervisor’s backup archive format. No USB hardware is attached.

[GitHub Actions](https://github.com/bruschill/ha-meshtasticd/actions/workflows/images.yml) checks the app manifest and shell scripts, then runs the simulator on native ARM64 and AMD64 runners for pull requests and pushes to main. A separate [HAOS test](CONTRIBUTING.md#home-assistant-os-tests) boots a disposable VM with real Supervisor and Core. It covers a clean install, an upgrade from 0.7.0 through 0.8.0, 0.9.0 and 0.9.1, discovery, backup and restore, and automatic startup after reboot. The radio is simulated. The [hardware checklist](meshtasticd/DOCS.md) covers the separate Supervisor install, physical Tadpole and radio tests.

See [Contributing](CONTRIBUTING.md) for local checks. Dependabot checks Docker and GitHub Actions weekly. Review upstream radio profiles and the pinned daemon version together before accepting an image change. The app keeps its USB access limited to the Supervisor USB mapping, which exposes the entire raw USB bus.

### Runtime permissions and scanning

The daemon runs with `no_new_privs`. When Linux allows it, the launcher also removes all capabilities from the daemon’s bounding set. The monitor keeps the container’s existing permissions to read USB and process state, check files and stop the daemon. The simulator checks the launcher with Docker’s default permissions and runs the radio tests as a restricted user. Verify USB access on the Pi with protection mode enabled.

Keep [Home Assistant’s default AppArmor profile](https://contributors.home-assistant.io/apps/guides/security/#apparmor) until a narrower profile has been tested on Home Assistant OS. A custom profile replaces the default. On a dedicated test host, check audit logs during USB reconnects, preference checks, configuration writes, watchdog recovery, Supervisor discovery and backup restores. Test enforcement before shipping a profile. Docker Desktop cannot verify these host rules.

The runtime uses signed Wolfi packages and the minimal curl library for Supervisor discovery. The Dockerfile sets minimum versions for curl and glibc. It rebuilds Orcania, Yder and Ulfius from Debian’s signed source repositories so Ulfius uses the same curl library as the launcher. The app uses Debian’s `protoc` to check saved settings on CPUs such as the Raspberry Pi 4. The decoder, its two libraries, libgpiod and libi2c retain their package records under `/var/lib/dpkg/status.d`. Check the license notices under `/usr/share/doc`. Scanners may miss libraries outside the main package database.

For glibc 2.44-r38, the [Wolfi recipe](https://github.com/wolfi-dev/os/blob/50d938dfe0aeb0e90d016c88f772262eb5b5d020/glibc-2.44.yaml) uses [the GNU 2.44 branch at ee48e27](https://sourceware.org/git/?p=glibc.git;a=shortlog;h=ee48e27846ae649d15d995b2acd74449ee697138). That revision includes the fixes for [CVE-2026-145112](https://sourceware.org/git/?p=glibc.git;a=commit;h=7a7432bf063144d8b581fb62b64bbb13daa12ddd) and [CVE-2026-146837](https://sourceware.org/git/?p=glibc.git;a=commit;h=cea36da5af2b359541efc2401dc256b8458af2ef). Verify the installed package revision if a scanner still flags either ID.

On every tested build and each Thursday, [Grype](https://github.com/anchore/scan-action) scans the local image on each architecture. Open the **Report known vulnerabilities** step in each simulator job for the findings. A scanner error or an unreviewed high or critical finding fails the job before that image can be uploaded. The [reviewed exception](.github/grype.yaml) applies only to CVE-2026-146837 in the exact glibc APK revision above. Any new revision needs a fresh review. To see all matches locally, run `grype docker:ha-meshtasticd:test` after the simulator.

### Prebuilt images

Home Assistant builds from source. Before 1.0, the test jobs build both architectures without uploading images. Manual runs of **Test and build Tadpole** run the same tests. To keep a local image, run `docker build -t ha-meshtasticd:local meshtasticd` on the target architecture.

For the first public release, review the image contents and treat every registry upload as public. The workflow requires all of the following before it can push any image.

- The repository variable `TADPOLE_PUBLISH_IMAGES` is explicitly set to `true`.
- A pushed Git tag matches `vX.Y.Z` and the version in `meshtasticd/config.yaml`. Only stable versions starting at 1.0.0 qualify.
- The Home Assistant OS lifecycle test passes on the tagged commit before either architecture can upload.
- The simulator and image scan pass on the architecture being uploaded. Both builds must succeed before the combined image is published.

Verify that both platforms can pull `ghcr.io/bruschill/ha-meshtasticd:X.Y.Z` without credentials before adding `image: ghcr.io/bruschill/ha-meshtasticd` on the default branch. Use a new version for each release. Publish and verify the tagged image before merging each version bump.

For a daemon update, review the upstream release and radio profiles, change the digest and version check in the Dockerfile, run the tests and bump the app version in `config.yaml`. Back up the installed app before upgrading.
