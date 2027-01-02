(function () {
  "use strict";

  const LED_PALETTES = {
    amber: { on: "#ffb020", off: "#2b1d07", glow: "rgba(255, 176, 32, 0.65)", bg: "#120c05" },
    red:   { on: "#ff3b30", off: "#2a0908", glow: "rgba(255, 59, 48, 0.65)",  bg: "#120505" },
    green: { on: "#22ff66", off: "#082912", glow: "rgba(34, 255, 102, 0.6)",  bg: "#051209" },
    blue:  { on: "#38bdf8", off: "#0a2233", glow: "rgba(56, 189, 248, 0.65)", bg: "#06101a" },
  };

  const METRIC_META = {
    s_meter: {
      label: "S-METER",
      getNorm: (s) => Math.max(0, Math.min(1, (s.meters?.s_meter || 0) / 255)),
      format: (s) => {
        const raw = s.meters?.s_meter || 0;
        if (raw <= 135) return `S${Math.max(1, Math.min(9, Math.round((raw / 135) * 9)))}`;
        return `S9+${Math.min(60, Math.round(((raw - 135) / 120) * 60))}dB`;
      },
    },
    power: {
      label: "RF PWR",
      getNorm: (s) => Math.max(0, Math.min(1, (s.meters?.power || 0) / 255)),
      format: (s) => `${Math.round(((s.meters?.power || 0) / 255) * 100)} W`,
    },
    swr: {
      label: "SWR",
      getNorm: (s) => Math.max(0, Math.min(1, (s.meters?.swr || 0) / 255)),
      format: (s) => `${(1.0 + ((s.meters?.swr || 0) / 255) * 3.0).toFixed(1)} : 1`,
    },
    alc: {
      label: "ALC",
      getNorm: (s) => Math.max(0, Math.min(1, (s.meters?.alc || 0) / 255)),
      format: (s) => `${Math.round(((s.meters?.alc || 0) / 255) * 100)}%`,
    },
  };

  window.registerExtraRackWidgets = function (catalog, ctxApi) {
    const { state, setFrequency, setMode, rigAction, setupHiDpiCanvas, drawVintageKnob, bindRotaryInteraction, getWidgetOpt, setWidgetOpt } = ctxApi;

    catalog.vfo_7segment = {
      title: "7-Segment LED VFO",
      desc: "Amber, Red, Green, or Blue LED VFO with digit wheel stepping & double-click entry",
      zone: "upper",
      create(container) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "width:100%;height:100%;min-height:84px;border-radius:6px;border:1px solid #334155;padding:7px 12px;display:flex;flex-direction:column;justify-content:space-between;box-sizing:border-box;";
        const topRow = document.createElement("div");
        topRow.style.cssText = "display:flex;justify-content:space-between;align-items:center;font-size:10px;letter-spacing:0.6px;";
        const lbl = document.createElement("span");
        lbl.style.fontWeight = "700";
        lbl.textContent = "VFO-A • 7-SEG LED";

        const colorSel = document.createElement("select");
        colorSel.style.cssText = "font-size:10px;padding:1px 4px;background:#0f172a;color:#f8fafc;border:1px solid #475569;border-radius:4px;";
        [["amber", "LED: Amber"], ["red", "LED: Red"], ["green", "LED: Green"], ["blue", "LED: Ice Blue"]].forEach(([v, t]) => {
          const o = document.createElement("option");
          o.value = v; o.textContent = t; colorSel.appendChild(o);
        });
        colorSel.onclick = (e) => e.stopPropagation();
        colorSel.onchange = () => setWidgetOpt("vfo_7segment", "color", colorSel.value);
        topRow.append(lbl, colorSel);

        const digitsRow = document.createElement("div");
        digitsRow.style.cssText = "display:flex;align-items:baseline;justify-content:center;gap:2px;font-family:'Courier New',ui-monospace,monospace;font-size:33px;font-weight:800;letter-spacing:2px;cursor:ns-resize;";
        digitsRow.ondblclick = (e) => {
          if (state.editMode) return;
          e.stopPropagation();
          const mhz = parseFloat(prompt("Enter VFO-A Frequency in MHz:", (state.freqHz / 1e6).toFixed(6)) || "");
          if (!Number.isNaN(mhz) && mhz > 0.1 && mhz < 60) setFrequency(mhz * 1e6);
        };
        wrap.append(topRow, digitsRow);
        container.appendChild(wrap);

        const mults = new Array(10000000, 1000000, 100000, 10000, 1000, 100, 10, 1);
        return () => {
          const colorKey = getWidgetOpt("vfo_7segment", "color", "blue");
          const pal = LED_PALETTES[colorKey] || LED_PALETTES.blue;
          colorSel.style.display = state.editMode ? "inline-block" : "none";
          colorSel.value = colorKey;
          wrap.style.background = pal.bg;
          wrap.style.borderColor = pal.off;
          lbl.style.color = pal.on;

          const padded = String(Math.round(state.freqHz)).padStart(8, "0");
          digitsRow.innerHTML = "";
          padded.split("").forEach((ch, idx) => {
            if (idx === 2 || idx === 5) {
              const dot = document.createElement("span");
              dot.textContent = ".";
              dot.style.cssText = `color:${pal.on};text-shadow:0 0 8px ${pal.glow};`;
              digitsRow.appendChild(dot);
            }
            const span = document.createElement("span");
            span.textContent = ch;
            span.style.cssText = `color:${pal.on};text-shadow:0 0 10px ${pal.glow};padding:0 2px;`;
            span.onwheel = (ev) => {
              if (state.editMode) return;
              ev.preventDefault(); ev.stopPropagation();
              setFrequency(state.freqHz + (ev.deltaY < 0 ? 1 : -1) * mults[idx]);
            };
            digitsRow.appendChild(span);
          });
        };
      },
    };

    catalog.meter_cluster = {
      title: "Multi-Channel Telemetry (1–4)",
      desc: "1 to 4 channels (S-Meter, Power, SWR, ALC) as Digital Data Lines or LED Bargraphs",
      zone: "upper",
      create(container) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "width:100%;height:100%;min-height:94px;background:#0b111c;border:1px solid #334155;border-radius:6px;padding:7px 10px;display:flex;flex-direction:column;justify-content:space-between;box-sizing:border-box;";
        const hdr = document.createElement("div");
        hdr.style.cssText = "display:flex;justify-content:space-between;align-items:center;font-size:10px;color:#94a3b8;";
        hdr.innerHTML = `<span style="font-weight:700;">TELEMETRY</span>`;

        const ctrls = document.createElement("div");
        ctrls.style.cssText = "display:flex;gap:4px;";
        ctrls.onclick = (e) => e.stopPropagation();

        const styleSel = document.createElement("select");
        styleSel.style.cssText = "font-size:10px;padding:1px 4px;background:#0f172a;color:#f8fafc;border:1px solid #475569;border-radius:4px;";
        [["analog_arc", "Analog Arc"], ["led_bar", "LED Bars"], ["digital_lines", "Data Lines"]].forEach(([v, t]) => {
          const o = document.createElement("option"); o.value = v; o.textContent = t; styleSel.appendChild(o);
        });

        const countSel = document.createElement("select");
        countSel.style.cssText = "font-size:10px;padding:1px 4px;background:#0f172a;color:#f8fafc;border:1px solid #475569;border-radius:4px;";
        [1, 2, 3, 4].forEach((n) => {
          const o = document.createElement("option"); o.value = String(n); o.textContent = `${n} Ch`; countSel.appendChild(o);
        });

        styleSel.onchange = () => setWidgetOpt("meter_cluster", "style", styleSel.value);
        countSel.onchange = () => {
          const n = Number(countSel.value);
          const cur = getWidgetOpt("meter_cluster", "metrics", ["s_meter", "power", "swr", "alc"]);
          const pool = ["s_meter", "power", "swr", "alc"];
          const next = [...cur.slice(0, n)];
          while (next.length < n) next.push(pool[next.length % pool.length]);
          setWidgetOpt("meter_cluster", "metrics", next);
        };
        ctrls.append(styleSel, countSel);
        hdr.appendChild(ctrls);

        const chPickers = document.createElement("div");
        chPickers.style.cssText = "display:none;gap:4px;flex-wrap:wrap;margin-top:2px;";
        chPickers.onclick = (e) => e.stopPropagation();
        const chSelects = [0, 1, 2, 3].map((idx) => {
          const s = document.createElement("select");
          s.style.cssText = "font-size:10px;padding:1px 4px;background:#0f172a;color:#fbbf24;border:1px solid #475569;border-radius:4px;";
          [["s_meter", `Ch${idx + 1}: S-METER`], ["power", `Ch${idx + 1}: RF PWR`], ["swr", `Ch${idx + 1}: SWR`], ["alc", `Ch${idx + 1}: ALC`]].forEach(([v, t]) => {
            const o = document.createElement("option"); o.value = v; o.textContent = t; s.appendChild(o);
          });
          s.onclick = (e) => e.stopPropagation();
          s.onchange = (e) => {
            e.stopPropagation();
            const cur = getWidgetOpt("meter_cluster", "metrics", ["s_meter", "power", "swr", "alc"]);
            setWidgetOpt("meter_cluster", "metrics", cur.map((k, i) => (i === idx ? s.value : k)));
          };
          chPickers.appendChild(s);
          return s;
        });

        const body = document.createElement("div");
        body.style.cssText = "display:grid;gap:5px;margin-top:4px;";
        wrap.append(hdr, chPickers, body);
        container.appendChild(wrap);

        const drawArcGauge = (cvs, key, norm, valTxt) => {
          const dpr = window.devicePixelRatio || 1;
          const W = Math.max(140, cvs.clientWidth || 220), H = Math.max(76, cvs.clientHeight || 88);
          cvs.width = Math.round(W * dpr); cvs.height = Math.round(H * dpr);
          const ctx = cvs.getContext("2d"); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
          ctx.fillStyle = "#060b14"; ctx.fillRect(0, 0, W, H);
          const cx = W / 2, cy = H * 0.94, r = Math.min(W * 0.42, H * 0.74);
          const a0 = Math.PI * 1.18, a1 = Math.PI * 1.82;
          ctx.lineWidth = 5; ctx.lineCap = "round";
          ctx.strokeStyle = "#1e293b"; ctx.beginPath(); ctx.arc(cx, cy, r, a0, a1); ctx.stroke();
          ctx.strokeStyle = norm > 0.8 ? "#ef4444" : "#38bdf8";
          ctx.beginPath(); ctx.arc(cx, cy, r, a0, a0 + (a1 - a0) * norm); ctx.stroke();
          const ang = a0 + (a1 - a0) * norm;
          ctx.strokeStyle = "#fbbf24"; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + Math.cos(ang) * (r + 4), cy + Math.sin(ang) * (r + 4)); ctx.stroke();
          ctx.fillStyle = "#cbd5e1"; ctx.font = "bold 11px monospace"; ctx.textAlign = "left";
          ctx.fillText((METRIC_META[key]?.label || key).toUpperCase(), 6, 12);
          ctx.fillStyle = "#f8fafc"; ctx.textAlign = "right"; ctx.fillText(valTxt, W - 6, 12);
        };

        return () => {
          const style = getWidgetOpt("meter_cluster", "style", "analog_arc");
          const metrics = getWidgetOpt("meter_cluster", "metrics", ["s_meter", "power", "swr", "alc"]);
          ctrls.style.display = state.editMode ? "flex" : "none";
          chPickers.style.display = state.editMode ? "flex" : "none";
          chSelects.forEach((s, idx) => {
            s.style.display = idx < metrics.length ? "inline-block" : "none";
            if (idx < metrics.length) s.value = metrics[idx];
          });
          styleSel.value = style;
          countSel.value = String(metrics.length);
          body.style.gridTemplateColumns = metrics.length >= 2 ? "1fr 1fr" : "1fr";
          body.style.flex = "1";
          body.innerHTML = "";
          const order = ["s_meter", "power", "swr", "alc"];
          const cycleMetric = (idx, curKey) => {
            const nextKey = order[(order.indexOf(curKey) + 1) % order.length];
            const updated = metrics.map((k, i) => (i === idx ? nextKey : k));
            setWidgetOpt("meter_cluster", "metrics", updated);
          };

          if (style === "analog_arc") {
            metrics.forEach((key, idx) => {
              const meta = METRIC_META[key] || METRIC_META.s_meter;
              const cvs = document.createElement("canvas");
              cvs.style.cssText = "width:100%;height:100%;min-height:66px;border:1px solid #1e293b;border-radius:4px;display:block;";
              if (state.editMode) {
                cvs.title = "Click to cycle channel (S-METER / RF PWR / SWR / ALC)";
                cvs.onclick = (e) => { e.stopPropagation(); cycleMetric(idx, key); };
              }
              body.appendChild(cvs);
              requestAnimationFrame(() => drawArcGauge(cvs, key, meta.getNorm(state), meta.format(state)));
            });
            return;
          }
          metrics.forEach((key, idx) => {
            const meta = METRIC_META[key] || METRIC_META.s_meter;
            const pct = Math.round(meta.getNorm(state) * 100);
            const row = document.createElement("div");
            row.style.cssText = "background:#111827;border:1px solid #1e293b;border-radius:4px;padding:4px 7px;";
            if (state.editMode) {
              row.title = "Click to cycle channel (S-METER / RF PWR / SWR / ALC)";
              row.onclick = (e) => { e.stopPropagation(); cycleMetric(idx, key); };
            }
            row.innerHTML = `<div style="display:flex;justify-content:space-between;font:11px monospace;"><span style="color:#94a3b8;font-weight:700;">${meta.label}</span><span style="color:#38bdf8;font-weight:800;">${meta.format(state)}</span></div>`;
            if (style === "led_bar") {
              const barColor = pct > 80 ? "#ef4444" : pct > 55 ? "#f59e0b" : "#22c55e";
              row.innerHTML += `<div style="height:5px;background:#020617;border-radius:3px;margin-top:3px;overflow:hidden;"><div style="height:100%;width:${pct}%;background:${barColor};"></div></div>`;
            }
            body.appendChild(row);
          });
        };
      },
    };

    catalog.band_mode_pad = {
      title: "Band & Mode Pushbutton Pad",
      desc: "Direct HF Band (80m–10m) and Mode (LSB, USB, CW-U, DATA-U) quick-select keys",
      zone: "upper",
      create(container) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "width:100%;height:100%;min-height:178px;background:#0b111c;border:1px solid #334155;border-radius:6px;padding:10px;display:flex;flex-direction:column;justify-content:space-between;gap:8px;box-sizing:border-box;";
        const bands = [["80M", 3573000], ["40M", 7074000], ["30M", 10136000], ["20M", 14074000], ["17M", 18100000], ["15M", 21074000], ["12M", 24915000], ["10M", 28074000]];
        const modes = ["LSB", "USB", "CW-U", "DATA-U", "AM", "FM"];

        const bandGrid = document.createElement("div");
        bandGrid.style.cssText = "display:grid;grid-template-columns:repeat(4,1fr);gap:6px;";
        bands.forEach(([lbl, hz]) => {
          const b = document.createElement("button");
          b.type = "button"; b.className = "cockpit-btn";
          b.style.cssText = "justify-content:center;padding:8px 4px;font-size:12px;";
          b.textContent = lbl;
          b.onclick = (e) => { if (!state.editMode) { e.stopPropagation(); setFrequency(hz); } };
          bandGrid.appendChild(b);
        });

        const modeRow = document.createElement("div");
        modeRow.style.cssText = "display:grid;grid-template-columns:repeat(6,1fr);gap:5px;";
        modes.forEach((m) => {
          const b = document.createElement("button");
          b.type = "button"; b.className = "cockpit-btn";
          b.style.cssText = "justify-content:center;padding:6px 2px;font-size:11px;";
          b.textContent = m; b.dataset.mode = m;
          b.onclick = (e) => { if (!state.editMode) { e.stopPropagation(); setMode(m); } };
          modeRow.appendChild(b);
        });

        wrap.append(bandGrid, modeRow);
        container.appendChild(wrap);
        return () => modeRow.querySelectorAll("button").forEach((b) => b.classList.toggle("active", b.dataset.mode === state.mode));
      },
    };

    catalog.dual_knob = {
      title: "RF / AF Gain Control",
      desc: "RF Gain & AF Volume (0–100% scaled to 0–255 CAT) as Sliders or Dual Knob",
      zone: "apron",
      create(container) {
        if (state.rfGain === undefined) state.rfGain = 85;
        if (state.afGain === undefined) state.afGain = 45;
        const wrap = document.createElement("div");
        wrap.style.cssText = "width:118px;height:98px;display:flex;flex-direction:column;align-items:center;justify-content:space-between;padding:4px 4px;box-sizing:border-box;";
        const modeSel = document.createElement("select");
        modeSel.style.cssText = "font-size:9px;padding:0 2px;background:#0f172a;color:#f8fafc;border:1px solid #475569;border-radius:3px;";
        [["slider", "Sliders"], ["knob", "Knob"]].forEach(([v, t]) => {
          const o = document.createElement("option"); o.value = v; o.textContent = t; modeSel.appendChild(o);
        });
        modeSel.onclick = (e) => e.stopPropagation();
        modeSel.onchange = () => setWidgetOpt("dual_knob", "controlStyle", modeSel.value);

        let emitTimer = null;
        const queueEmit = () => {
          clearTimeout(emitTimer);
          emitTimer = setTimeout(() => {
            rigAction("set_rf_gain", { val: Math.round((state.rfGain / 100) * 255) });
            rigAction("set_af_gain", { val: Math.round((state.afGain / 100) * 255) });
          }, 70);
        };

        const sWrap = document.createElement("div");
        sWrap.style.cssText = "display:none;flex-direction:column;gap:5px;width:100%;margin:auto 0;font:bold 9px monospace;";
        const mkRow = (lbl, color, getV, setV) => {
          const row = document.createElement("div");
          row.style.cssText = "display:flex;flex-direction:column;gap:1px;";
          const top = document.createElement("div");
          top.style.cssText = `display:flex;justify-content:space-between;color:${color};`;
          const valEl = document.createElement("span");
          top.innerHTML = `<span>${lbl}</span>`; top.appendChild(valEl);
          const rng = document.createElement("input");
          rng.type = "range"; rng.min = "0"; rng.max = "100"; rng.step = "1";
          rng.style.cssText = `width:100%;accent-color:${color};cursor:pointer;margin:0;`;
          rng.onpointerdown = (e) => e.stopPropagation();
          rng.oninput = () => { setV(Number(rng.value)); valEl.textContent = getV() + "%"; queueEmit(); };
          row.append(top, rng);
          return { row, rng, valEl };
        };
        const afR = mkRow("AF VOL", "#38bdf8", () => state.afGain, (v) => { state.afGain = v; });
        const rfR = mkRow("RF GAIN", "#4ade80", () => state.rfGain, (v) => { state.rfGain = v; });
        sWrap.append(afR.row, rfR.row);

        const canvas = document.createElement("canvas");
        let activeRing = "af";
        canvas.addEventListener("pointerdown", (e) => {
          const r = canvas.getBoundingClientRect();
          activeRing = Math.hypot(e.clientX - (r.left + r.width / 2), e.clientY - (r.top + r.height * 0.52)) > 17 ? "rf" : "af";
        });
        bindRotaryInteraction(canvas, {
          onStep(dir) {
            if (activeRing === "rf") state.rfGain = Math.max(0, Math.min(100, state.rfGain + dir * 4));
            else state.afGain = Math.max(0, Math.min(100, state.afGain + dir * 4));
            queueEmit(); ctxApi.renderAll();
          },
          onDragDelta(dy) {
            const d = Math.round(-dy * 1.1);
            if (!d) return;
            if (activeRing === "rf") state.rfGain = Math.max(0, Math.min(100, state.rfGain + d));
            else state.afGain = Math.max(0, Math.min(100, state.afGain + d));
            queueEmit(); ctxApi.renderAll();
          },
        });

        wrap.append(modeSel, sWrap, canvas);
        container.appendChild(wrap);
        return () => {
          const st = getWidgetOpt("dual_knob", "controlStyle", "slider");
          modeSel.value = st;
          sWrap.style.display = st === "slider" ? "flex" : "none";
          canvas.style.display = st === "knob" ? "block" : "none";
          if (st === "slider") {
            afR.rng.value = String(state.afGain); afR.valEl.textContent = state.afGain + "%";
            rfR.rng.value = String(state.rfGain); rfR.valEl.textContent = state.rfGain + "%";
            return;
          }
          const w = 118, h = 104;
          const ctx = setupHiDpiCanvas(canvas, w, h);
          const cx = w / 2, cy = 66;
          ctx.fillStyle = "#f8fafc"; ctx.font = "bold 11px sans-serif"; ctx.textAlign = "center";
          ctx.fillText("RF / AF GAIN", cx, 12);
          ctx.fillStyle = "#090d16"; ctx.beginPath(); ctx.roundRect(cx - 52, 17, 104, 18, 4); ctx.fill();
          ctx.strokeStyle = "#334155"; ctx.lineWidth = 1; ctx.stroke();
          ctx.fillStyle = "#fbbf24"; ctx.font = "bold 10px monospace";
          ctx.fillText(`RF ${state.rfGain}% · AF ${state.afGain}%`, cx, 29);
          drawVintageKnob(ctx, cx, cy, 26, -135 + (state.rfGain / 100) * 270, true);
          drawVintageKnob(ctx, cx, cy, 15, -135 + (state.afGain / 100) * 270, true);
        };
      },
    };

    catalog.rf_power = {
      title: "RF Power Control",
      desc: "Transmit RF Power (5W–100W) as Rotary Knob or Calibrated Slider",
      zone: "apron",
      create(container) {
        if (state.rfPower === undefined) state.rfPower = 50;
        const wrap = document.createElement("div");
        wrap.style.cssText = "width:116px;height:114px;display:flex;flex-direction:column;align-items:center;justify-content:space-between;padding:4px 2px;box-sizing:border-box;";

        const modeSel = document.createElement("select");
        modeSel.style.cssText = "font-size:9px;padding:0 2px;background:#0f172a;color:#f8fafc;border:1px solid #475569;border-radius:3px;";
        [["knob", "Knob"], ["slider", "Slider"]].forEach(([v, t]) => {
          const o = document.createElement("option"); o.value = v; o.textContent = t; modeSel.appendChild(o);
        });
        modeSel.onclick = (e) => e.stopPropagation();
        modeSel.onchange = () => setWidgetOpt("rf_power", "controlStyle", modeSel.value);

        const canvas = document.createElement("canvas");
        const sWrap = document.createElement("div");
        sWrap.style.cssText = "display:none;flex-direction:column;align-items:center;gap:4px;width:100%;margin:auto 0;";
        const sLbl = document.createElement("div");
        sLbl.style.cssText = "font:bold 11px monospace;color:#38bdf8;";
        const slider = document.createElement("input");
        slider.type = "range"; slider.min = "5"; slider.max = "100"; slider.step = "1"; slider.style.width = "82px";

        let pwrTimer = null;
        const setPower = (w) => {
          state.rfPower = Math.max(5, Math.min(100, Math.round(w)));
          clearTimeout(pwrTimer);
          pwrTimer = setTimeout(() => rigAction("set_rf_power", { watts: state.rfPower }), 90);
          ctxApi.renderAll();
        };
        slider.oninput = (e) => { e.stopPropagation(); setPower(Number(slider.value)); };
        sWrap.append(sLbl, slider);
        wrap.append(modeSel, canvas, sWrap);
        container.appendChild(wrap);

        bindRotaryInteraction(canvas, {
          onStep(dir) { setPower(state.rfPower + dir * 5); },
          onDragDelta(dy) { const d = Math.round(-dy * 0.6); if (d) setPower(state.rfPower + d); },
        });

        return () => {
          const st = getWidgetOpt("rf_power", "controlStyle", "knob");
          modeSel.style.display = state.editMode ? "block" : "none";
          modeSel.value = st;
          if (st === "slider") {
            canvas.style.display = "none"; sWrap.style.display = "flex";
            sLbl.textContent = `PWR: ${state.rfPower}W`; slider.value = String(state.rfPower);
            return;
          }
          sWrap.style.display = "none"; canvas.style.display = "block";
          const w = 112, h = state.editMode ? 92 : 110;
          const ctx = setupHiDpiCanvas(canvas, w, h);
          const cx = w / 2, cy = state.editMode ? 60 : 70;
          ctx.fillStyle = "#f8fafc"; ctx.font = "bold 11px sans-serif"; ctx.textAlign = "center";
          ctx.fillText("RF POWER", cx, 12);
          ctx.fillStyle = "#090d16"; ctx.beginPath(); ctx.roundRect(cx - 34, 17, 68, 19, 4); ctx.fill();
          ctx.strokeStyle = "#fbbf24"; ctx.lineWidth = 1; ctx.stroke();
          ctx.fillStyle = "#fbbf24"; ctx.font = "bold 12px monospace";
          ctx.fillText(`${state.rfPower} W`, cx, 30.5);
          drawVintageKnob(ctx, cx, cy, 25, -135 + ((state.rfPower - 5) / 95) * 270, true);
        };
      },
    };

    catalog.step_keys = {
      title: "Modern Tuning Step Keys",
      desc: "Illuminated pushbuttons for 10 Hz, 100 Hz, 1 kHz, and 5 kHz tuning steps",
      zone: "apron",
      group: "commands",
      create(container) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "display:grid;grid-template-columns:repeat(2,1fr);gap:5px;padding:6px;background:#0b111c;border:1px solid #334155;border-radius:6px;width:132px;height:98px;align-items:center;box-sizing:border-box;";
        const steps = [["10 Hz", 10], ["100 Hz", 100], ["1 kHz", 1000], ["5 kHz", 5000]];
        const els = steps.map(([lbl, hz]) => {
          const b = document.createElement("button");
          b.type = "button"; b.className = "cockpit-btn";
          b.style.cssText = "justify-content:center;padding:6px 4px;font-size:10px;font-weight:700;";
          b.textContent = lbl;
          b.onclick = (e) => { if (!state.editMode) { e.stopPropagation(); state.stepHz = hz; ctxApi.renderAll(); } };
          wrap.appendChild(b);
          return { b, hz };
        });
        container.appendChild(wrap);
        return () => els.forEach(({ b, hz }) => b.classList.toggle("active", state.stepHz === hz));
      },
    };

    catalog.modern_dsp_keys = {
      title: "Modern DSP & ATU Keys",
      desc: "Illuminated modern pushbuttons for NB, DNR, ATU Tune, A↔B, and A=B",
      zone: "apron",
      create(container) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "display:grid;grid-template-columns:repeat(3,1fr);gap:5px;padding:6px;background:#0b111c;border:1px solid #334155;border-radius:6px;height:98px;align-items:center;box-sizing:border-box;";
        const btns = [
          ["NB", () => !!state.nb, () => { state.nb = !state.nb; rigAction("set_nb", { val: state.nb ? 1 : 0 }); ctxApi.renderAll(); }],
          ["DNR", () => !!state.nr, () => { state.nr = !state.nr; rigAction("set_nr", { val: state.nr ? 1 : 0 }); ctxApi.renderAll(); }],
          ["ATU", () => !!state.atuActive, () => { state.atuActive = true; rigAction("atu_tune"); ctxApi.renderAll(); setTimeout(() => { state.atuActive = false; ctxApi.renderAll(); }, 1800); }],
          ["A↔B", () => false, () => rigAction("vfo_swap")],
          ["A=B", () => false, () => rigAction("vfo_a_to_b")],
        ];
        const els = btns.map(([lbl, isOn, fn]) => {
          const b = document.createElement("button");
          b.type = "button"; b.className = "cockpit-btn";
          b.style.cssText = "justify-content:center;padding:6px 4px;font-size:10px;font-weight:700;";
          b.textContent = lbl;
          b.onclick = (e) => { if (!state.editMode) { e.stopPropagation(); fn(); } };
          wrap.appendChild(b);
          return { b, isOn };
        });
        container.appendChild(wrap);
        return () => els.forEach(({ b, isOn }) => b.classList.toggle("active", isOn()));
      },
    };

    function makeBlankSlot(zone, minH, minW) {
      return {
        title: "Open / Blank Bay",
        desc: "Empty rack filler plate — click in Edit mode to snap in any module",
        zone,
        create(container) {
          const box = document.createElement("div");
          box.style.cssText = `width:100%;min-width:${minW}px;height:100%;min-height:${minH}px;background:rgba(15,23,42,0.55);border:1px dashed #475569;border-radius:6px;display:flex;align-items:center;justify-content:center;color:#94a3b8;font:600 11px sans-serif;letter-spacing:0.6px;box-sizing:border-box;`;
          box.textContent = "+ OPEN RACK BAY";
          container.appendChild(box);
          return () => { box.textContent = state.editMode ? "+ CLICK TO CHOOSE MODULE" : "BLANK RACK PANEL"; };
        },
      };
    }
    catalog.blank_upper = makeBlankSlot("upper", 88, 220);
    catalog.blank_apron = makeBlankSlot("apron", 98, 92);

    catalog.rig_status_panel = {
      title: "Rig & Audio Status Monitor",
      desc: "Informative readout for Rig link, RX/TX beacon, USB Audio, rigctld :4532, and live level bar",
      zone: "upper",
      group: "informative",
      create(container) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "width:100%;height:100%;min-height:178px;background:#0b111c;border:1px solid #334155;border-radius:6px;padding:12px 14px;display:flex;flex-direction:column;justify-content:space-between;box-sizing:border-box;font-family:ui-monospace,monospace;";

        const top = document.createElement("div");
        top.style.cssText = "display:flex;justify-content:space-between;align-items:center;";
        const rigLbl = document.createElement("strong");
        rigLbl.style.cssText = "color:#f8fafc;font-size:13px;letter-spacing:0.4px;";
        const txPill = document.createElement("span");
        txPill.style.cssText = "padding:3px 9px;border-radius:999px;font-size:11px;font-weight:800;";
        top.append(rigLbl, txPill);

        const grid = document.createElement("div");
        grid.style.cssText = "display:grid;grid-template-columns:1fr 1fr;gap:6px;font-size:11px;";

        const barWrap = document.createElement("div");
        barWrap.style.cssText = "display:flex;flex-direction:column;gap:4px;";
        const barLbl = document.createElement("div");
        barLbl.style.cssText = "display:flex;justify-content:space-between;font-size:10px;color:#94a3b8;";
        const barTrack = document.createElement("div");
        barTrack.style.cssText = "height:8px;background:#020617;border:1px solid #1e293b;border-radius:4px;overflow:hidden;";
        const barFill = document.createElement("div");
        barFill.style.cssText = "height:100%;width:0%;background:linear-gradient(90deg,#22c55e,#eab308,#ef4444);transition:width 0.1s;";
        barTrack.appendChild(barFill);
        barWrap.append(barLbl, barTrack);

        wrap.append(top, grid, barWrap);
        container.appendChild(wrap);

        return () => {
          const isTx = !!state.tx;
          rigLbl.textContent = state.rigModel || "TRANSCEIVER BUS";
          txPill.textContent = isTx ? "● TRANSMIT" : "● RECEIVE";
          txPill.style.background = isTx ? "#7f1d1d" : "#064e3b";
          txPill.style.color = isTx ? "#fca5a5" : "#6ee7b7";
          txPill.style.border = isTx ? "1px solid #ef4444" : "1px solid #10b981";

          const cells = [
            ["MODE", state.mode || "USB"],
            ["STEP", `${state.stepHz || 100} Hz`],
            ["USB AUDIO", state.usbAudioOk === false ? "CHECK DEV" : "READY (48k)"],
            ["RIGCTLD", state.rigctldEnabled !== false ? ":4532 ON" : ":4532 OFF"],
          ];
          grid.innerHTML = cells.map(([k, v]) =>
            `<div style="background:#111827;border:1px solid #1e293b;border-radius:4px;padding:5px 8px;display:flex;justify-content:space-between;"><span style="color:#64748b;">${k}</span><span style="color:#38bdf8;font-weight:700;">${v}</span></div>`
          ).join("");

          const pct = Math.round(Math.max(0, Math.min(1, (isTx ? state.meters?.power : state.meters?.s_meter) / 255)) * 100);
          barLbl.innerHTML = `<span>${isTx ? "TX OUTPUT ENVELOPE" : "RX SIGNAL ENVELOPE"}</span><span>${pct}%</span>`;
          barFill.style.width = `${pct}%`;
        };
      },
    };

    const wfListeners = new Set();
    window.onRackWaterfallFrame = (kind, bins) => wfListeners.forEach((fn) => fn(kind, bins));

    catalog.waterfall_scope = {
      title: "Spectrum & Waterfall Scope",
      desc: "Live scrolling Waterfall + Spectrum trace (selectable RF Panadapter or Audio Passband)",
      zone: "upper",
      group: "informative",
      create(container) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "width:100%;height:100%;min-height:310px;background:#05080f;border:1px solid #334155;border-radius:6px;padding:6px 8px;display:flex;flex-direction:column;gap:4px;box-sizing:border-box;";

        const hdr = document.createElement("div");
        hdr.style.cssText = "display:flex;justify-content:space-between;align-items:center;gap:4px;font:700 10px monospace;color:#94a3b8;";
        const title = document.createElement("span");
        const rightCtrls = document.createElement("div");
        rightCtrls.style.cssText = "display:flex;align-items:center;gap:4px;";
        const refSel = document.createElement("select");
        refSel.title = "Waterfall Noise Floor (dBFS)";
        refSel.style.cssText = "font-size:10px;padding:1px 3px;background:#0f172a;color:#f8fafc;border:1px solid #475569;border-radius:4px;";
        [-135, -125, -115, -105, -95].forEach((db) => {
          const o = document.createElement("option"); o.value = String(db); o.textContent = `Floor ${db}dB`; refSel.appendChild(o);
        });
        refSel.onclick = (e) => e.stopPropagation();
        refSel.onchange = () => setWidgetOpt("waterfall_scope", "floorDb", Number(refSel.value));
        const srcSel = document.createElement("select");
        srcSel.style.cssText = "font-size:10px;padding:1px 3px;background:#0f172a;color:#f8fafc;border:1px solid #475569;border-radius:4px;";
        [["rf", "RF"], ["audio", "Audio"]].forEach(([v, t]) => {
          const o = document.createElement("option"); o.value = v; o.textContent = t; srcSel.appendChild(o);
        });
        srcSel.onclick = (e) => e.stopPropagation();
        srcSel.onchange = () => setWidgetOpt("waterfall_scope", "source", srcSel.value);
        const clearBtn = document.createElement("button");
        clearBtn.className = "cockpit-btn";
        clearBtn.style.cssText = "font-size:10px;padding:2px 7px;display:inline-flex;";
        clearBtn.textContent = "🎯 Clear Slot";
        clearBtn.title = "Scan 400–2800 Hz audio passband and snap TX offset to quietest gap";
        clearBtn.onclick = (e) => {
          e.stopPropagation();
          if (getWidgetOpt("waterfall_scope", "source", "rf") !== "audio") setWidgetOpt("waterfall_scope", "source", "audio");
          const bins = state.lastAudFft;
          if (!bins || !bins.length) return;
          const hzPerBin = 3500 / bins.length;
          const lo = Math.max(2, Math.floor(400 / hzPerBin));
          const hi = Math.min(bins.length - 4, Math.floor(2800 / hzPerBin));
          let bestHz = 1500, bestScore = Infinity;
          for (let i = lo; i <= hi; i++) {
            const score = (bins[i - 1] + bins[i] + bins[i + 1]) / 3;
            if (score < bestScore) { bestScore = score; bestHz = Math.round(i * hzPerBin); }
          }
          state.txAudioHz = bestHz;
          if (typeof sendBus === "function") sendBus("PUBLISH", { event: "modem.tx_offset", data: { hz: bestHz } });
        };
        rightCtrls.append(clearBtn, refSel, srcSel);
        hdr.append(title, rightCtrls);

        const specCvs = document.createElement("canvas");
        specCvs.width = 640; specCvs.height = 68;
        specCvs.style.cssText = "width:100%;height:68px;background:#020617;border-radius:3px 3px 0 0;display:block;";

        const wfCvs = document.createElement("canvas");
        wfCvs.width = 640; wfCvs.height = 210;
        wfCvs.style.cssText = "width:100%;height:210px;background:#020617;border-radius:0 0 3px 3px;display:block;";
        const wfCtx = wfCvs.getContext("2d");

        wrap.append(hdr, specCvs, wfCvs);
        container.appendChild(wrap);

        const drawFrame = (bins) => {
          if (!bins || !bins.length) return;
          const cw = Math.round(specCvs.clientWidth || 0);
          if (cw > 120 && Math.abs(specCvs.width - cw) > 4) {
            specCvs.width = cw;
            wfCvs.width = cw;
          }
          const W = specCvs.width, sH = specCvs.height, wH = wfCvs.height;
          const sCtx = specCvs.getContext("2d");
          sCtx.fillStyle = "#020617";
          sCtx.fillRect(0, 0, W, sH);
          sCtx.strokeStyle = "#38bdf8";
          sCtx.lineWidth = 1.4;
          sCtx.beginPath();

          wfCtx.drawImage(wfCvs, 0, 0, W, wH - 1, 0, 1, W, wH - 1);
          const rowImg = wfCtx.createImageData(W, 1);

          for (let x = 0; x < W; x++) {
            const idx = Math.min(bins.length - 1, Math.floor((x / W) * bins.length));
            const floorDb = Number(getWidgetOpt("waterfall_scope", "floorDb", -125));
            const norm = Math.max(0, Math.min(1, (bins[idx] - floorDb) / 85));
            const y = sH - 2 - norm * (sH - 6);
            if (x === 0) sCtx.moveTo(x, y); else sCtx.lineTo(x, y);

            const p = x * 4;
            rowImg.data[p]     = norm > 0.65 ? Math.round((norm - 0.65) * 728) : 0;
            rowImg.data[p + 1] = norm > 0.25 ? Math.round(Math.min(1, (norm - 0.25) * 1.4) * 235) : Math.round(norm * 140);
            rowImg.data[p + 2] = Math.round((1 - norm * 0.65) * 220);
            rowImg.data[p + 3] = 255;
          }
          sCtx.stroke();
          const wantMode = getWidgetOpt("waterfall_scope", "source", "rf");
          if (wantMode === "audio") {
            const xLo = (300 / 3500) * W, xHi = (3000 / 3500) * W;
            sCtx.fillStyle = "rgba(15,23,42,0.68)";
            sCtx.fillRect(0, 0, xLo, sH);
            sCtx.fillRect(xHi, 0, W - xHi, sH);
            const txX = Math.max(0, Math.min(W - 1, ((state.txAudioHz || 1500) / 3500) * W));
            sCtx.strokeStyle = "#ef4444"; sCtx.lineWidth = 1.5;
            sCtx.beginPath(); sCtx.moveTo(txX, 0); sCtx.lineTo(txX, sH); sCtx.stroke();
            if (window.rackFt8Targets) {
              const nowA = Date.now(), laneA = [-999, -999, -999];
              sCtx.font = "bold 10px monospace";
              [...window.rackFt8Targets.values()].filter((t) => t.audHz >= 300 && t.audHz <= 3000 && nowA - t.seenAt < 45000)
                .map((t) => ({ t, px: (t.audHz / 3500) * W })).sort((a, b) => a.px - b.px)
                .forEach(({ t, px }) => {
                  const tw = sCtx.measureText(t.call).width + 6, x1 = px - tw / 2, x2 = px + tw / 2;
                  const ln = laneA.findIndex((r) => x1 > r + 4);
                  if (ln < 0) return;
                  laneA[ln] = x2;
                  const yT = 2 + ln * 13;
                  sCtx.fillStyle = t.isReplyToMe ? "rgba(234,179,8,0.92)" : "rgba(15,118,110,0.9)";
                  sCtx.fillRect(x1, yT, tw, 11);
                  sCtx.fillStyle = t.isReplyToMe ? "#000" : "#fff";
                  sCtx.fillText(t.call, x1 + 3, yT + 9);
                });
            }
            const sec = Math.floor(Date.now() / 1000);
            if (sec % 15 === 0 && wrap.dataset.lastTick !== String(sec)) {
              wrap.dataset.lastTick = String(sec);
              for (let gx = 0; gx < W; gx += 8) {
                const p = gx * 4;
                rowImg.data[p] = 250; rowImg.data[p + 1] = 204; rowImg.data[p + 2] = 21;
              }
            }
          }
          if (wantMode === "rf" && window.rackRfSpots) {
            const now = Date.now(), spanHz = 48000, loHz = state.freqHz - spanHz / 2;
            wrap._pins = [];
            sCtx.font = "bold 10px monospace";
            const visible = [...window.rackRfSpots.values()]
              .filter((sp) => sp.freq_hz && now - sp.seenAt < 120000 && !/^(SSB|CW|RF)\s/.test(sp.call))
              .map((sp) => ({ sp, px: ((sp.freq_hz - loHz) / spanHz) * W }))
              .filter((it) => it.px >= 12 && it.px <= W - 12)
              .sort((a, b) => a.px - b.px);
            const laneRight = [-999, -999, -999];
            visible.forEach(({ sp, px }) => {
              const tw = sCtx.measureText(sp.call).width + 6;
              const x1 = px - tw / 2, x2 = px + tw / 2;
              const lane = laneRight.findIndex((r) => x1 > r + 4);
              if (lane < 0) return;
              laneRight[lane] = x2;
              const yTop = 2 + lane * 13;
              const isSota = sp.source === "SOTA";
              sCtx.strokeStyle = isSota ? "#38bdf8" : "#fbbf24";
              sCtx.beginPath(); sCtx.moveTo(px, yTop + 11); sCtx.lineTo(px, sH); sCtx.stroke();
              sCtx.fillStyle = isSota ? "rgba(2,132,199,0.92)" : "rgba(180,83,9,0.92)";
              sCtx.fillRect(x1, yTop, tw, 11);
              sCtx.fillStyle = "#fff";
              sCtx.fillText(sp.call, x1 + 3, yTop + 9);
              wrap._pins.push({ x1, x2, freq_hz: sp.freq_hz });
            });
          }
          wfCtx.putImageData(rowImg, 0, 0);
        };

        const listener = (kind, bins) => {
          const want = getWidgetOpt("waterfall_scope", "source", "rf");
          if (kind === want) drawFrame(bins);
        };
        wfListeners.add(listener);

        const handleTune = (e) => {
          if (state.editMode) return;
          e.stopPropagation();
          const want = getWidgetOpt("waterfall_scope", "source", "rf");
          const r = e.currentTarget.getBoundingClientRect();
          const ratio = Math.max(0, Math.min(1, (e.clientX - r.left) / Math.max(1, r.width)));
          if (want === "audio") {
            const hz = Math.max(300, Math.min(3000, Math.round((ratio * 3500) / 10) * 10));
            state.txAudioHz = hz;
            if (typeof sendBus === "function") sendBus("PUBLISH", { event: "modem.tx_offset", data: { hz } });
            return;
          }
          const clickX = ratio * specCvs.width;
          const hit = (wrap._pins || []).find((p) => clickX >= p.x1 && clickX <= p.x2);
          if (hit) { setFrequency(hit.freq_hz); return; }
          setFrequency(state.freqHz + Math.round(((ratio - 0.5) * 48000) / 100) * 100);
        };
        specCvs.style.cursor = wfCvs.style.cursor = "crosshair";
        specCvs.onclick = wfCvs.onclick = handleTune;
        wrap.onwheel = (e) => {
          if (state.editMode) return;
          e.preventDefault(); e.stopPropagation();
          setFrequency(state.freqHz + (e.deltaY < 0 ? 1 : -1) * (state.stepHz || 100));
        };
        return () => {
          if (!document.body.contains(wrap)) { wfListeners.delete(listener); return; }
          const want = getWidgetOpt("waterfall_scope", "source", "rf");
          refSel.value = String(getWidgetOpt("waterfall_scope", "floorDb", -125));
          srcSel.value = want;
          clearBtn.style.display = "inline-flex";
          title.textContent = want === "audio" ? `AUDIO PASSBAND • TX ${state.txAudioHz || 1500}Hz` : "RF SPECTRUM & WATERFALL";
          const cached = want === "audio" ? state.lastAudFft : state.lastRfFft;
          if (cached) drawFrame(cached);
        };
      },
    };

    function openMacroEditor(item, onSave) {
      let bd = document.getElementById("macroEditModal");
      if (!bd) {
        bd = document.createElement("div");
        bd.id = "macroEditModal";
        bd.className = "modal-backdrop";
        bd.innerHTML = `<div class="modal-card" style="max-width:360px;">
          <div class="modal-header"><span class="modal-title">CONFIGURE MACRO KEY</span><button id="meClose" class="cockpit-btn">✕</button></div>
          <div style="display:flex;flex-direction:column;gap:9px;font-size:12px;">
            <label>Button Label<input id="meLbl" maxlength="14" style="width:100%;margin-top:3px;padding:6px;background:#0f172a;color:#f8fafc;border:1px solid #475569;border-radius:4px;"/></label>
            <label>Action Type<select id="meType" style="width:100%;margin-top:3px;padding:6px;background:#0f172a;color:#f8fafc;border:1px solid #475569;border-radius:4px;">
              <option value="qsy">QSY + Mode Preset (Hz,MODE)</option>
              <option value="cat">Rig CAT Action (e.g. atu_tune, vfo_swap)</option>
              <option value="url">App / Web Launcher (URL or URI)</option>
            </select></label>
            <label><span id="meHint">Target Value</span><input id="meVal" style="width:100%;margin-top:3px;padding:6px;background:#0f172a;color:#f8fafc;border:1px solid #475569;border-radius:4px;"/></label>
          </div>
          <div class="modal-footer" style="justify-content:flex-end;gap:8px;">
            <button id="meCancel" class="cockpit-btn">Cancel</button>
            <button id="meApply" class="cockpit-btn active">Save Key</button>
          </div></div>`;
        document.body.appendChild(bd);
      }
      const lblEl = bd.querySelector("#meLbl"), typeEl = bd.querySelector("#meType"), valEl = bd.querySelector("#meVal"), hintEl = bd.querySelector("#meHint");
      const hints = { qsy: "Frequency Hz, Mode (e.g. 14074000,DATA-U)", cat: "CAT Action (e.g. atu_tune, vfo_swap)", url: "URL / App URI (e.g. https://pota.app)" };
      lblEl.value = item.label; typeEl.value = item.type; valEl.value = item.val; hintEl.textContent = hints[item.type] || "Target Value";
      typeEl.onchange = () => { hintEl.textContent = hints[typeEl.value] || "Target Value"; };
      const close = () => bd.classList.remove("open");
      bd.querySelector("#meClose").onclick = bd.querySelector("#meCancel").onclick = close;
      bd.querySelector("#meApply").onclick = () => {
        onSave({ label: (lblEl.value.trim() || item.label).slice(0, 14), type: typeEl.value, val: valEl.value.trim() || item.val });
        close();
      };
      bd.classList.add("open");
    }

    catalog.macro_bank = {
      title: "Station Macro & App Bank",
      desc: "4 wide two-line color-coded keys for FT8/POTA QSY, CAT macros, or App launchers",
      zone: "apron",
      group: "commands",
      create(container, zone = "apron", index = 0) {
        const isUpper = zone !== "apron";
        const count = isUpper ? 6 : 4;
        const optKey = `macro_bank_${zone}_${index}`;
        const defaults = [
          { label: "20M FT8", type: "qsy", val: "14074000,DATA-U" },
          { label: "40M POTA", type: "qsy", val: "7240000,LSB" },
          { label: "POTA SPOTS", type: "url", val: "https://pota.app" },
          { label: "PSK MAP", type: "url", val: "https://pskreporter.info" },
          { label: "ATU TUNE", type: "cat", val: "atu_tune" },
          { label: "VFO A↔B", type: "cat", val: "vfo_swap" },
        ];
        const accents = { qsy: "#fbbf24", cat: "#38bdf8", url: "#4ade80" };
        const wrap = document.createElement("div");
        wrap.style.cssText = isUpper
          ? "display:grid;grid-template-columns:repeat(3,1fr);gap:7px;padding:10px;background:#0b111c;border:1px solid #334155;border-radius:6px;width:100%;height:100%;min-height:178px;box-sizing:border-box;"
          : "display:grid;grid-template-columns:repeat(2,1fr);gap:6px;padding:6px;background:#0b111c;border:1px solid #334155;border-radius:6px;width:236px;height:98px;box-sizing:border-box;";
        container.appendChild(wrap);

        const formatSub = (m) => {
          if (m.type === "qsy") {
            const [hz, md] = m.val.split(",").map((s) => s.trim());
            const mhz = Number(hz) ? (Number(hz) / 1e6).toFixed(3) : hz;
            return `${mhz} ${md || ""}`.trim();
          }
          if (m.type === "url") return m.val.replace(/^https?:\/\/(www\.)?/, "").split("/")[0].toUpperCase();
          return `CAT • ${m.val.toUpperCase()}`;
        };

        const runMacro = (m) => {
          if (!m || !m.val) return;
          if (m.type === "qsy") {
            const [hzStr, mode] = m.val.split(",").map((s) => s.trim());
            const hz = Number(hzStr);
            if (!Number.isNaN(hz) && hz > 0) setFrequency(hz);
            if (mode) setMode(mode);
          } else if (m.type === "cat") rigAction(m.val.trim());
          else if (m.type === "url") window.open(m.val.trim(), "_blank", "noopener,noreferrer");
        };

        return () => {
          const list = getWidgetOpt(optKey, "buttons", defaults);
          wrap.innerHTML = "";
          list.slice(0, count).forEach((item, idx) => {
            const accent = accents[item.type] || "#fbbf24";
            const b = document.createElement("button");
            b.type = "button";
            b.className = "cockpit-btn";
            b.style.cssText = `flex-direction:column;align-items:flex-start;justify-content:center;gap:1px;padding:4px 7px;border-left:3px solid ${accent};overflow:hidden;min-width:0;`;
            const fTag = isUpper ? `<span style="color:#64748b;font-size:9px;margin-right:4px;">F${idx + 1}</span>` : "";
            b.innerHTML = `<span style="font-size:11px;font-weight:800;color:#f8fafc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%;">${state.editMode ? "✎ " : fTag}${item.label}</span><span style="font:700 8.5px monospace;color:${accent};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%;">${formatSub(item)}</span>`;
            b.onclick = (e) => {
              e.stopPropagation();
              if (!state.editMode) { runMacro(item); return; }
              openMacroEditor(item, (updatedKey) => {
                setWidgetOpt(optKey, "buttons", list.map((x, i) => (i === idx ? updatedKey : x)));
              });
            };
            wrap.appendChild(b);
          });
        };
      },
    };

    if (!window.wavedeckFKeyBound) {
      window.wavedeckFKeyBound = true;
      window.addEventListener("keydown", (e) => {
        if (state.editMode || ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement?.tagName)) return;
        const m = /^F([1-6])$/.exec(e.key);
        if (!m) return;
        const btns = document.querySelectorAll('[data-zone="upperStack"] button.cockpit-btn');
        const targetBtn = btns[Number(m[1]) - 1];
        if (targetBtn) { e.preventDefault(); targetBtn.click(); }
      });
    }

    catalog.macro_bank_upper = {
      ...catalog.macro_bank,
      title: "Station Macro & App Pad (6-Key)",
      desc: "Upper-bay 6-key color-coded command pad for FT8/POTA QSY, CAT macros, or App launchers",
      zone: "upper",
    };
  };
})();
