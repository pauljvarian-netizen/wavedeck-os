# 🌐 WaveDeck OS — Remote Access & Security Guide

WaveDeck OS uses a decoupled client-server architecture: the Python backend (`wavedeckd.py`) handles rig CAT control, SDR IQ streaming, and digital mode decoding in the shack, while the browser interface (`ui/index.html`) renders the cockpit over a WebSocket bus.

This guide covers how to configure remote operation safely across your home network or over the internet.

---

## 1. Binding the Daemon for Network Access

By default, local installations bind only to `127.0.0.1` (localhost) for security. To allow another device on your network to connect:

1. Update your WaveDeck OS server configuration to bind to `0.0.0.0` (all network interfaces) on your configured port (default: `8765`).
2. Restart the WaveDeck OS daemon (`./launchers/stop_wavedeck.sh` followed by `./scripts/start.sh`).

---

## 2. Option A: Local Network (LAN / Yard Operation)

If you only plan to operate from another room, porch, or workshop on the same router:

1. **Find your shack host's LAN IP:**
   ```bash
   hostname -I
   ```
2. **Allow port `8765` on your local subnet only (Linux `ufw`):**
   ```bash
   sudo ufw allow from 192.168.1.0/24 to any port 8765 proto tcp
   ```
   *(Replace `192.168.1.0/24` with your actual home subnet if different.)*
3. **Connect from your client device:**
   Open a browser on your laptop, tablet, or phone and navigate to:
   `http://<shack-lan-ip>:8765`

---

## 3. Option B: Remote Over the Internet (Recommended: Tailscale Mesh VPN)

Do **not** forward port `8765` on your home router. Instead, use a zero-config mesh VPN like [Tailscale](https://tailscale.com) or [WireGuard](https://wireguard.com) so your transmitter controls stay encrypted and invisible to the public internet.

### Step 1: Install Tailscale on the Shack Host (Linux)
```bash
curl -fsSL https://tailscale.com | sh
sudo tailscale up
```
Follow the authentication link in your terminal to join your Tailscale network (tailnet).

### Step 2: Lock Down Your Firewall to Tailscale Only
Once Tailscale is active, you can restrict port `8765` so **only** your authenticated Tailscale devices can reach WaveDeck OS:
```bash
sudo ufw allow in on tailscale0 to any port 8765 proto tcp
sudo ufw reload
```

### Step 3: Connect from Anywhere
1. Install the Tailscale client on your remote laptop, tablet, or smartphone and sign in to the same account.
2. Check your shack host's Tailscale IP (`100.x.y.z`):
   ```bash
   tailscale ip -4
   ```
3. Open your browser remotely and navigate to:
   `http://100.x.y.z:8765`

---

## 4. Browser Microphone Access (`HTTPS`) for Remote Voice

Modern browsers (Chrome, Firefox, Edge, Safari) block access to a remote device's microphone (`navigator.mediaDevices.getUserMedia`) over plain `http://` connections unless the origin is `localhost` or served over **`https://`**.

* **Digital Modes (FT8 / JS8 / CW):** Work over plain `http://` because audio is generated and decoded directly on the shack host.
* **Remote Voice (SSB / FM):** Requires `HTTPS`. If using Tailscale, you can enable **Tailscale HTTPS Certificates** (`tailscale cert`) or place a lightweight reverse proxy like [Caddy](https://caddyserver.com) in front of WaveDeck OS to provide automatic TLS (`https://` and `wss://`).

---

## 5. Remote Operating Safety Checklist

* **Dead-Man / Heartbeat Watchdog:** Never leave a transceiver unattended in `TX` mode. Ensure your TX watchdog timeout is enabled both in your transceiver menu (e.g., Yaesu `TOT` / Time-Out Timer set to 3–5 minutes) and in WaveDeck OS.
* **RF Grounding & Choking:** Remote operation often amplifies common-mode RFI issues if a shack PC hangs or drops USB connections on transmit. Use proper ferrite chokes on your rig's USB and coax lines.
* **Remote Power Control:** Consider pairing your shack host and power supply with a smart switch or UPS monitoring so you can cleanly reboot or shut down the station if a storm rolls through while you are away.
