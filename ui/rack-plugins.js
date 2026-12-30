(function () {
  "use strict";

  const feed = [];
  const replies = [];
  const spots = new Map();
  const listeners = new Set();
  const notify = () => listeners.forEach((fn) => fn());

  window.onRackBusEvent = function (msg) {
    if (!msg || !msg.event) return;
    if (msg.event === "modem.decode" && msg.data) {
      const proto = msg.data.protocol || "FT8";
      const txt = String(msg.data.text || "").trim();
      if (!txt) return;
      const myCall = (localStorage.getItem("wavedeck_mycall") || "").toUpperCase();
      const isMine = Boolean(myCall && txt.toUpperCase().includes(myCall) && !txt.includes("TX]"));
      const entry = { proto, text: txt, isMine };
      feed.push(entry);
      if (feed.length > 80) feed.shift();
      if (isMine) { replies.push(entry); if (replies.length > 30) replies.shift(); }
      notify();
    } else if (msg.event === "spot.rf" && msg.data && msg.data.call) {
      spots.set(msg.data.call, { ...msg.data, seenAt: Date.now() });
      notify();
    }
  };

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

    catalog.plugin_bay = {
      title: "Live Decoder & Spot Bay",
      desc: "Snap-in FT8, JS8Call, CW decode feed or click-to-QSY RF Spot board",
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
        [["ALL", "Feed: All Decodes"], ["FT8", "Feed: FT8"], ["JS8", "Feed: JS8Call"], ["CW", "Feed: CW"], ["SPOTS", "Feed: Live Spots"]].forEach(([v, t]) => {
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
          const flt = getWidgetOpt(optKey, "filter", "ALL");
          sel.value = flt;
          title.textContent = flt === "SPOTS" ? "LIVE RF SPOTS (CLICK TO QSY)" : `DECODER FEED • ${flt}`;
          if (flt === "SPOTS") renderSpots(listBox, (hz) => setFrequency(hz));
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
          <strong style="color:#fbbf24;">DIGITAL DECODERS & SPOTS</strong>
          <button data-flt="ALL" class="cockpit-btn active" style="padding:3px 9px;">All</button>
          <button data-flt="FT8" class="cockpit-btn" style="padding:3px 9px;">FT8</button>
          <button data-flt="JS8" class="cockpit-btn" style="padding:3px 9px;">JS8</button>
          <button data-flt="CW" class="cockpit-btn" style="padding:3px 9px;">CW</button>
        </div>
        <div style="display:flex;gap:6px;align-items:center;">
          <button id="rpFt8On" class="cockpit-btn">FT8: ON</button>
          <button id="rpJs8Launch" class="cockpit-btn">Launch JS8Call</button>
          <button id="rpClear" class="cockpit-btn">Clear</button>
        </div>
      </div>
      <div style="display:grid;grid-template-columns:1.35fr 0.65fr;gap:8px;">
        <div id="rpLeft" style="height:230px;overflow-y:auto;background:#020617;border:1px solid #1e293b;border-radius:5px;padding:6px 8px;font-size:12.5px;line-height:1.4;"></div>
        <div style="display:flex;flex-direction:column;gap:6px;height:230px;">
          <div id="rpReplies" style="flex:1;overflow-y:auto;background:#080d14;border:1px solid #1e3a8a;border-radius:5px;padding:5px 7px;font-size:12px;"></div>
          <div id="rpSpots" style="flex:1;overflow-y:auto;background:#020617;border:1px solid #1e293b;border-radius:5px;padding:5px 7px;font-size:11.5px;"></div>
        </div>
      </div>
      <div style="display:flex;gap:6px;align-items:center;margin-top:7px;flex-wrap:wrap;">
        <strong style="color:#f87171;">TX:</strong>
        <button id="rpCq" class="cockpit-btn">CQ</button>
        <input id="rpTxIn" type="text" placeholder="Type FT8 / JS8 message & press Enter..." style="flex:1;min-width:180px;background:#020617;color:#f8fafc;border:1px solid #475569;border-radius:4px;padding:5px 8px;font:12px ui-monospace,monospace;user-select:text;"/>
        <button id="rpSend" class="cockpit-btn active">Send TX</button>
        <button id="rpAbort" class="cockpit-btn" style="border-color:#ef4444;color:#fca5a5;">Abort</button>
      </div>`;
      let curFlt = "ALL";
      const leftBox = drawerEl.querySelector("#rpLeft"), repBox = drawerEl.querySelector("#rpReplies"), spotBox = drawerEl.querySelector("#rpSpots"), txIn = drawerEl.querySelector("#rpTxIn");
      drawerEl.querySelectorAll("[data-flt]").forEach((b) => {
        b.onclick = () => {
          curFlt = b.dataset.flt;
          drawerEl.querySelectorAll("[data-flt]").forEach((x) => x.classList.toggle("active", x === b));
          sync();
        };
      });
      drawerEl.querySelector("#rpFt8On").onclick = () => sendBus("PUBLISH", { event: "modem.wsjt_mode", data: { mode: "FT8" } });
      drawerEl.querySelector("#rpJs8Launch").onclick = () => sendBus("PUBLISH", { event: "js8.launch", data: {} });
      drawerEl.querySelector("#rpClear").onclick = () => { feed.length = 0; replies.length = 0; sync(); };
      drawerEl.querySelector("#rpCq").onclick = () => {
        const call = (localStorage.getItem("wavedeck_mycall") || "N0CALL").toUpperCase();
        const grid = (localStorage.getItem("wavedeck_mygrid") || "FN31").toUpperCase();
        txIn.value = `CQ ${call} ${grid}`;
      };
      const doTx = () => {
        const txt = txIn.value.trim().toUpperCase();
        if (!txt) return;
        sendBus("PUBLISH", { event: "modem.tx", data: { mode: "FT8", text: txt, hz: 1500, repeat: 3, gain: 0.5 } });
        txIn.value = "";
      };
      drawerEl.querySelector("#rpSend").onclick = doTx;
      txIn.onkeydown = (e) => { if (e.key === "Enter") doTx(); };
      drawerEl.querySelector("#rpAbort").onclick = () => sendBus("PUBLISH", { event: "modem.tx_abort", data: {} });
      const sync = () => {
        renderLines(leftBox, feed.filter((x) => curFlt === "ALL" || x.proto === curFlt).slice(-35), `Listening on WebSocket bus (${curFlt})...`);
        renderLines(repBox, replies.slice(-15), "[Replies to My Call]");
        renderSpots(spotBox, (hz) => setFrequency(hz));
      };
      listeners.add(sync);
      sync();
    };
  };
})();
