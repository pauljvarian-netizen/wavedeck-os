(function () {
  "use strict";

  const PRESETS_KEY = "wavedeck_faceplate_presets";
  const BACKUP_KEY = "wavedeck_faceplate_presets_backup";
  const ACTIVE_KEY = "wavedeck_active_faceplate_id";

  const BUILTIN_PRESETS = [
    {
      id: "ol_geezer",
      name: "Ol' Geezer's Radio",
      badge: "★  OL' GEEZER'S RADIO  ★",
      finish: "vintage-steel",
      builtin: true,
      layout: {
        upperMain: ["slide_rule"],
        upperStack: ["nixie_vfo", "amber_meter"],
        apron: [
          "band_rotary", "mode_rotary", "main_flywheel", "step_keys",
          "toggle_nb", "toggle_nr", "toggle_atu", "if_shift",
          "notch_knob", "dial_dimmer", "meter_select",
        ],
      },
      widgetOpts: {},
    },
    {
      id: "modern_contest",
      name: "Modern Contest Rack",
      badge: "⚡  MODERN CONTEST & DX RACK  ⚡",
      finish: "dark-rack",
      upperStyle: "contest_60_40",
      builtin: true,
      layout: {
        upperMain: ["waterfall_scope"],
        upperStack: ["plugin_bay", "macro_bank_upper"],
        apron: ["main_flywheel", "tuning_step", "dual_knob", "rf_power", "modern_dsp_keys"],
      },
      widgetOpts: {
        waterfall_scope: { source: "rf", floorDb: -125 },
        rf_power: { controlStyle: "slider" },
        dual_knob: { controlStyle: "slider" },
        plugin_bay_upperStack_0: { filter: "SPOTS" },
        macro_bank_upperStack_1: {
          buttons: [
            { label: "20M RUN", type: "qsy", val: "14225000,USB" },
            { label: "15M RUN", type: "qsy", val: "21300000,USB" },
            { label: "40M NIGHT", type: "qsy", val: "7185000,LSB" },
            { label: "20M FT8", type: "qsy", val: "14074000,DATA-U" },
            { label: "VFO A↔B", type: "cat", val: "vfo_swap" },
            { label: "ATU TUNE", type: "cat", val: "atu_tune" },
          ],
        },
      },
    },
    {
      id: "custom_starter",
      name: "Custom Build Starter",
      badge: "🛠️  CUSTOM TRANSCEIVER RACK  🛠️",
      finish: "dark-rack",
      builtin: true,
      layout: {
        upperMain: ["blank_upper"],
        upperStack: ["blank_upper", "blank_upper"],
        apron: ["blank_apron", "blank_apron", "blank_apron", "blank_apron"],
      },
      widgetOpts: {},
    },
  ];

  const clone = (obj) => JSON.parse(JSON.stringify(obj));

  function loadUserPresets() {
    try {
      const raw = JSON.parse(localStorage.getItem(PRESETS_KEY) || "[]");
      return Array.isArray(raw) ? raw.filter((p) => p && !p.builtin) : [];
    } catch (_) {
      return [];
    }
  }

  function saveUserPresets(list) {
    const json = JSON.stringify(list);
    localStorage.setItem(PRESETS_KEY, json);
    localStorage.setItem(BACKUP_KEY, JSON.stringify({ savedAt: new Date().toISOString(), presets: list }));
  }

  function getAllPresets() {
    return [...clone(BUILTIN_PRESETS), ...loadUserPresets()];
  }

  function getPresetById(id) {
    return getAllPresets().find((p) => p.id === id) || clone(BUILTIN_PRESETS[0]);
  }

  function getInitialPresetId() {
    const params = new URLSearchParams(window.location.search);
    const fromUrl = params.get("preset");
    if (fromUrl) { localStorage.setItem(ACTIVE_KEY, fromUrl); return fromUrl; }
    if (params.get("mode") === "edit") return "custom_starter";
    return localStorage.getItem(ACTIVE_KEY) || "ol_geezer";
  }

  const setActivePresetId = (id) => localStorage.setItem(ACTIVE_KEY, id);

  function saveCustomPreset(presetObj) {
    const users = loadUserPresets();
    const clean = { ...clone(presetObj), builtin: false };
    const idx = users.findIndex((p) => p.id === clean.id);
    if (idx >= 0) users[idx] = clean; else users.push(clean);
    saveUserPresets(users);
    setActivePresetId(clean.id);
    return clean;
  }

  function deleteCustomPreset(id) {
    saveUserPresets(loadUserPresets().filter((p) => p.id !== id));
    setActivePresetId("ol_geezer");
  }

  function exportConfigBundle() {
    return {
      schema: "wavedeck-faceplates-v1",
      exportedAt: new Date().toISOString(),
      activePresetId: localStorage.getItem(ACTIVE_KEY) || "ol_geezer",
      presets: loadUserPresets(),
    };
  }

  function importConfigBundle(rawText) {
    const parsed = JSON.parse(rawText);
    const incoming = Array.isArray(parsed) ? parsed : parsed?.presets;
    if (!Array.isArray(incoming)) throw new Error("Invalid WaveDeck preset JSON format.");
    const users = loadUserPresets();
    let count = 0;
    incoming.forEach((p) => {
      if (!p || !p.id || !p.layout || BUILTIN_PRESETS.some((b) => b.id === p.id)) return;
      const clean = { ...clone(p), builtin: false };
      const idx = users.findIndex((u) => u.id === clean.id);
      if (idx >= 0) users[idx] = clean; else users.push(clean);
      count++;
    });
    saveUserPresets(users);
    if (parsed?.activePresetId) setActivePresetId(parsed.activePresetId);
    return count;
  }

  function restoreAutoBackup() {
    const raw = JSON.parse(localStorage.getItem(BACKUP_KEY) || "null");
    if (!raw || !Array.isArray(raw.presets)) return 0;
    saveUserPresets(raw.presets);
    return raw.presets.length;
  }

  window.WaveDeckPresets = {
    BUILTIN_PRESETS, getAllPresets, getPresetById, getInitialPresetId,
    setActivePresetId, saveCustomPreset, deleteCustomPreset,
    exportConfigBundle, importConfigBundle, restoreAutoBackup, clone,
  };
})();
