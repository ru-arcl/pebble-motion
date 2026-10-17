// Parity of docs/js/engine.js with the Python package: tests/fixtures/parity.json
// (scripts/make_parity_fixtures.py) and the demo data in docs/data/examples.js.
"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const ROOT = path.join(__dirname, "..", "..");
const E = require(path.join(ROOT, "docs", "js", "engine.js"));

// Round-trip through JSON so objects from the vm context compare by value.
const plain = (x) => JSON.parse(JSON.stringify(x));

function loadExamples() {
  const window = {};
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "docs", "data", "examples.js"), "utf8"), { window });
  return plain(window.PEBBLE_DATA.examples);
}

test("parity fixtures: verdicts and equivalence classes", () => {
  const recs = JSON.parse(fs.readFileSync(path.join(ROOT, "tests", "fixtures", "parity.json"), "utf8")).records;
  assert.equal(recs.length, 436);
  let checked = 0;
  for (const [k, r] of recs.entries()) {
    const what = `record ${k} (n=${r.graph.n}, rotations=${r.rotations})`;
    assert.deepStrictEqual(E.feasible(r.graph, r.start, r.goal, r.rotations), r.verdict, what);
    assert.deepStrictEqual(E.equivalenceClasses(r.graph, r.start, r.rotations), r.classes, what);
    checked++;
  }
  console.log(`parity: ${checked}/${recs.length} records match Python`);
});

test("demo examples: verdicts, plans and reconfiguration slides", () => {
  const examples = loadExamples();
  assert.equal(examples.length, 8);
  for (const ex of examples) {
    const graph = { n: ex.n, edges: ex.edges };
    for (const mode of ["pmg", "pmr"]) {
      const rot = mode === "pmr";
      const m = ex.modes[mode];
      const what = `${ex.name}/${mode}`;
      assert.deepStrictEqual(E.feasible(graph, ex.start, ex.goal, rot), m.verdict, what);
      if (m.verdict.feasible) assert.ok(Array.isArray(m.plan), `${what}: feasible but no plan`);
      if (m.plan) {
        const end = m.plan.reduce((c, mv) => E.applyMove(graph, c, mv, rot), ex.start);
        assert.deepStrictEqual(end, ex.goal, `${what}: plan`);
      }
      const end = m.reconfig.reduce((c, mv) => E.applyMove(graph, c, mv, rot), ex.start);
      const red = m.verdict.reduction;
      assert.deepStrictEqual(end, red ? red.start_reduced : ex.start, `${what}: reconfig`);
    }
  }
});
