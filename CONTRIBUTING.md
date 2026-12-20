# Contributing to MeshTadpole

Keep the app focused on one USB radio. The [Meshtastic integration](https://github.com/meshtastic/home-assistant) owns Home Assistant setup and radio configuration.

## Local checks

From the repository root, run the following with ShellCheck, Docker and uv installed.

```sh
shellcheck meshtasticd/run.sh artwork/render.sh tests/boot-haos.sh tests/usb-probe.sh tests/pi4.sh
uv run tests/smoke.py
```

The simulator uses temporary data, a private Docker network for the mock Supervisor and a port on loopback. It needs no physical radio. Both test runners require Python assertions. Leave `PYTHONOPTIMIZE` unset. CI also validates the Home Assistant app manifest. Regenerate the artwork on macOS with ImageMagick using `bash artwork/render.sh`.

The ARM64 CI job also traces a synthetic settings check under QEMU. Its Cortex-A72 model includes optional instructions missing on a Pi 4, so `tests/pi4.sh` checks the trace for those instructions.

For USB changes, describe the tested hardware and follow the [Pi checklist](meshtasticd/DOCS.md#4-verify-on-the-pi). Distinguish simulator results from physical tests. Never attach raw logs, channel links, private keys, device identifiers, tokens or backups.

## 48-hour Pi stability test

The standard plan covers 48 hours. For a shorter run, record the agreed duration and use one sample per minute plus the starting sample. Six hours gives 361 samples. State the actual coverage in release notes.

Use the installed app with one radio, the integration connected and the host port closed. Record the app, Core and HAOS versions and the start and end times in UTC. Leave the integration in control of the radio. Opening a second TCP client can disconnect it.

- Take one sample per minute, including the start and end. Expect 2,881 samples for 48 hours. Track app state, CPU, memory, network totals and changes in counts of daemon starts, USB events and failed announcements. Keep credentials, raw logs and device identifiers out of the report.
- Use the first sample as the baseline. Report gaps, counter resets and log rotation separately. Compare restarts with scheduled cold backups. A missing sample is an unknown interval.
- Report unexplained restarts, repeated USB errors, discovery failures and sustained memory growth. Verify the original gateway is still connected at the end. Network totals alone cannot confirm radio message delivery.
- Run the [physical recovery and message checks](meshtasticd/DOCS.md#4-verify-on-the-pi) outside this window.

## Home Assistant OS tests

From a full Git checkout, run the following commands on Apple silicon with Homebrew and uv.

```sh
brew install qemu mtools
uv run tests/haos.py
```

On Ubuntu 24.04 x86-64, install `qemu-system-x86`, `qemu-utils`, `ovmf`, `mtools`, `curl` and `openssh-client`. Your account needs access to `/dev/kvm`. Run the same uv command. GitHub Actions runs the Linux test on pull requests, pushes to `main` and `test/**`, version tags, weekly and on manual runs.

Allow two virtual CPUs, 4 GiB of guest RAM and at least 12 GiB of free space. The runner downloads a [HAOS 18.4 disk](https://github.com/home-assistant/operating-system/releases/tag/18.4) for the host architecture, checks its SHA-256 digest and boots a temporary copy. Core and Supervisor download during setup, so internet access is required. When updating HAOS, check both disk hashes against the official release.

The VM uses QEMU user networking with outbound access. SSH and the temporary radio and Core tunnels listen only on localhost. It has no host folder sharing, physical USB passthrough or access to production settings. A temporary [CONFIG disk](https://contributors.home-assistant.io/os/operating-system/debugging/#ssh-on-port-22222) installs a new SSH key. The runner stops QEMU and discards the test directory on normal exit or a test failure. It accepts no address or login for another installation.

The VM receives only Git-tracked app files with your local edits. Stage new app files with Git before testing them. Each version gets a clean build directory.

The suite checks that Supervisor recognizes the public repository. It installs the unmodified local candidate first, verifies protection mode, the closed host port, startup without USB and log settings, then uninstalls it. Only the simulated install removes any registry image from the guest manifest, so Supervisor builds the modified Dockerfile with a simulated USB device and radio.

The guest upgrades from 0.7.0 through 0.8.0, 0.9.0 and 0.9.1 to 0.9.2. It backs up 0.9.2, upgrades to the candidate, rolls back to that backup and upgrades again. The test checks the actual installed version and compares the node, owner, public key, region, channel, channel key and telemetry interval. It also checks damaged settings, cold restore and a guest reboot.

The last stage creates a temporary owner and tests two integration installations in the guest.

1. **Published integration.** Verify the [v0.9.0 release archive](https://github.com/meshtastic/home-assistant/releases/tag/v0.9.0) by SHA-256. Install it directly, add the gateway via manual TCP/IP, check the Web 2.7.2 script and read the settings. Remove only this temporary entry and wait for the connection to close.
2. **Proposed changes.** Install [the reconnect fix from #329](https://github.com/meshtastic/home-assistant/commit/1713e27edcf9b3a62afcbeccd1a80e9dbd94d1fc) with [the web client from #328](https://github.com/meshtastic/home-assistant/commit/e3a5c0971911ce1639bf5a7fb255b066ca0f6a17). Confirm the Supervisor discovery card, select the simulated radio, enable the web client and leave the TCP proxy off. Verify the Web 2.8.2 script and read the node, region and test channel. Repeat the read after four short USB disconnects, a 20-second disconnect and separate app, Core and Supervisor restarts. Each recovery must return the original gateway and entry with no duplicate prompt.

### Run the browser checks

GitHub Actions also exercises the bundled Web 2.8.2 client in headless Chromium. For the same run locally, use the following commands instead of the basic VM command. On Linux, add `--with-deps` to the browser install if browser libraries are missing.

```sh
uvx --from playwright==1.61.0 playwright install --only-shell chromium
uv run --with playwright==1.61.0 tests/haos.py --browser
```

The test creates a temporary standard user in the disposable guest and checks that the integration refuses to issue a web client grant. An administrator then opens the web client with a fresh grant. Chromium is limited to the guest origin. After confirming the simulated profile, the test changes the region and the secondary channel name, saves, reloads, simulates USB removal and opens a new session. An independent read checks the region, name and original test key. Never run these edits on real hardware.

The basic run still checks both delivered scripts and the shared web API. Neither run verifies over-the-air delivery, acknowledgements or a Marketplace or HACS installation.

For a physical USB test on Apple silicon, see the [Mac test instructions and hardware report](tests/macos/README.md). The optional QEMU patch is confined to the test VM.

### Check discovery with a different integration version

In `tests/haos_integration.py`, change the release URL and digest together. Review the release archive layout before extraction. Update the expected script filenames and SHA-256 digests from the corresponding artifacts. Replace the two test commits with one verified upstream revision once both fixes are included. When using one revision, remove the separate web overlay. Check that the integration still logs `Reconnect finished` from the same logger after configuration and that the setup steps still match. Run `uv run tests/haos.py` and record the versions with the results.

For an interactive test, use [the connection guide](meshtasticd/DOCS.md#2-connect-home-assistant). Start with the stick disconnected and the integration installed. Attach the antenna, connect the stick and check for one discovery card. Disconnect and reconnect while choosing nodes. Finish the original setup flow and confirm another reconnect restores that same gateway. Keep the host port closed throughout.

## Changes

- Keep the host port closed by default. Avoid new privileges or a second TCP client.
- Include a regression test for a bug fix and update user instructions when behavior changes.
- Review the upstream release notes, USB profiles and image digest together for daemon updates. A passing build alone cannot establish radio compatibility.
- Leave version changes and image publication to the maintainer. See the [1.0 release checklist](RELEASE.md).
