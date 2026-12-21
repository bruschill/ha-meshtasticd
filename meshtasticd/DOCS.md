# Set up your MeshTadpole

The **USB Gateway for MeshTadpole** app runs the USB radio. The **Meshtastic®** integration connects Home Assistant to that radio. Install both on the same Home Assistant OS host. You can complete setup in the browser.

You’ll need an administrator account, 64-bit Home Assistant OS on a Raspberry Pi or an x86-64 computer, and one factory-configured MeshTadpole with its antenna. Disconnect other CH341 SPI adapters. Keep the antenna attached whenever the radio has power.

**Upgrading?** [Back up the app](#5-backup-and-recovery) first. Keep the original stick and existing integration entry. Choose **Check for updates** in the app store and update the existing app.

**Switching from a local copy?** A local copy and a repository installation have separate settings and keys. Back up and stop the local copy before starting the repository copy. Keep the stopped copy until you verify the replacement.

**Which version do I install?** Home Assistant reads the app from the repository’s default branch. A branch named `test/...` is for isolated testing. The integration has its own release number. If you already run the app, check both versions before changing the installation.

## 1. Install from the app store

1. Open **Settings → Apps → Install app → ⋮ → Repositories**.
2. Paste `https://github.com/bruschill/ha-meshtasticd` and select **Add**. Use the exact URL so the internal hostname matches the one below.
3. Close the dialog. Under **MeshTadpole for Home Assistant**, open **USB Gateway for MeshTadpole** and select **Install**. Allow extra time for Home Assistant to build the app on your device.
4. Leave the network host port blank and protection mode on. Enable **Start on boot** and select **Start**. Open **Log**. With the stick disconnected, expect `Waiting for MeshTadpole USB`.
5. Attach the antenna, then plug the stick into the host. Look for `CH341 SPI device detected`, a radio product and finally `Meshtastic TCP gateway listening on port 4403`. The last message means you can connect the integration.

Installation and updates require internet access to download dependencies. If installation fails before you see a log, check free disk space and the Supervisor log for build or download errors. Confirm that the host runs 64-bit Home Assistant OS and that it can reach the package registries. Leave the app’s port blank during troubleshooting.

Some factory sticks report **MESHTOAD** and load the **MeshToad E22** profile. This is expected. Leave the factory programming intact. If the gateway never starts, see [Troubleshooting](#troubleshooting).

## 2. Connect Home Assistant

Install [Meshtastic](https://github.com/meshtastic/home-assistant#installation) from **Settings → Marketplace** or HACS, then restart Home Assistant. Choose [v0.10.0](https://github.com/meshtastic/home-assistant/releases/tag/v0.10.0) or later for automatic discovery. Version 0.10.0 [requires Core 2026.12.2 or later](https://github.com/meshtastic/home-assistant/blob/v0.10.0/hacs.json).

If Marketplace still lists v0.9.0, refresh the Meshtastic repository listing and check the version again. After restarting Home Assistant, open **Settings → Devices & services** and choose one path.

| What you see | What to do |
| --- | --- |
| Your gateway is already configured | Keep that entry. Let it reconnect, then use its options to enable the web client. |
| A discovered Meshtastic gateway | Check the host and port against the table below, then confirm the gateway. |
| No card, including on integration v0.9.0 | Choose **Add integration → Meshtastic → TCP/IP** and enter the host and port below. |

| Installation | Host | Port |
| --- | --- | --- |
| GitHub repository from step 1 | `23305127-meshtasticd` | `4403` |
| Local apps folder | `local-meshtasticd` | `4403` |

For another repository URL, copy the hostname from the app’s **Info** tab. Leave the host port blank to keep port `4403` on the internal network. Other apps on that network can control the radio without a login. The radio accepts one direct connection, so close any other direct client before setup.

### Finish setup

1. Select your local node. You can add other nodes later. Choose your notification preferences.
2. Turn on **Enable Web Client** to configure the radio from Home Assistant. Leave **Enable TCP Proxy** off. Choose whether to enable **Mesh Chat** and finish setup.
3. Confirm that one Meshtastic gateway shows **Connected**. As an administrator, open **Meshtastic** in the sidebar and select **Open** on that gateway.

The [web client](https://github.com/meshtastic/home-assistant#meshtastic-web-client) shares the integration’s connection and gives administrators full radio control. Its URL contains an access token. Keep the URL private. **Mesh Chat** is a separate messaging panel.

## 3. Set the region and channels in Home Assistant

Use the web client from [step 2](#finish-setup). Set the region first, then either import your channels or enter them manually.

1. Setting the region can start radio transmissions. With the antenna attached, select **Set region** or go to **Radio Config → LoRa → Region**. Choose the [region for the radio’s physical location](https://meshtastic.org/docs/configuration/radio/lora/). Match the modem preset and frequency slot on your other nodes. Save the changes and allow time for a reconnect.
2. To join an existing mesh, copy the channel share URL from a trusted node. In the web client, choose **Channels → Import**. Paste it into **Channel Set/QR Code URL**. Check each destination slot. Leave **Import LoRa Config** off to keep the radio settings you just chose. Confirm and save. Anyone with the link can read the keys, so keep it private.
3. For manual setup, open **Channels** and select a slot. Match the channel name and pre-shared key exactly. Keep one primary channel in slot 0. Use secondary slots for additional channels. Save changes.
4. Recheck the region, preset and frequency slot. With automatic slot selection, a new primary channel name can change the frequency. See [channel settings](https://meshtastic.org/docs/configuration/radio/channels/).

If your integration offers **Mesh Chat → Channel management from the chat**, you can also edit individual channels in the chat's channel details. Leave this optional setting off unless you want chat users to be able to change the radio's channels.

In Web 2.8.3, select **Save changes** and wait for **Saved**. The radio software may restart. Reopen the web client from the sidebar, check the region and preset under **LoRa**, and select the edited slot under **Channels** to confirm its name and role. If a change is missing, check the app log before trying again. Save a [backup](#5-backup-and-recovery). The settings and keys live in the app’s data on the host.

## 4. Verify on the Pi

1. Confirm that Home Assistant shows one connected gateway. Record the node ID privately so you can recognize it after a restart.
2. With both antennas attached, test encrypted direct messages in both directions with a second node. Verify the actual text on each receiving device even if the delivery indicator is delayed. See [message troubleshooting](#messages-and-the-web-client).
3. Optionally, if both radios already share a private test channel, send a message and reply on that channel. Everyone on the channel can receive the test.
4. Unplug just the stick, wait for `Waiting for MeshTadpole USB`, then reconnect it. The app checks USB every two seconds. Allow extra time for Home Assistant to reconnect. Verify that the same gateway, node ID, region and channels return without a second setup card.

### Recovery checks

- Restart the app. Confirm the original gateway returns and retains its settings.
- Restart Home Assistant Core with the radio connected. Confirm the existing gateway returns and another message goes through. Restart Supervisor separately and check again after the next discovery refresh. Do these checks when a brief service interruption is acceptable.
- With the app still running, unplug the stick. The app stops announcing while the radio is away. Supervisor can retain a setup card. Reconnect before confirming it. Avoid deleting an existing gateway.
- After a quick reconnect in the same USB port, look for a fresh startup in the log. If two matching USB bridges are present, the monitor stops the daemon until only one remains.

The app checks the TCP listener and whether the radio software is still making progress. If either check detects a stall for 90 seconds, the app stops the radio software and retries after 10 seconds. If Linux cannot report the listener state, discovery pauses while the monitor keeps checking. The monitor never opens a second radio connection.

A quiet mesh is normal. These checks cannot confirm message delivery. Use a second radio to verify the connection.

## 5. Backup and recovery

### Before an update

1. In **Settings → System → Backups**, include **USB Gateway for MeshTadpole** in the backup. Older installations may still show **Meshtasticd for MeshTadpole**. Keep the backup and its decryption information somewhere safe outside the Pi. Avoid sharing backups or raw logs.
2. Record the installed app version and node ID privately. Save a separate copy of your channel settings securely. A channel link contains keys.
3. Leave the original radio connected during the first startup on 0.6.0 or later. Older versions did not record a USB fingerprint, so the app cannot tell whether you changed radios before that first successful start.

From 0.6.0, Supervisor stops the app during backups so the files stay consistent. Expect a short interruption. Messages sent during that time may be missed.

### Restore or roll back

1. Keep the existing integration and the original backup. Make a separate backup of the current state if needed. Disable automatic updates for the app during rollback, then stop the app.
2. Under **Settings → System → Backups**, select the known-good backup and restore the Tadpole app and its data. Use a backup from before the update to roll back. Check the version on the **Info** tab before starting the app. Restoring data replaces newer settings. If the version is wrong or the restore fails, leave the app stopped, preserve both backups and review the Supervisor log.
3. Use the original stick. Keep any other copy of this node offline. Start the app, verify the node ID, region and channels, and check that the same gateway reconnects. Restore your previous automatic update preference when ready.

An app backup covers the radio data. The integration and its bundled web client are installed separately. Restoring the app will not roll back a HACS update or restore a browser’s local message history. Back up Home Assistant separately before changing the integration.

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

[No discovery card](#no-discovery-card) · [USB or startup issues](#usb-and-startup) · [Saved settings](#saved-settings) · [Messages and the web client](#messages-and-the-web-client)

### No discovery card

1. Open the app’s **Log**. If you see `Waiting for MeshTadpole USB` instead of a listening gateway, [check USB first](#usb-and-startup).
2. Look for `Announced Meshtastic gateway to Supervisor`. This means Supervisor accepted the announcement. The app refreshes it every five minutes while the gateway is ready. If you see `Supervisor discovery failed`, the app retries after 30 seconds. You can still use [manual TCP/IP setup](#2-connect-home-assistant).
3. In **Settings → Devices & services**, check existing and ignored entries. A configured gateway should reconnect without another card. If you ignored the discovery, stop ignoring it. Check the **integration** version separately from the app version. Integration v0.9.0 needs manual setup.
4. If the card opens but setup fails, make sure the radio is plugged in and listening. Supervisor can retain a card while USB is disconnected. Close other direct clients, check the host and port in [step 2](#2-connect-home-assistant) and retry.

The radio’s TCP interface grants control without a login. Keep the host port blank and the TCP proxy off. Never forward port `4403` to the internet.

### USB and startup

| Symptom | What to check |
| --- | --- |
| Missing from the app store | Verify the repository URL, select **Check for updates**, refresh the page and inspect **Settings → System → Logs → Supervisor**. |
| Installation fails | Check **Settings → System → Logs → Supervisor** for the first download or build error. Check internet access and available storage, then retry. Keep existing app data. |
| Stuck in Starting on 0.7.0 | Back up the app and update to 0.8.0 or later. The new health check runs even without USB. |
| Waiting for MeshTadpole USB or cannot open the CH341 bridge | Check the antenna and USB connection, unplug any other CH341 adapters and restart the app. Check that the OS lists the USB device. A serial port is unnecessary. |
| Multiple CH341 SPI devices found | Disconnect all other adapters with USB ID `1a86:5512`. The app pauses to avoid selecting the wrong one. |
| Unsupported CH341 USB product | Disconnect other USB programmers. The app looks for names starting with MeshStick, MeshToad, MeshTadpole or Mesh Tadpole. For another name, verify the product family with the vendor. Keep the serial number private. |
| USB radio profile unavailable or invalid radio identity | Confirm the hardware revision and factory programming with the vendor. The pinned daemon must also have a matching radio profile. |
| USB transfer stalled | Check the cable and power, then reconnect the radio. If using a VM, check that the host can forward USB data. Reading the model alone does not prove the radio is reachable. |
| Cannot identify this USB radio | The app retries a temporary USB label read error after one second. If access still fails or the serial is missing, it keeps checking every 10 seconds. Check USB access if this persists. An invalid factory label pauses startup until you reconnect the stick. |
| USB inventory unavailable | Check the app’s USB access and the host’s hardware list. Leave protection mode on. |
| Repeated watchdog restarts | Look for a missing TCP listener or stalled daemon. Check USB power, disconnect other SPI adapters and verify the profile before restarting the app. |
| Cannot inspect TCP listeners | The app pauses discovery while it cannot check the listener. If this persists, record the app and OS versions and report it. |

### Saved settings

| Symptom | What to check |
| --- | --- |
| Cannot save radio settings | Check storage space and app data permissions. Preserve your last good backup. Verify changes after a restart. |
| Different USB radio | Reconnect the original stick. Keep the backup. |
| Settings checker failed | Keep the app data. Check for an update and report your app version and Pi model if the error persists. |
| Missing or invalid saved preferences | On a Pi 4 running 0.9.0 or 0.9.1, back up the app and update to 0.9.2 or later first. A checker crash can trigger this warning. If the warning persists, stop the app and restore the last known-good app backup. Avoid deleting individual files. |

### Messages and the web client

| Symptom | What to check |
| --- | --- |
| The sidebar item is missing | Confirm **Enable Web Client** is on for this gateway. Sign in as an administrator and reload Home Assistant. |
| The client opens with missing labels or mixed languages after an update | Close older tabs. Open a new link from Home Assistant and hard-refresh once. Avoid clearing site data if you need the browser’s stored conversations. |
| Older conversations are absent after a Web 2.8.2 upgrade | Web 2.8.2 uses a separate local message history. Check the original browser profile. The app backup contains no browser history. |
| An old web client link fails | Open **Meshtastic → Open** again. The link expires and a Home Assistant restart invalidates it. |
| The web client stalls after reconnecting | Wait for the gateway to reload its settings, then reopen the client from the sidebar. Close any separate client using port `4403`. |
| Connected but no messages | With both antennas attached, check the region, modem preset and actual frequency slot on both radios. Compare the channel name and key privately. Test at short range. |
| The sender still shows a pending acknowledgement | Check the receiving radio before resending. A missing receipt alone cannot tell you whether a message arrived. Pending statuses saved before an update can remain pending. Integration v0.10.0 includes the [delivery indicator fix](https://github.com/meshtastic/home-assistant/pull/328). After updating, restart Home Assistant and reopen the web client. |
| Channel messages work but direct messages fail | Check that each radio knows the other node and its [public key](https://meshtastic.org/docs/overview/encryption/). Test each direction separately. An [upstream firmware report](https://github.com/meshtastic/firmware/issues/12260) covers outgoing direct messages on a simulated Linux node. |

### Report a problem

[Open a public issue](https://github.com/bruschill/ha-meshtasticd/issues/new?template=bug.yml) with the host model, app, OS, Supervisor, Core and integration versions. Describe the last successful step, what happened next and whether reconnecting helped. Include only relevant, redacted log lines. Omit names, node IDs, USB serials, locations, message text, keys, tokens, channel links, web client URLs and backups.

### Attribution

This is an independent community project. Meshtastic LLC and the Open Home Foundation do not sponsor or endorse it.

[Meshtastic®](https://meshtastic.org/) is a registered trademark of Meshtastic LLC. The [upstream projects](https://github.com/meshtastic) use several licenses. The software comes without warranty. Use it at your own risk.
