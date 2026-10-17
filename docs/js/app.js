// Browser demo: draws an example, plays its preset plan, and lets the visitor move
// pebbles while PebbleEngine re-decides reachability after every move.
(function () {
  "use strict";

  var DATA = window.PEBBLE_DATA || { examples: [] };
  var E = window.PebbleEngine;
  var EX = DATA.examples;
  var NS = "http://www.w3.org/2000/svg";
  var MOVE_MS = 350;
  var U = 100; // SVG user units per shortest edge
  var PALETTE = 8;
  var MAX_PX = 1.25; // CSS px per user unit at most
  var MIN_PX = 0.4; // and at least: 12 px pebble numbers, 40 px touch targets; wider maps scroll sideways
  var TOUCH = 20; // CSS px radius of a vertex's hit area, where neighbours leave room for it

  var CASES = {
    trivial: "Trivial", full: "Fully occupied", tree: "Tree", cycle: "Cycle", "one-hole": "One hole",
    "two-edge-connected": "2-edge-connected", sparse: "Sparse", contraction: "Room contraction",
    skeleton: "Skeleton tree", components: "Several components"
  };
  var KINDS = {
    cycle: "cyclic shifts only", theta0: "θ₀: a group of order 120", alternating: "even permutations only",
    symmetric: "every permutation", component: "pebbles must stay inside"
  };

  var $ = function (id) { return document.getElementById(id); };
  var ui = {
    stage: $("stage"), stageScroll: $("stage-scroll"), scrollHint: $("scroll-hint"), map: $("map"), speed: $("speed"), play: $("play"), back: $("back"), fwd: $("fwd"),
    reset: $("reset"), undo: $("undo"), showGoal: $("show-goal"), colorClass: $("color-class"),
    theme: $("theme"), progressText: $("progress-text"), progressBar: $("progress-bar"), notice: $("notice"),
    title: $("map-title"), badge: $("badge"), verdict: $("verdict"), verdictTitle: $("verdict-title"),
    caseName: $("case-name"), reason: $("reason"), classes: $("classes"), groupsCard: $("groups-card"),
    groupsTitle: $("groups-title"), groups: $("groups"), idea: $("idea")
  };

  var S = {
    ex: null, mode: "pmg", rot: false, graph: null, P: [], adj: [], cycles: [], cyclesByEdge: {},
    script: [], seq: [], configs: [], pos: 0, frac: 0, userFrom: null,
    anim: null, playing: false, speed: 1, witnessOn: false, selected: -1,
    verdict: null, classes: [], classOf: [], hover: null, groupsSig: null, nodes: null, box: null, labels: [],
    nn: [], focusV: 0, lastRot: null
  };

  function svg(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  // Unchanged text is left alone so the aria-live verdict only speaks on real changes.
  function setText(el, t) { if (el.textContent !== t) el.textContent = t; }
  function f(x) { return Math.round(x * 100) / 100; }
  function ease(t) { return t < 0.5 ? 2 * t * t : 1 - 2 * (1 - t) * (1 - t); }
  function vname(v) { return S.ex.vertex_names ? S.ex.vertex_names[v] : null; }
  function edgeKey(u, v) { return u < v ? u + "," + v : v + "," + u; }
  function diverged() { return S.userFrom !== null; }
  function presetFeasible() { return S.ex.modes[S.mode].verdict.feasible; }

  // ---------- loading ----------

  function load(name, mode) {
    var ex = EX.filter(function (e) { return e.name === name; })[0] || EX[0];
    stop();
    hideNotice();
    S.ex = ex;
    S.mode = mode === "pmr" ? "pmr" : "pmg";
    S.rot = S.mode === "pmr";
    S.graph = { n: ex.n, edges: ex.edges };
    S.adj = [];
    for (var v = 0; v < ex.n; v++) S.adj.push([]);
    ex.edges.forEach(function (e) { S.adj[e[0]].push(e[1]); S.adj[e[1]].push(e[0]); });
    S.cycles = E ? E.simpleCycles(S.graph) : [];
    S.cyclesByEdge = {};
    S.cycles.forEach(function (c) {
      for (var i = 0; i < c.length; i++) {
        var k = edgeKey(c[i], c[(i + 1) % c.length]);
        (S.cyclesByEdge[k] = S.cyclesByEdge[k] || []).push(c);
      }
    });
    for (var k in S.cyclesByEdge) S.cyclesByEdge[k].sort(function (a, b) { return a.length - b.length; });
    var m = ex.modes[S.mode];
    S.script = m.plan ? m.plan : m.reconfig;
    S.selected = -1;
    S.hover = null;
    S.lastRot = null;
    S.focusV = ex.start.length ? ex.start[0] : 0;
    resetTimeline();
    try { configAt(S.seq.length); } catch (err) { // keep the legal prefix of a rejected preset
      S.script = S.seq.slice(0, S.configs.length - 1);
      S.seq = S.script.slice();
      setTimeout(function () { notice("Preset plan rejected by the engine: " + err.message); }, 0);
    }
    ui.map.value = ex.name;
    document.querySelector('input[name="mode"][value="' + S.mode + '"]').checked = true;
    ui.title.textContent = ex.title;
    ui.idea.textContent = ex.idea;
    build();
    afterMove();
    syncUrl();
  }

  function resetTimeline() {
    S.seq = S.script.slice();
    S.configs = [S.ex.start.slice()];
    S.pos = 0;
    S.frac = 0;
    S.userFrom = null;
    S.witnessOn = false;
  }

  function configAt(k) {
    while (S.configs.length <= k) {
      var j = S.configs.length - 1;
      S.configs.push(E.applyMove(S.graph, S.configs[j], S.seq[j], S.rot));
    }
    return S.configs[k];
  }

  // ---------- drawing ----------

  // Two label directions (radians) in the widest angular gaps between a vertex's edges.
  function freeAngles(v) {
    var p = S.P[v];
    var a = S.adj[v].map(function (u) { return Math.atan2(S.P[u][1] - p[1], S.P[u][0] - p[0]); }).sort(function (x, y) { return x - y; });
    if (!a.length) return [Math.PI / 2, -Math.PI / 4];
    var gaps = a.map(function (x, i) {
      var nx = i + 1 < a.length ? a[i + 1] : a[0] + 2 * Math.PI;
      return { from: x, size: nx - x };
    }).sort(function (g, h) { return h.size - g.size || g.from - h.from; });
    var g = gaps[0];
    if (gaps.length === 1 || g.size >= 2.4) return [g.from + g.size / 3, g.from + 2 * g.size / 3];
    return [g.from + g.size / 2, gaps[1].from + gaps[1].size / 2];
  }

  function build() {
    var ex = S.ex, st = ui.stage;
    while (st.firstChild) st.removeChild(st.firstChild);
    var dmin = Infinity;
    ex.edges.forEach(function (e) {
      var a = ex.pos[e[0]], b = ex.pos[e[1]];
      dmin = Math.min(dmin, Math.hypot(a[0] - b[0], a[1] - b[1]));
    });
    if (!isFinite(dmin) || dmin <= 0) dmin = 1;
    var s = U / dmin;
    S.P = ex.pos.map(function (p) { return [p[0] * s, p[1] * s]; });
    var xs = S.P.map(function (p) { return p[0]; }), ys = S.P.map(function (p) { return p[1]; });
    var pad = 0.6 * U; // clears pebbles, rings and hit areas; labels widen the box in layout()
    S.box = [Math.min.apply(null, xs) - pad, Math.min.apply(null, ys) - pad, Math.max.apply(null, xs) + pad, Math.max.apply(null, ys) + pad];
    S.labels = [];
    // Nearest other vertex: hit areas grow to touch size only as far as this leaves room.
    S.nn = S.P.map(function (p, v) {
      var m = Infinity;
      S.P.forEach(function (q, u) { if (u !== v) m = Math.min(m, Math.hypot(p[0] - q[0], p[1] - q[1])); });
      return m;
    });
    st.setAttribute("aria-label", ex.title + ": graph with " + ex.n + " vertices and " + ex.start.length + " pebbles");

    var L = {};
    ["rooms", "edges", "marks", "vertices", "goals", "pebbles", "targets", "hits"].forEach(function (k) {
      // The drawing is decoration for assistive tech; the hit areas carry the names and states.
      L[k] = svg("g", k === "hits" ? { "class": "layer-hits" } : { "class": "layer-" + k, "aria-hidden": "true" }, st);
    });

    // Rooms: union of the filled cycles of each nontrivial 2-edge-connected component,
    // padded by a round stroke so the room reads as one soft region.
    var struct = E ? E.structure(S.graph) : { teccLabel: [], teccs: [], bridges: [] };
    var lab = struct.teccLabel;
    var inRoom = function (u, v) { return lab[u] >= 0 && lab[u] === lab[v]; };
    var roomW = f(0.62 * U);
    if (S.cycles.length <= 4000) {
      S.cycles.forEach(function (c) {
        svg("polygon", {
          "class": "room", points: c.map(function (v) { return f(S.P[v][0]) + "," + f(S.P[v][1]); }).join(" "),
          "stroke-width": roomW, "stroke-linejoin": "round"
        }, L.rooms);
      });
    }
    ex.edges.forEach(function (e) {
      var a = S.P[e[0]], b = S.P[e[1]], room = inRoom(e[0], e[1]);
      if (room) svg("line", { "class": "room", x1: f(a[0]), y1: f(a[1]), x2: f(b[0]), y2: f(b[1]), "stroke-width": roomW, "stroke-linecap": "round" }, L.rooms);
      svg("line", {
        "class": room ? "room-edge" : "edge", x1: f(a[0]), y1: f(a[1]), x2: f(b[0]), y2: f(b[1]),
        "stroke-width": f(0.045 * U), "stroke-linecap": "round"
      }, L.edges);
    });

    var nodes = { goals: [], goalLabels: [], pebbles: [], hits: [], L: L };
    var anglesFor = [];
    for (var v = 0; v < ex.n; v++) {
      var p = S.P[v], ang = freeAngles(v);
      anglesFor.push(ang);
      svg("circle", { "class": "vertex", cx: f(p[0]), cy: f(p[1]), r: f(0.13 * U), "stroke-width": f(0.035 * U) }, L.vertices);
      if (vname(v) !== null) {
        var t = svg("text", { "class": "vname", "text-anchor": "middle", "dominant-baseline": "central" }, L.vertices);
        t.textContent = vname(v);
        S.labels.push({ el: t, v: v, ang: ang[0], alt: ang[1], base: 0.17 * U, minPx: 10.5, name: true });
      }
      // Hit areas are the keyboard targets too: one tab stop (roving), arrows move between them.
      nodes.hits.push(svg("circle", {
        "class": "hit", cx: f(p[0]), cy: f(p[1]), r: f(0.48 * U), "data-v": v, role: "button",
        tabindex: v === S.focusV ? "0" : "-1"
      }, L.hits));
    }
    ex.goal.forEach(function (g, i) {
      var p = S.P[g], named = vname(g) !== null, ang = anglesFor[g][named ? 1 : 0];
      nodes.goals.push(svg("circle", {
        "class": "goal", cx: f(p[0]), cy: f(p[1]), r: f(0.39 * U), "stroke-width": f(0.03 * U),
        "stroke-dasharray": f(0.075 * U) + " " + f(0.06 * U)
      }, L.goals));
      var t = svg("text", { "class": "goal-label", "text-anchor": "middle", "dominant-baseline": "central" }, L.goals);
      t.textContent = String(i + 1);
      nodes.goalLabels.push(t);
      S.labels.push({ el: t, v: g, ang: ang, alt: anglesFor[g][named ? 0 : 1], base: 0.18 * U, minPx: 12, name: false });
    });
    ex.start.forEach(function (_, i) {
      var g = svg("g", { "class": "pebble" }, L.pebbles);
      var inner = svg("g", {}, g);
      svg("circle", { "class": "mark wit", r: f(0.43 * U), "stroke-width": f(0.075 * U) }, inner);
      svg("circle", { "class": "sel", r: f(0.385 * U), "stroke-width": f(0.05 * U) }, inner);
      svg("circle", { "class": "body", r: f(0.3 * U) }, inner);
      var t = svg("text", { "text-anchor": "middle", "dominant-baseline": "central", "font-size": f((i < 9 ? 0.3 : 0.27) * U), y: f(0.01 * U) }, inner);
      t.textContent = String(i + 1);
      nodes.pebbles.push({ g: g, inner: inner, wit: inner.firstChild });
    });
    S.nodes = nodes;
    layout();
  }

  function rectOverlap(a, b) {
    return Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
  }
  function circleHitsRect(c, rad, r) {
    var dx = Math.max(r[0] - c[0], 0, c[0] - r[2]), dy = Math.max(r[1] - c[1], 0, c[1] - r[3]);
    return dx * dx + dy * dy < rad * rad;
  }
  function segHitsRect(a, b, r) { // Liang-Barsky clip of segment ab against rect r
    var t0 = 0, t1 = 1, dx = b[0] - a[0], dy = b[1] - a[1];
    var p = [-dx, dx, -dy, dy], q = [a[0] - r[0], r[2] - a[0], a[1] - r[1], r[3] - a[1]];
    for (var i = 0; i < 4; i++) {
      if (p[i] === 0) { if (q[i] < 0) return false; continue; }
      var t = q[i] / p[i];
      if (p[i] < 0) { if (t > t1) return false; if (t > t0) t0 = t; } else { if (t < t0) return false; if (t < t1) t1 = t; }
    }
    return true;
  }
  function angDist(a, b) { var d = Math.abs(a - b) % (2 * Math.PI); return d > Math.PI ? 2 * Math.PI - d : d; }

  // Labels are sized for the drawn scale px (CSS px per user unit) and placed greedily, goal
  // numbers first: each tries its preferred gap, then the other gap, then 16 directions, and
  // keeps the spot that collides least with placed labels, other vertices (where pebbles sit)
  // and edges. Returns the drawing's box grown to hold the labels.
  function placeLabels(px) {
    var b = S.box, x0 = b[0], y0 = b[1], x1 = b[2], y1 = b[3], placed = [], dirs = [];
    for (var k = 0; k < 16; k++) dirs.push(k * Math.PI / 8);
    var order = S.labels.slice().sort(function (p, q) { return p.name - q.name; });
    order.forEach(function (l) {
      var fs = Math.min(0.3 * U, Math.max(l.base, l.minPx / px));
      var hide = l.name && l.base * px < 8; // vertex names give way when a map is drawn tiny
      l.el.setAttribute("font-size", f(fs));
      if (!l.name) l.el.setAttribute("stroke-width", f(0.28 * fs));
      l.el.setAttribute("visibility", hide ? "hidden" : "visible");
      if (hide) return;
      var w = 0.62 * fs * l.el.textContent.length, h = 0.8 * fs, o = S.P[l.v], best = null;
      [l.ang, l.alt].concat(dirs).forEach(function (ang, idx) {
        var c = Math.cos(ang), s = Math.sin(ang);
        var d = 0.47 * U + Math.abs(c) * w / 2 + Math.abs(s) * h / 2 + 0.02 * U;
        var x = o[0] + d * c, y = o[1] + d * s, r = [x - w / 2, y - h / 2, x + w / 2, y + h / 2];
        var cost = idx === 0 ? 0 : idx === 1 ? 0.3 : 0.6 + 0.15 * angDist(ang, l.ang);
        for (var i = 0; i < placed.length && (!best || cost < best.cost); i++) cost += 12 * rectOverlap(r, placed[i]) / (w * h);
        var core = [r[0] + 0.15 * h, r[1] + 0.15 * h, r[2] - 0.15 * h, r[3] - 0.15 * h];
        for (var u = 0; u < S.ex.n && (!best || cost < best.cost); u++) if (u !== l.v && circleHitsRect(S.P[u], 0.47 * U, r)) cost += 4;
        S.ex.edges.forEach(function (e) { if (segHitsRect(S.P[e[0]], S.P[e[1]], core)) cost += 1.5; });
        if (!best || cost < best.cost - 1e-9) best = { cost: cost, x: x, y: y, r: r };
      });
      var m = 0.04 * U;
      placed.push([best.r[0] - m, best.r[1] - m, best.r[2] + m, best.r[3] + m]);
      l.el.setAttribute("x", f(best.x));
      l.el.setAttribute("y", f(best.y));
      x0 = Math.min(x0, best.x - w / 2 - 4); x1 = Math.max(x1, best.x + w / 2 + 4);
      y0 = Math.min(y0, best.y - h / 2 - 4); y1 = Math.max(y1, best.y + h / 2 + 4);
    });
    return [x0, y0, x1, y1];
  }

  // Font sizes are in user units, so labels are resized from the drawn scale to stay legible
  // on small screens, and the viewBox grows to hold them. The first pass guesses the scale,
  // the second uses the measured one (the new viewBox changes it a little). Below MIN_PX the
  // stage is drawn at MIN_PX and scrolls sideways inside its card instead of shrinking further.
  function layout() {
    var st = ui.stage, px = MAX_PX, drawn = 0, forced = false, W = 0;
    st.style.width = st.style.height = st.style.maxHeight = "";
    for (var pass = 0; pass < 3; pass++) {
      var b = placeLabels(px), H = b[3] - b[1];
      W = b[2] - b[0];
      st.setAttribute("viewBox", [f(b[0]), f(b[1]), f(W), f(H)].join(" "));
      if (forced) {
        st.style.maxWidth = st.style.maxHeight = "none";
        st.style.width = Math.ceil(W * MIN_PX) + "px";
        st.style.height = Math.ceil(H * MIN_PX) + "px";
        drawn = MIN_PX;
        break;
      }
      st.style.maxWidth = Math.round(W * MAX_PX) + "px"; // small maps should not balloon
      var ctm = st.getScreenCTM();
      drawn = ctm && ctm.a > 0 ? ctm.a : 0;
      if (!drawn || (pass === 1 && drawn >= MIN_PX)) break; // not rendered, or settled
      forced = drawn < MIN_PX;
      px = forced ? MIN_PX : drawn;
    }
    ui.scrollHint.hidden = !(forced && ui.stageScroll.scrollWidth > ui.stageScroll.clientWidth + 1);
    // Touch-sized hit areas, shrunk where they would overlap a neighbour's.
    var touch = TOUCH / (drawn || MAX_PX);
    S.nodes.hits.forEach(function (hit, v) {
      hit.setAttribute("r", f(Math.min(0.5 * S.nn[v], Math.max(0.48 * U, touch))));
    });
  }

  // Pebble positions at move k plus a fraction of move k (already eased).
  function positions(k, e) {
    var cfg = configAt(k);
    var out = cfg.map(function (v) { return S.P[v]; });
    if (e <= 0 || k >= S.seq.length) return out;
    var mv = S.seq[k];
    var lerp = function (a, b) { return [a[0] + (b[0] - a[0]) * e, a[1] + (b[1] - a[1]) * e]; };
    if (mv.type === "slide") {
      out[mv.pebble] = lerp(S.P[mv.from], S.P[mv.to]);
    } else {
      var at = {};
      cfg.forEach(function (v, i) { at[v] = i; });
      var c = mv.cycle;
      for (var j = 0; j < c.length; j++) {
        if (at[c[j]] !== undefined) out[at[c[j]]] = lerp(S.P[c[j]], S.P[c[(j + 1) % c.length]]);
      }
    }
    return out;
  }

  function drawPebbles(k, e) {
    var pts = positions(k, e);
    S.nodes.pebbles.forEach(function (pb, i) {
      pb.g.setAttribute("transform", "translate(" + f(pts[i][0]) + " " + f(pts[i][1]) + ")");
    });
  }

  function drawState() {
    var cfg = configAt(S.pos), color = ui.colorClass.checked;
    var w = S.witnessOn && S.verdict && S.verdict.witness ? S.verdict.witness : null;
    var witPebbles = {};
    if (w && w.pebble !== undefined) witPebbles[w.pebble] = 1;
    if (w && w.occupant !== undefined) witPebbles[w.occupant] = 1;
    S.nodes.pebbles.forEach(function (pb, i) {
      var k = S.classOf[i];
      var cls = "pebble" + (color ? (k < 0 ? " neutral" : " k" + (k % PALETTE)) : "");
      if (i === S.selected) cls += " selected";
      if (witPebbles[i]) cls += " witness";
      pb.g.setAttribute("class", cls);
    });
    var show = ui.showGoal.checked;
    S.ex.goal.forEach(function (g, i) {
      var met = cfg[i] === g;
      S.nodes.goals[i].style.display = show && !met ? "" : "none";
      S.nodes.goalLabels[i].style.display = show && !met ? "" : "none";
    });
    drawMarks(w);
    drawTargets();
    drawPebbles(S.pos, ease(S.frac));
    labelHits(cfg, show);
  }

  // Accessible names for the vertex buttons: "pebble 7 on b1", "empty vertex t3", plus state.
  function labelHits(cfg, show) {
    var at = occupancy(cfg), goalOf = {}, target = {};
    S.ex.goal.forEach(function (g, i) { if (show && cfg[i] !== g) goalOf[g] = i; });
    if (S.selected >= 0 && !S.anim) legalTargets(S.selected).forEach(function (v) { target[v] = 1; });
    S.nodes.hits.forEach(function (hit, v) {
      var name = vname(v) !== null ? vname(v) : String(v + 1);
      var t = at[v] >= 0 ? "pebble " + (at[v] + 1) + " on " + (vname(v) !== null ? name : "vertex " + name) : "empty vertex " + name;
      if (at[v] >= 0 && at[v] === S.selected) t += ", selected";
      if (target[v]) t += at[v] >= 0 ? ", rotate here" : ", move here";
      if (goalOf[v] !== undefined) t += ", goal of pebble " + (goalOf[v] + 1);
      if (hit.getAttribute("aria-label") !== t) hit.setAttribute("aria-label", t);
      var ti = v === S.focusV ? "0" : "-1";
      if (hit.getAttribute("tabindex") !== ti) hit.setAttribute("tabindex", ti);
    });
  }

  function drawMarks(w) {
    var L = S.nodes.L.marks;
    while (L.firstChild) L.removeChild(L.firstChild);
    var block = S.hover || (w && (w.block || w.leaves_component || w.component)) || null;
    if (!block) return;
    var inB = {};
    block.forEach(function (v) { inB[v] = 1; });
    var g = svg("g", { "class": "mark-block-g", opacity: S.hover ? 0.5 : 0.32 }, L);
    S.ex.edges.forEach(function (e) {
      if (!inB[e[0]] || !inB[e[1]]) return;
      var a = S.P[e[0]], b = S.P[e[1]];
      svg("line", { "class": "mark-line", x1: f(a[0]), y1: f(a[1]), x2: f(b[0]), y2: f(b[1]), "stroke-width": f(0.5 * U), "stroke-linecap": "round" }, g);
    });
    block.forEach(function (v) {
      svg("circle", { "class": "mark-dot", cx: f(S.P[v][0]), cy: f(S.P[v][1]), r: f(0.25 * U) }, g);
    });
    S.nodes.blockMark = g;
  }

  function legalTargets(i) {
    var cfg = configAt(S.pos), at = occupancy(cfg), u = cfg[i], out = [];
    S.adj[u].forEach(function (v) {
      if (at[v] < 0 || (S.rot && rotationFor(u, v, at))) out.push(v);
    });
    return out;
  }

  function drawTargets() {
    var L = S.nodes.L.targets;
    while (L.firstChild) L.removeChild(L.firstChild);
    if (S.selected < 0 || S.anim) return;
    var at = occupancy(configAt(S.pos));
    legalTargets(S.selected).forEach(function (v) { // an occupied target means a rotation
      svg("circle", { "class": "target", cx: f(S.P[v][0]), cy: f(S.P[v][1]), r: f((at[v] < 0 ? 0.22 : 0.385) * U), "stroke-width": f(0.035 * U) }, L);
    });
  }

  // ---------- verdict panel ----------

  function occupancy(cfg) {
    var at = [];
    for (var v = 0; v < S.ex.n; v++) at.push(-1);
    cfg.forEach(function (v, i) { at[v] = i; });
    return at;
  }

  function verts(list) {
    if (S.ex.vertex_names) return "{" + list.map(function (v) { return S.ex.vertex_names[v]; }).join(", ") + "}";
    return list.length === S.ex.n ? "(all " + list.length + " vertices)" : "(" + list.length + " vertices)";
  }

  // Engine sentences use 0-based pebble ids and raw vertex lists; show what the stage shows.
  function pretty(s) {
    s = s.replace(/pebble (\d+)/g, function (_, d) { return "pebble " + (+d + 1); })
      .replace(/\[(\d+(?:, \d+)*)\]/g, function (_, l) { return verts(l.split(", ").map(Number)); })
      .replace(/<=/g, "≤").replace(/>=/g, "≥").replace(/theta-0/g, "θ₀");
    if (/^[a-z]{2}/.test(s)) s = s.charAt(0).toUpperCase() + s.slice(1);
    return s + (/[.!?]$/.test(s) ? "" : ".");
  }

  function ranges(nums) {
    var out = [], i = 0;
    while (i < nums.length) {
      var j = i;
      while (j + 1 < nums.length && nums[j + 1] === nums[j] + 1) j++;
      out.push(j - i >= 2 ? nums[i] + "–" + nums[j] : j > i ? nums[i] + ", " + nums[j] : String(nums[i]));
      i = j + 1;
    }
    return out.join(", ");
  }

  function computeVerdict() {
    var cfg = configAt(S.pos);
    try {
      S.verdict = E.feasible(S.graph, cfg, S.ex.goal, S.rot);
      S.classes = E.equivalenceClasses(S.graph, cfg, S.rot);
    } catch (err) {
      S.verdict = { feasible: false, case: "error", reason: "engine error: " + err.message };
      S.classes = cfg.map(function (_, i) { return [i]; });
    }
    S.classOf = cfg.map(function () { return -1; });
    var k = 0;
    S.classes.forEach(function (c) {
      if (c.length < 2) return;
      c.forEach(function (i) { S.classOf[i] = k; });
      k++;
    });
  }

  function renderPanel() {
    var v = S.verdict, yes = !!v.feasible;
    ui.verdict.className = "card verdict " + (yes ? "yes" : "no");
    ui.verdict.querySelector("use").setAttribute("href", yes ? "#i-yes" : "#i-no");
    setText(ui.verdictTitle, yes ? "Reachable" : "Not reachable");
    ui.badge.className = "badge " + (yes ? "yes" : "no");
    ui.badge.textContent = yes ? "Reachable" : "Not reachable";
    setText(ui.caseName, "Case: " + (CASES[v.case] || v.case));
    setText(ui.reason, pretty(v.reason || ""));

    var box = ui.classes, color = ui.colorClass.checked;
    box.textContent = "";
    var singles = [];
    var k = 0;
    S.classes.forEach(function (c) {
      if (c.length < 2) { singles.push(c[0] + 1); return; }
      var chip = document.createElement("span");
      chip.className = "chip " + (color ? "k" + (k % PALETTE) : "plain");
      chip.innerHTML = "<i></i>";
      chip.appendChild(document.createTextNode(ranges(c.map(function (i) { return i + 1; }))));
      box.appendChild(chip);
      k++;
    });
    if (singles.length) {
      var chip = document.createElement("span");
      chip.className = "chip" + (color ? "" : " plain");
      chip.innerHTML = "<i></i><small>alone</small>";
      chip.appendChild(document.createTextNode(ranges(singles.sort(function (a, b) { return a - b; }))));
      box.appendChild(chip);
    }
    if (!S.classes.length) box.textContent = "No pebbles.";

    renderGroups(v);
  }

  function renderGroups(v) {
    var list = ui.groups;
    var rows = [];
    if (v.groups) {
      ui.groupsTitle.textContent = v.case === "full" ? "Rooms (2-edge-connected)" : v.case === "cycle" ? "Cycle" : "Blocks";
      v.groups.forEach(function (g) {
        rows.push({ name: (v.case === "full" ? "Room " : "Block ") + verts(g.vertices), what: KINDS[g.kind] || g.kind, ok: g.ok, vertices: g.vertices });
      });
    } else if (v.parts) {
      ui.groupsTitle.textContent = "Components";
      v.parts.forEach(function (p, i) {
        rows.push({ name: "Component " + (i + 1), what: CASES[p.case] || p.case, ok: p.feasible });
      });
    }
    var sig = JSON.stringify(rows);
    if (sig === S.groupsSig) return; // unchanged: keep the rows (and any hover) as they are
    S.groupsSig = sig;
    S.hover = null;
    list.textContent = "";
    ui.groupsCard.hidden = !rows.length;
    rows.forEach(function (r) {
      var li = document.createElement("li");
      var what = document.createElement("span");
      what.className = "what";
      what.textContent = r.name;
      var small = document.createElement("small");
      small.textContent = r.what;
      what.appendChild(small);
      var st = document.createElement("span");
      st.className = r.ok ? "ok" : "bad";
      st.textContent = r.ok ? "✓ ok" : "✗ fails";
      li.appendChild(what);
      li.appendChild(st);
      if (r.vertices) {
        li.addEventListener("mouseenter", function () { S.hover = r.vertices; drawMarks(null); });
        li.addEventListener("mouseleave", function () { S.hover = null; drawState(); });
      }
      list.appendChild(li);
    });
  }

  function renderControls() {
    var N = S.seq.length, busy = !!S.anim;
    ui.back.disabled = S.pos === 0 && !busy && S.frac === 0;
    ui.fwd.disabled = S.pos >= N;
    ui.undo.disabled = !canUndo();
    ui.play.querySelector("use").setAttribute("href", S.playing ? "#i-pause" : "#i-play");
    ui.play.querySelector(".btn-text").textContent = S.playing ? "Pause" : "Play";
    ui.play.setAttribute("aria-label", S.playing ? "Pause" : "Play");
    var x = Math.min(N, S.pos + S.frac);
    var txt = "move " + S.pos + " / " + N;
    if (diverged()) txt += " · " + (N - S.userFrom) + " by you";
    else if (!presetFeasible()) txt += N ? " · reconfiguration only" : " · no plan exists";
    ui.progressText.textContent = txt;
    ui.progressBar.style.width = (N ? 100 * x / N : 0) + "%";
  }

  function afterMove() {
    computeVerdict();
    renderPanel();
    drawState();
    renderControls();
  }

  // ---------- playback ----------

  function stop() {
    S.playing = false;
    if (S.anim) {
      cancelAnimationFrame(S.anim.raf);
      S.pos = S.anim.to;
      S.anim = null;
      S.frac = 0;
      return true;
    }
    S.frac = 0;
    return false;
  }

  function animate(to) {
    var from = S.pos;
    S.witnessOn = false;
    S.anim = { from: from, to: to, start: performance.now(), raf: 0 };
    renderControls();
    drawTargets();
    S.anim.raf = requestAnimationFrame(tick);
  }

  function tick(now) {
    var a = S.anim;
    if (!a) return;
    var dur = MOVE_MS / S.speed;
    var t = Math.min(1, (now - a.start) / dur);
    var m = Math.min(a.from, a.to), e = ease(t);
    drawPebbles(m, a.to > a.from ? e : 1 - e);
    if (t < 1) { a.raf = requestAnimationFrame(tick); return; }
    S.anim = null;
    S.pos = a.to;
    if (S.playing && S.pos < S.seq.length) {
      afterMove();
      animate(S.pos + 1);
      return;
    }
    var ended = a.to > a.from && S.pos >= S.seq.length; // by Play or by a step: show the witness
    S.playing = false;
    afterMove();
    if (ended) reachedEnd(true);
  }

  function atPresetEnd() { return !diverged() && !presetFeasible() && S.pos >= S.seq.length; }

  function reachedEnd(pulse) {
    if (!atPresetEnd()) return;
    S.witnessOn = true;
    computeVerdict();
    if (pulse) {
      afterMove();
      pulseWitness();
      notice(witnessMessage());
    }
  }

  function witnessMessage() {
    var w = (S.verdict && S.verdict.witness) || {};
    var pre = S.seq.length ? "Rearranged to the reduced start (Theorem 3). " : "";
    if (w.pebble !== undefined && w.occupant !== undefined)
      return pre + "Pebble " + (w.pebble + 1) + " can never trade places with pebble " + (w.occupant + 1) + ".";
    if (w.block) return pre + "The marked block cannot realize the required permutation.";
    if (w.leaves_component || w.component) return pre + "Pebble " + (w.pebble + 1) + " would have to leave the marked region.";
    if (w.fixed) return pre + "Pebble " + (w.pebble + 1) + " can never move.";
    if (w.pebble !== undefined) return pre + "Pebble " + (w.pebble + 1) + " cannot reach its goal.";
    return pre + "The goal is not reachable.";
  }

  function pulseWitness() {
    var els = [];
    S.nodes.pebbles.forEach(function (pb) { if (/\bwitness\b/.test(pb.g.getAttribute("class"))) els.push(pb.wit); });
    var bm = S.nodes.L.marks.firstChild;
    if (bm) els.push(bm);
    els.forEach(function (el) {
      el.classList.remove("pulse");
      void el.getBoundingClientRect();
      el.classList.add("pulse");
    });
  }

  function play() {
    if (S.playing) { S.playing = false; renderControls(); return; }
    stop();
    S.selected = -1;
    if (S.pos >= S.seq.length) {
      if (!S.seq.length) {
        if (atPresetEnd()) reachedEnd(true);
        else notice(diverged() ? "No moves to play." : "Already at the goal.");
        return;
      }
      S.pos = 0;
      afterMove();
    }
    S.playing = true;
    animate(S.pos + 1);
  }

  // One move per step; a static mid-move position (from seek) snaps instead.
  function step(dir) {
    var a = S.anim, snapOnly = S.frac > 0;
    S.playing = false;
    if (a) {
      // Same direction: finish this move at once and animate the next one.
      // Opposite direction: return to where the move began.
      cancelAnimationFrame(a.raf);
      S.anim = null;
      var same = (a.to - a.from) * dir > 0;
      S.pos = same ? a.to : a.from;
      snapOnly = !same;
    } else if (S.frac > 0 && dir > 0) {
      S.pos += 1;
    }
    S.frac = 0;
    if (snapOnly) { afterMove(); return; }
    var to = S.pos + dir;
    if (to < 0 || to > S.seq.length) { afterMove(); return; }
    afterMove();
    animate(to);
  }

  function seek(t) {
    stop();
    var N = S.seq.length, raw = +t || 0;
    t = Math.max(0, Math.min(N, raw));
    S.pos = Math.floor(t);
    S.frac = S.pos < N ? t - S.pos : 0;
    S.witnessOn = atPresetEnd() && (N > 0 || raw > 0); // t > 0 shows the witness when there is nothing to play
    afterMove();
  }

  function playToEnd() {
    stop();
    S.pos = S.seq.length;
    configAt(S.pos);
    S.witnessOn = atPresetEnd();
    afterMove();
  }

  function reset() {
    stop();
    S.selected = -1;
    resetTimeline();
    afterMove();
  }

  function canUndo() { return diverged() && S.pos === S.seq.length && S.pos > S.userFrom && !S.anim; }

  function undo() {
    stop();
    if (!canUndo()) return;
    S.seq.pop();
    S.configs.length = Math.min(S.configs.length, S.seq.length + 1);
    S.pos = S.seq.length;
    if (S.seq.length === S.userFrom) { S.seq = S.script.slice(); S.userFrom = null; }
    afterMove();
  }

  // ---------- puzzle ----------

  // Fully occupied simple cycles through edge uv, shortest first, each oriented to move u to v.
  function rotationsFor(u, v, at) {
    var cs = S.cyclesByEdge[edgeKey(u, v)] || [], all = [];
    for (var j = 0; j < cs.length; j++) {
      var c = cs[j];
      if (!c.every(function (x) { return at[x] >= 0; })) continue;
      var i = c.indexOf(u), L = c.length, out = [];
      var d = c[(i + 1) % L] === v ? 1 : -1;
      for (var k = 0; k < L; k++) out.push(c[((i + d * k) % L + L) % L]);
      all.push(out);
    }
    return all;
  }
  function rotationFor(u, v, at) { return rotationsFor(u, v, at)[0] || null; }

  function rotate(cs, k, u, v) {
    var mv = { type: "rotate", cycle: cs[k] };
    S.lastRot = { move: mv, pebble: S.selected, from: u, to: v, k: k };
    userMove(mv);
    if (cs.length > 1) notice("Cycle " + (k + 1) + " of " + cs.length + " through this edge: click the pebble again for the next.");
  }

  // A second click on the pebble that just rotated swaps that rotation for the next cycle
  // through the same edge. False when there is no such rotation to replace.
  function rotateAgain() {
    var r = S.lastRot;
    if (!r || r.pebble !== S.selected || !canUndo() || S.seq[S.pos - 1] !== r.move) return false;
    var cs = rotationsFor(r.from, r.to, occupancy(configAt(S.pos - 1)));
    if (cs.length < 2) return false;
    S.pos -= 1;
    rotate(cs, (r.k + 1) % cs.length, r.from, r.to);
    return true;
  }

  function userMove(mv) {
    var cfg = configAt(S.pos), next;
    try { next = E.applyMove(S.graph, cfg, mv, S.rot); } catch (err) { refuse(err.message); return; }
    // A move made after stepping back past the first one of yours starts your moves there.
    if (S.userFrom === null || S.pos < S.userFrom) S.userFrom = S.pos;
    S.seq = S.seq.slice(0, S.pos).concat([mv]);
    S.configs.length = S.pos + 1;
    S.configs.push(next);
    animate(S.pos + 1);
  }

  function refuse(msg) {
    notice(msg);
    if (S.selected >= 0) {
      var inner = S.nodes.pebbles[S.selected].inner;
      inner.classList.remove("shake");
      void inner.getBoundingClientRect();
      inner.classList.add("shake");
    }
  }

  function onVertex(v) {
    var interrupted = S.playing || S.anim;
    stop();
    if (interrupted) afterMove();
    var cfg = configAt(S.pos), at = occupancy(cfg);
    if (S.selected < 0) {
      if (at[v] >= 0) S.selected = at[v];
      else notice("Pick a pebble first, then an empty neighbour.");
      drawState();
      return;
    }
    var u = cfg[S.selected];
    if (v === u) { if (!rotateAgain()) { S.selected = -1; drawState(); } return; }
    var adjacent = S.adj[u].indexOf(v) >= 0;
    if (at[v] < 0) {
      if (adjacent) userMove({ type: "slide", pebble: S.selected, from: u, to: v });
      else refuse("A pebble slides only to an adjacent empty vertex.");
      return;
    }
    if (S.rot && adjacent) {
      var cs = rotationsFor(u, v, at);
      if (cs.length) { rotate(cs, 0, u, v); return; }
      notice("No fully occupied cycle through that edge — selected pebble " + (at[v] + 1) + ".");
    } else if (adjacent && !S.rot) {
      notice("Slides only: that vertex is taken. Switch to rotations to turn a full cycle.");
    }
    S.selected = at[v];
    drawState();
  }

  var noticeTimer = 0;
  function hideNotice() { clearTimeout(noticeTimer); ui.notice.classList.remove("show"); }
  function notice(msg) {
    ui.notice.textContent = msg;
    ui.notice.classList.add("show");
    clearTimeout(noticeTimer);
    noticeTimer = setTimeout(function () { ui.notice.classList.remove("show"); }, 2600);
  }

  // ---------- theme, url, wiring ----------

  var THEMES = ["auto", "light", "dark"];
  var theme = "auto";
  function setTheme(t, persist) {
    theme = THEMES.indexOf(t) >= 0 ? t : "auto";
    if (theme === "auto") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", theme);
    var label = "Theme: " + theme + (theme === "auto" ? " (follows system)" : "");
    ui.theme.setAttribute("aria-label", label);
    ui.theme.title = label;
    ui.theme.querySelector("use").setAttribute("href", theme === "auto" ? "#i-auto" : theme === "light" ? "#i-sun" : "#i-moon");
    if (!persist) return;
    try { localStorage.setItem("pebble-theme", theme); } catch (e) { /* storage unavailable */ }
    try { // a ?theme= in the URL would undo the choice on reload
      var q = new URLSearchParams(location.search);
      if (q.has("theme")) { q.set("theme", theme); history.replaceState(null, "", "?" + q.toString()); }
    } catch (e) { /* file:// or sandboxed */ }
  }

  function syncUrl() {
    try {
      var q = new URLSearchParams(location.search);
      q.set("map", S.ex.name);
      q.set("mode", S.mode);
      q.delete("t");
      history.replaceState(null, "", "?" + q.toString());
    } catch (e) { /* file:// or sandboxed: the URL just stays as it is */ }
  }

  // Focus bookkeeping: a control clicked with the mouse keeps focus, which would swallow the
  // keyboard shortcuts, so settings changed by pointer hand focus to the stage, and radios or
  // switches focused by pointer pass Space, arrows and R on. Reached with the keyboard, they
  // keep their own keys.
  var lastPointer = -1e9, pointerFocus = false;
  function recentPointer() { return performance.now() - lastPointer < 1000; }
  function focusStage() { ui.stage.focus({ preventScroll: true }); }

  function setFocusV(v) {
    if (v === S.focusV) return;
    var hits = S.nodes.hits;
    if (hits[S.focusV]) hits[S.focusV].setAttribute("tabindex", "-1");
    hits[v].setAttribute("tabindex", "0");
    S.focusV = v;
  }

  // The vertex nearest to v in screen direction (dx, dy), within about 60 degrees of it.
  function vertexToward(v, dx, dy) {
    var p = S.P[v], best = -1, bestCost = Infinity;
    for (var u = 0; u < S.ex.n; u++) {
      var x = S.P[u][0] - p[0], y = S.P[u][1] - p[1], along = x * dx + y * dy, across = Math.abs(x * dy - y * dx);
      if (u === v || along <= 1e-6 || across > 1.8 * along) continue;
      var cost = (along + 2 * across) * (S.adj[v].indexOf(u) >= 0 ? 0.8 : 1);
      if (cost < bestCost) { bestCost = cost; best = u; }
    }
    return best;
  }
  var NAV = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

  function wire() {
    EX.forEach(function (e) {
      var o = document.createElement("option");
      o.value = e.name;
      o.textContent = e.title;
      ui.map.appendChild(o);
    });
    ["pointerdown", "pointerup"].forEach(function (t) {
      document.addEventListener(t, function () { lastPointer = performance.now(); }, true);
    });
    document.addEventListener("focusin", function () { pointerFocus = recentPointer(); });
    var mapKeyAt = -1e9; // arrow keys on a closed select change it at once: keep focus there
    ui.map.addEventListener("keydown", function (ev) { if (ev.key !== "Enter" && ev.key !== " ") mapKeyAt = performance.now(); });
    ui.map.addEventListener("change", function () {
      load(ui.map.value, S.mode);
      if (performance.now() - mapKeyAt > 150) focusStage();
    });
    document.querySelectorAll('input[name="mode"]').forEach(function (r) {
      r.addEventListener("change", function () {
        if (!r.checked) return;
        load(S.ex.name, r.value);
        if (recentPointer()) focusStage();
      });
    });
    ui.play.addEventListener("click", play);
    ui.back.addEventListener("click", function () { step(-1); });
    ui.fwd.addEventListener("click", function () { step(1); });
    ui.reset.addEventListener("click", reset);
    ui.undo.addEventListener("click", undo);
    ui.speed.addEventListener("change", function () {
      var old = S.speed;
      S.speed = +ui.speed.value || 1;
      if (S.anim) { // keep the current move's progress when the speed changes
        var now = performance.now();
        S.anim.start = now - (now - S.anim.start) * old / S.speed;
      }
    });
    ui.showGoal.addEventListener("change", function () { drawState(); if (recentPointer()) focusStage(); });
    ui.colorClass.addEventListener("change", function () { renderPanel(); drawState(); if (recentPointer()) focusStage(); });
    var relayout = 0;
    window.addEventListener("resize", function () {
      cancelAnimationFrame(relayout);
      relayout = requestAnimationFrame(function () { if (S.nodes) layout(); });
    });
    ui.theme.addEventListener("click", function () { setTheme(THEMES[(THEMES.indexOf(theme) + 1) % 3], true); });
    ui.stage.addEventListener("click", function (ev) {
      var t = ev.target;
      if (t && t.getAttribute && t.getAttribute("data-v") !== null) onVertex(+t.getAttribute("data-v"));
      else if (S.selected >= 0) { S.selected = -1; drawState(); }
    });
    ui.stage.addEventListener("focusin", function (ev) {
      var v = ev.target.getAttribute && ev.target.getAttribute("data-v");
      if (v !== null && v !== undefined) setFocusV(+v);
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.altKey || ev.ctrlKey || ev.metaKey) return;
      var t = ev.target, tag = t && t.tagName, key = ev.key, space = key === " " || key === "Spacebar";
      var v = t && t.getAttribute ? t.getAttribute("data-v") : null;
      if (v !== null && !pointerFocus) { // a vertex reached with the keyboard: pick it, or move on
        if (space || key === "Enter") { ev.preventDefault(); onVertex(+v); return; }
        if (NAV[key]) {
          ev.preventDefault();
          var u = vertexToward(+v, NAV[key][0], NAV[key][1]);
          if (u >= 0) { setFocusV(u); S.nodes.hits[u].focus(); }
          return;
        }
      }
      if (tag === "SELECT" || tag === "TEXTAREA") return; // never take keys from a menu
      if (tag === "INPUT" && (!/^(radio|checkbox)$/.test(t.type) || !(pointerFocus || key === "r" || key === "R"))) return;
      if (space) {
        if (tag === "BUTTON") return;
        ev.preventDefault();
        play();
      } else if (key === "ArrowLeft") { ev.preventDefault(); step(-1); }
      else if (key === "ArrowRight") { ev.preventDefault(); step(1); }
      else if (key === "r" || key === "R") { ev.preventDefault(); reset(); }
      else if (key === "Escape" && S.selected >= 0) { S.selected = -1; drawState(); }
    });
  }

  function fatal(msg) {
    ui.verdict.className = "card verdict no error";
    ui.verdict.setAttribute("role", "alert");
    ui.verdict.querySelector("use").setAttribute("href", "#i-no");
    ui.verdictTitle.textContent = "Demo unavailable";
    ui.reason.textContent = msg + " The interactive demo cannot run; reload the page, or serve docs/ with all its files.";
    ui.badge.className = "badge no";
    ui.badge.textContent = "Unavailable";
    ui.title.textContent = "Demo unavailable";
    ui.progressText.textContent = "not loaded";
    document.querySelectorAll(".settings select, .settings input, .playbar button, .playbar select").forEach(function (el) {
      el.disabled = true;
    });
  }

  function init() {
    var q = new URLSearchParams(location.search);
    var stored = null;
    try { stored = localStorage.getItem("pebble-theme"); } catch (e) { /* ignore */ }
    setTheme(q.get("theme") || stored || "auto", false);
    if (q.get("ui") === "stage") document.body.classList.add("ui-stage");
    if (!E) { fatal("js/engine.js did not load."); return; }
    if (!EX.length) { fatal("data/examples.js did not load."); return; }
    wire();
    load(q.get("map") || EX[0].name, q.get("mode") || "pmg");
    if (q.get("t") !== null) seek(parseFloat(q.get("t")));
  }

  window.PebbleDemo = {
    load: function (name, mode) { load(name, mode || S.mode); },
    seek: seek,
    playToEnd: playToEnd,
    config: function () { return configAt(S.pos).slice(); },
    goal: function () { return S.ex.goal.slice(); },
    verdict: function () { return S.verdict; },
    maps: function () { return EX.map(function (e) { return e.name; }); },
    isAnimating: function () { return !!S.anim || S.playing; }
  };

  init();
})();
