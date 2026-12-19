# Set up your MeshTadpole

This app runs one USB MeshTadpole as a Meshtastic node on Home Assistant OS. The Meshtastic integration provides the controls and sensors. You can run both on the same Pi.

## 1. Install from the app store

Use 64-bit Home Assistant OS and a single factory-configured MeshTadpole. Disconnect other CH341 SPI adapters during setup so the daemon can select the correct device.

1. Open **Settings → Apps → Install app → ⋮ → Repositories**.
2. Paste `https://github.com/bruschill/ha-meshtasticd` and select **Add**. Use this exact URL without a trailing slash, `.git` or a branch suffix.
3. Close the dialog. Find **Meshtasticd for MeshTadpole** under **MeshTadpole for Home Assistant** and select **Install**. The Pi downloads the base image and builds the app.
4. Attach the antenna before plugging in the Tadpole. Leave the host port blank, keep protection mode enabled and start the app. Check **Log** for radio detection.

The log should identify a CH341 device and select a hardware profile. Enable **Start on boot** if needed.

**Already installed a local copy?** Back it up and stop it before starting the repository version. These are separate installations with separate data. The new app starts with fresh settings and keys. Keep the local copy until you verify the replacement. To switch back, stop the new app before starting the local one.

## 2. Connect Home Assistant

1. Install [Meshtastic](https://github.com/meshtastic/home-assistant) from **Settings → Marketplace** or HACS and restart Home Assistant. The current integration lists Home Assistant Core 2026.12.2 or later as its minimum.
2. Go to **Settings → Devices & services → Add integration → Meshtastic**.
3. Choose **TCP**. Use host `23305127-meshtasticd` and port `4403` for the GitHub URL above. For a manual install from the local apps folder, use `local-meshtasticd`. Leave the TCP proxy off.
4. Enable the integration's web client. As a Home Assistant administrator, open **Meshtastic** in the sidebar and select **Open** on your gateway. Reload the page if the sidebar entry is missing.
5. Choose the [LoRa region](https://meshtastic.org/docs/configuration/radio/lora/) for your location before transmitting. Match your existing mesh's modem preset, frequency slot and channels. Save changes. The node may restart. Check the app is running again after a configuration change.

The USB stick carries radio identification information. Settings and keys live on the computer running the daemon.

## 3. Verify on the Pi

- Confirm that Home Assistant shows your local node. Record its node ID and set a recognizable node name.
- Use a second node to send a test message on a shared private channel. Confirm the message and sender appear in Home Assistant. Send a reply and check it arrives.
- Restart the app and confirm that the node ID, name, region and channels are unchanged. Verify that the integration reconnects.
- Include the app in a Home Assistant backup. Protect the backup because the app's persistent `/data/node` directory contains private keys and channel settings. Uninstalling the app can erase these files.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Missing from the app store | Verify the repository URL, select **Check for updates**, refresh the page and inspect **Settings → System → Logs → Supervisor**. |
| Could not locate CH341 or any devices | Check the antenna and USB connection, unplug any other CH341 adapters and restart the app. Check that the OS lists the USB device. A serial port is unnecessary. |
| Unknown product, missing profile or blank MAC | Save the USB product name and startup error. Confirm the hardware revision and factory EEPROM programming with the vendor before changing anything. |
| Connection failed | Check the app log first. Use TCP with port `4403` and the host shown in the app's **Info** tab. The [repository ID](https://developers.home-assistant.io/docs/apps/repository/#the-repository-id) varies with the URL. Close other direct clients. The integration's built-in web client shares the connection. |
| No messages | Check region, frequency slot, preset and channel keys on both nodes. Test at short range with antennas connected. |

The TCP API grants control of the radio without a login. Leave the optional host port blank for normal use. Do not forward it to the internet. Treat logs and web client links as sensitive.
