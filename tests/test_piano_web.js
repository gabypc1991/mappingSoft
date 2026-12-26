const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "..", "static", "js", "app.js"), "utf8");
const elements = new Map();
const windowEvents = new Map();
const documentEvents = new Map();
const timers = new Map();
const intervals = [];
const requests = [];
const responses = [];
const bodyClasses = new Set();
const cssVars = new Map();
let timerId = 0;
let stateLoads = 0;
let wakeLockRequests = 0;

function element(id) {
  if (!elements.has(id)) {
    const attrs = new Map();
    elements.set(id, {
      value: 0,
      hidden: false,
      src: "",
      events: new Map(),
      addEventListener(event, callback) { this.events.set(event, callback); },
      setAttribute(name, value) {
        attrs.set(name, String(value));
        if (name === "src") this.src = String(value);
      },
      getAttribute(name) {
        if (name === "src") return this.src;
        return attrs.has(name) ? attrs.get(name) : null;
      }
    });
  }
  return elements.get(id);
}

const documentObj = {
  getElementById: element,
  addEventListener(event, callback) { documentEvents.set(event, callback); },
  activeElement: null,
  fullscreenElement: null,
  webkitFullscreenElement: null,
  visibilityState: "visible",
  documentElement: {
    style: {
      setProperty(name, value) { cssVars.set(name, String(value)); }
    },
    requestFullscreen: async function requestFullscreen() {
      documentObj.fullscreenElement = documentObj.documentElement;
      const callback = documentEvents.get("fullscreenchange");
      if (callback) {
        callback();
      }
    }
  },
  exitFullscreen: async function exitFullscreen() {
    documentObj.fullscreenElement = null;
    const callback = documentEvents.get("fullscreenchange");
    if (callback) {
      callback();
    }
  },
  body: {
    classList: {
      add(token) { bodyClasses.add(token); },
      remove(token) { bodyClasses.delete(token); },
      contains(token) { return bodyClasses.has(token); },
      toggle(token, force) {
        if (force === true) {
          bodyClasses.add(token);
          return true;
        }
        if (force === false) {
          bodyClasses.delete(token);
          return false;
        }
        if (bodyClasses.has(token)) {
          bodyClasses.delete(token);
          return false;
        }
        bodyClasses.add(token);
        return true;
      }
    }
  }
};

const windowObj = {
  innerHeight: 900,
  addEventListener(event, callback) { windowEvents.set(event, callback); },
  requestAnimationFrame(callback) { callback(); }
};

const context = vm.createContext({
  document: documentObj,
  window: windowObj,
  navigator: {
    wakeLock: {
      request: async () => {
        wakeLockRequests += 1;
        return {
          release: async () => {},
          addEventListener() {}
        };
      }
    }
  },
  console: { error() {} },
  setTimeout(callback) { timers.set(++timerId, callback); return timerId; },
  clearTimeout(id) { timers.delete(id); },
  setInterval(callback) { intervals.push(callback); },
  loadState: async () => { stateLoads++; },
  fetch(url, options) {
    requests.push({ url, body: options ? JSON.parse(options.body) : null });
    return new Promise((resolve) => responses.push(resolve));
  }
});
context.apiWithProjectGuard = async (url, options) => {
  const response = await context.fetch(url, options);
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || "Error en solicitud.");
  }
  return data;
};
vm.runInContext(
  source.slice(source.indexOf("let pianoState"), source.indexOf("const LONG_PRESS_MS"))
  + source.slice(source.indexOf("function pianoTime")),
  context
);

const playback = {
  loaded: true, duration: 20, position: 0, playing: false,
  speed: 1, sound_enabled: false, error: ""
};
function respond(data, ok = true) {
  responses.shift()({ ok, json: async () => data });
}
function flush() {
  return new Promise((resolve) => setImmediate(resolve));
}

async function run() {
  context.syncPianoControls({
    ...playback,
    metronome_enabled: true,
    metronome_tempo_mode: "manual",
    metronome_bpm: 142,
    metronome_effective_bpm: 142,
    metronome_bpm_min: 20,
    metronome_bpm_max: 280,
    score_note_duration_line_enabled: true,
  });
  assert.equal(element("pianoMetronomeEnabled").checked, true);
  assert.equal(element("pianoMetronomeBpm").value, "142");
  assert.equal(element("pianoMetronomeSync").disabled, false);
  assert.equal(element("scoreNoteDurationLineToggleTransport").checked, true);
  assert.equal(element("scoreNoteDurationLineToggleEditor").checked, true);
  assert.equal(element("pianoCommands").hidden, false);
  assert.equal(element("pianoSpeed").value, "1");
  assert.equal(element("pianoPlayRepeatButton").getAttribute("aria-pressed"), "false");
  context.syncPianoControls({ ...playback, speed: 2.5 });
  assert.equal(element("pianoSpeed").value, "2.5");
  context.syncPianoControls({ ...playback, repeat_enabled: true });
  assert.equal(element("pianoPlayRepeatButton").getAttribute("aria-pressed"), "true");
  const setBpm = context.onPianoMetronomeBpmChange({ value: "181" });
  respond({
    ...playback,
    metronome_enabled: true,
    metronome_tempo_mode: "manual",
    metronome_bpm: 181,
    metronome_effective_bpm: 181,
    metronome_bpm_min: 20,
    metronome_bpm_max: 280
  });
  await setBpm;
  assert.equal(requests.at(-1).body.action, "metronome_bpm");
  assert.equal(requests.at(-1).body.value, 181);
  const syncTempo = context.syncPianoMetronomeTempo();
  respond({
    ...playback,
    metronome_enabled: true,
    metronome_tempo_mode: "sync",
    metronome_bpm: 181,
    metronome_effective_bpm: 120,
    metronome_bpm_min: 20,
    metronome_bpm_max: 280
  });
  await syncTempo;
  assert.equal(requests.at(-1).body.action, "metronome_sync");
  assert.equal(element("pianoMetronomeBpm").value, "120");
  assert.equal(element("pianoMetronomeSync").disabled, true);
  const durationLineOff = context.setScoreNoteDurationLineEnabled(false);
  respond({ settings: { score_note_duration_line_enabled: false } });
  await durationLineOff;
  assert.equal(requests.at(-1).body.settings.score_note_duration_line_enabled, false);
  assert.equal(element("scoreNoteDurationLineToggleTransport").checked, false);
  assert.equal(element("scoreNoteDurationLineToggleEditor").checked, false);
  const seekRequestStart = requests.length;
  const slider = element("pianoPosition");
  slider.events.get("pointerdown")();
  for (const position of [1, 2, 3]) {
    slider.value = position;
    slider.events.get("input")();
  }
  assert.equal(timers.size, 1);
  timers.values().next().value();
  timers.clear();
  assert.equal(requests[seekRequestStart].body.value, 3);
  for (const position of [4, 5]) {
    slider.value = position;
    slider.events.get("input")();
  }
  context.syncPianoControls({ ...playback, position: 1 });
  assert.equal(slider.value, 5);
  respond({ ...playback, position: 3 });
  await flush();
  assert.equal(requests.length, seekRequestStart + 2);
  assert.equal(requests[seekRequestStart + 1].body.value, 5);
  assert.equal(slider.value, 5);
  respond({ ...playback, position: 5 });
  await flush();
  windowEvents.get("pointerup")();
  const poll = intervals[0]();
  respond({ ...playback, position: 5 });
  await poll;
  assert.equal(slider.value, 5);
  assert.match(element("pianoTime").textContent, /Pausa.*00:05\.00/);
  const play = context.pianoCommand("play");
  respond({ ...playback, position: 5, playing: true });
  await play;
  assert.equal(stateLoads, 1);
  assert.match(element("pianoTime").textContent, /^Play/);
  vm.runInContext(`
    scoreEditing = { id: "score-test", events: [], tempo: 120 };
    scoreEditorPlaybackMode = "playback";
    scoreEditorPlaybackState = {
      mode: "playback",
      loaded: true,
      duration: 20,
      position: 2,
      playing: true,
      speed: 1,
      sound_enabled: false,
      error: ""
    };
    scoreEditorPlaybackStateSyncAtMs = Date.now();
    scoreMainGuidePoint = { positionSeconds: 6.5 };
  `, context);
  const originalUpdateGuide = context.updateScoreMainGuideFromClientPoint;
  const originalDrawScoreCanvas = context.drawScoreCanvas;
  const originalPlaybackMode = context.isScoreEditorPlaybackMode;
  context.updateScoreMainGuideFromClientPoint = () => {};
  context.drawScoreCanvas = () => {};
  context.isScoreEditorPlaybackMode = () => true;
  const scoreClickRequestStart = requests.length;
  const scoreClick = context.onScoreCanvasClick({ clientX: 0, clientY: 0, target: {} });
  await flush();
  assert.equal(requests.length, scoreClickRequestStart + 1);
  assert.equal(requests[scoreClickRequestStart].body.action, "pause");
  respond({
    mode: "playback",
    loaded: true,
    duration: 20,
    position: 6.5,
    playing: false,
    speed: 1,
    sound_enabled: false,
    error: ""
  });
  await flush();
  assert.equal(requests.length, scoreClickRequestStart + 2);
  assert.equal(requests[scoreClickRequestStart + 1].body.action, "pulse_at");
  assert.equal(requests[scoreClickRequestStart + 1].body.value, 6.5);
  respond({
    mode: "playback",
    loaded: true,
    duration: 20,
    position: 6.5,
    playing: false,
    speed: 1,
    sound_enabled: false,
    error: ""
  });
  await scoreClick;
  assert.deepEqual(
    requests.slice(scoreClickRequestStart, scoreClickRequestStart + 2).map((entry) => entry.body.action),
    ["pause", "pulse_at"]
  );
  context.updateScoreMainGuideFromClientPoint = originalUpdateGuide;
  context.drawScoreCanvas = originalDrawScoreCanvas;
  context.isScoreEditorPlaybackMode = originalPlaybackMode;
  vm.runInContext(`
    scoreEditing = null;
    scoreStaffEditing = null;
    scoreEditorPlaybackMode = "edit";
    scoreEditorPlaybackState = null;
    scoreMainGuidePoint = null;
  `, context);
  slider.events.get("pointerdown")();
  slider.value = 8;
  slider.events.get("input")();
  windowEvents.get("pointerup")();
  assert.equal(requests.at(-1).body.value, 8);
  respond({ ...playback, position: 8, playing: true });
  await flush();
  assert.match(element("pianoTime").textContent, /^Play.*00:08\.00/);
  const invalid = context.pianoCommand("speed", 3);
  respond({ error: "Velocidad fuera de rango." }, false);
  assert.equal(await invalid, null);
  assert.equal(element("pianoError").textContent, "Velocidad fuera de rango.");
  context.syncPianoControls(playback);
  assert.equal(element("pianoError").textContent, "Velocidad fuera de rango.");
  const stream = element("stream");
  stream.src = "/stream/editor";
  context.state = { execution_mode: true, piano: { source_mode: "score" } };
  context.syncPianoControls({ ...playback, source_mode: "score", active_score_id: "" });
  context.renderScoreExecutionViewer();
  assert.equal(stream.src, "");
  const mainTransportBody = element("mainTransportBody");
  mainTransportBody.hidden = true;
  context.toggleScoreExecImmersiveMode();
  assert.equal(bodyClasses.has("score-exec-immersive"), true);
  assert.equal(mainTransportBody.hidden, false);
  assert.equal(element("scoreExecImmersiveToggle").getAttribute("aria-pressed"), "true");
  await context.toggleScoreExecFullscreenMode();
  assert.equal(documentObj.fullscreenElement, documentObj.documentElement);
  assert.equal(element("scoreExecFullscreenToggle").getAttribute("aria-pressed"), "true");
  assert.equal(cssVars.get("--score-exec-transport-height"), "170px");
  assert.ok(wakeLockRequests >= 1);
  await context.toggleScoreExecFullscreenMode();
  assert.equal(documentObj.fullscreenElement, null);
  assert.equal(element("scoreExecFullscreenToggle").getAttribute("aria-pressed"), "false");
  context.state = { execution_mode: false, piano: { source_mode: "midi" } };
  context.renderScoreExecutionViewer();
  assert.equal(bodyClasses.has("score-exec-immersive"), false);
  assert.equal(element("scoreExecImmersiveToggle").getAttribute("aria-pressed"), "false");
  assert.match(stream.src, /^\/stream\/editor\?_=/);
  const pagedScore = {
    page_count: 2,
    systems_per_page: 5,
    time_signature: [4, 4],
    events: [
      { id: "evt-1", page: 1, start_beat: 2, duration_beats: 1, note_type: "quarter", staff: "treble", pitch: 60 },
      { id: "evt-2", page: 1, start_beat: 4, duration_beats: 1, note_type: "quarter", staff: "treble", pitch: 64 }
    ]
  };
  const typeMap = { quarter: { is_rest: false, beats: 1 } };
  const palette = {
    left_upcoming_color: "#ffd28a",
    left_active_color: "#ff6b00",
    right_upcoming_color: "#a8dcff",
    right_active_color: "#0066ff"
  };
  const markerLabels = [];
  const markerContext = {
    save() {},
    restore() {},
    beginPath() {},
    moveTo() {},
    lineTo() {},
    stroke() {},
    fillText(value) { markerLabels.push(String(value)); },
    set strokeStyle(_value) {},
    set lineWidth(_value) {},
    set lineCap(_value) {},
    set lineJoin(_value) {},
    set fillStyle(_value) {},
    set font(_value) {},
    set textAlign(_value) {},
    set textBaseline(_value) {}
  };
  if (typeof context.safeColor !== "function") {
    context.safeColor = (value, fallback = "") => {
      if (typeof value === "string" && value.trim()) {
        return value;
      }
      return String(fallback || "");
    };
  }
  context.drawScoreStaffGroupMarker(markerContext, {
    trebleTop: 80,
    bassBottom: 170,
    staffLineLeft: 60,
    spacing: 10,
    systemGlobalIndex: 3
  }, {
    symbolScale: 1
  });
  assert.deepEqual(markerLabels, ["4"]);
  assert.equal(context.scoreStemDownFromStep(3), false);
  assert.equal(context.scoreStemDownFromStep(4), true);
  assert.equal(context.scoreEventStemDown({}, 5), true);
  assert.equal(context.scoreEventStemDown({ stem_down: false }, 6), false);
  const guideGeometry = {
    xLeft: 100,
    xRight: 500,
    beatsInSystem: 8,
    staffBottom: 220,
    spacing: 20
  };
  const guideCenter = {
    x: 300,
    rawX: 300,
    step: 4,
    inAccidentalZone: false
  };
  assert.equal(context.scoreStaffGuideCurrentBeat(guideCenter, guideGeometry), 4);
  const shiftedGuide = context.scoreStaffGuideShiftRawPoint(guideCenter, guideGeometry, 1, 1);
  assert.equal(shiftedGuide.rawX, 350);
  assert.equal(shiftedGuide.rawY, 170);
  const shiftedGuideClamped = context.scoreStaffGuideShiftRawPoint(guideCenter, guideGeometry, -20, 0);
  assert.equal(shiftedGuideClamped.rawX, 100);
  const accidentalZoneGuide = {
    x: 92,
    rawX: 88,
    step: 3,
    inAccidentalZone: true
  };
  const accidentalZoneShifted = context.scoreStaffGuideShiftRawPoint(accidentalZoneGuide, guideGeometry, 0, 1);
  assert.equal(accidentalZoneShifted.rawX, 88);
  assert.equal(context.scorePitchFromNaturalAndAccidental(62, "flat"), 61);
  assert.equal(context.scorePitchFromNaturalAndAccidental(60, "flat"), null);
  assert.equal(context.scorePitchFromNaturalAndAccidental(60, "sharp"), 61);
  assert.equal(context.scoreDisplayPitchForEvent({ pitch: 61, accidental: "flat" }, 60), 62);
  assert.equal(context.scoreDisplayPitchForEvent({ pitch: 61, accidental: "sharp" }, 60), 60);
  const noCollisionShift = context.scoreResolveAccidentalCollisionX({
    noteX: 120,
    noteY: 100,
    rowX: 90,
    rowY: 100,
    noteHeadX: 130,
    spacing: 10,
    symbolScale: 1
  });
  assert.equal(noCollisionShift.noteX, 120);
  const collisionShift = context.scoreResolveAccidentalCollisionX({
    noteX: 92,
    noteY: 100,
    rowX: 90,
    rowY: 100,
    noteHeadX: 100,
    spacing: 10,
    symbolScale: 1
  });
  assert.ok(collisionShift.noteX > 92);
  assert.ok(collisionShift.noteX <= 100);
  const staggeredRows = context.scoreStaffLineAccidentalXByStep(
    [{ step: 0 }, { step: 1 }, { step: 2 }],
    100,
    10,
    1
  );
  const firstStaggerX = staggeredRows.get(0);
  const secondStaggerX = staggeredRows.get(1);
  const thirdStaggerX = staggeredRows.get(2);
  const expectedShift = Math.max(8, 10 * 0.95) * 1.5;
  assert.ok(Math.abs(firstStaggerX - (100 - expectedShift)) < 1e-9);
  assert.ok(Math.abs(secondStaggerX - (100 + expectedShift)) < 1e-9);
  assert.ok(Math.abs(thirdStaggerX - (100 - expectedShift)) < 1e-9);
  const ruleScore = {
    systems_per_page: 5,
    time_signature: [4, 4],
    upper_clef: "sol",
    lower_clef: "fa",
    staff_line_accidentals: [],
    events: [
      { id: "rule-1", page: 0, start_beat: 0, duration_beats: 1, note_type: "quarter", staff: "treble", pitch: 62, accidental: "natural" },
      { id: "rule-2", page: 0, start_beat: 1, duration_beats: 1, note_type: "quarter", staff: "treble", pitch: 64, accidental: "natural" }
    ]
  };
  const rowStep = context.scoreStepsFromPitch(64, 62);
  const applyRule = context.scoreApplyStaffLineAccidentalRule(ruleScore, 0, "treble", rowStep, "flat");
  assert.equal(applyRule.ok, true);
  assert.equal(ruleScore.events[0].pitch, 61);
  assert.equal(ruleScore.events[0].accidental, "flat");
  assert.equal(ruleScore.staff_line_accidentals.length, 1);
  const secondRowStep = rowStep + 1;
  const applySecondRule = context.scoreApplyStaffLineAccidentalRule(ruleScore, 0, "treble", secondRowStep, "flat");
  assert.equal(applySecondRule.ok, true);
  assert.equal(ruleScore.events[0].accidental, "flat");
  assert.equal(ruleScore.staff_line_accidentals.length, 2);
  const preservedFirstRule = context.scoreStaffLineAccidentalRuleForStep(ruleScore, 0, "treble", rowStep);
  assert.equal(preservedFirstRule.accidental, "flat");
  const removeRule = context.scoreApplyStaffLineAccidentalRule(ruleScore, 0, "treble", rowStep, "natural");
  assert.equal(removeRule.ok, true);
  assert.equal(ruleScore.events[0].pitch, 62);
  assert.equal(ruleScore.events[0].accidental, "natural");
  assert.equal(ruleScore.staff_line_accidentals.length, 1);
  const conflictScore = {
    systems_per_page: 5,
    time_signature: [4, 4],
    upper_clef: "sol",
    lower_clef: "fa",
    staff_line_accidentals: [],
    events: [
      { id: "conf-1", page: 0, start_beat: 0, duration_beats: 1, note_type: "quarter", staff: "treble", pitch: 62, accidental: "natural" },
      { id: "conf-2", page: 0, start_beat: 0, duration_beats: 1, note_type: "quarter", staff: "treble", pitch: 61, accidental: "flat" }
    ]
  };
  const conflictRule = context.scoreApplyStaffLineAccidentalRule(conflictScore, 0, "treble", rowStep, "flat");
  assert.equal(conflictRule.ok, false);
  assert.equal(context.scorePageCount({ page_count: 3, events: [] }), 3);
  assert.equal(context.scoreEventAbsoluteStartBeat(pagedScore.events[0], 80), 82);
  const pagedHighlight = context.buildScoreHighlightMap(pagedScore, typeMap, 82.25);
  assert.equal(pagedHighlight.nextStartByStaff.treble, 84);
  assert.equal(
    context.scoreEventHighlightColor(pagedScore.events[0], typeMap.quarter, pagedHighlight, palette),
    palette.right_active_color
  );
  assert.equal(
    context.scoreEventHighlightColor(pagedScore.events[1], typeMap.quarter, pagedHighlight, palette),
    palette.right_upcoming_color
  );
  context.syncPianoControls({ ...playback, score_symbol_size_offset_percent: 5 });
  const pulseMiddle = context.pulseScoreSymbolSizeOffset();
  respond({ settings: { score_symbol_size_offset_percent: 4.99 } });
  await flush();
  respond({ settings: { score_symbol_size_offset_percent: 5 } });
  await pulseMiddle;
  const middlePulseRequests = requests.slice(-2).map((item) => item.body.settings.score_symbol_size_offset_percent);
  assert.ok(Math.abs(middlePulseRequests[0] - 4.99) < 1e-9);
  assert.ok(Math.abs(middlePulseRequests[1] - 5) < 1e-9);
  context.syncPianoControls({ ...playback, score_symbol_size_offset_percent: -50 });
  const pulseMin = context.pulseScoreSymbolSizeOffset();
  respond({ settings: { score_symbol_size_offset_percent: -49.99 } });
  await flush();
  respond({ settings: { score_symbol_size_offset_percent: -50 } });
  await pulseMin;
  const minPulseRequests = requests.slice(-2).map((item) => item.body.settings.score_symbol_size_offset_percent);
  assert.ok(Math.abs(minPulseRequests[0] - (-49.99)) < 1e-9);
  assert.ok(Math.abs(minPulseRequests[1] - (-50)) < 1e-9);
  context.state = { execution_mode: true, piano: { source_mode: "score" } };
  element("scoreAutoPulseToggle").checked = false;
  assert.equal(await context.runScoreAutoPulseTick(), false);
  assert.equal(element("scoreAutoPulseStatus").hidden, true);
  element("scoreAutoPulseToggle").checked = true;
  context.syncPianoControls({ ...playback, source_mode: "score", score_symbol_size_offset_percent: 5 });
  assert.equal(element("scoreAutoPulseStatus").textContent, "Auto 🔄 activo");
  const autoPulseRequestStart = requests.length;
  const expectedMetronomeEnabled = Boolean(element("pianoMetronomeEnabled").checked);
  const autoPulse = context.runScoreAutoPulseTick();
  respond({
    ...playback,
    source_mode: "score",
    metronome_enabled: expectedMetronomeEnabled
  });
  assert.equal(await autoPulse, true);
  assert.equal(requests.length, autoPulseRequestStart + 1);
  const autoPulseRequest = requests.at(-1);
  assert.equal(autoPulseRequest.body.action, "metronome_enabled");
  assert.equal(autoPulseRequest.body.value, expectedMetronomeEnabled);
  context.state = { execution_mode: false, piano: { source_mode: "midi" } };
  context.refreshScoreAutoPulseStatus();
  assert.equal(element("scoreAutoPulseStatus").textContent, "Auto 🔄 en espera");
  assert.equal(context.pianoTime(59.999), "01:00.00");
  console.log("Web MIDI: coalesced ordered seeks in Play/Pausa, polling and errors OK.");
}
run().catch((error) => { console.error(error); process.exitCode = 1; });
