# 0.2.0

- Start the app with or without the USB stick connected. Detect the CH341 SPI bridge every two seconds.
- Stop the daemon on removal and start it again on reconnection. Retry after a daemon exit while the radio is attached.
- Pause if multiple CH341 SPI adapters are present.
- Document the one-time TCP connection, region setup and channel import.

# 0.1.0

- Run meshtasticd 2.7.26.54e0d8d with USB radio auto-detection.
- Store node settings under the app's persistent data directory.
- Offer the TCP API on the internal network with optional host port mapping.
