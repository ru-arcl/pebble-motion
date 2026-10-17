// Unit tests of docs/js/engine.js beyond the parity fixtures.
"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");

const E = require(path.join(__dirname, "..", "..", "docs", "js", "engine.js"));

function grid(r, c) {
  const edges = [];
  for (let i = 0; i < r; i++) {
    for (let j = 0; j < c; j++) {
      if (j + 1 < c) edges.push([i * c + j, i * c + j + 1]);
      if (i + 1 < r) edges.push([i * c + j, (i + 1) * c + j]);
    }
  }
  return { n: r * c, edges };
}

const K4 = { n: 4, edges: [[0, 1], [0, 2], [0, 3], [1, 2], [1, 3], [2, 3]] };

test("exposes the contract", () => {
  assert.equal(E.version, "1.0.0");
  assert.equal(globalThis.PebbleEngine, E);
  for (const f of ["feasible", "equivalenceClasses", "applyMove", "simpleCycles", "structure"]) {
    assert.equal(typeof E[f], "function", f);
  }
});

test("applyMove: legal slides and rotations", () => {
  const g = grid(2, 2); // cycle 0-1-3-2
  assert.deepStrictEqual(E.applyMove(g, [0, 1, 3], { type: "slide", pebble: 2, from: 3, to: 2 }, false), [0, 1, 2]);
  assert.deepStrictEqual(E.applyMove(g, [0, 1, 3, 2], { type: "rotate", cycle: [0, 1, 3, 2] }, true), [1, 3, 2, 0]);
  const c = [0, 1, 3];
  E.applyMove(g, c, { type: "slide", pebble: 0, from: 0, to: 2 }, false);
  assert.deepStrictEqual(c, [0, 1, 3], "the input configuration is not modified");
});

test("applyMove: illegal moves throw", () => {
  const g = grid(2, 3); // 0 1 2 / 3 4 5
  const c = [0, 1, 4];
  const bad = [
    [{ type: "slide", pebble: 0, from: 0, to: 1 }, true, /occupied/],
    [{ type: "slide", pebble: 0, from: 0, to: 4 }, true, /not an edge/],
    [{ type: "slide", pebble: 0, from: 3, to: 4 }, true, /is at 0/],
    [{ type: "slide", pebble: 7, from: 0, to: 3 }, true, /no pebble/],
    [{ type: "rotate", cycle: [0, 1, 4, 3] }, true, /not fully occupied/],
    [{ type: "rotate", cycle: [0, 1, 2] }, true, /not an edge/],
    [{ type: "rotate", cycle: [0, 1] }, true, /not a simple cycle/],
    [{ type: "jump" }, true, /unknown move type/],
  ];
  for (const [mv, rot, re] of bad) assert.throws(() => E.applyMove(g, c, mv, rot), re, JSON.stringify(mv));
  assert.throws(() => E.applyMove(g, [0, 1, 4, 3], { type: "rotate", cycle: [0, 1, 4, 3] }, false), /not allowed/);
  assert.deepStrictEqual(E.applyMove(g, [0, 1, 4, 3], { type: "rotate", cycle: [0, 1, 4, 3] }, true), [1, 4, 3, 0]);
});

test("simpleCycles: K4 and the 4x4 grid", () => {
  assert.deepStrictEqual(E.simpleCycles(K4),
    [[0, 1, 2], [0, 1, 2, 3], [0, 1, 3], [0, 1, 3, 2], [0, 2, 1, 3], [0, 2, 3], [1, 2, 3]]);
  const cs = E.simpleCycles(grid(4, 4));
  assert.equal(cs.length, 213); // Python structure.simple_cycles on the same grid
  assert.deepStrictEqual(cs[0], [0, 1, 2, 3, 7, 6, 5, 4]);
  assert.deepStrictEqual(cs[cs.length - 1], [10, 11, 15, 14]);
  assert.deepStrictEqual(E.simpleCycles({ n: 5, edges: [[0, 1], [1, 2], [2, 3]] }), []);
});

test("structure: TECCs and bridges", () => {
  // triangle 0-1-2, bridge 2-3, path 3-4, square 4-5-6-7
  const g = { n: 8, edges: [[0, 1], [1, 2], [0, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7], [4, 7]] };
  assert.deepStrictEqual(E.structure(g), {
    teccLabel: [0, 0, 0, -1, 1, 1, 1, 1],
    teccs: [[0, 1, 2], [4, 5, 6, 7]],
    bridges: [[2, 3], [3, 4]],
  });
});

test("invalid input throws", () => {
  assert.throws(() => E.feasible({ n: 3, edges: [[0, 0]] }, [], []), /self-loop/);
  assert.throws(() => E.feasible({ n: 3, edges: [[0, 1], [1, 0]] }, [], []), /duplicate edge/);
  assert.throws(() => E.feasible({ n: 3, edges: [[0, 1]] }, [0, 0], [1, 2]), /share a vertex/);
  assert.throws(() => E.feasible({ n: 3, edges: [[0, 1]] }, [0], [1, 2]), /pebbles but goal/);
});

test("feasible: the 15-puzzle swap needs a rotation", () => {
  const g = grid(4, 4);
  const S = [...Array(15).keys()];
  const D = S.slice();
  [D[13], D[14]] = [D[14], D[13]];
  assert.equal(E.feasible(g, S, D, false).feasible, false);
  assert.equal(E.feasible(g, S, D, true).feasible, true);
});

test("applyMove: rotations are not allowed when rotations is omitted", () => {
  const tri = { n: 3, edges: [[0, 1], [1, 2], [0, 2]] };
  assert.throws(() => E.applyMove(tri, [0, 1, 2], { type: "rotate", cycle: [0, 1, 2] }), /not allowed/);
  assert.deepStrictEqual(E.applyMove(tri, [0, 1, 2], { type: "rotate", cycle: [0, 1, 2] }, true), [1, 2, 0]);
  assert.deepStrictEqual(E.applyMove(tri, [0], { type: "slide", pebble: 0, from: 0, to: 1 }), [1]);
});

test("vertex ids must be integers", () => {
  const g = { n: 3, edges: [[0, 1], [1, 2]] };
  assert.throws(() => E.feasible({ n: 3, edges: [[0, 1.7]] }, [], []), /must be integers/);
  assert.throws(() => E.feasible(g, [0.9], [1]), /must be integers/);
  assert.throws(() => E.equivalenceClasses(g, [1.5]), /must be integers/);
  assert.throws(() => E.applyMove(g, [0], { type: "slide", pebble: 0, from: 0, to: 1.5 }), /must be integers/);
  assert.throws(() => E.applyMove(g, [0.5], { type: "slide", pebble: 0, from: 0.5, to: 1 }), /must be integers/);
  const tri = { n: 3, edges: [[0, 1], [1, 2], [0, 2]] };
  assert.throws(() => E.applyMove(tri, [0, 1, 2], { type: "rotate", cycle: [0, 1, 2.5] }, true), /must be integers/);
});

