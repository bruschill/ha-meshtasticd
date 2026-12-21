# 1.0.0

- Install **USB Gateway for MeshTadpole** on 64-bit Home Assistant OS (ARM64 or AMD64). Home Assistant builds the app on your host. Allow several minutes for installation and updates.
- Install [Meshtastic v0.10.0](https://github.com/meshtastic/home-assistant/releases/tag/v0.10.0) separately for automatic discovery and Web 2.8.3. This integration requires Core 2026.12.2 or later. Restart Home Assistant and confirm the discovered gateway. [Manual TCP/IP setup](DOCS.md#2-connect-home-assistant) remains available.
- [Back up the app and its data](DOCS.md#5-backup-and-recovery) before upgrading. Keep the original stick and gateway entry. Check your node, region and channels after reconnecting. To roll back, stop the app and restore the previous app and its data together.
- The radio software and permissions are unchanged from 0.9.2. Keep protection enabled and the host port blank. Only one direct TCP client can connect at a time.

# 1.0.0-rc.4

- Look for **USB Gateway for MeshTadpole** in Home Assistant. Back up the app and update it in place. Keep your existing radio, integration entry and network settings.
- Home Assistant continues to build the app on your 64-bit host. Automated tests build and scan the app without publishing images.
- Include the MIT license for the original app code, third-party notices and the LGPLv3 text. Radio behavior and permissions are unchanged. To roll back, stop the app and restore the previous app and its data together.

# 1.0.0-rc.2

- Bundle the five license texts referenced by the Debian copyright files and check that those references resolve in both images.
- Test administrator and standard user access in an isolated Home Assistant OS guest. Use Chromium to change the simulated region and secondary channel, reload and reconnect USB, then verify the original channel key through the integration.
- Keep the 0.9.2 radio software, USB behavior, permissions and source build. Back up the app and its data first. Keep the original stick attached with its antenna. To roll back, stop the app and restore the pre-update backup.
- Automatic discovery and the newer web client require separate integration updates. For integration v0.9.0, use [manual TCP setup](DOCS.md#2-connect-home-assistant).

# 1.0.0-rc.1

- This source-built test candidate keeps the 0.9.2 radio software and USB behavior. It includes the daemon’s GPLv3 license text and adds installation, recovery and release checks. No registry download is required.
- Back up the app before upgrading. Keep the original stick attached with its antenna. Check the node, region and channels afterward. To roll back, stop the app and restore the pre-update app backup, including its data.
- Use 64-bit Home Assistant OS on ARM64 or AMD64. With Meshtastic integration v0.9.0, use manual TCP setup. Automatic discovery, the newer web client and reconnect fixes depend on the integration version installed separately. See the [setup and recovery guide](DOCS.md).

# 0.9.2

- Fix a Raspberry Pi 4 crash when checking saved settings after a USB reconnect or app restart. Back up the app and update in place with the original radio attached.
- Keep startup paused if the settings checker crashes and report the checker failure separately from damaged settings.
- Test the ARM64 decoder for instructions missing on the Pi 4 and verify upgrades from 0.9.1 in Home Assistant OS.

# 0.9.1

- Keep settings tied to the original stick if the first start is interrupted after writing data.
- Pause startup if previously saved module settings disappear, so you can restore a complete backup.
- Retry temporary USB read failures and delayed serial numbers without requiring another unplug.
- Refuse to run either test suite with Python assertions disabled. Test upgrades through 0.9.0 and verify the telemetry interval after restore.
- Require the Home Assistant OS test on release tags. Block image uploads for unreviewed high or critical advisories. Image publishing stays disabled for 0.x.

# 0.9.0

- Move the pinned daemon to a smaller Wolfi runtime with updated USB and network libraries. The first install builds three support libraries locally.
- Recognize factory MeshTadpoles that identify as `MESHTOAD` but have no Linux USB product name. The app reads the model from the selected device and still requires a serial number. No firmware or EEPROM update is needed.
- Retry a failed USB read once and check for a changed or second adapter before starting the daemon.
- Report stalled USB transfers once per daemon start without printing device identifiers.
- Test the factory label, malformed or unrecognized replies, and a Home Assistant OS upgrade from 0.7.0 through 0.8.0.

# 0.8.0

- Fix the app getting stuck in **Starting** while waiting for a radio. Supervisor now checks that the USB monitor is running, even with the stick unplugged.
- Announce the gateway through the local Supervisor API socket when available. Keep the existing token method for older installations.
- Test installation, upgrades from 0.7.0, USB reconnects, discovery, backups, recovery and reboots in a disposable Home Assistant OS virtual machine. The radio is simulated.

# 0.7.0

- Choose warnings, normal status or extra startup checks in **Configuration**. The app replaces raw daemon output with fixed messages at all three levels.
- Pause on unknown CH341 USB products. Report profile, identity and USB access problems without printing the USB serial or raw product string.
- Prevent the daemon from gaining privileges and drop its Linux capabilities when the runtime permits it. Keep Home Assistant's default AppArmor profile.
- Update Debian packages during the build while keeping the firmware pinned.
- Scan both tested images for known vulnerabilities on every build and weekly. Review the reports in GitHub Actions. Image uploads remain disabled for 0.x.

# 0.6.0

- Back up before upgrading. Connect the original factory-programmed radio on first start. The app remembers its USB product and serial fingerprint once it starts listening. A different or unidentified adapter pauses startup.
- Use Home Assistant's cold backup mode. The radio briefly goes offline while Supervisor copies the app data.
- Check stored device, channel and configuration files before startup. If checks fail, the app leaves the preferences alone. Follow the recovery instructions in the Documentation tab.
- Test upgrades from 0.5.1, sudden stops, damaged preferences, cold data restores and rollback in both native simulator jobs.

# 0.5.1

- Pause discovery when the radio process stops making progress, even if its TCP port still looks open.
- Keep the daemon running when the monitor cannot read the Linux TCP table. Resume discovery once the listener is visible again.
- Retry malformed discovery replies, including invalid discovery IDs and multiple responses in one body.

# 0.5.0

- Restart a stalled daemon if its main thread stops yielding or the TCP listener is missing for 90 seconds. The monitor never opens a second connection.
- Refresh discovery every five minutes while the gateway is listening. Retry rejected, malformed or unsuccessful responses after 30 seconds. Keep existing settings and the discovery record during a USB disconnect.
- Test rapid reattachment, competing adapters, client reconnects, Supervisor restarts, stale announcements and both watchdog paths. Add weekly checks for Docker and GitHub Actions updates.
- Keep the same firmware, network defaults, storage and USB access. Automatic setup still needs [integration support](https://github.com/meshtastic/home-assistant/pull/326).

# 0.4.0

- Show the firmware version, recognized USB product, TCP readiness and missing discovery credentials in the app log.
- Add the MeshTadpole icon and logo, issue forms and a contribution guide.
- Validate the app configuration and shell scripts before running both simulator builds.

# 0.3.0

- Announce a listening gateway through Supervisor when the daemon starts or restarts. The integration needs [Supervisor discovery support](https://github.com/meshtastic/home-assistant/pull/326) to show the setup card.
- Retry failed announcements after 30 seconds and keep manual TCP setup available.
- Keep the Supervisor token out of the radio daemon's environment.

# 0.2.0

- Start the app with or without the USB stick connected. Detect the CH341 SPI bridge every two seconds.
- Stop the daemon on removal and start it again on reconnection. Retry after a daemon exit while the radio is attached.
- Pause if multiple CH341 SPI adapters are present.
- Document the one-time TCP connection, region setup and channel import.

# 0.1.0

- Run meshtasticd 2.7.26.54e0d8d with USB radio auto-detection.
- Store node settings under the app's persistent data directory.
- Offer the TCP API on the internal network with optional host port mapping.
