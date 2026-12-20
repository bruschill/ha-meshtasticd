# MeshTadpole 0.9.0 hardware retest

**The connected Tadpole recovered after a physical unplug and replug in the Mac test VM.** Stock QEMU stalled after the replug. A temporary QEMU build that activates an unconfigured CH341 USB interface restored transfers. The Tadpole app and integration were identical in both tests.

## What ran

- The [Tadpole test branch at 44703c4](https://github.com/bruschill/ha-meshtasticd/commit/44703c4ca9e2d6d52c145e9216d57949a66130cd) ran as a local Home Assistant OS app with meshtasticd 2.7.26.54e0d8d. Protection mode stayed enabled and no TCP port was published on the host.
- A disposable ARM64 VM on the Mac ran Home Assistant OS 18.4, Supervisor 2026.12.4 and Core 2026.12.3. The [test revision of PR #326](https://github.com/bruschill/home-assistant/commit/0f10dffb34b328711bcaa8d47a2b5963f5a7b651) supplied Supervisor discovery.
- One physical USB Tadpole was attached with its antenna. The VM used new app data and a temporary local account. The region was verified unset. No settings were written through the web client, no channels imported and no test messages sent.

## Results

| Test | Observation |
|---|---|
| Start without USB | The app waited. No discovery prompt or existing gateway was present. |
| Attach and confirm | The app identified MESHTOAD, loaded MeshToad E22 and advertised port 4403. Home Assistant offered one confirmation for local-meshtasticd. |
| Set up the integration | One gateway, 14 available entities and a Meshtastic sidebar panel appeared. The authenticated web client retrieved the node, LoRa and channel configuration over the shared connection. |
| Restart the app, then test a separate Core restart | Both recovered the saved gateway. Restarting Core preserved the running app container. |
| Stock QEMU 11.2.0 | A physical replug and a separate guest-only disconnect both stalled. The guest identified the product but lost USB data transfers. The Mac reported configuration 0 while Linux reported 1. The daemon retried and sometimes aborted. A full VM relaunch with the interface active restored the gateway. |
| Local QEMU build | Initial attachment and guest-only reconnect passed. The second physical unplug and replug restored the saved gateway automatically. About 8 seconds elapsed from observing detection to completing the checks. No transfer stalls or unexpected daemon exits appeared in this run. |
| After the physical replug | Same saved radio fingerprint, one Supervisor record, one TCP client, one loaded gateway, no new setup prompt and 14 of 14 entities available. The web client read the configuration again. |
| Supervisor backup | The backup replaced the app container. The original identity, all 14 entities and web client access returned. No backup restore was performed in this physical run. |

The checks used Home Assistant APIs. They did not exercise a browser manually. The VM, its account, app data and backup were removed after the test. The installed Mac emulator, Pi, default branch and radio firmware were left unchanged.

## Mac test workaround

The accompanying patch applies to QEMU 11.2.0 at `hw/usb/host-libusb.c`. The source archive had SHA-256 `baae6eac4a6dbeffaff194e23f0fe7f72514480071bb2d0f0e9b70c3b4aaded5`. On macOS, before QEMU maps USB endpoints, the test build claims and releases interface 0 if the forwarded bridge has USB ID `1a86:5512` and no active configuration. This ID is shared with other hardware. Only the verified Tadpole was forwarded. The patch is for the Mac lab only. It does not belong in the Home Assistant app or on a Pi.

## What remains

Verify direct USB reconnect on a Pi when available, repeat discovery with a published integration containing PR #326, and test two-way radio messages with a second trusted node and an appropriate region. This run only establishes local USB and Home Assistant behavior.
