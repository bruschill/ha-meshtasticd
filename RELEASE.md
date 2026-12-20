# MeshTadpole 1.0 release checklist

Use this checklist on a `test/**` branch. Record the candidate commit, test date, hardware, app and integration versions, HA OS, Core, Supervisor and links to sanitized results. Leave a box open until you have evidence for that candidate. A push to `main` can offer an update to Home Assistant installations.

## 1. Check the installation experience

- [ ] Follow the [installation guide](meshtasticd/DOCS.md) on a clean 64-bit Home Assistant OS host. Start without USB. Confirm the app waits with protection mode on, start on boot enabled and the host port blank. Attach the antenna and connect one supported stick. Verify the gateway listens on port `4403`.
- [ ] Install the published [Meshtastic integration](https://github.com/meshtastic/home-assistant/releases) through Marketplace or HACS. Record the minimum Core version. Verify [Supervisor discovery](https://github.com/meshtastic/home-assistant/pull/326) on that release before advertising it. Confirm one card, one setup flow and one gateway. Recheck [reconnect recovery](https://github.com/meshtastic/home-assistant/pull/329) on the published integration after five USB disconnects. Test manual TCP/IP separately on a fresh installation.
- [ ] As an administrator, open the bundled web client, set the correct region and join a private test channel. Reopen it after reconnecting and check the saved settings. Verify the TCP proxy is off.
- [ ] Record the bundled web version. Retest [the acknowledgement change](https://github.com/meshtastic/home-assistant/pull/328) on the released integration before claiming the fix. Check the recipient’s message and the sender’s status after a page reload. Document any remaining limitations.

## 2. Verify stability, recovery and upgrades

- [ ] Review the [Pi stability results](CONTRIBUTING.md#48-hour-pi-stability-test). Record the approved duration, build and sample count. The shortened six-hour run on 0.9.2 covers that baseline only. Account for gaps and planned cold backups. Investigate unexplained restarts, USB faults, discovery failures or memory growth. Label results from an older build as baseline evidence.
- [ ] Outside the stability window, run the [physical checks](meshtasticd/DOCS.md#4-verify-on-the-pi). Test a quick unplug and a longer disconnect, app restart, Core restart, Supervisor restart and host reboot. Check that the same node and gateway return each time.
- [ ] Exchange private secondary-channel messages and encrypted direct messages in both directions with a second radio. Confirm receipt on both devices. Keep channel keys and message text out of the report.
- [ ] On an isolated host, back up the previous supported version, upgrade in place and verify the same identity, owner, region, channels and telemetry settings. Exercise [restore and rollback](meshtasticd/DOCS.md#restore-or-roll-back). Keep other copies of that identity offline.

## 3. Prepare the candidate

- [ ] Review the [app manifest](meshtasticd/config.yaml), [Dockerfile](meshtasticd/Dockerfile), pinned daemon digest, USB profiles, runtime permissions and dependency notices. Review distribution terms for the daemon and libraries, including how to provide matching source with prebuilt images. Record the maintainer’s license decision separately.
- [ ] Update the app version and [changelog](meshtasticd/CHANGELOG.md) on the candidate branch. Include backup instructions, compatibility, known limitations and rollback steps. Keep the version in the source manifest consistent with the proposed tag.
- [ ] Run the [local checks and disposable VM suite](CONTRIBUTING.md#local-checks). Review the complete change and resolve outstanding findings. Verify that the final candidate passes [GitHub Actions](.github/workflows/images.yml) on ARM64, AMD64 and Linux HA OS. Review both image scans, any exceptions and the Pi 4 compatibility check.
- [ ] Run the [Chromium checks](CONTRIBUTING.md#run-the-browser-checks) with the simulated profile and verify that administrator access, standard-user denial, edits and recovery pass. Check that CI uses the intended integration revision. A pinned development commit cannot establish what users receive from Marketplace or HACS.

## 4. Choose how Home Assistant installs the app

**Build on the host.** Keep `image` absent from the manifest and `TADPOLE_PUBLISH_IMAGES` unset or disabled. Verify a clean source install and upgrade, then continue to step 5.

**Use prebuilt images.** Complete these checks before switching the default branch to [registry downloads](https://contributors.home-assistant.io/apps/guides/publishing/).

- [ ] Check that the [VM runner](tests/haos.py) can still build its modified source locally with the simulated radio. The simulator edits the guest Dockerfile and radio profile. A registry pull bypasses those changes. Test the unmodified release image separately.
- [ ] Get explicit maintainer approval for the registry upload and public visibility. Review the image contents and treat uploads as public. [GitHub package visibility](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility) cannot be changed back to private after publication.
- [ ] Start from the approved source candidate without an `image` field. Set the repository variable `TADPOLE_PUBLISH_IMAGES` to `true` only for an approved publication. Push a new matching stable tag such as `v1.0.0`. Verify the tag run passed the HA OS job, both builds, both scans and publication. Disable the variable again after the run.
- [ ] Verify the published manifest includes `linux/arm64` and `linux/amd64`. From a clean Docker environment without registry credentials, test both pulls for the approved version.

  ```sh
  docker pull --platform linux/arm64 ghcr.io/bruschill/ha-meshtasticd:1.0.0
  docker pull --platform linux/amd64 ghcr.io/bruschill/ha-meshtasticd:1.0.0
  ```

- [ ] Only after both pulls pass, add `image: ghcr.io/bruschill/ha-meshtasticd` to the candidate manifest. Keep the same version. Verify the manifest change separately, repeat CI and test a clean install and upgrade using the published image. Record the image digest and both commits.

### Verify the exact artifacts

Before publishing, save a software bill of materials for each tested image. Record the image ID, platform, base image digest and build revision. A package scanner can miss the daemon, rebuilt Orcania, Yder and Ulfius libraries, USB helper and launcher. Record those six components separately. Check the notices in `/usr/share/doc`, every referenced file under `/usr/share/common-licenses` and the matching source materials. Rebuilds can resolve different package versions. Use the images from the actual release run for the final inventories.

A loopback registry can rehearse anonymous downloads without a GitHub upload. Check that the returned index lists exactly ARM64 and AMD64, that the downloaded configurations match the tested image IDs, and that the daemon and decoder start on both platforms. Keep the public registry checks above open until they pass on the actual release.

## 5. Release and monitor

- [ ] Review the final diff and obtain approval to update `main`. Confirm the release notes match the actual install method. Reuse the published image’s source tag if one exists. For a source-only release, tag the approved source commit once.
- [ ] Merge the approved changes. Verify the app store sees the intended version from the documented repository URL. Check a clean installation and a backed-up upgrade. Publish the release notes with the [setup](meshtasticd/DOCS.md) and [recovery](meshtasticd/DOCS.md#5-backup-and-recovery) links.
- [ ] If installation fails, stop the rollout and preserve the previous working version and backups. Document the failure and recovery path. Use a new version for a correction. Never overwrite a published image or move a release tag.
