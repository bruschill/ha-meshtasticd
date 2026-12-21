# Retest a physical MeshTadpole on Apple silicon

[Hardware results for 0.9.0](Tadpole-0.9.0-Mac-reconnect.md) · [Mac USB patch for QEMU 11.2.0](Tadpole-QEMU-11.2.0-Mac-USB.patch)

Use this manual test to check USB recovery with a physical radio. The automated [HAOS suite](../haos.py) uses a simulated radio. The patch affects only the local emulator. Keep the [upstream USB file notice](QEMU-USB-notice.txt) with the patch. It is separate from the app image and the Pi.

## Build the test emulator

Use an Apple silicon Mac with Xcode command line tools, Homebrew, internet access and at least 15 GiB free. Install missing prerequisites with `brew install qemu mtools uv pkgconf glib pixman libusb libslirp dtc xz`. Run the blocks in order in one new Bash shell from a full checkout of this repository. The build stays in the printed temporary directory. Keep the antenna attached and the Tadpole unplugged until the USB step.

```bash
set -euo pipefail
umask 077
repo=$(git rev-parse --show-toplevel)
app=44703c4ca9e2d6d52c145e9216d57949a66130cd
integration=0f10dffb34b328711bcaa8d47a2b5963f5a7b651
lab=$(mktemp -d /tmp/tadpole-mac.XXXXXXXX)
echo "$lab"
cd "$lab"
curl -fsSL --retry 2 https://download.qemu.org/qemu-11.2.0.tar.xz -o qemu.tar.xz
echo 'baae6eac4a6dbeffaff194e23f0fe7f72514480071bb2d0f0e9b70c3b4aaded5  qemu.tar.xz' | shasum -a 256 -c -
tar -xf qemu.tar.xz
cd qemu-11.2.0
patch -p1 < "$repo/tests/macos/Tadpole-QEMU-11.2.0-Mac-USB.patch"

export PATH="$lab/env/bin:$PATH"
export PYTHON="$lab/env/bin/python"
export PKG_CONFIG_PATH="$(brew --prefix dtc)/lib/pkgconfig:$(brew --prefix)/lib/pkgconfig"
uv venv --python 3.13 "$lab/env"
cd "$lab/qemu-11.2.0"
uv pip install --python "$PYTHON" ninja==1.13.2 meson==1.12.1 packaging==26.4 \
  setuptools==84.2.0 pip==26.3.1 wheel==0.48.0 python/wheels/qemu*.whl python/wheels/pycotap*.whl
./configure --python="$PYTHON" --cc=clang --target-list=aarch64-softmmu \
  --disable-tcg --enable-hvf --enable-libusb --enable-slirp --enable-fdt=system \
  --disable-download --disable-pvg --disable-cocoa --disable-docs --disable-tools \
  --disable-guest-agent --disable-gtk --disable-sdl --disable-werror \
  --extra-cflags="-I$(brew --prefix)/include" --extra-ldflags="-L$(brew --prefix)/lib"
ninja -C build -j8 qemu-system-aarch64
build/qemu-system-aarch64 --version
```

## Boot a disposable guest

These steps pin the HAOS disk, Tadpole app and discovery integration from the [hardware retest](Tadpole-0.9.0-Mac-reconnect.md). Core, Supervisor and package repositories can change. Record the installed versions when comparing results. Keep localhost ports 12222 and 18123 free. Use a fresh test account with no production backups or channel keys.

```bash
cd "$lab"
curl -fLsS --retry 3 -o base.qcow2.xz \
  https://github.com/home-assistant/operating-system/releases/download/18.4/haos_generic-aarch64-18.4.qcow2.xz
echo '1616dd368542591f7b144fc4b21fae51c8d1d23b4545a5b3904011d11ed724a3  base.qcow2.xz' | shasum -a 256 -c -
xz -d base.qcow2.xz
chmod 400 base.qcow2
git init -q integration
git -C integration fetch --depth=1 https://github.com/bruschill/home-assistant.git "$integration"
test "$(git -C integration rev-parse FETCH_HEAD)" = "$integration"

mkdir "$lab/guest"
cd "$lab/guest"
git -C "$repo" show "${app}:tests/boot-haos.sh" | sed \
  -e 's/-monitor none/-L "$firmware" -monitor unix:monitor.sock,server=on,wait=off/' \
  -e 's/-:22222"/-:22222,hostfwd=tcp:127.0.0.1:18123-:80"/' > boot.sh
PATH="$lab/qemu-11.2.0/build:$PATH" bash boot.sh "$lab/base.qcow2" 12222 &
vm=$!
set +e
```

The temporary launcher adds a private QEMU monitor socket and forwards the Home Assistant interface to [localhost](http://127.0.0.1:18123). Wait until the account setup page appears. The VM may take several minutes to download Core. This guest used port 80 for Core. If the page fails to load, check the port with `guest_ssh 'ha core info'` after defining the function below. If QEMU exits or a command fails, stop and resolve the error before continuing. The SSH helper below targets this guest only.

## Install the two components

```bash
guest_ssh() {
  ssh -F /dev/null -p 12222 -i "$lab/guest/key" -o IdentitiesOnly=yes \
    -o UserKnownHostsFile="$lab/guest/known_hosts" -o StrictHostKeyChecking=accept-new \
    root@127.0.0.1 "$@"
}
guest_ssh 'ha info'
git -C "$repo" archive "${app}:meshtasticd" | guest_ssh \
  'mkdir -p /mnt/data/supervisor/apps/local/meshtasticd && tar -xf - -C /mnt/data/supervisor/apps/local/meshtasticd'
git -C "$lab/integration" archive "$integration" custom_components/meshtastic | \
  guest_ssh 'docker exec -i homeassistant tar -xf - -C /config'
guest_ssh 'ha core restart'
```

Wait for the test instance to return. Complete onboarding with a disposable administrator account. If the restart reports another Core job is running, wait for startup to finish and retry `guest_ssh 'ha core restart'` before onboarding.

```bash
guest_ssh 'ha store reload && ha apps install local_meshtasticd && ha apps start local_meshtasticd'
guest_ssh 'ha apps logs local_meshtasticd'
```

Look for **Waiting for MeshTadpole USB**. Check that protection mode is on and the host port is blank.

## Test discovery and recovery

1. Disconnect any other CH341 SPI devices. The USB filter matches **every** device with ID `1a86:5512`, including some programmers. Confirm the antenna is attached. Plug in the Tadpole.
2. Run `nc -U "$lab/guest/monitor.sock"` in the same shell. Enter this command at the QEMU monitor prompt.

   ```text
   device_add usb-host,id=tadpole,vendorid=0x1a86,productid=0x5512,guest-reset=off,msos-desc=off
   ```

3. In the guest, open **Settings → Devices & services**. Confirm one Meshtastic prompt for `local-meshtasticd:4403`. Select the local node, enable Web Client and leave the TCP proxy off. Check that the node and entities are available. Open the gateway from the Meshtastic sidebar and verify that LoRa and channel settings load. Leave the region unset and do not send messages.
4. Restart the Tadpole app and then Core separately. Check that the same gateway returns after each restart. To simulate a guest-only disconnect, enter `device_del tadpole` in the monitor. Wait for the USB waiting message and repeat the `device_add` command.
5. With forwarding still enabled, physically unplug the stick for 10 seconds and reconnect it to the same port. Let QEMU detect it automatically. Verify one gateway, no duplicate setup card, available entities and readable settings. If QEMU needed to activate the interface, its terminal reports `Tadpole lab: claim 0, active config 1`. Record any USB stalls or unexpected daemon exits.
6. Create a backup of just the app inside the VM. Verify recovery once more. The [report](Tadpole-0.9.0-Mac-reconnect.md) lists the original observations. Never publish device identifiers, tokens, raw logs or backups.

## Shut down

Press Control-C to disconnect netcat. In the same shell, run `guest_ssh 'ha host shutdown'` and wait for QEMU to exit. Remove only the temporary directory printed earlier, including its SSH key, test disks and backup. Close the test shell. No system QEMU installation needs replacing.
