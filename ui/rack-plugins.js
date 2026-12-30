(function () {
  "use strict";

  const feed = [];
  const replies = [];
  const spots = new Map();
  const targets = new Map();
  let qsoLog = [];
  const hzToBand = (hz) => {
    const m = hz / 1e6;
    if (m >= 1.8 && m <= 2.0) return "160m"; if (m >= 3.5 && m <= 4.0) return "80m";
    if (m >= 5.3 && m <= 5.41) return "60m"; if (m >= 7.0 && m <= 7.3) return "40m";
    if (m >= 10.1 && m <= 10.15) return "30m"; if (m >= 14.0 && m <= 14.35) return "20m";
    if (m >= 18.06 && m <= 18.17) return "17m"; if (m >= 21.0 && m <= 21.45) return "15m";
    if (m >= 24.89 && m <= 24.99) return "12m"; if (m >= 28.0 && m <= 29.7) return "10m";
    return m >= 50 ? "6m" : "20m";
  };
  const listeners = new Set();
  const notify = () => listeners.forEach((fn) => fn());

  const seq = {
    active: false, auto: true, call: "", grid: "", snr: "",
    stage: "IDLE", txHz: 1500, logged: false, status: "Idle",
  };
  let lastDialHz = 14074000;
  let busSend = null;

  const myCall = () => (localStorage.getItem("wavedeck_mycall") || "").trim().toUpperCase();
  const myGrid = () => (localStorage.getItem("wavedeck_mygrid") || "FN31").trim().toUpperCase().slice(0, 4);

  function parseFt8(rawText, snrVal) {
    const clean = rawText.replace(/^\[.*?\]\s*/, "").trim().toUpperCase();
    const parts = clean.split(/\s+/);
    if (parts.length < 2) return null;
    const me = myCall();
    let from = "", to = "", payload = "", tag = "";
    if (parts[0] === "CQ") {
      if (parts.length >= 4 && /^[A-Z]{2,4}$/.test(parts[1])) {
        tag = parts[1]; from = parts[2]; payload = parts[3];
      } else {
        from = parts[1]; payload = parts[2] || "";
      }
      to = "CQ";
    } else if (parts.length >= 3) {
      to = parts[0]; from = parts[1]; payload = parts.slice(2).join(" ");
    } else return null;
    if (!/^[A-Z0-9/]{3,12}$/.test(from) || from === me) return null;
    return { call: from, to, payload, tag, snr: snrVal ?? "", isReplyToMe: Boolean(me && to === me), raw: clean };
  }

  const txGain = () => Math.max(0.002, Math.min(0.20, Number(localStorage.getItem("wavedeck_ft8_gain") || 0.01)));

  const fmtSnr = (s) => {
    const n = parseInt(s, 10);
    if (isNaN(n)) return "-10";
    return (n >= 0 ? "+" : "-") + String(Math.abs(n)).padStart(2, "0");
  };

  function transmitStage(msgText, label, reps = 4) {
    if (!busSend || !msgText) return;
    seq.status = `${label}: ${msgText}`;
    busSend("PUBLISH", { event: "modem.tx", data: { mode: "FT8", text: msgText, hz: seq.txHz, repeat: reps, gain: txGain() } });
  }

  function logQsoToQlog(call, rstRcvd, rstSent, grid) {
    if (!busSend || !call || seq.logged) return;
    seq.logged = true;
    busSend("PUBLISH", {
      event: "qlog.log",
      data: { call, freq_hz: lastDialHz, mode: "FT8", rst_sent: rstSent || "-10", rst_rcvd: rstRcvd || "-10", grid: /^[A-R]{2}[0-9]{2}$/i.test(grid || "") ? grid.toUpperCase() : "", comment: "WaveDeck OS AutoSeq" },
    });
    seq.logged = true;
    seq.status = `✓ Logged ${call} to QLog`;
    notify();
  }

  function startWorkStation(t) {
    const me = myCall();
    if (!me) { alert("Enter your Callsign in the Plugins bar first."); return; }
    seq.active = true; seq.call = t.call;
    seq.grid = /^[A-R]{2}[0-9]{2}$/.test(t.payload) ? t.payload : (t.grid || "");
    seq.snr = t.snr || "-10"; seq.logged = false;
    if (t.isReplyToMe && /^R?[+-]\d{2}$/.test(t.payload)) {
      const rpt = t.payload.replace(/^R/, "");
      seq.stage = t.payload.startsWith("R") ? "RR73" : "R_REPORT";
      transmitStage(t.payload.startsWith("R") ? `${t.call} ${me} RR73` : `${t.call} ${me} R${fmtSnr(seq.snr)}`, seq.stage);
      if (t.payload.startsWith("R")) logQsoToQlog(t.call, rpt, seq.snr, seq.grid);
    } else if (t.isReplyToMe) {
      seq.stage = "REPORT";
      transmitStage(`${t.call} ${me} ${fmtSnr(seq.snr)}`, "REPORT");
    } else {
      seq.stage = "CALL";
      transmitStage(`${t.call} ${me} ${myGrid()}`, "CALL");
    }
    notify();
  }

  function advanceSequencer(p) {
    if (!seq.active || !seq.auto || p.call !== seq.call || !p.isReplyToMe) return;
    const me = myCall(), pay = p.payload;
    if (/^[A-R]{2}[0-9]{2}$/.test(pay) && pay !== "RR73") {
      seq.grid = pay; seq.stage = "REPORT"; transmitStage(`${p.call} ${me} ${fmtSnr(p.snr)}`, "REPORT");
    } else if (/^[+-]\d{2}$/.test(pay)) {
      seq.snr = pay; seq.stage = "R_REPORT"; transmitStage(`${p.call} ${me} R${fmtSnr(p.snr)}`, "R+RPT");
    } else if (/^R[+-]\d{2}$/.test(pay)) {
      seq.snr = pay.slice(1); seq.stage = "RR73"; transmitStage(`${p.call} ${me} RR73`, "RR73", 1);
      if (!seq.logged) logQsoToQlog(p.call, seq.snr, p.snr, seq.grid);
      seq.active = false;
    } else if (pay === "RR73" || pay === "73") {
      if (!seq.logged) logQsoToQlog(p.call, seq.snr, p.snr, seq.grid);
      transmitStage(`${p.call} ${me} 73`, "73", 1);
      seq.active = false; seq.stage = "DONE";
    }
  }

  window.onRackBusEvent = function (msg) {
    if (!msg || !msg.event) return;
    if (msg.event === "rig.state" && msg.data?.freq_hz) lastDialHz = Number(msg.data.freq_hz) || lastDialHz;
    else if (msg.event === "modem.tx_offset" && msg.data?.hz) seq.txHz = Number(msg.data.hz) || seq.txHz;
    else if (msg.event === "modem.decode" && msg.data) {
      const proto = msg.data.protocol || "FT8", txt = String(msg.data.text || "").trim();
      if (!txt) return;
      const me = myCall(), isMine = Boolean(me && txt.toUpperCase().includes(me) && !txt.includes("TX]"));
      const entry = { proto, text: txt, isMine };
      feed.push(entry); if (feed.length > 80) feed.shift();
      if (isMine) { replies.push(entry); if (replies.length > 30) replies.shift(); }
      if (proto === "FT8") {
        const mHdr = txt.match(/^\[[^|]+\|\s*([+-]?\d+)\s*dB\s*\|\s*(\d+)\s*Hz\]/i);
        const parsed = parseFt8(txt, msg.data.snr ?? (mHdr ? mHdr[1] : ""));
        if (parsed) {
          const prev = targets.get(parsed.call) || {};
          const audHz = Number(msg.data.hz || (mHdr ? mHdr[2] : 0)) || prev.audHz || 0; const merged = { ...prev, ...parsed, audHz, grid: !/^(RR73|73)$/.test(parsed.payload) ? parsed.payload : (prev.grid || ""), seenAt: Date.now() }; window.rackFt8Targets = targets;
          targets.set(parsed.call, merged);
          advanceSequencer(merged);
        }
      }
      notify();
    } else if (msg.event === "spot.rf" && msg.data?.call) {
      spots.set(msg.data.call, { ...msg.data, seenAt: Date.now() }); window.rackRfSpots = spots; notify();
    } else if (msg.event === "qlog.history" && Array.isArray(msg.data?.records)) {
      qsoLog = msg.data.records; notify();
    } else if (msg.event === "qlog.logged" && msg.data?.call) {
      if (Array.isArray(msg.data.records)) qsoLog = msg.data.records;
      seq.status = `✓ Logged ${msg.data.call}`; notify();
    }
  };

  function renderLogbook(box) {
    const grids = new Set(qsoLog.map((q) => (q.gridsquare || "").slice(0, 4)).filter(Boolean));
    const bands = new Set(qsoLog.map((q) => q.band).filter(Boolean));
    box.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;padding-bottom:4px;border-bottom:1px solid #1e293b;font-size:11px;">
      <span style="color:#38bdf8;"><strong>${qsoLog.length}</strong> QSOs • <strong>${grids.size}</strong> Grids • <strong>${bands.size}</strong> Bands</span>
      <button id="rpExportAdi" class="cockpit-btn" style="padding:2px 7px;font-size:10px;">⬇ Export .ADI</button>
    </div>`;
    const expBtn = box.querySelector("#rpExportAdi");
    if (expBtn) expBtn.onclick = () => {
      const adi = "<ADIF_VER:5>3.1.4 <PROGRAMID:11>WaveDeck-OS <EOH>\n" + qsoLog.map((q) =>
        Object.entries(q).map(([k, v]) => `<${k.toUpperCase()}:${String(v).length}>${v}`).join(" ") + " <EOR>"
      ).join("\n") + "\n";
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([adi], { type: "text/plain" }));
      a.download = `wavedeck_log_${new Date().toISOString().slice(0, 10)}.adi`;
      a.click();
    };
    if (!qsoLog.length) { box.innerHTML += `<div style="color:#64748b;padding:6px;">No contacts logged yet. Complete a QSO or click Log on any card.</div>`; return; }
    qsoLog.slice().reverse().slice(0, 40).forEach((q) => {
      const r = document.createElement("div");
      r.style.cssText = "display:flex;justify-content:space-between;padding:3px 4px;border-bottom:1px solid #0f172a;font-size:11px;";
      const dt = q.qso_date ? `${q.qso_date.slice(4,6)}/${q.qso_date.slice(6,8)} ${(q.time_on||"").slice(0,4)}Z` : "";
      r.innerHTML = `<span><strong style="color:#4ade80;">${q.call}</strong> <span style="color:#94a3b8;">${q.band||""} ${q.mode||""}</span></span><span style="color:#38bdf8;">${q.gridsquare||""}</span><span style="color:#cbd5e1;">${q.rst_sent||""}/${q.rst_rcvd||""}</span><span style="color:#64748b;">${dt}</span>`;
      box.appendChild(r);
    });
  }

  function renderTargetCards(box) {
    box.innerHTML = "";
    const now = Date.now();
    const list = [...targets.values()]
      .filter((t) => now - t.seenAt < 75000)
      .sort((a, b) => (b.isReplyToMe - a.isReplyToMe) || ((b.to === "CQ" ? 1 : 0) - (a.to === "CQ" ? 1 : 0)) || (b.seenAt - a.seenAt))
      .slice(0, 14);
    if (!list.length) {
      box.innerHTML = `<div style="color:#64748b;padding:4px;">Listening for FT8 CQs & replies...</div>`;
      return;
    }
    list.forEach((t) => {
      const card = document.createElement("div");
      const activeWork = seq.active && seq.call === t.call;
      card.style.cssText = `display:flex;justify-content:space-between;align-items:center;gap:6px;padding:4px 6px;margin-bottom:4px;border-radius:4px;border:1px solid ${t.isReplyToMe ? "#eab308" : activeWork ? "#22c55e" : "#1e293b"};background:${t.isReplyToMe ? "rgba(234,179,8,0.12)" : "#0b1220"};`;
      const curBand = hzToBand(lastDialHz);
      const isB4 = qsoLog.some((q) => q.call === t.call && (!q.band || q.band.toLowerCase() === curBand));
      const g4 = (t.grid || "").slice(0, 4);
      const isNewGrid = Boolean(g4 && /^[A-R]{2}[0-9]{2}$/.test(g4) && !qsoLog.some((q) => (q.gridsquare || "").startsWith(g4)));
      const b4Tag = isB4 ? `<span style="background:#334155;color:#cbd5e1;padding:0 4px;border-radius:3px;font-size:9px;">B4</span>` : "";
      const ngTag = isNewGrid ? `<span style="background:#7c3aed;color:#fff;font-weight:700;padding:0 4px;border-radius:3px;font-size:9px;">NEW GRID</span>` : "";
      const badge = (t.isReplyToMe ? `<span style="background:#eab308;color:#000;font-weight:700;padding:0 4px;border-radius:3px;font-size:9px;">REPLY</span>`
        : t.tag ? `<span style="background:#0284c7;color:#fff;font-weight:700;padding:0 4px;border-radius:3px;font-size:9px;">CQ ${t.tag}</span>`
        : t.to === "CQ" ? `<span style="background:#16a34a;color:#fff;font-weight:700;padding:0 4px;border-radius:3px;font-size:9px;">CQ</span>` : "") + b4Tag + ngTag;
      const info = document.createElement("div");
      info.style.cssText = "display:flex;align-items:center;gap:5px;flex-wrap:wrap;font-size:11px;";
      const hzTag = t.audHz ? `<span style="color:#64748b;font-size:10px;">${t.audHz}Hz</span>` : "";
      info.innerHTML = `<strong style="color:${t.isReplyToMe ? "#fde047" : "#38bdf8"};">${t.call}</strong>${badge}<span style="color:#94a3b8;">${t.grid || t.payload}</span><span style="color:#4ade80;">${t.snr ? t.snr + "dB" : ""}</span>${hzTag}`;
      const btns = document.createElement("div");
      btns.style.cssText = "display:flex;gap:4px;";
      const bWork = document.createElement("button");
      bWork.className = "cockpit-btn" + (activeWork ? " active" : "");
      bWork.style.cssText = "padding:1px 7px;font-size:10px;";
      bWork.textContent = activeWork ? seq.stage : "Work";
      bWork.onclick = (e) => { e.stopPropagation(); startWorkStation(t); };
      const bLog = document.createElement("button");
      bLog.className = "cockpit-btn";
      bLog.style.cssText = "padding:1px 6px;font-size:10px;";
      bLog.textContent = "Log";
      bLog.onclick = (e) => { e.stopPropagation(); logQsoToQlog(t.call, t.snr, "-10", t.grid); };
      btns.append(bWork, bLog);
      card.append(info, btns);
      box.appendChild(card);
    });
  }

  function renderLines(box, items, emptyMsg) {
    box.innerHTML = "";
    if (!items.length) { box.innerHTML = `<div style="color:#64748b;">${emptyMsg}</div>`; return; }
    items.forEach((it) => {
      const div = document.createElement("div");
      div.style.cssText = `padding:2px 4px;border-bottom:1px solid #0f172a;user-select:text;color:${it.isMine ? "#fde047" : "#4ade80"};font-weight:${it.isMine ? "700" : "400"};`;
      div.textContent = `[${it.proto}] ${it.text}`;
      box.appendChild(div);
    });
    box.scrollTop = box.scrollHeight;
  }

  function renderSpots(box, onQsy) {
    box.innerHTML = "";
    const now = Date.now();
    const active = [...spots.values()].filter((s) => now - s.seenAt < 90000).slice(-18).reverse();
    if (!active.length) { box.innerHTML = `<div style="color:#64748b;">Waiting for live spots...</div>`; return; }
    active.forEach((sp) => {
      const row = document.createElement("div");
      const mhz = sp.freq_hz ? (sp.freq_hz / 1e6).toFixed(5) : "";
      row.style.cssText = "display:flex;justify-content:space-between;padding:3px 5px;border-bottom:1px solid #1e293b;cursor:pointer;";
      row.innerHTML = `<strong style="color:#fbbf24;">${sp.call}</strong><span style="color:#94a3b8;">${sp.text || ""}</span><span style="color:#38bdf8;">${mhz}</span>`;
      row.onclick = (e) => { e.stopPropagation(); if (sp.freq_hz && onQsy) onQsy(sp.freq_hz); };
      box.appendChild(row);
    });
  }

  window.registerRackPluginWidgets = function (catalog, ctxApi) {
    const { setFrequency, sendBus, getWidgetOpt, setWidgetOpt } = ctxApi;
    busSend = sendBus;

    catalog.plugin_bay = {
      title: "Live Decoder & Spot Bay",
      desc: "FT8 Target Cards with 1-click Work/Log, Decoder feed, or RF Spot board",
      zone: "upper",
      group: "informative",
      create(container, zone = "upperStack", index = 0) {
        const optKey = `plugin_bay_${zone}_${index}`;
        const wrap = document.createElement("div");
        wrap.style.cssText = "width:100%;height:100%;min-height:178px;background:#05080f;border:1px solid #334155;border-radius:6px;padding:7px 9px;display:flex;flex-direction:column;gap:5px;box-sizing:border-box;font-family:ui-monospace,monospace;";
        const hdr = document.createElement("div");
        hdr.style.cssText = "display:flex;justify-content:space-between;align-items:center;font-size:10px;color:#94a3b8;";
        const title = document.createElement("strong");
        const sel = document.createElement("select");
        sel.style.cssText = "font-size:10px;padding:1px 4px;background:#0f172a;color:#f8fafc;border:1px solid #475569;border-radius:4px;";
        [["CARDS", "FT8 Target Cards"], ["ALL", "Feed: All Decodes"], ["FT8", "Feed: FT8 Raw"], ["JS8", "Feed: JS8Call"], ["CW", "Feed: CW"], ["SPOTS", "Feed: Live Spots"]].forEach(([v, t]) => {
          const o = document.createElement("option"); o.value = v; o.textContent = t; sel.appendChild(o);
        });
        sel.onclick = (e) => e.stopPropagation();
        sel.onchange = () => setWidgetOpt(optKey, "filter", sel.value);
        hdr.append(title, sel);
        const listBox = document.createElement("div");
        listBox.style.cssText = "flex:1;overflow-y:auto;font-size:11px;line-height:1.35;background:#020617;border:1px solid #1e293b;border-radius:4px;padding:4px 6px;";
        wrap.append(hdr, listBox);
        container.appendChild(wrap);
        const refresh = () => {
          if (!document.body.contains(wrap)) { listeners.delete(refresh); return; }
          const flt = getWidgetOpt(optKey, "filter", "CARDS");
          sel.value = flt;
          title.textContent = flt === "CARDS" ? `FT8 TARGETS • ${seq.status}` : flt === "SPOTS" ? "LIVE RF SPOTS (CLICK TO QSY)" : `DECODER FEED • ${flt}`;
          if (flt === "CARDS") renderTargetCards(listBox);
          else if (flt === "SPOTS") renderSpots(listBox, (hz) => setFrequency(hz));
          else renderLines(listBox, feed.filter((x) => flt === "ALL" || x.proto === flt).slice(-22), `Listening (${flt})...`);
        };
        listeners.add(refresh);
        return refresh;
      },
    };

    window.mountRackPluginDrawer = function (drawerEl) {
      if (!drawerEl || drawerEl.dataset.mounted) return;
      drawerEl.dataset.mounted = "1";
      drawerEl.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:7px;flex-wrap:wrap;gap:6px;">
        <div style="display:flex;gap:5px;align-items:center;flex-wrap:wrap;">
          <strong style="color:#fbbf24;">FT8 / DIGITAL</strong>
          <button data-flt="CARDS" class="cockpit-btn active" style="padding:3px 8px;">Target Cards</button>
          <button data-flt="ALL" class="cockpit-btn" style="padding:3px 8px;">All Text</button>
          <button data-flt="JS8" class="cockpit-btn" style="padding:3px 8px;">JS8</button>
          <button data-flt="CW" class="cockpit-btn" style="padding:3px 8px;">CW</button>
          <button data-flt="LOG" class="cockpit-btn" style="padding:3px 8px;">Logbook</button>
        </div>
        <div style="display:flex;gap:5px;align-items:center;flex-wrap:wrap;">
          <input id="rpMyCall" type="text" placeholder="My Call" maxlength="10" style="width:76px;background:#020617;color:#fde047;border:1px solid #475569;border-radius:4px;padding:3px 6px;font:11px ui-monospace,monospace;text-transform:uppercase;"/>
          <input id="rpMyGrid" type="text" placeholder="Grid" maxlength="4" style="width:48px;background:#020617;color:#38bdf8;border:1px solid #475569;border-radius:4px;padding:3px 6px;font:11px ui-monospace,monospace;text-transform:uppercase;"/>
          <button id="rpAutoSeq" class="cockpit-btn active" style="padding:3px 8px;">AutoSeq: ON</button>
          <button id="rpFt8On" class="cockpit-btn" style="padding:3px 8px;">FT8: ON</button>
          <button id="rpClear" class="cockpit-btn" style="padding:3px 8px;">Clear</button>
        </div>
      </div>
      <div style="display:grid;grid-template-columns:1.35fr 0.65fr;gap:8px;">
        <div id="rpLeft" style="height:225px;overflow-y:auto;background:#020617;border:1px solid #1e293b;border-radius:5px;padding:6px 8px;font-size:12px;"></div>
        <div style="display:flex;flex-direction:column;gap:6px;height:225px;">
          <div id="rpReplies" style="flex:1;overflow-y:auto;background:#080d14;border:1px solid #1e3a8a;border-radius:5px;padding:5px 7px;font-size:11.5px;"></div>
          <div id="rpSpots" style="flex:1;overflow-y:auto;background:#020617;border:1px solid #1e293b;border-radius:5px;padding:5px 7px;font-size:11.5px;"></div>
        </div>
      </div>
      <div style="display:flex;gap:6px;align-items:center;margin-top:7px;flex-wrap:wrap;">
        <span id="rpSeqStatus" style="font-size:11px;color:#4ade80;min-width:140px;">Idle</span>
        <button id="rpCq" class="cockpit-btn">CQ</button>
        <input id="rpTxIn" type="text" placeholder="Manual FT8 / JS8 TX message..." style="flex:1;min-width:160px;background:#020617;color:#f8fafc;border:1px solid #475569;border-radius:4px;padding:4px 8px;font:12px ui-monospace,monospace;user-select:text;"/>
        <label title="FT8 USB Audio Drive (adjust so FTdx10 ALC stays 0–2 bars)" style="display:flex;align-items:center;gap:4px;font-size:11px;color:#94a3b8;">Drive <input id="rpDrive" type="range" min="0.2" max="15" step="0.2" value="1.0" style="width:72px;"/><span id="rpDrvVal">1.0%</span></label>
        <button id="rpSend" class="cockpit-btn active">Send TX</button>
        <button id="rpAbort" class="cockpit-btn" style="border-color:#ef4444;color:#fca5a5;">Abort</button>
      </div>`;
      let curFlt = "CARDS";
      const leftBox = drawerEl.querySelector("#rpLeft"), repBox = drawerEl.querySelector("#rpReplies"), spotBox = drawerEl.querySelector("#rpSpots"), txIn = drawerEl.querySelector("#rpTxIn");
      const callIn = drawerEl.querySelector("#rpMyCall"), gridIn = drawerEl.querySelector("#rpMyGrid"), seqBtn = drawerEl.querySelector("#rpAutoSeq"), stEl = drawerEl.querySelector("#rpSeqStatus");
      callIn.value = myCall(); gridIn.value = localStorage.getItem("wavedeck_mygrid") || "";
      callIn.onchange = () => { localStorage.setItem("wavedeck_mycall", callIn.value.trim().toUpperCase()); notify(); };
      gridIn.onchange = () => { localStorage.setItem("wavedeck_mygrid", gridIn.value.trim().toUpperCase()); notify(); };
      seqBtn.onclick = () => { seq.auto = !seq.auto; seqBtn.classList.toggle("active", seq.auto); seqBtn.textContent = `AutoSeq: ${seq.auto ? "ON" : "OFF"}`; };
      drawerEl.querySelectorAll("[data-flt]").forEach((b) => {
        b.onclick = () => { curFlt = b.dataset.flt; drawerEl.querySelectorAll("[data-flt]").forEach((x) => x.classList.toggle("active", x === b)); sync(); };
      });
      drawerEl.querySelector("#rpFt8On").onclick = () => sendBus("PUBLISH", { event: "modem.wsjt_mode", data: { mode: "FT8" } });
      drawerEl.querySelector("#rpClear").onclick = () => { feed.length = 0; replies.length = 0; targets.clear(); sync(); };
      drawerEl.querySelector("#rpCq").onclick = () => { txIn.value = `CQ ${myCall() || "N0CALL"} ${myGrid()}`; };
      const doTx = () => {
        const txt = txIn.value.trim().toUpperCase();
        if (!txt) return;
        transmitStage(txt, "MANUAL");
        txIn.value = "";
      };
      const drvIn = drawerEl.querySelector("#rpDrive"), drvVal = drawerEl.querySelector("#rpDrvVal");
      if (drvIn && drvVal) {
        const initPct = +(txGain() * 100).toFixed(1);
        drvIn.value = String(initPct); drvVal.textContent = initPct.toFixed(1) + "%";
        drvIn.oninput = () => {
          const pct = Number(drvIn.value);
          drvVal.textContent = pct.toFixed(1) + "%";
          localStorage.setItem("wavedeck_ft8_gain", (pct / 100).toFixed(4));
        };
      }
      drawerEl.querySelector("#rpSend").onclick = doTx;
      txIn.onkeydown = (e) => { if (e.key === "Enter") doTx(); };
      drawerEl.querySelector("#rpAbort").onclick = () => { seq.active = false; seq.stage = "IDLE"; seq.status = "Aborted"; sendBus("PUBLISH", { event: "modem.tx_abort", data: {} }); notify(); };
      const sync = () => {
        stEl.textContent = seq.status;
        if (curFlt === "CARDS") renderTargetCards(leftBox);
        else if (curFlt === "LOG") renderLogbook(leftBox);
        else renderLines(leftBox, feed.filter((x) => curFlt === "ALL" || x.proto === curFlt).slice(-35), `Listening (${curFlt})...`);
        renderLines(repBox, replies.slice(-15), "[Replies to My Call]");
        renderSpots(spotBox, (hz) => setFrequency(hz));
      };
      listeners.add(sync);
      if (busSend) busSend("PUBLISH", { event: "qlog.fetch", data: {} });
      sync();
    };
  };
})();
