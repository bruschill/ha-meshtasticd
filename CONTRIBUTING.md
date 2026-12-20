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

## Home Assistant OS tests

From a full Git checkout, run the following commands on Apple silicon with Homebrew and uv.

```sh
brew install qemu mtools
uv run tests/haos.py
```

On Ubuntu 24.04 x86-64, install `qemu-system-x86`, `qemu-utils`, `ovmf`, `mtools`, `curl` and `openssh-client`. Your account needs access to `/dev/kvm`. Run the same uv command. GitHub Actions runs the Linux test on pull requests, pushes to `main` and `test/**`, version tags, weekly and on manual runs.

Allow two virtual CPUs, 4 GiB of guest RAM and at least 12 GiB of free space. The runner downloads a [HAOS 18.4 disk](https://github.com/home-assistant/operating-system/releases/tag/18.4) for the host architecture, checks its SHA-256 digest and boots a temporary copy. Core and Supervisor download during setup, so internet access is required. When updating HAOS, check both disk hashes against the official release.

The VM uses QEMU user networking with outbound access. SSH and the temporary radio tunnel listen only on localhost. It has no host folder sharing, physical USB passthrough or access to production settings. A temporary [CONFIG disk](https://contributors.home-assistant.io/os/operating-system/debugging/#ssh-on-port-22222) installs a new SSH key. The runner stops QEMU and discards the test directory on normal exit or a test failure. It accepts no address or login for another installation.

The VM receives only Git-tracked app files with your local edits. Stage new app files with Git before testing them. Each version gets a clean build directory.

The suite checks that Supervisor recognizes the public repository. It installs the local candidate first, verifies protection mode, the closed host port, startup without USB and log settings, then uninstalls it. In a second installation, the guest uses a simulated USB device and radio profile. The test upgrades the original 0.7.0 source through 0.8.0, 0.9.0 and 0.9.1 to the candidate, checks one Supervisor discovery record across reconnects, takes an app backup, damages the guest’s channel file and restores it. It verifies the identity, region, channel, key and telemetry interval after a guest reboot.

This tests the app’s side of discovery. Follow the [Pi checklist](meshtasticd/DOCS.md#4-verify-on-the-pi) to verify physical radio traffic and the integration’s discovery prompt on a supported release.

For a physical USB test on Apple silicon, see the [Mac test instructions and hardware report](tests/macos/README.md). The optional QEMU patch is confined to the test VM.

## Changes

- Keep the host port closed by default. Avoid new privileges or a second TCP client.
- Include a regression test for a bug fix and update user instructions when behavior changes.
- Review the upstream release notes, USB profiles and image digest together for daemon updates. A passing build alone cannot establish radio compatibility.
- Leave version changes and image publication to the maintainer. See the [release procedure](README.md#prebuilt-images).
