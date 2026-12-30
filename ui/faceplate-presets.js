(function () {
  "use strict";

  const PRESETS_KEY = "wavedeck_faceplate_presets";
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
          "band_rotary",
          "mode_rotary",
          "main_flywheel",
          "step_keys",
          "toggle_nb",
          "toggle_nr",
          "toggle_atu",
          "if_shift",
          "notch_knob",
          "dial_dimmer",
          "meter_select",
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
        apron: [
          "main_flywheel",
          "tuning_step",
          "dual_knob",
          "rf_power",
          "modern_dsp_keys",
        ],
      },
      widgetOpts: {
        waterfall_scope: { source: "rf", floorDb: -125 },
        rf_power: { controlStyle: "slider" },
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

  function clone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function loadUserPresets() {
    try {
      const raw = JSON.parse(localStorage.getItem(PRESETS_KEY) || "[]");
      return Array.isArray(raw) ? raw.filter((p) => p && !p.builtin) : [];
    } catch (_) {
      return [];
    }
  }

  function saveUserPresets(list) {
    localStorage.setItem(PRESETS_KEY, JSON.stringify(list));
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
    if (fromUrl) {
      localStorage.setItem(ACTIVE_KEY, fromUrl);
      return fromUrl;
    }
    if (params.get("mode") === "edit") return "custom_starter";
    return localStorage.getItem(ACTIVE_KEY) || "ol_geezer";
  }

  function setActivePresetId(id) {
    localStorage.setItem(ACTIVE_KEY, id);
  }

  function saveCustomPreset(presetObj) {
    const users = loadUserPresets();
    const idx = users.findIndex((p) => p.id === presetObj.id);
    const clean = {
      ...clone(presetObj),
      builtin: false,
    };
    if (idx >= 0) users[idx] = clean;
    else users.push(clean);
    saveUserPresets(users);
    setActivePresetId(clean.id);
    return clean;
  }

  function deleteCustomPreset(id) {
    const users = loadUserPresets().filter((p) => p.id !== id);
    saveUserPresets(users);
    setActivePresetId("ol_geezer");
  }

  window.WaveDeckPresets = {
    BUILTIN_PRESETS,
    getAllPresets,
    getPresetById,
    getInitialPresetId,
    setActivePresetId,
    saveCustomPreset,
    deleteCustomPreset,
    clone,
  };
})();
