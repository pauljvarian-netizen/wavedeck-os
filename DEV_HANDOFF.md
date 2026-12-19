WaveDeck OS — Developer & Release Handoff


Project Overview

• Project: WaveDeck OS — Browser-based amateur radio station cockpit for HF transceivers and SDR panadapters
• Repository: https://github.com/pauljvarian-netizen/wavedeck-os
• Current Release: v0.6.0-beta (tagged and live on main)
• Primary Test Station: Linux Mint, Yaesu FTdx10 (USB CAT + Audio CODEC), SDRplay RSP1B (SoapySDR), QLog (UDP logging)

Architecture & Current Features (v0.6.0-beta)

• Headless Core Daemon (core/wavedeckd.py):
	• WebSocket event bus (ws://127.0.0.1:8765) + HTTP UI server (http://127.0.0.1:8080)
	• Cross-radio YAML rig profiles supporting ascii (Yaesu, Kenwood) and native binary civ_hex with BCD conversion (Icom, Xiegu)
	• Sanitized default station config (N0CALL / EM63) and --sim hardware-free simulation mode
• SDR & Audio Engines:
	• core/sdr_engine.py: 60 FPS SoapySDR waterfall with FFT averaging, span/zoom controls, RF gain, noise floor, contrast/range, peak hold, passband overlay, and TX=RX lock toggle
	• core/audio_engine.py: 48 kHz USB audio engine
• Built-In Modes & Companion Bridges:
	• Built-In: FT8, FT4, WSPR, CW, PSK31, RTTY with UDP QSO logging to QLog
	• Companion Plugins (plugins/): JS8Call TCP/UDP bridge (plugins/js8_spots.py) with in-cockpit launch/TX controls
• Browser Cockpit (ui/):
	• ui/index.html (two-column widescreen layout stacking RF & audio waterfalls, 80m–6m band presets, themes, panel toggles) and ui/custom.html starter faceplate

Community Launch Status

• GitHub: v0.6.0-beta published with updated README.md, docs/ARCHITECTURE.md, docs/RIG_PROFILE_SPEC.md, and rig-profile issue template.
• QRZ Forums: Launch announcement formatted with full-size cockpit screenshot and submitted to Amateur Radio News (pending moderator approval).
• Facebook Amateur Radio Groups: Photo-post draft prepared (GitHub repository URL staged for the first comment to avoid reach suppression).
• Reddit: Reviewed account requirements and new-account filters for r/amateurradio and r/RTLSDR.

Next Priorities

1. Outreach & Early Tester Support:
	• Publish the Facebook group announcement and monitor QRZ Forums approval/comments.
	• Triage incoming GitHub issues and community-submitted YAML rig profiles.
2. Next Feature Milestones (Post-v0.6.0-beta):
	• Expand cross-radio YAML profiles and validate community hardware reports.
	• Evaluate additional companion digital modem bridges (e.g., VARA HF / Winlink / Olivia / SSTV).
	• Continue UI/DSP refinements based on beta tester feedback.