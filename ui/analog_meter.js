(() => {
  const canvas = document.getElementById("analog-meter-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");

  const scales = ["AUTO", "S-METER", "POWER", "SWR"];
  let scaleIdx = 0;
  let peakEnabled = true;

  const state = {
    tx: false, sDbm: -127, poWatts: 0, swr: 1.0, alcRaw: 0,
    needle: 0, velocity: 0, peak: 0, peakHoldTimer: 0
  };

  window.cycleAnalogScale = () => {
    scaleIdx = (scaleIdx + 1) % scales.length;
    document.getElementById("analog-scale-btn").textContent = "Scale: " + scales[scaleIdx];
    state.peak = 0;
  };

  window.toggleAnalogPeak = () => {
    peakEnabled = !peakEnabled;
    document.getElementById("analog-peak-btn").textContent = "Peak: " + (peakEnabled ? "ON" : "OFF");
    if (!peakEnabled) state.peak = 0;
  };

  window.updateAnalogMeter = (t) => Object.assign(state, t);

  function getMode() {
    return scales[scaleIdx] === "AUTO" ? (state.tx ? "POWER" : "S-METER") : scales[scaleIdx];
  }

  function getTargetNorm(mode) {
    if (mode === "S-METER") {
      if (state.tx && scales[scaleIdx] === "AUTO") return 0;
      const c = Math.max(-127, Math.min(-13, state.sDbm));
      return c <= -73 ? ((c + 127) / 54) * 0.5625 : 0.5625 + ((c + 73) / 60) * 0.4375;
    }
    if (mode === "POWER") return Math.max(0, Math.min(1, state.poWatts / 100));
    if (mode === "SWR") return Math.pow((Math.max(1.0, Math.min(5.0, state.swr)) - 1.0) / 4.0, 0.72);
    return 0;
  }

  const normToAngle = (n) => ((-138 + n * 96) * Math.PI) / 180;
  function drawMeter() {
    const w = canvas.width, h = canvas.height, mode = getMode(), target = getTargetNorm(mode);
    state.velocity = (state.velocity + (target - state.needle) * 0.24) * 0.62;
    state.needle = Math.max(0, Math.min(1.03, state.needle + state.velocity));

    if (peakEnabled) {
      if (state.needle >= state.peak) { state.peak = state.needle; state.peakHoldTimer = 55; }
      else if (state.peakHoldTimer > 0) { state.peakHoldTimer--; }
      else { state.peak = Math.max(state.needle, state.peak - 0.008); }
    }

    const L = document.body.classList.contains("theme-daylight") || document.body.classList.contains("theme-paper");
    const grad = ctx.createRadialGradient(w * 0.5, h * 0.95, 18, w * 0.5, h * 0.6, w * 0.65);
    grad.addColorStop(0, L ? (state.tx ? "#fee2e2" : "#fffdf7") : (state.tx ? "#3b1c14" : "#2f2617"));
    grad.addColorStop(0.65, L ? (state.tx ? "#fecaca" : "#f5eedc") : (state.tx ? "#23120e" : "#1b1812"));
    grad.addColorStop(1, L ? (state.tx ? "#fca5a5" : "#e6dcc5") : (state.tx ? "#120a09" : "#0f1115"));
    ctx.fillStyle = grad; ctx.fillRect(0, 0, w, h);
    const cx = w * 0.5, cy = h * 1.36, rMain = h * 1.06, rSub = h * 0.84;
    const cInk = L ? "#1e293b" : "#e6edf3", cLbl = L ? "#0f172a" : "#f0f6fc", cRed = L ? "#dc2626" : "#f85149", cRedL = L ? "#b91c1c" : "#ff7b72";
    ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(cx, cy, rMain, normToAngle(0), normToAngle(0.5625)); ctx.strokeStyle = cInk; ctx.stroke();
    ctx.beginPath(); ctx.arc(cx, cy, rMain, normToAngle(0.5625), normToAngle(1.0)); ctx.strokeStyle = cRed; ctx.stroke();
    ctx.font = "bold 11px system-ui, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    if (mode === "S-METER") {
      [[0,"S1"],[0.14,"3"],[0.28,"5"],[0.42,"7"],[0.5625,"9"],[0.708,"+20"],[0.854,"+40"],[1,"+60dB"]].forEach(([n, lbl]) => {
        const a = normToAngle(n), over = n > 0.5625;
        ctx.beginPath(); ctx.moveTo(cx + Math.cos(a) * (rMain - 6), cy + Math.sin(a) * (rMain - 6)); ctx.lineTo(cx + Math.cos(a) * (rMain + 6), cy + Math.sin(a) * (rMain + 6));
        ctx.strokeStyle = over ? cRed : cInk; ctx.lineWidth = 2; ctx.stroke();
        ctx.fillStyle = over ? cRedL : cLbl; ctx.fillText(lbl, cx + Math.cos(a) * (rMain + 17), cy + Math.sin(a) * (rMain + 17));
      });
    } else {
      [0, 10, 25, 50, 75, 100].forEach(watts => {
        const a = normToAngle(watts / 100);
        ctx.beginPath(); ctx.moveTo(cx + Math.cos(a) * (rMain - 6), cy + Math.sin(a) * (rMain - 6)); ctx.lineTo(cx + Math.cos(a) * (rMain + 6), cy + Math.sin(a) * (rMain + 6));
        ctx.strokeStyle = watts >= 85 ? cRed : (L ? "#15803d" : "#3fb950"); ctx.lineWidth = 2; ctx.stroke();
        ctx.fillStyle = watts >= 85 ? cRedL : (L ? "#166534" : "#7ee787"); ctx.fillText(watts === 100 ? "100W" : String(watts), cx + Math.cos(a) * (rMain + 17), cy + Math.sin(a) * (rMain + 17));
      });
    }
    ctx.beginPath(); ctx.arc(cx, cy, rSub, normToAngle(0), normToAngle(0.52)); ctx.strokeStyle = L ? "rgba(2,132,199,0.8)" : "rgba(88,166,255,0.75)"; ctx.lineWidth = 2; ctx.stroke();
    ctx.beginPath(); ctx.arc(cx, cy, rSub, normToAngle(0.52), normToAngle(1.0)); ctx.strokeStyle = L ? "rgba(220,38,38,0.85)" : "rgba(248,81,73,0.85)"; ctx.lineWidth = 2; ctx.stroke();
    ctx.font = "10px system-ui, sans-serif";
    [[1.0,"1.0"],[1.5,"1.5"],[2.0,"2.0"],[3.0,"3.0"],[5.0,"∞"]].forEach(([swr, lbl]) => {
      const a = normToAngle(Math.pow((swr - 1.0) / 4.0, 0.72));
      ctx.beginPath(); ctx.moveTo(cx + Math.cos(a) * (rSub - 4), cy + Math.sin(a) * (rSub - 4)); ctx.lineTo(cx + Math.cos(a) * (rSub + 4), cy + Math.sin(a) * (rSub + 4));
      ctx.strokeStyle = swr >= 2.0 ? cRed : (L ? "#0284c7" : "#79c0ff"); ctx.lineWidth = 1.5; ctx.stroke();
      ctx.fillStyle = swr >= 2.0 ? cRedL : (L ? "#475569" : "#8b949e"); ctx.fillText(lbl, cx + Math.cos(a) * (rSub - 13), cy + Math.sin(a) * (rSub - 13));
    });
    const readout = mode === "S-METER" ? `${state.sDbm <= -73 ? "S" + Math.max(1, Math.min(9, Math.round((state.sDbm + 127) / 6))) : "S9+" + Math.round(state.sDbm + 73) + "dB"} (${state.sDbm.toFixed(0)} dBm)` : mode === "POWER" ? `PO ${state.poWatts} W | SWR ${state.swr.toFixed(1)} | ALC ${state.alcRaw}` : `SWR ${state.swr.toFixed(2)} : 1`;
    ctx.fillStyle = state.tx ? cRedL : (L ? "#92400e" : "#e3b341"); ctx.font = "bold 12px monospace"; ctx.fillText(readout, cx, h - 18);
    if (peakEnabled && state.peak > 0.01) {
      const pa = normToAngle(Math.min(1.0, state.peak));
      ctx.beginPath(); ctx.moveTo(cx + Math.cos(pa) * (rMain - 8), cy + Math.sin(pa) * (rMain - 8)); ctx.lineTo(cx + Math.cos(pa) * (rMain + 8), cy + Math.sin(pa) * (rMain + 8));
      ctx.strokeStyle = L ? "#d97706" : "#ffd33d"; ctx.lineWidth = 2.5; ctx.stroke();
    }
    const na = normToAngle(state.needle), txX = cx + Math.cos(na) * (rMain + 5), txY = cy + Math.sin(na) * (rMain + 5);
    ctx.beginPath(); ctx.moveTo(cx + 2, cy + 3); ctx.lineTo(txX + 2, txY + 3); ctx.strokeStyle = L ? "rgba(0,0,0,0.22)" : "rgba(0,0,0,0.55)"; ctx.lineWidth = 3; ctx.stroke();
    ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(txX, txY); ctx.strokeStyle = L ? "#dc2626" : "#ff5533"; ctx.lineWidth = 2.2; ctx.stroke();
    ctx.beginPath(); ctx.arc(cx, cy, 14, Math.PI, 0);
    ctx.fillStyle = L ? "#cbd5e1" : "#21262d"; ctx.fill(); ctx.strokeStyle = L ? "#94a3b8" : "#484f58"; ctx.lineWidth = 1.5; ctx.stroke();

    requestAnimationFrame(drawMeter);
  }
  requestAnimationFrame(drawMeter);
})();
