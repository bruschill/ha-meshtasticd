#!/bin/sh
set -eu
umask 077

# Keep the firmware filesystem separate from Supervisor's /data/options.json.
mkdir -p /data/node
cd /data/node
echo "Starting meshtasticd $(meshtasticd --version). Attach one MeshTadpole with its antenna."
exec stdbuf -oL -eL meshtasticd --config=/etc/meshtasticd/config.yaml --fsdir=/data/node
