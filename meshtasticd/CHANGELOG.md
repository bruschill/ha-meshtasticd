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
