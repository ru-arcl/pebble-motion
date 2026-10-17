// End-to-end check of the browser demo in headless Chrome over the DevTools protocol.
// Node 22, no dependencies:  node scripts/check_demo.mjs [--shots DIR] [--chrome PATH]
// Plays every map in both modes, exercises the controls and the click puzzle, takes
// screenshots, and exits non-zero on any page error or failed assertion.
import { spawn } from "node:child_process";
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const PAGE = pathToFileURL(join(ROOT, "docs", "index.html")).href;
const arg = (name, dflt) => { const i = process.argv.indexOf(name); return i > 0 ? process.argv[i + 1] : dflt; };
const CHROME = arg("--chrome", "/usr/bin/google-chrome");
const SHOTS = resolve(arg("--shots", join(process.env.CLAUDE_SCRATCH || tmpdir(), "pebble-shots")));
const SPEED = 16; // playback multiplier injected into the speed menu
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function freePort() {
  return new Promise((ok, fail) => {
    const s = createServer();
    s.once("error", fail);
    s.listen(0, "127.0.0.1", () => { const { port } = s.address(); s.close(() => ok(port)); });
  });
}

// ---------- DevTools connection ----------

const port = await freePort();
const profile = mkdtempSync(join(tmpdir(), "pebble-chrome-"));
const chrome = spawn(CHROME, ["--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
  `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, "--window-size=1280,900", "about:blank"],
{ stdio: "ignore" });
let exiting = false;
function shutdown(code) {
  if (exiting) return;
  exiting = true;
  try { chrome.kill("SIGKILL"); } catch { /* already gone */ }
  setTimeout(() => { try { rmSync(profile, { recursive: true, force: true }); } catch { /* busy */ } process.exit(code); }, 300);
}
process.on("SIGINT", () => shutdown(130));

let target = null;
for (let i = 0; i < 300 && !target; i++) {
  try {
    const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    target = list.find((t) => t.type === "page");
  } catch { /* not up yet */ }
  if (!target) await sleep(100);
}
if (!target) { console.error("Chrome DevTools did not come up on port " + port); shutdown(2); await sleep(1e9); }

const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((ok, fail) => { ws.onopen = ok; ws.onerror = () => fail(new Error("websocket failed")); });
let nextId = 0;
const pending = new Map(), waiters = [];
const problems = []; // console errors, exceptions, failed requests
ws.onmessage = (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id) {
    const p = pending.get(m.id);
    pending.delete(m.id);
    if (p) m.error ? p.fail(new Error(p.method + ": " + m.error.message)) : p.ok(m.result);
    return;
  }
  const P = m.params || {};
  if (m.method === "Runtime.exceptionThrown") {
    const d = P.exceptionDetails;
    problems.push("exception: " + ((d.exception && d.exception.description) || d.text));
  } else if (m.method === "Runtime.consoleAPICalled" && (P.type === "error" || P.type === "assert")) {
    problems.push("console." + P.type + ": " + P.args.map((a) => a.value ?? a.description).join(" "));
  } else if (m.method === "Log.entryAdded" && P.entry.level === "error") {
    problems.push("log: " + P.entry.text + (P.entry.url ? " (" + P.entry.url + ")" : ""));
  } else if (m.method === "Network.loadingFailed" && !P.canceled) {
    problems.push("request failed: " + P.errorText + " " + (requests.get(P.requestId) || ""));
  } else if (m.method === "Network.responseReceived" && P.response.status >= 400) {
    problems.push("HTTP " + P.response.status + ": " + P.response.url);
  } else if (m.method === "Network.requestWillBeSent") {
    requests.set(P.requestId, P.request.url);
  }
  for (let i = waiters.length - 1; i >= 0; i--) {
    if (waiters[i].method === m.method) { waiters[i].ok(P); waiters.splice(i, 1); }
  }
};
const requests = new Map();
const send = (method, params = {}) => new Promise((ok, fail) => {
  const id = ++nextId;
  pending.set(id, { ok, fail, method });
  ws.send(JSON.stringify({ id, method, params }));
});
const once = (method) => new Promise((ok) => waiters.push({ method, ok }));

async function js(expr) {
  const r = await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error((r.exceptionDetails.exception && r.exceptionDetails.exception.description) || r.exceptionDetails.text);
  return r.result.value;
}
// Run fn(...args) in the page; fn is serialized, so it must be self-contained.
const call = (fn, ...args) => js(`(${fn})(...${JSON.stringify(args)})`);

async function viewport(width, height, mobile = false) {
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile });
}
async function scheme(value) {
  // Reduced motion keeps the witness pulse from fading a screenshot mid-blink.
  await send("Emulation.setEmulatedMedia", { features: [
    { name: "prefers-color-scheme", value }, { name: "prefers-reduced-motion", value: "reduce" }] });
}
async function open(query = "") {
  const loaded = once("Page.loadEventFired");
  await send("Page.navigate", { url: PAGE + query });
  await loaded;
  await js("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))");
  if (!(await js("!!window.PebbleDemo"))) throw new Error("PebbleDemo missing after load");
}
async function shot(name) {
  const r = await send("Page.captureScreenshot", { format: "png" });
  const file = join(SHOTS, name + ".png");
  writeFileSync(file, Buffer.from(r.data, "base64"));
  shots.push(file);
}
const shots = [];
// A real key press through the input pipeline (focus navigation, default actions), not a synthetic event.
const KEYS = { Enter: [13, "\r"], Tab: [9, ""], ArrowLeft: [37, ""], ArrowUp: [38, ""], ArrowRight: [39, ""], ArrowDown: [40, ""] };
async function press(key) {
  const [vk, text] = KEYS[key];
  await send("Input.dispatchKeyEvent", { type: text ? "keyDown" : "rawKeyDown", key, code: key, windowsVirtualKeyCode: vk, text });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key, code: key, windowsVirtualKeyCode: vk });
}

// ---------- in-page helpers (serialized into the page) ----------

const PAGE_HELPERS = function (speed) {
  const D = window.PebbleDemo, E = window.PebbleEngine;
  const sel = document.getElementById("speed");
  if (!sel.querySelector(`option[value="${speed}"]`)) {
    const o = document.createElement("option");
    o.value = String(speed);
    o.textContent = speed + "×";
    sel.appendChild(o);
  }
  sel.value = String(speed);
  sel.dispatchEvent(new Event("change"));
  const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const ex = (name) => window.PEBBLE_DATA.examples.find((e) => e.name === name);
  const settle = async (ms = 60000) => {
    const t0 = performance.now();
    while (D.isAnimating()) {
      if (performance.now() - t0 > ms) throw new Error("animation did not finish in " + ms + " ms");
      await new Promise((r) => setTimeout(r, 15));
    }
    await new Promise((r) => requestAnimationFrame(r));
  };
  const btn = (id) => document.getElementById(id);
  // A click as a visitor makes it: hit-test the vertex's screen position, then fire the
  // pointer and mouse events on whatever element is on top there.
  const clickVertex = (v) => {
    const hit = document.querySelector(`#stage .hit[data-v="${v}"]`);
    hit.scrollIntoView({ block: "center" });
    const r = hit.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    const el = document.elementFromPoint(x, y);
    if (!el || !document.getElementById("stage").contains(el)) throw new Error("vertex " + v + " is covered by " + (el && el.outerHTML.slice(0, 80)));
    const o = { bubbles: true, cancelable: true, clientX: x, clientY: y, button: 0, view: window };
    el.dispatchEvent(new PointerEvent("pointerdown", o));
    el.dispatchEvent(new MouseEvent("mousedown", o));
    el.dispatchEvent(new PointerEvent("pointerup", o));
    el.dispatchEvent(new MouseEvent("mouseup", o));
    el.dispatchEvent(new MouseEvent("click", o));
  };
  const graph = (e) => ({ n: e.n, edges: e.edges });
  // The app keeps a pebble selected after it moves; Escape clears the selection.
  const deselect = () => document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  window.__check = { D, E, eq, ex, settle, btn, clickVertex, graph, deselect };
};

// Full playback of one map in one mode, through the Play button.
const PLAY = async function (name, mode) {
  const { D, eq, ex, settle, btn } = window.__check;
  const e = ex(name), m = e.modes[mode], out = { notes: [] };
  D.load(name, mode);
  out.verdict0 = eq(D.verdict(), m.verdict);
  if (!out.verdict0) out.notes.push("initial verdict differs from stored data");
  const t0 = performance.now();
  btn("play").click();
  await settle();
  out.ms = Math.round(performance.now() - t0);
  out.moves = (m.plan || m.reconfig).length;
  const cfg = D.config(), v = D.verdict();
  const prog = document.getElementById("progress-text").textContent;
  if (!prog.startsWith(`move ${out.moves} / ${out.moves}`)) out.notes.push("progress reads '" + prog + "'");
  const badge = document.getElementById("badge").textContent;
  if (m.verdict.feasible) {
    out.end = eq(cfg, D.goal()) && v.feasible === true;
    if (!eq(cfg, D.goal())) out.notes.push("playback did not end at the goal");
    if (badge !== "Reachable") out.notes.push("badge reads '" + badge + "'");
    const goalsShown = [...document.querySelectorAll("#stage .goal")].filter((g) => g.style.display !== "none").length;
    if (goalsShown) out.notes.push(goalsShown + " goal rings still shown at the goal");
  } else {
    const want = m.reconfig.length ? m.verdict.reduction.start_reduced : e.start;
    if (!eq(cfg, want)) out.notes.push("infeasible playback did not end at the reduced start");
    const wit = document.querySelectorAll("#stage .pebble.witness").length;
    const marks = document.querySelector("#stage .layer-marks").childElementCount;
    const note = document.getElementById("notice");
    const msg = note.classList.contains("show") ? note.textContent : "";
    out.witness = { pebbles: wit, marks, msg };
    if (!wit && !marks) out.notes.push("no witness highlight");
    if (!msg) out.notes.push("no witness message");
    if (badge !== "Not reachable") out.notes.push("badge reads '" + badge + "'");
    out.end = eq(cfg, want) && v.feasible === false && (wit + marks) > 0 && !!msg;
  }
  return out;
};

// Step forward / back, reset, a clicked slide (with undo) and, with rotations, a clicked rotation.
const INTERACT = async function (name, mode) {
  const { D, E, eq, ex, settle, btn, clickVertex, graph, deselect } = window.__check;
  const e = ex(name), m = e.modes[mode], rot = mode === "pmr", g = graph(e), out = { notes: [] };
  const fail = (s) => out.notes.push(s);
  D.load(name, mode);
  const seq = m.plan || m.reconfig;

  if (seq.length) {
    const c1 = E.applyMove(g, e.start, seq[0], rot), c2 = E.applyMove(g, c1, seq[1] || seq[0], rot);
    btn("fwd").click(); await settle();
    const a = eq(D.config(), c1);
    btn("fwd").click(); await settle();
    const b = seq.length < 2 || eq(D.config(), c2);
    btn("back").click(); await settle();
    const c = eq(D.config(), c1);
    btn("back").click(); await settle();
    const d = eq(D.config(), e.start) && btn("back").disabled;
    out.step = a && b && c && d;
    if (!out.step) fail(`step fwd/back mismatch (${a},${b},${c},${d})`);
    btn("fwd").click(); btn("fwd").click(); await settle(); // the second press lands mid-animation
    btn("reset").click(); await settle();
    out.reset = eq(D.config(), e.start) && document.getElementById("progress-text").textContent.startsWith("move 0 /");
    if (!out.reset) fail("reset did not restore the start");
  } else {
    out.step = btn("fwd").disabled ? "n/a" : false;
    if (out.step === false) fail("forward enabled with nothing to play");
    btn("reset").click(); await settle();
    out.reset = eq(D.config(), e.start);
    if (!out.reset) fail("reset did not restore the start");
  }

  // Slide: the first pebble with an empty neighbour.
  const start = D.config(), at = new Array(e.n).fill(-1);
  start.forEach((v, i) => { at[v] = i; });
  const adj = Array.from({ length: e.n }, () => []);
  e.edges.forEach(([u, v]) => { adj[u].push(v); adj[v].push(u); });
  let mv = null;
  for (let i = 0; i < start.length && !mv; i++) {
    const v = adj[start[i]].filter((w) => at[w] < 0).sort((x, y) => x - y)[0];
    if (v !== undefined) mv = { i, u: start[i], v };
  }
  if (mv) {
    clickVertex(mv.u);
    const selected = document.querySelectorAll("#stage .pebble.selected").length === 1;
    const targets = document.querySelectorAll("#stage .target").length;
    clickVertex(mv.v);
    await settle();
    const after = D.config();
    const want = start.slice(); want[mv.i] = mv.v;
    const prog = document.getElementById("progress-text").textContent;
    const undoOn = !btn("undo").disabled;
    btn("undo").click(); await settle();
    const back = eq(D.config(), start);
    out.slide = selected && targets > 0 && eq(after, want) && /by you/.test(prog) && undoOn && back;
    if (!out.slide) fail(`slide ${mv.u}->${mv.v}: selected=${selected} targets=${targets} moved=${eq(after, want)} progress='${prog}' undo=${undoOn} undone=${back}`);
  } else {
    out.slide = "n/a";
  }

  // An illegal click (non-adjacent empty vertex) must leave the configuration alone.
  if (mv) {
    const far = at.findIndex((o, w) => o < 0 && w !== mv.v && adj[mv.u].indexOf(w) < 0);
    if (far >= 0) {
      deselect(); clickVertex(mv.u); clickVertex(far); await settle();
      if (!eq(D.config(), start)) fail("an illegal click changed the configuration");
    }
  }
  deselect();

  if (rot) {
    // Rotation: an edge of a fully occupied simple cycle.
    const full = E.simpleCycles(g).filter((c) => c.every((v) => at[v] >= 0)).sort((a, b) => a.length - b.length)[0];
    if (full) {
      const [u, v] = full;
      clickVertex(u); clickVertex(v);
      await settle();
      const after = D.config();
      const moved = after.map((w, i) => w !== start[i] ? start[i] : -1).filter((w) => w >= 0).sort((a, b) => a - b);
      const cyc = E.simpleCycles(g).some((c) => c.every((w) => at[w] >= 0) && eq(c.slice().sort((a, b) => a - b), moved));
      out.rotate = after[at[u]] === v && cyc;
      if (!out.rotate) fail(`rotation ${u}->${v} gave ${JSON.stringify(after)}`);
      btn("undo").click(); await settle();
      if (!eq(D.config(), start)) fail("undo after rotation did not restore the start");
    } else {
      out.rotate = "n/a";
    }
  } else {
    // Slides only: clicking an occupied neighbour must not move anything.
    const pair = e.edges.find(([u, v]) => at[u] >= 0 && at[v] >= 0);
    if (pair) {
      clickVertex(pair[0]); clickVertex(pair[1]); await settle();
      deselect();
      if (!eq(D.config(), start)) fail("slides-only click on an occupied vertex moved a pebble");
    }
  }
  btn("reset").click(); await settle();
  return out;
};

// First pebble (in id order) with an empty neighbour in the current configuration.
const FREE_SLIDE = function () {
  const { D, ex } = window.__check;
  const e = ex(document.getElementById("map").value), cfg = D.config(), at = new Array(e.n).fill(-1);
  cfg.forEach((v, i) => { at[v] = i; });
  for (let i = 0; i < cfg.length; i++) {
    const nb = e.edges.filter((ed) => ed.includes(cfg[i])).map((ed) => ed[0] === cfg[i] ? ed[1] : ed[0]).filter((w) => at[w] < 0).sort((x, y) => x - y);
    if (nb.length) return { i, u: cfg[i], v: nb[0] };
  }
  return null;
};

// Your moves after stepping back past the first of them: the "by you" count must stay
// equal to the moves after the branch point, and Undo must lead back to the preset.
const BRANCH = async function () {
  const { D, settle, btn, clickVertex, deselect } = window.__check;
  const free = window.__freeSlide, out = { notes: [] }, prog = () => document.getElementById("progress-text").textContent;
  const slide = async () => {
    const mv = free();
    if (!mv) throw new Error("no free slide at " + JSON.stringify(D.config()));
    deselect(); clickVertex(mv.u); clickVertex(mv.v); await settle(); deselect();
  };
  D.load("tree", "pmg");
  const N0 = +prog().match(/\/ (\d+)/)[1];
  for (let k = 0; k < 3; k++) { btn("fwd").click(); await settle(); }
  await slide(); // yours from move 3
  const a = prog();
  if (!/^move 4 \/ 4 · 1 by you/.test(a)) out.notes.push("after one move of yours: '" + a + "'");
  for (let k = 0; k < 3; k++) { btn("back").click(); await settle(); }
  const before = D.config();
  await slide(); // back at move 1, before your first move: yours now start at move 1
  const b = prog(), m = b.match(/^move (\d+) \/ (\d+) · (-?\d+) by you/);
  out.after = b;
  if (!m || +m[3] < 1 || m[1] !== "2" || m[2] !== "2" || m[3] !== "1") out.notes.push("after stepping back and moving: '" + b + "'");
  if (btn("undo").disabled) out.notes.push("undo disabled after stepping back and moving");
  btn("undo").click(); await settle();
  const c = prog();
  if (JSON.stringify(D.config()) !== JSON.stringify(before) || !c.startsWith("move 1 / " + N0) || /by you/.test(c))
    out.notes.push("undo did not restore the preset at move 1: '" + c + "'");
  if (!btn("undo").disabled) out.notes.push("undo still enabled back on the preset");
  btn("reset").click(); await settle();
  return out;
};

// The witness of an infeasible preset appears when its last move is reached by stepping,
// and again when Play (pressed at the end) restarts and finishes.
const STEP_WITNESS = async function (name, mode) {
  const { D, settle, btn } = window.__check;
  const out = { notes: [] };
  const seen = (when) => {
    const wit = document.querySelectorAll("#stage .pebble.witness").length + document.querySelector("#stage .layer-marks").childElementCount;
    const note = document.getElementById("notice");
    if (!wit) out.notes.push("no witness highlight " + when);
    if (!note.classList.contains("show") || !note.textContent) out.notes.push("no witness message " + when);
  };
  D.load(name, mode);
  const N = window.__check.ex(name).modes[mode].reconfig.length;
  D.seek(N - 1); await settle();
  if (document.querySelectorAll("#stage .pebble.witness").length) out.notes.push("witness shown before the last move");
  btn("fwd").click(); await settle();
  seen("after stepping to the end");
  document.getElementById("notice").classList.remove("show");
  btn("play").click(); await settle();
  if (!document.getElementById("progress-text").textContent.startsWith(`move ${N} / ${N}`)) out.notes.push("play at the end did not replay to the end");
  seen("after replaying from the end");
  btn("reset").click(); await settle();
  return out;
};

const LAYOUT = function () {
  const doc = document.documentElement, st = document.getElementById("stage").getBoundingClientRect();
  const box = document.getElementById("stage-scroll"), hint = document.getElementById("scroll-hint");
  const bad = [...document.querySelectorAll("body *")].filter((el) => {
    const r = el.getBoundingClientRect();
    return r.width && (r.right > doc.clientWidth + 0.5 || r.left < -0.5) && !el.closest("svg defs") && getComputedStyle(el).position !== "absolute";
  }).map((el) => el.tagName.toLowerCase() + (el.id ? "#" + el.id : el.className && typeof el.className === "string" ? "." + el.className.split(" ")[0] : ""));
  return { scrollWidth: doc.scrollWidth, clientWidth: doc.clientWidth, stageW: Math.round(st.width), stageH: Math.round(st.height),
    boxW: Math.round(box.getBoundingClientRect().width), scrolls: box.scrollWidth > box.clientWidth + 1, hint: !hint.hidden, overflow: bad.slice(0, 5) };
};

// ---------- run ----------

const rows = [];
const failures = [];
let status = 0;
try {
  mkdirSync(SHOTS, { recursive: true });
  await Promise.all(["Page.enable", "Runtime.enable", "Log.enable", "Network.enable"].map((m) => send(m)));
  await viewport(1280, 900);
  await scheme("light");
  await open();
  await call(PAGE_HELPERS, SPEED);
  const maps = await js("PebbleDemo.maps()");
  if (maps.length !== 8) failures.push(`expected 8 maps, got ${maps.length}`);

  for (const name of maps) {
    for (const mode of ["pmg", "pmr"]) {
      const p = await call(PLAY, name, mode);
      const lay = await call(LAYOUT);
      if (lay.scrollWidth > lay.clientWidth) p.notes.push("horizontal overflow at 1280 px: " + lay.overflow.join(" "));
      await js("window.scrollTo(0, 0)");
      await shot(`light-${name}-${mode}`);
      const k = await call(INTERACT, name, mode);
      const notes = [...p.notes, ...k.notes];
      const ok = p.end && p.verdict0 && k.notes.length === 0 && p.notes.length === 0;
      rows.push({ name, mode, verdict: (await js(`window.__check.ex(${JSON.stringify(name)}).modes.${mode}.verdict.feasible`)) ? "yes" : "no",
        moves: p.moves, ms: p.ms, end: p.end, step: k.step, reset: k.reset, slide: k.slide, rotate: k.rotate ?? "-", ok, notes });
      if (!ok) failures.push(`${name}/${mode}: ${notes.join("; ")}`);
    }
  }

  // Your moves after stepping back, and the witness reached by stepping.
  await js(`window.__freeSlide = ${FREE_SLIDE}`);
  const br = await call(BRANCH);
  br.notes.forEach((n) => failures.push("branch: " + n));
  const sw = await call(STEP_WITNESS, "rooms", "pmg");
  sw.notes.forEach((n) => failures.push("step witness rooms/pmg: " + n));

  // Keyboard: Tab into the graph (one stop), Enter picks a pebble, arrows move between
  // vertices, Enter on an empty neighbour slides it. A fresh page: no recent pointer input.
  await open("?map=tree&mode=pmg");
  await call(PAGE_HELPERS, SPEED);
  await js(`window.__freeSlide = ${FREE_SLIDE}`);
  {
    const kb = (s) => failures.push("keyboard: " + s);
    const active = () => js("(() => { const a = document.activeElement; return a && a.getAttribute ? { v: a.getAttribute('data-v'), label: a.getAttribute('aria-label') || '', role: a.getAttribute('role') } : null; })()");
    const stops = await js("document.querySelectorAll('#stage .hit[tabindex=\"0\"]').length");
    if (stops !== 1) kb(stops + " tab stops in the graph");
    await js("document.getElementById('color-class').focus()");
    await press("Tab");
    const first = await active();
    if (!first || first.v === null || first.role !== "button") kb("Tab from the last setting did not reach a vertex: " + JSON.stringify(first));
    await press("ArrowRight");
    const moved = await active();
    if (!moved || moved.v === null || moved.v === first.v) kb("ArrowRight did not move between vertices: " + JSON.stringify(moved));
    const cfg0 = await js("PebbleDemo.config()"), prog0 = await js("document.getElementById('progress-text').textContent");
    if (cfg0.join() !== (await js("PebbleDemo.config()")).join() || !prog0.startsWith("move 0 /")) kb("arrows inside the graph stepped the playback");
    const mv = await js("window.__freeSlide()");
    await js(`document.querySelector('#stage .hit[data-v="${mv.u}"]').focus()`);
    await press("Enter");
    const sel = await active();
    if (!/, selected/.test(sel.label)) kb(`Enter on pebble ${mv.i + 1} did not select it: '${sel.label}'`);
    const tgt = await js(`document.querySelector('#stage .hit[data-v="${mv.v}"]').getAttribute('aria-label')`);
    if (!/, move here/.test(tgt)) kb(`target vertex ${mv.v} not announced as a move: '${tgt}'`);
    await js(`document.querySelector('#stage .hit[data-v="${mv.v}"]').focus()`);
    await press("Enter");
    await js("window.__check.settle()");
    const cfg1 = await js("PebbleDemo.config()"), want = cfg0.slice();
    want[mv.i] = mv.v;
    const prog1 = await js("document.getElementById('progress-text').textContent");
    if (cfg1.join() !== want.join()) kb(`Enter on vertex ${mv.v} did not slide pebble ${mv.i + 1}: ${JSON.stringify(cfg1)}`);
    if (!/1 by you/.test(prog1)) kb("progress after a keyboard move reads '" + prog1 + "'");
    await js("window.scrollTo(0, 0)");
    await shot("keyboard-tree-pmg");
  }

  // Dark theme: explicit data-theme and the system preference (auto).
  const dark = [["fifteen", "pmg", "theme=dark&t=1"], ["rooms", "pmg", "theme=dark&t=99"], ["molecule", "pmr", "theme=dark&t=99"],
    ["sparse", "pmr", "theme=dark&t=99"], ["tree", "pmg", "t=99"], ["bracelet", "pmg", "t=1"], ["theta", "pmr", "t=2.5"]];
  await scheme("dark");
  for (const [name, mode, q] of dark) {
    if (q.includes("theme=")) await scheme("light"); else await scheme("dark");
    await open(`?map=${name}&mode=${mode}&${q}`);
    const bg = await js("getComputedStyle(document.body).backgroundColor");
    if (bg !== "rgb(19, 21, 25)") failures.push(`dark ${name}: body background ${bg}`);
    await shot(`dark-${name}-${mode}${q.includes("theme=") ? "" : "-auto"}`);
  }

  // Phone width: no horizontal page scroll, the stage's scroll box fits (a wide map scrolls
  // inside it, with the hint shown), and the whole page as one image.
  await scheme("light");
  const phone = [["fifteen", "pmr", "t=3"], ["rooms", "pmg", "t=99"], ["molecule", "pmg", "t=1"], ["tree", "pmr", "t=99"],
    ["sparse", "pmg", "t=12.4"], ["bracelet", "pmr", "theme=dark&t=4"],
    ["fifteen", "pmr", "t=3", 320], ["rooms", "pmg", "t=99", 320], ["molecule", "pmg", "t=1", 320]];
  for (const [name, mode, q, w = 390] of phone) {
    const tag = `${w === 390 ? "phone" : "phone" + w} ${name}/${mode}`, file = `${w === 390 ? "phone" : "phone" + w}-${name}-${mode}`;
    await viewport(w, 844, true);
    await open(`?map=${name}&mode=${mode}&${q}`);
    const lay = await call(LAYOUT);
    if (lay.scrollWidth > w) failures.push(`${tag}: scrollWidth ${lay.scrollWidth} (${lay.overflow.join(" ")})`);
    if (lay.boxW > w - 16) failures.push(`${tag}: stage scroll box ${lay.boxW}px wide`);
    if (lay.scrolls !== lay.hint) failures.push(`${tag}: stage ${lay.scrolls ? "scrolls" : "fits"} but the scroll hint is ${lay.hint ? "shown" : "hidden"}`);
    await shot(file);
    const h = await js("document.documentElement.scrollHeight");
    await viewport(w, h, true);
    await shot(`${file}-full`);
  }
  // Resizing the window re-lays out the labels for the new scale.
  await viewport(1280, 900);
  await open("?map=tree&mode=pmg");
  const fs = () => js("+document.querySelector('#stage .goal-label').getAttribute('font-size')");
  const wide = await fs();
  await viewport(390, 844, true);
  await js("new Promise((r) => setTimeout(r, 100))");
  const narrow = await fs();
  if (!(narrow > wide)) failures.push(`labels not re-laid out on resize (${wide} -> ${narrow})`);
  // Tablet / small laptop: one column, no horizontal scroll.
  for (const [name, mode] of [["rooms", "pmr"], ["molecule", "pmg"]]) {
    await viewport(960, 800);
    await open(`?map=${name}&mode=${mode}&t=99`);
    const lay = await call(LAYOUT);
    if (lay.scrollWidth > lay.clientWidth) failures.push(`960 ${name}/${mode}: scrollWidth ${lay.scrollWidth} (${lay.overflow.join(" ")})`);
    await shot(`w960-${name}-${mode}`);
  }
  // Stage-only view used for recordings.
  await viewport(960, 720);
  await open("?map=molecule&mode=pmr&ui=stage&t=4.5");
  await shot("stage-molecule-pmr");
  // A clicked selection at phone width (touch-sized targets).
  await viewport(390, 844, true);
  await open("?map=fifteen&mode=pmr");
  await call(PAGE_HELPERS, SPEED);
  await js("window.__check.clickVertex(PebbleDemo.config()[5])");
  await js("window.scrollTo(0, 0)");
  await shot("phone-fifteen-pmr-selected");
} catch (err) {
  failures.push("driver: " + (err && err.stack || err));
}

// ---------- report ----------

const fmt = (x) => x === true ? "ok" : x === false ? "FAIL" : String(x);
const head = ["map", "mode", "reach", "moves", "play ms", "end", "step", "reset", "slide", "rotate", "result"];
const body = rows.map((r) => [r.name, r.mode, r.verdict, r.moves, r.ms, fmt(r.end), fmt(r.step), fmt(r.reset), fmt(r.slide), fmt(r.rotate), r.ok ? "PASS" : "FAIL"].map(String));
const widths = head.map((h, i) => Math.max(h.length, ...body.map((b) => b[i].length)));
const line = (cells) => cells.map((c, i) => c.padEnd(widths[i])).join("  ");
console.log(line(head));
console.log(widths.map((w) => "-".repeat(w)).join("  "));
body.forEach((b) => console.log(line(b)));
console.log(`\n${shots.length} screenshots in ${SHOTS}`);
if (problems.length) console.log("\nPage problems:\n  " + [...new Set(problems)].join("\n  "));
if (failures.length) console.log("\nFailures:\n  " + failures.join("\n  "));
status = problems.length || failures.length ? 1 : 0;
console.log(`\n${status ? "FAILED" : "PASSED"}: ${rows.filter((r) => r.ok).length}/${rows.length} map-modes, ${problems.length} page problems, ${failures.length} failures`);
ws.close();
shutdown(status);
