# Set up your MeshTadpole

This app runs one USB MeshTadpole as a Meshtastic node on Home Assistant OS. The Meshtastic integration provides the controls and sensors. You can run both on the same Pi.

## 1. Install from the app store

Use 64-bit Home Assistant OS and a single factory-configured MeshTadpole. Disconnect other CH341 SPI adapters during setup so the daemon can select the correct device.

1. Open **Settings → Apps → Install app → ⋮ → Repositories**.
2. Paste `https://github.com/bruschill/ha-meshtasticd` and select **Add**. Use this exact URL without a trailing slash, `.git` or a branch suffix.
3. Close the dialog. Find **Meshtasticd for MeshTadpole** under **MeshTadpole for Home Assistant** and select **Install**. The Pi downloads the firmware and runtime images and compiles three support libraries. Allow extra time for the first build.
4. Attach the antenna before plugging in the Tadpole. Leave the host port blank, keep protection mode enabled and start the app. Check **Log** for radio detection.

Enable **Start on boot**. If the stick is unplugged, the log shows **Waiting for MeshTadpole USB**. Plug it in and look for **CH341 SPI device detected**, followed by the radio family and **Meshtastic TCP gateway listening**. A **Loaded** line identifies a recognized profile. A CH341 bridge alone does not identify a radio. The app can stay running while the radio is absent.

Some factory MeshTadpoles appear as **MESHTOAD** and load the **MeshToad E22** profile. Linux can show a blank USB product name on these devices. From 0.9.0 the app checks the factory label directly if needed. Leave the factory programming intact.

**Updating an existing installation?** Back up the app first. Leave only the original radio connected. Select **Check for updates** in the app store, then update the existing app and start it. Keep the existing integration entry. See [backup and recovery](#5-backup-and-recovery) before changing radios.

**Already installed a local copy?** Back it up and stop it before starting the repository version. These are separate installations with separate data. The new app starts with fresh settings and keys. Keep the local copy until you verify the replacement. To switch back, stop the new app before starting the local one.

## 2. Connect Home Assistant

1. Install [Meshtastic](https://github.com/meshtastic/home-assistant) from **Settings → Marketplace** or HACS and restart Home Assistant. The current integration lists Home Assistant Core 2026.12.2 or later as its minimum.
2. Open **Settings → Devices & services**. If your integration includes [PR #326](https://github.com/meshtastic/home-assistant/pull/326), confirm the discovered gateway and continue to step 4. If you already configured the gateway, keep the existing entry.
3. If no card appears, select **Add integration → Meshtastic → TCP**. Use host `23305127-meshtasticd` and port `4403` for the GitHub URL above. For a manual install from the local apps folder, use `local-meshtasticd`. Leave the TCP proxy off.
4. Turn on **Enable Web Client** in the integration options. As a Home Assistant administrator, open **Meshtastic** in the sidebar and select **Open** on your gateway. Reload the page if the sidebar entry is missing.

### Test automatic discovery

The app and the integration are separate. The integration must include [Supervisor discovery](https://github.com/meshtastic/home-assistant/pull/326). Version 0.9.0 of the integration lacks this feature.

1. Back up Home Assistant before testing an unreleased integration. If testing a source checkout, replace `/config/custom_components/meshtastic` with the `meshtastic` folder from its `custom_components` directory. Keep any old copy outside `custom_components`. Restart Home Assistant.
2. Start this app with the USB stick disconnected. Attach the antenna and plug in the stick. Look for **Announced Meshtastic gateway to Supervisor** in the app log. This means Supervisor accepted the announcement.
3. Open **Settings → Devices & services**. For a new gateway, confirm the Meshtastic card. If the endpoint is already configured, expect the existing entry to reconnect without a duplicate card. Leave that entry in place.
4. On a first install, disconnect and reconnect the radio while choosing nodes. Check that only one setup flow is open. Finish setup and verify that the gateway reconnects after another unplug and replug.

While the gateway is listening and responsive to the monitor, the app refreshes the same discovery announcement every five minutes. This lets Supervisor recover a missed or stale announcement after a restart. Supervisor can ignore duplicates. The app retries rejected or malformed responses after 30 seconds. A discovery failure leaves the gateway running. If it accepts a request but no card appears, check the integration version, existing entries and ignored discoveries. Keep the host port blank.

## 3. Set the region and channels in Home Assistant

Use the web client opened from the **Meshtastic** sidebar in step 2. It shares the integration's connection to the radio. Leave the app's network port blank. You do not need a separate client or a copy of your keys in app options.

1. In the web client, select **Set region** or go to **Radio Config → LoRa → Region**. Choose the [region for the radio’s physical location](https://meshtastic.org/docs/configuration/radio/lora/). Match the modem preset and frequency slot on your other nodes. Save the changes and allow time for a reconnect.
2. To join an existing mesh, copy the channel share URL from a trusted node. In the web client, choose **Channels → Import**. Paste it into **Channel Set/QR Code URL**. Check each destination slot. Leave **Import LoRa Config** off to keep the radio settings you just chose. Confirm and save. Anyone with the link can read the keys, so keep it private.
3. For manual setup, open **Channels** and select a slot. Match the channel name and pre-shared key exactly. Keep one primary channel in slot 0. Use secondary slots for additional channels. Save changes.
4. Recheck the region, preset and frequency slot. With automatic slot selection, a new primary channel name can change the frequency. See [channel settings](https://meshtastic.org/docs/configuration/radio/channels/).

If your integration offers **Mesh Chat → Channel management from the chat**, you can also edit individual channels in the chat's channel details. Leave this optional setting off unless you want chat users to be able to change the radio's channels.

The app checks for a USB adapter every two seconds and restarts the daemon when the adapter returns. Home Assistant may take longer to reconnect. Supervisor can remember an announcement while USB is disconnected. If setup fails, plug the radio back in and retry.

The USB stick carries radio identification information. Settings and keys live on the computer running the daemon.

## 4. Verify on the Pi

- Confirm that Home Assistant shows your local node. Record its node ID and set a recognizable node name.
- Use a second node to send a test message on a shared private channel. Confirm the message and sender appear in Home Assistant. Send a reply and check it arrives. Also send an encrypted direct message in each direction. An [upstream report](https://github.com/meshtastic/firmware/issues/12260) describes outgoing direct messages failing on a simulated Linux node with the pinned firmware. Record whether the physical radio reproduces it.
- Unplug the USB stick, wait for the waiting message, then plug it back in. Restart the app and confirm that the node ID, name, region and channels are unchanged. Verify that the integration reconnects.
- Include the app in a Home Assistant backup. Protect the backup because the app's persistent `/data/node` directory contains private keys and channel settings. Uninstalling the app can erase these files.

### Recovery checks

- Restart Home Assistant Core with the radio connected. Confirm the existing gateway returns and another message goes through. Restart Supervisor separately and check again after the next discovery refresh. Do these checks when a brief service interruption is acceptable.
- With the app still running, unplug the stick. The app stops announcing while the radio is away. Supervisor can retain a setup card. Reconnect before confirming it. Avoid deleting an existing gateway.
- After a quick reconnect in the same USB port, look for a fresh startup in the log. If two matching USB bridges are present, the monitor stops the daemon until only one remains.

The monitor checks the TCP listener and a Linux counter that changes when the firmware's main thread yields. If the TCP port is closed or the counter stays unchanged for 90 seconds, the monitor stops the daemon and retries after 10 seconds. Discovery pauses during a stall. If Linux cannot report the listener state, the app pauses discovery and keeps checking the daemon. A failed port check alone does not trigger a restart. It never opens a second TCP connection. A quiet mesh is normal. A busy but unresponsive radio can still pass these checks. If restarts repeat, save redacted log lines and check the USB connection and radio profile.

## 5. Backup and recovery

### Before an update

1. In **Settings → System → Backups**, create a backup that includes **Meshtasticd for MeshTadpole**. Keep the backup and its decryption information somewhere safe outside the Pi. Avoid sharing backups or raw logs.
2. Record the installed app version and node ID privately. Save a separate copy of your channel settings securely. A channel link contains keys.
3. Leave the original radio connected during the first startup on 0.6.0 or later. Older versions did not record a USB fingerprint, so the app cannot tell whether you changed radios before that first successful start.

From 0.6.0, Supervisor stops the app during backups so the files stay consistent. Expect a short interruption. Messages sent during that time may be missed.

### Restore or roll back

1. Stop the app. Keep the existing integration and the original backup. If you need to preserve the current state, make a separate backup before restoring.
2. Under **Settings → System → Backups**, select the known-good backup and restore the Tadpole app and its data. Use a backup from before the update to roll back. Check the restored version and disable automatic app updates during a rollback. Restoring data replaces newer settings.
3. Use the original stick. Keep any other copy of this node offline. Start the app, verify the node ID, region and channels, and exchange a message on a private test channel. Re-enable automatic updates when ready.

The app stores a fingerprint of the USB product and serial in app data. From 0.9.1, if the first start stops after writing preferences, reconnect the same stick to finish setup. A failed start that saved no preferences leaves a new node free to use another stick. Duplicate USB identifiers cannot distinguish two physical devices. If the original radio fails, keep the backup and set up a replacement with separate, fresh app data. Do not delete the original data to bypass the check.

The app checks the saved preference format and version used by the pinned firmware. A new node may lack radio or module settings until the first edit. Once the app sees either file, that file must remain present. From 0.9.1, this check covers module settings such as the telemetry interval. These checks detect missing files and structural damage. They cannot identify every change to an otherwise readable file. Older backups can lack the tracking files.

## 6. Log settings

In the app's **Configuration** tab, choose a **Log level**, save and restart the app. The restart briefly disconnects the radio.

- **info** (default) shows USB, startup, connection and discovery events.
- **warn** shows problems that may need attention. Switch back to **info** before following the setup steps.
- **debug** also shows the privilege limits and the results of the USB identity and preference checks.

The app only prints selected events. It suppresses raw firmware output at every level because that output can contain keys, names, messages and device identifiers. This setting only affects this app. Review logs before sharing them.

## Troubleshooting

**Running** means the app is monitoring USB. It can be waiting for the radio or protecting damaged settings. Check the log at **info** level for **Meshtastic TCP gateway listening** to confirm the gateway is ready.

From 0.8.0 the app prefers the local Supervisor API socket for discovery. Older hosts can still use the Supervisor token. The Meshtastic integration must also support discovery to offer setup in Home Assistant.

| Symptom | What to check |
| --- | --- |
| Missing from the app store | Verify the repository URL, select **Check for updates**, refresh the page and inspect **Settings → System → Logs → Supervisor**. |
| Stuck in Starting on 0.7.0 | Back up the app and update to 0.8.0 or later. The new health check runs even without USB. |
| Waiting for MeshTadpole USB or cannot open the CH341 bridge | Check the antenna and USB connection, unplug any other CH341 adapters and restart the app. Check that the OS lists the USB device. A serial port is unnecessary. |
| Multiple CH341 SPI devices found | Disconnect all other adapters with USB ID `1a86:5512`. The app pauses to avoid selecting the wrong one. |
| Unsupported CH341 USB product | Disconnect other USB programmers. The app looks for names starting with MeshStick, MeshToad, MeshTadpole or Mesh Tadpole. For another name, verify the product family with the vendor. Keep the serial number private. |
| USB radio profile unavailable or invalid radio identity | Confirm the hardware revision and factory programming with the vendor. The pinned daemon must also have a matching radio profile. |
| USB transfer stalled | Check the cable and power, then reconnect the radio. If using a VM, check that the host can forward USB data. Reading the model alone does not prove the radio is reachable. |
| Cannot identify this USB radio | The app retries a temporary USB label read error after one second. If access still fails or the serial is missing, it keeps checking every 10 seconds. Check USB access if this persists. An invalid factory label pauses startup until you reconnect the stick. |
| Different USB radio | Reconnect the original stick. Keep the backup. |
| Settings checker failed | Keep the app data. Check for an update and report your app version and Pi model if the error persists. |
| Missing or invalid saved preferences | On a Pi 4 running 0.9.0 or 0.9.1, back up the app and update to 0.9.2 or later first. A checker crash can trigger this warning. If the warning persists, stop the app and restore the last known-good app backup. Avoid deleting individual files. |
| Repeated watchdog restarts | Check for the missing TCP port or stalled daemon message. Disconnect other SPI adapters, check the profile and restart the app. Keep your backup before reinstalling. |
| Connection failed | Check the app log first. Use TCP with port `4403` and the host shown in the app's **Info** tab. The [repository ID](https://developers.home-assistant.io/docs/apps/repository/#the-repository-id) varies with the URL. Close other direct clients. The integration's built-in web client shares the connection. |
| No messages | Check region, frequency slot, preset and channel keys on both nodes. Test at short range with antennas connected. |

The TCP API grants control of the radio without a login. Leave the optional host port blank for normal use. Do not forward it to the internet. Treat logs and web client links as sensitive.
