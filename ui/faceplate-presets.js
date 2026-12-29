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
          "tuning_step",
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
      builtin: true,
      layout: {
        upperMain: ["rig_status_panel"],
        upperStack: ["vfo_7segment", "meter_cluster"],
        apron: [
          "main_flywheel",
          "tuning_step",
          "dual_knob",
          "rf_power",
          "modern_dsp_keys",
          "if_shift",
          "notch_knob",
        ],
      },
      widgetOpts: {
        vfo_7segment: { color: "blue" },
        meter_cluster: {
          style: "digital_lines",
          metrics: ["s_meter", "power", "swr", "alc"],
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
