# USB Gateway for MeshTadpole

Copyright (c) 2026 bruschill. The [MIT license](LICENSE) covers the original app code, including the launcher and USB helper. The other components keep their own licenses.

Home Assistant builds this app on your host. The [Dockerfile](Dockerfile) downloads the following components during installation and updates.

- [Meshtastic® firmware](https://github.com/meshtastic/firmware/tree/54e0d8d0ab2ff56b3a9ce967e53f79e49af560fb) supplies meshtasticd 2.7.26.54e0d8d and the radio profiles. The [upstream Dockerfile](https://github.com/meshtastic/firmware/blob/54e0d8d0ab2ff56b3a9ce967e53f79e49af560fb/Dockerfile) declares GPL-3.0-or-later. See `/usr/share/doc/meshtasticd/LICENSE`.
- [Debian](https://sources.debian.org/) supplies libgpiod, i2c-tools and protobuf packages. The build compiles Orcania, Yder and Ulfius from Debian sources. See `/usr/share/doc/<package>/copyright` and `/usr/share/common-licenses/` inside the app.
- [Wolfi](https://github.com/wolfi-dev/os) supplies the runtime. Check `/lib/apk/db/installed` for installed versions and licenses, and `/var/lib/db/sbom/` for package source references. Package versions can vary between builds.

This independent project has no affiliation with Meshtastic LLC or the Open Home Foundation. Meshtastic® is a registered trademark of Meshtastic LLC. The Home Assistant integration and its web client are installed separately.
