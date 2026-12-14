const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "..", "static", "js", "app.js"), "utf8");
const elements = new Map();
const windowEvents = new Map();
const timers = new Map();
const intervals = [];
const requests = [];
const responses = [];
let timerId = 0;
let stateLoads = 0;

function element(id) {
  if (!elements.has(id)) {
    elements.set(id, {
      value: 0,
      events: new Map(),
      addEventListener(event, callback) { this.events.set(event, callback); }
    });
  }
  return elements.get(id);
}

const context = vm.createContext({
  document: { getElementById: element, activeElement: null },
  window: { addEventListener(event, callback) { windowEvents.set(event, callback); } },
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
  context.syncPianoControls(playback);
  assert.equal(element("pianoCommands").hidden, false);
  const slider = element("pianoPosition");
  slider.events.get("pointerdown")();
  for (const position of [1, 2, 3]) {
    slider.value = position;
    slider.events.get("input")();
  }
  assert.equal(timers.size, 1);
  timers.values().next().value();
  timers.clear();
  assert.equal(requests[0].body.value, 3);
  for (const position of [4, 5]) {
    slider.value = position;
    slider.events.get("input")();
  }
  context.syncPianoControls({ ...playback, position: 1 });
  assert.equal(slider.value, 5);
  respond({ ...playback, position: 3 });
  await flush();
  assert.equal(requests.length, 2);
  assert.equal(requests[1].body.value, 5);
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
  assert.equal(context.pianoTime(59.999), "01:00.00");
  console.log("Web MIDI: coalesced ordered seeks in Play/Pausa, polling and errors OK.");
}
run().catch((error) => { console.error(error); process.exitCode = 1; });
