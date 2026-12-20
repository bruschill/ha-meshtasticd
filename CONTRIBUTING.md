# Contributing to MeshTadpole

Keep the app focused on one USB radio. The [Meshtastic integration](https://github.com/meshtastic/home-assistant) owns Home Assistant setup and radio configuration.

## Local checks

From the repository root, run the following with ShellCheck, Docker and uv installed.

```sh
shellcheck meshtasticd/run.sh artwork/render.sh
uv run tests/smoke.py
```

The simulator uses temporary data, a private Docker network for the mock Supervisor and a port on loopback. It needs no physical radio. CI also validates the Home Assistant app manifest. Regenerate the artwork on macOS with ImageMagick using `bash artwork/render.sh`.

For USB changes, describe the tested hardware and follow the [Pi checklist](meshtasticd/DOCS.md#4-verify-on-the-pi). Distinguish simulator results from physical tests. Never attach raw logs, channel links, private keys, device identifiers, tokens or backups.

## Changes

- Keep the host port closed by default. Avoid new privileges or a second TCP client.
- Include a regression test for a bug fix and update user instructions when behavior changes.
- Review the upstream release notes, USB profiles and image digest together for daemon updates. A passing build alone cannot establish radio compatibility.
- Leave version changes and image publication to the maintainer. See the [release procedure](README.md#prebuilt-images).
