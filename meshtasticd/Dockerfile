# Meshtastic's multi-architecture Debian beta, 2.7.26.54e0d8d.
FROM meshtastic/meshtasticd@sha256:23e92b1331a3a471eaef0c63cbca4365ca40b3111a9781cfdbe5a5114e5773d4 AS base

FROM base AS probe
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev linux-libc-dev
COPY tadpole-product.c /tmp/
RUN gcc -Os -Wall -Wextra -Werror -o /tadpole-product /tmp/tadpole-product.c

FROM base
LABEL org.opencontainers.image.source="https://github.com/bruschill/ha-meshtasticd" \
      org.opencontainers.image.description="Meshtasticd for MeshTadpole on Home Assistant OS"

# curl and jq handle discovery. protoc checks stored preferences before startup.
# Refresh Debian packages inherited from the pinned firmware image.
RUN apt-get update && \
    DEBIAN_FRONTEND=noninteractive apt-get upgrade -y --no-install-recommends && \
    apt-get install -y --no-install-recommends curl jq protobuf-compiler && \
    rm -rf /var/lib/apt/lists/*

COPY meshtasticd.yaml /etc/meshtasticd/config.yaml
COPY --from=probe /tadpole-product /usr/local/bin/
COPY run.sh /usr/local/bin/start-meshtasticd
RUN command -v setpriv && test "$(meshtasticd --version)" = "2.7.26.54e0d8d" && \
    test -s /etc/meshtasticd/available.d/lora-usb-meshtoad-e22.yaml && \
    test -s /etc/meshtasticd/available.d/lora-usb-meshstick-1262.yaml && \
    chmod 0755 /usr/local/bin/start-meshtasticd
WORKDIR /data
# Override the inherited HEALTHCHECK NONE. Supervisor waits for a healthy
# event even while the monitor is waiting for a USB stick.
HEALTHCHECK --start-period=15s --interval=30s --timeout=3s \
    CMD find /dev/shm/tadpole-monitor -mmin -1 -print | grep -q .
CMD ["/usr/local/bin/start-meshtasticd"]
