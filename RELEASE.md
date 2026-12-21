# MeshTadpole 1.0 release checklist

Use this checklist on a `test/**` branch. Record the candidate commit, test date, hardware, app and integration versions, HA OS, Core, Supervisor and links to sanitized results. Distinguish tests on this build from earlier results. A push to `main` can offer an update to Home Assistant installations.

## 1. Check the installation experience

- [ ] Follow the [installation guide](meshtasticd/DOCS.md) on a clean 64-bit Home Assistant OS host. Start without USB. Confirm the app waits with protection mode on, start on boot enabled and the host port blank. Attach the antenna and connect one supported stick. Verify the gateway listens on port `4403`.
- [ ] Install the published [Meshtastic integration](https://github.com/meshtastic/home-assistant/releases) through Marketplace or HACS. Record the minimum Core version. Verify [Supervisor discovery](https://github.com/meshtastic/home-assistant/pull/326) on that release before advertising it. Confirm one card, one setup flow and one gateway. Recheck [reconnect recovery](https://github.com/meshtastic/home-assistant/pull/329) on the published integration after five USB disconnects. Test manual TCP/IP separately on a fresh installation.
- [ ] Use the simulator to edit the region and secondary channel as an administrator. Reopen the web client after reconnecting and check the saved settings. On an existing radio, verify the settings without changing them. Keep the TCP proxy off.
- [ ] Record the bundled web version. Retest [the acknowledgement change](https://github.com/meshtastic/home-assistant/pull/328) on the released integration before claiming the fix. Check the recipient’s message and the sender’s status after a page reload. Document any remaining limitations.

## 2. Verify stability, recovery and upgrades

- [ ] Record any limits on stability testing. The 0.9.2 memory test ended early. It establishes no six-hour or 48-hour result. An [extended run](CONTRIBUTING.md#48-hour-pi-stability-test) is optional for 1.0. Investigate unexplained restarts, USB faults or discovery failures.
- [ ] Review the [physical recovery checks](meshtasticd/DOCS.md#4-verify-on-the-pi) for quick and longer disconnects, app, Core and Supervisor restarts and a host reboot. Repeat them if radio or recovery behavior changes. On every upgrade, confirm automatic reconnection to the same node and gateway with the original entities.
- [ ] Verify encrypted direct messages in both directions with a second radio. Record the builds used and confirm receipt on both devices. A shared-channel test is optional. Keep keys and message text out of the report.
- [ ] On an isolated host, back up the previous supported version, upgrade in place and verify the same identity, owner, region, channels and telemetry settings. Exercise [restore and rollback](meshtasticd/DOCS.md#restore-or-roll-back). Keep other copies of that identity offline.

## 3. Prepare the candidate

- [ ] Review the [app manifest](meshtasticd/config.yaml), [Dockerfile](meshtasticd/Dockerfile), pinned daemon digest, USB profiles, runtime permissions and dependency notices. Check that the [MIT license](LICENSE) matches the app copy and that [third-party notices](meshtasticd/NOTICE.md) reflect the build.
- [ ] Update the app version and [changelog](meshtasticd/CHANGELOG.md) on the candidate branch. Include backup instructions, compatibility, known limitations and rollback steps. Keep the version in the source manifest consistent with the proposed tag.
- [ ] Run the [local checks and disposable VM suite](CONTRIBUTING.md#local-checks). Review the complete change and resolve outstanding findings. Verify that the final candidate passes [GitHub Actions](.github/workflows/test.yml) on ARM64, AMD64 and Linux HA OS. Review both image scans, any exceptions and the Pi 4 compatibility check.
- [ ] Run the [Chromium checks](CONTRIBUTING.md#run-the-browser-checks) with the simulated profile and verify that administrator access, standard-user denial, edits and recovery pass. Check that CI uses the intended integration revision. A pinned development commit cannot establish what users receive from Marketplace or HACS.

## 4. Verify installation from source

- [ ] Keep `image` absent from the app manifest. Verify the [workflow](.github/workflows/test.yml) tests both processor architectures and the disposable Home Assistant OS guest with read-only permissions. Ship only the app source and documentation.
- [ ] Verify a clean install and a backed-up upgrade with the [documented repository](repository.yaml). Confirm the display name, existing gateway address and saved settings. Allow extra time for the host to download dependencies and build the app.

## 5. Release and monitor

- [ ] Review the final diff and obtain approval to update `main`. Confirm the release notes describe the on-device build. Merge the approved changes and verify the app store sees the intended version. Complete the installation and upgrade checks above before tagging.
- [ ] For a stable release, tag the verified source commit once. Publish the release notes with the [setup](meshtasticd/DOCS.md) and [recovery](meshtasticd/DOCS.md#5-backup-and-recovery) links.
- [ ] If installation fails, stop the rollout and preserve the previous working version and backups. Document the failure and recovery path. Use a new version for a correction. Never move a release tag.
