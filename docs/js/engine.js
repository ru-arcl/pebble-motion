/* Pebble motion feasibility engine: a faithful port of the Python package
 * src/pebble_motion (structure, reconfigure, trees, _shared, pmg, pmr, feasibility).
 *
 * Every traversal and every reported collection follows the Python code's
 * deterministic order, so feasible(...) returns exactly Verdict.to_json() (checked
 * by tests/js/parity.test.js). Plain ES2017 classic script; also loads under Node.
 */
(function (root) {
  "use strict";

  // -------------------------------------------------------------------------
  // Small helpers
  // -------------------------------------------------------------------------

  function fill(n, x) {
    const a = new Array(n);
    for (let i = 0; i < n; i++) a[i] = x;
    return a;
  }

  function range(n) {
    const a = new Array(n);
    for (let i = 0; i < n; i++) a[i] = i;
    return a;
  }

  function sortNum(a) {
    return a.slice().sort((x, y) => x - y);
  }

  // Python's ordering of int sequences (lexicographic, shorter prefix first).
  function cmpLex(a, b) {
    const m = Math.min(a.length, b.length);
    for (let i = 0; i < m; i++) if (a[i] !== b[i]) return a[i] - b[i];
    return a.length - b.length;
  }

  function sortLex(a) {
    return a.slice().sort(cmpLex);
  }

  function sameArray(a, b) {
    return cmpLex(a, b) === 0;
  }

  function byFirst(a, b) {
    return a[0] - b[0];
  }

  // str() of a Python list of ints, as used in the reason strings.
  function pyList(a) {
    return "[" + a.join(", ") + "]";
  }

  // where[v] = index of v in config, or -1.
  function invert(n, config) {
    const where = fill(n, -1);
    config.forEach((v, i) => { where[v] = i; });
    return where;
  }

  function toSet(a) {
    return new Set(a);
  }

  // -------------------------------------------------------------------------
  // Graph (graph.py): vertices 0..n-1, edges (u, v) with u < v, sorted adjacency
  // -------------------------------------------------------------------------

  function makeGraph(n, edgeList) {
    if (!Number.isInteger(n) || n < 0) throw new Error("n must be a non-negative int, got " + n);
    const seen = new Set();
    const keys = [];
    const adj = [];
    for (let v = 0; v < n; v++) adj.push([]);
    for (const e of edgeList || []) {
      const u = e[0], v = e[1];
      if (!(Number.isInteger(u) && Number.isInteger(v))) {
        throw new Error("edge (" + u + ", " + v + "): vertices must be integers");
      }
      if (!(u >= 0 && u < n && v >= 0 && v < n)) {
        throw new Error("edge (" + u + ", " + v + ") has a vertex outside 0.." + (n - 1));
      }
      if (u === v) throw new Error("self-loop at vertex " + u);
      const a = Math.min(u, v), b = Math.max(u, v);
      const key = a * n + b;
      if (seen.has(key)) throw new Error("duplicate edge (" + a + ", " + b + ")");
      seen.add(key);
      keys.push([a, b]);
      adj[u].push(v);
      adj[v].push(u);
    }
    return {
      n: n,
      m: keys.length,
      edges: sortLex(keys),
      adj: adj.map(sortNum),
      edgeSet: seen,
    };
  }

  function toGraph(g) {
    if (g && g.adj && g.edgeSet) return g;
    return makeGraph(g.n, g.edges);
  }

  function hasEdge(G, u, v) {
    const a = Math.min(u, v), b = Math.max(u, v);
    return G.edgeSet.has(a * G.n + b);
  }

  // Induced subgraph relabelled to 0..k-1; returns [graph, oldIds].
  function subgraph(G, vertices) {
    const old = sortNum(Array.from(toSet(vertices)));
    const nw = new Map();
    old.forEach((v, i) => nw.set(v, i));
    const es = [];
    for (const [u, v] of G.edges) if (nw.has(u) && nw.has(v)) es.push([nw.get(u), nw.get(v)]);
    return [makeGraph(old.length, es), old];
  }

  function induced(G, vertices) {
    if (vertices == null) return [G, range(G.n)];
    return subgraph(G, vertices);
  }

  // -------------------------------------------------------------------------
  // Structure (structure.py)
  // -------------------------------------------------------------------------

  function labelComponents(n, adj) {
    const comp = fill(n, -1);
    const groups = [];
    for (let r = 0; r < n; r++) {
      if (comp[r] !== -1) continue;
      const cid = groups.length;
      comp[r] = cid;
      const members = [r];
      const stack = [r];
      while (stack.length) {
        const v = stack.pop();
        for (const w of adj[v]) {
          if (comp[w] === -1) {
            comp[w] = cid;
            members.push(w);
            stack.push(w);
          }
        }
      }
      groups.push(sortNum(members));
    }
    return [comp, groups];
  }

  function components(G) {
    return labelComponents(G.n, G.adj);
  }

  // Iterative Hopcroft-Tarjan DFS: blocks (edge lists), bridges (u < v), cut vertices.
  function lowpointDfs(G) {
    const n = G.n, adj = G.adj;
    const disc = fill(n, -1), low = fill(n, 0), parent = fill(n, -1), it = fill(n, 0);
    const cut = fill(n, false);
    const blocks = [], bridges = [];
    let t = 0;
    for (let r = 0; r < n; r++) {
      if (disc[r] !== -1) continue;
      disc[r] = low[r] = t++;
      let rootChildren = 0;
      const stack = [r];
      const estack = [];
      while (stack.length) {
        const v = stack[stack.length - 1];
        const nbrs = adj[v];
        if (it[v] < nbrs.length) {
          const w = nbrs[it[v]++];
          if (w === parent[v]) continue; // simple graph: the only edge to the parent
          if (disc[w] === -1) {
            parent[w] = v;
            disc[w] = low[w] = t++;
            estack.push([v, w]);
            stack.push(w);
            if (v === r) rootChildren++;
          } else if (disc[w] < disc[v]) {
            // back edge to an ancestor (each back edge is seen once this way)
            if (disc[w] < low[v]) low[v] = disc[w];
            estack.push([v, w]);
          }
          continue;
        }
        stack.pop();
        const p = parent[v];
        if (p === -1) continue;
        if (low[v] < low[p]) low[p] = low[v];
        if (low[v] >= disc[p]) {
          if (p !== r) cut[p] = true;
          const block = [];
          for (;;) {
            const e = estack.pop();
            block.push(e);
            if (e[0] === p && e[1] === v) break;
          }
          blocks.push(block);
          if (low[v] > disc[p]) bridges.push(p < v ? [p, v] : [v, p]);
        }
      }
      if (rootChildren > 1) cut[r] = true;
    }
    return { blocks: blocks, bridges: bridges, cut: cut };
  }

  function bridgesOf(G) {
    return sortLex(lowpointDfs(G).bridges);
  }

  // Blocks as {vertices, edges}, sorted; ordered by smallest edge.
  function biconnectedComponents(G) {
    const out = [];
    for (const block of lowpointDfs(G).blocks) {
      const es = sortLex(block.map(([u, v]) => (u < v ? [u, v] : [v, u])));
      const vs = new Set();
      for (const e of es) { vs.add(e[0]); vs.add(e[1]); }
      out.push({ vertices: sortNum(Array.from(vs)), edges: es });
    }
    out.sort((a, b) => cmpLex(a.edges[0], b.edges[0]));
    return out;
  }

  // Components after deleting all bridges: [label per vertex, sorted vertex lists].
  function twoEdgeConnectedComponents(G) {
    const br = new Set(lowpointDfs(G).bridges.map(([u, v]) => u * G.n + v));
    const adj = [];
    for (let v = 0; v < G.n; v++) {
      adj.push(G.adj[v].filter((w) => !br.has(Math.min(v, w) * G.n + Math.max(v, w))));
    }
    return labelComponents(G.n, adj);
  }

  function isBipartite(G, vertices) {
    const g = induced(G, vertices)[0];
    const color = fill(g.n, -1);
    for (let r = 0; r < g.n; r++) {
      if (color[r] !== -1) continue;
      color[r] = 0;
      const q = [r];
      for (let h = 0; h < q.length; h++) {
        const v = q[h];
        for (const w of g.adj[v]) {
          if (color[w] === -1) {
            color[w] = 1 - color[v];
            q.push(w);
          } else if (color[w] === color[v]) {
            return false;
          }
        }
      }
    }
    return true;
  }

  function isCycleGraph(G, vertices) {
    const g = induced(G, vertices)[0];
    if (g.n < 3 || g.adj.some((a) => a.length !== 2)) return false;
    return components(g)[1].length === 1;
  }

  // Wilson's theta-0: two degree-3 hubs joined by disjoint paths of lengths 2, 3, 3.
  function isTheta0(G, vertices) {
    const g = induced(G, vertices)[0];
    if (g.n !== 7 || g.m !== 8) return false;
    const degs = g.adj.map((a) => a.length);
    const hubs = range(7).filter((v) => degs[v] === 3);
    if (hubs.length !== 2 || !sameArray(sortNum(degs), [2, 2, 2, 2, 2, 3, 3])) return false;
    const a = hubs[0], b = hubs[1];
    const lengths = [];
    for (const first of g.adj[a]) {
      let prev = a, cur = first, length = 1;
      while (degs[cur] === 2) {
        const x = g.adj[cur][0], y = g.adj[cur][1];
        const nxt = x === prev ? y : x;
        prev = cur;
        cur = nxt;
        length++;
      }
      if (cur !== b) return false;
      lengths.push(length);
    }
    return sameArray(sortNum(lengths), [2, 3, 3]);
  }

  // A cycle block gives its own length; a 2-connected non-cycle block always has an even cycle.
  function hasEvenCycle(G, vertices) {
    const g = induced(G, vertices)[0];
    for (const block of lowpointDfs(g).blocks) {
      const ne = block.length;
      if (ne < 3) continue;
      const vs = new Set();
      for (const e of block) { vs.add(e[0]); vs.add(e[1]); }
      const nv = vs.size;
      if (ne > nv || nv % 2 === 0) return true;
    }
    return false;
  }

  // Every simple cycle once, canonical (min vertex first, c1 < ck), sorted.
  function simpleCycles(graph, vertices, limit) {
    const G = toGraph(graph);
    const [g, old] = induced(G, vertices);
    const n = g.n, adj = g.adj;
    const out = [];
    const mark = fill(n, 0);
    let stamp = 0;

    function canReach(src, targets, blocked, lo) {
      stamp++;
      mark[src] = stamp;
      const stack = [src];
      while (stack.length) {
        const v = stack.pop();
        if (targets.has(v)) return true;
        for (const w of adj[v]) {
          if (w > lo && !blocked[w] && mark[w] !== stamp) {
            mark[w] = stamp;
            stack.push(w);
          }
        }
      }
      return false;
    }

    const onPath = fill(n, false);
    for (let s = 0; s < n; s++) {
      onPath[s] = true;
      for (const v1 of adj[s]) {
        if (v1 <= s) continue;
        // Close only through a neighbour of s larger than v1 (canonical direction).
        const targets = new Set(adj[s].filter((u) => u > v1));
        if (!targets.size || !canReach(v1, targets, onPath, s)) continue;
        const path = [s, v1];
        onPath[v1] = true;
        const pos = [0]; // next adjacency index for each path vertex after s
        while (pos.length) {
          const x = path[path.length - 1];
          let i = pos[pos.length - 1];
          const nbrs = adj[x];
          let advanced = false;
          while (i < nbrs.length) {
            const w = nbrs[i++];
            if (w > s && !onPath[w] && canReach(w, targets, onPath, s)) {
              pos[pos.length - 1] = i;
              path.push(w);
              onPath[w] = true;
              pos.push(0);
              if (targets.has(w)) {
                out.push(path.map((u) => old[u]));
                if (limit != null && out.length > limit) {
                  throw new Error("more than " + limit + " simple cycles");
                }
              }
              advanced = true;
              break;
            }
          }
          if (!advanced) {
            pos.pop();
            onPath[path.pop()] = false;
          }
        }
      }
      onPath[s] = false;
    }
    return out.sort(cmpLex);
  }

  // -------------------------------------------------------------------------
  // Permutations (perm.py)
  // -------------------------------------------------------------------------

  // 0 for an even permutation, 1 for an odd one.
  function parity(p) {
    const seen = fill(p.length, false);
    let s = 0;
    for (let x = 0; x < p.length; x++) {
      if (seen[x]) continue;
      seen[x] = true;
      for (let y = p[x]; y !== x; y = p[y]) {
        seen[y] = true;
        s++;
      }
    }
    return s & 1;
  }

  // -------------------------------------------------------------------------
  // Configurations and moves (moves.py)
  // -------------------------------------------------------------------------

  function checkConfig(G, config, name) {
    name = name || "configuration";
    const c = Array.from(config);
    if (!c.every(Number.isInteger)) throw new Error(name + ": vertices must be integers");
    for (const v of c) {
      if (v < 0 || v >= G.n) throw new Error(name + ": vertex " + v + " is outside 0.." + (G.n - 1));
    }
    if (toSet(c).size !== c.length) throw new Error(name + ": two pebbles share a vertex");
    return c;
  }

  function checkInstance(G, start, goal) {
    const s = checkConfig(G, start, "start");
    const g = checkConfig(G, goal, "goal");
    if (s.length !== g.length) {
      throw new Error("start has " + s.length + " pebbles but goal has " + g.length);
    }
    return [s, g];
  }

  // Rotations are only legal with rotations = true (as in feasible); vertex ids must be integers.
  function applyMove(graph, config, move, rotations) {
    const G = toGraph(graph);
    const allowRot = !!rotations;
    const c = Array.from(config);
    if (!c.every(Number.isInteger)) throw new Error("configuration: vertices must be integers");
    if (move && move.type === "slide") {
      const i = move.pebble, u = move.from, v = move.to;
      if (![i, u, v].every(Number.isInteger)) throw new Error("slide: pebble and vertex ids must be integers");
      if (!(i >= 0 && i < c.length)) throw new Error("no pebble " + i);
      if (c[i] !== u) throw new Error("pebble " + i + " is at " + c[i] + ", not " + u);
      if (!(u >= 0 && u < G.n && v >= 0 && v < G.n) || !hasEdge(G, u, v)) {
        throw new Error("(" + u + ", " + v + ") is not an edge");
      }
      if (c.indexOf(v) >= 0) throw new Error("vertex " + v + " is occupied");
      c[i] = v;
      return c;
    }
    if (move && move.type === "rotate") {
      if (!allowRot) throw new Error("rotations are not allowed in this problem");
      const cyc = Array.from(move.cycle);
      if (!cyc.every(Number.isInteger)) throw new Error("rotate: vertex ids must be integers");
      const L = cyc.length;
      if (L < 3 || toSet(cyc).size !== L) throw new Error(pyList(cyc) + " is not a simple cycle");
      for (let k = 0; k < L; k++) {
        const a = cyc[k], b = cyc[(k + 1) % L];
        const inRange = (x) => x >= 0 && x < G.n;
        if (!inRange(a) || !inRange(b) || !hasEdge(G, a, b)) {
          throw new Error("(" + a + ", " + b + ") is not an edge of the cycle " + pyList(cyc));
        }
      }
      const where = new Map();
      c.forEach((v, i) => where.set(v, i));
      if (cyc.some((v) => !where.has(v))) throw new Error("cycle " + pyList(cyc) + " is not fully occupied");
      for (let k = 0; k < L; k++) c[where.get(cyc[k])] = cyc[(k + 1) % L];
      return c;
    }
    throw new Error("unknown move type " + JSON.stringify(move && move.type));
  }

  // -------------------------------------------------------------------------
  // Unlabeled reconfiguration along the BFS spanning forest (reconfigure.py)
  // -------------------------------------------------------------------------

  function bfsForest(G) {
    const parent = fill(G.n, -1);
    const order = [];
    for (let s = 0; s < G.n; s++) {
      if (parent[s] !== -1) continue;
      parent[s] = s;
      order.push(s);
      const q = [s];
      for (let h = 0; h < q.length; h++) {
        for (const w of G.adj[q[h]]) {
          if (parent[w] === -1) {
            parent[w] = q[h];
            order.push(w);
            q.push(w);
          }
        }
      }
    }
    return [parent, order];
  }

  function checkTargets(G, S, A) {
    const a = Array.from(A);
    for (const v of a) {
      if (!Number.isInteger(v) || v < 0 || v >= G.n) {
        throw new Error("target vertex " + v + " is outside 0.." + (G.n - 1));
      }
    }
    if (toSet(a).size !== a.length) throw new Error("target set contains a repeated vertex");
    if (a.length !== S.length) throw new Error(S.length + " pebbles but " + a.length + " target vertices");
    return a;
  }

  // S2 with set(S2) == set(A), reachable from S by tree slides (the "stream" rule).
  function reconfigure(G, S0, A) {
    const S = checkConfig(G, S0, "S");
    const a = checkTargets(G, S, A);
    const n = G.n, p = S.length;
    const [parent, order] = bfsForest(G);
    const children = [];
    for (let v = 0; v < n; v++) children.push([]);
    for (let v = 0; v < n; v++) if (parent[v] !== v) children[parent[v]].push(v);

    const inA = fill(n, false);
    for (const v of a) inA[v] = true;
    const owner = invert(n, S);

    // Surplus lists are doubly linked over pebble ids, deficit lists over vertex ids.
    const pn = fill(p, -1), pp = fill(p, -1);
    const vn = fill(n, -1), vp = fill(n, -1);
    const surH = fill(n, -1), surT = fill(n, -1);
    const dfcH = fill(n, -1), dfcT = fill(n, -1);
    const final = fill(p, -1);

    for (let k = order.length - 1; k >= 0; k--) { // children before parents
      const v = order[k];
      let sh = -1, st = -1;
      if (owner[v] !== -1) sh = st = owner[v];
      let dh = -1, dt = -1;
      for (const c of children[v]) {
        let h = surH[c], t = surT[c];
        if (h !== -1) {
          if (sh === -1) {
            sh = h; st = t;
          } else {
            pn[st] = h; pp[h] = st;
            st = t;
          }
        }
        h = dfcH[c]; t = dfcT[c];
        if (h !== -1) {
          if (dh === -1) {
            dh = h; dt = t;
          } else {
            vn[dt] = h; vp[h] = dt;
            dt = t;
          }
        }
      }
      while (sh !== -1 && dh !== -1) {
        final[sh] = dh;
        sh = pn[sh];
        dh = vn[dh];
      }
      if (sh !== -1) pp[sh] = -1;
      else st = -1;
      if (dh !== -1) vp[dh] = -1;
      else dt = -1;

      if (dh === -1) { // stream covered the demand; (sh, st) is the remainder
        if (inA[v]) {
          if (sh !== -1) {
            final[st] = v; // the last pebble of the remainder stays on v
            st = pp[st];
            if (st === -1) sh = -1;
            else pn[st] = -1;
          } else {
            dh = dt = v;
            vn[v] = vp[v] = -1;
          }
        }
      } else if (inA[v]) {
        vn[dt] = v; vp[v] = dt; vn[v] = -1;
        dt = v;
      }
      surH[v] = sh; surT[v] = st;
      dfcH[v] = dh; dfcT[v] = dt;
      if (parent[v] === v && (sh !== -1 || dh !== -1)) {
        throw new Error("the component of vertex " + v + " holds a different number of pebbles and targets");
      }
    }
    return final;
  }

  // -------------------------------------------------------------------------
  // Equivalence classes of tokens on a tree (trees.py)
  // -------------------------------------------------------------------------

  const NEG = -Math.pow(2, 40);

  function DSU(items) {
    this.parent = new Map();
    for (const x of items) this.parent.set(x, x);
  }
  DSU.prototype.find = function (x) {
    const p = this.parent;
    let r = x;
    while (p.get(r) !== r) r = p.get(r);
    while (p.get(x) !== r) {
      const nx = p.get(x);
      p.set(x, r);
      x = nx;
    }
    return r;
  };
  DSU.prototype.union = function (a, b) {
    let ra = this.find(a), rb = this.find(b);
    if (ra !== rb) {
      if (rb < ra) { const t = ra; ra = rb; rb = t; }
      this.parent.set(rb, ra);
    }
  };
  DSU.prototype.classes = function (members) {
    const out = new Map();
    for (const x of members) {
      const r = this.find(x);
      if (!out.has(r)) out.set(r, []);
      out.get(r).push(x);
    }
    return Array.from(out.values()).map(sortNum).sort(byFirst);
  };

  // Rooted tree with hole counts; H and nearest junctions in O(1).
  function TreeInfo(adj, occupant, composite) {
    const n = adj.length;
    this.n = n; this.adj = adj; this.occ = occupant; this.comp = composite;
    for (let v = 0; v < n; v++) {
      if (composite[v] && occupant[v] < 0) throw new Error("composite vertex " + v + " must be occupied");
    }
    const parent = fill(n, -1);
    const order = [];
    if (n) {
      parent[0] = 0;
      const dq = [0];
      for (let h = 0; h < dq.length; h++) {
        const v = dq[h];
        order.push(v);
        for (const w of adj[v]) {
          if (parent[w] < 0) {
            parent[w] = v;
            dq.push(w);
          }
        }
      }
    }
    const deg = adj.reduce((s, a) => s + a.length, 0);
    if (order.length !== n || deg !== (n ? 2 * (n - 1) : 0)) throw new Error("the input is not a tree");
    const holes = range(n).map((v) => (occupant[v] < 0 ? 1 : 0));
    for (let k = order.length - 1; k >= 1; k--) holes[parent[order[k]]] += holes[order[k]];
    this.parent = parent; this.order = order; this.holesSub = holes;
    this.totalHoles = n ? holes[0] : 0;
    this.junction = range(n).map((v) => !!composite[v] || adj[v].length >= 3);
    // slack threshold for being capable at a junction
    this.thr = range(n).map((v) => (composite[v] ? -1 : 0));
    this.cntNz = range(n).map((u) => adj[u].filter((x) => this.H(u, x) >= 1).length);
    this.near = new Map();
    for (let u = 0; u < n; u++) for (const x of adj[u]) this.nearest(u, x);
  }

  // Empty vertices in the component of T - u containing the neighbour x.
  TreeInfo.prototype.H = function (u, x) {
    if (x !== u && this.parent[x] === u) return this.holesSub[x];
    return this.totalHoles - this.holesSub[u];
  };

  // Nearest junction seen from u through x: [w, d], or null (a leaf).
  TreeInfo.prototype.nearest = function (u, x) {
    const near = this.near, n = this.n;
    const key = (a, b) => a * n + b;
    if (near.has(key(u, x))) return near.get(key(u, x));
    const chain = [[u, x]];
    let res;
    for (;;) {
      const [a, b] = chain[chain.length - 1];
      if (this.junction[b] || this.adj[b].length === 1) {
        res = this.junction[b] ? [b, 1] : null;
        break;
      }
      const nb = this.adj[b];
      const c = nb[0] !== a ? nb[0] : nb[1];
      if (near.has(key(b, c))) {
        const r = near.get(key(b, c));
        res = r === null ? null : [r[0], r[1] + 1];
        break;
      }
      chain.push([b, c]);
    }
    for (let k = chain.length - 1; k >= 0; k--) {
      near.set(key(chain[k][0], chain[k][1]), res);
      if (res !== null) res = [res[0], res[1] + 1];
    }
    return near.get(key(u, x));
  };

  TreeInfo.prototype.nearOf = function (u, x) {
    return this.near.get(u * this.n + x);
  };

  // The token on junction u is capable at u itself.
  TreeInfo.prototype.capableHere = function (u) {
    return !!this.comp[u] || (this.adj[u].length >= 3 && this.cntNz[u] >= 2);
  };

  // Partition the tokens on a tree into equivalence classes in O(n).
  function treeClasses(adj, occupant, composite) {
    const n = adj.length;
    if (occupant.length !== n) throw new Error("occupant must have one entry per vertex");
    composite = composite != null ? Array.from(composite) : fill(n, false);
    if (composite.length !== n) throw new Error("composite must have one entry per vertex");
    const toks = occupant.filter((t) => t >= 0);
    if (toSet(toks).size !== toks.length) throw new Error("a token occupies two vertices");
    if (n === 0) return [];
    const T = new TreeInfo(adj, occupant, composite);
    const H = (u, x) => T.H(u, x);
    const parent = T.parent, order = T.order, thr = T.thr;
    const J = (v) => -1 - v; // DSU node of junction v (tokens are >= 0)
    const dsu = new DSU(toks.concat(range(n).filter((v) => T.junction[v]).map(J)));

    // best(a -> b): the largest slack with which a token on a's side of edge ab arrives at b.
    const own = (a, b) => (occupant[a] >= 0 ? H(a, b) - 2 : NEG);

    const down = fill(n, NEG); // best(v -> parent[v])
    for (let k = order.length - 1; k >= 1; k--) {
      const v = order[k], p = parent[v];
      let val = own(v, p);
      for (const c of adj[v]) if (c !== p && down[c] - 1 > val) val = down[c] - 1;
      down[v] = val;
    }
    const up = fill(n, NEG); // best(parent[v] -> v)
    for (const a of order) {
      const kids = a === 0 ? adj[a].slice() : adj[a].filter((c) => c !== parent[a]);
      const base = a !== 0 ? up[a] - 1 : NEG;
      let top1 = NEG, top2 = NEG, arg1 = -1;
      for (const c of kids) {
        const val = down[c] - 1;
        if (val > top1) {
          top2 = top1; top1 = val; arg1 = c;
        } else if (val > top2) {
          top2 = val;
        }
      }
      for (const v of kids) up[v] = Math.max(own(a, v), base, v === arg1 ? top2 : top1);
    }
    const best = (a, b) => (parent[a] === b && a !== b ? down[a] : up[b]);

    // Tokens: join the junction they sit on, and the nearest junction in each direction.
    for (let u = 0; u < n; u++) {
      const x = occupant[u];
      if (x < 0) continue;
      if (T.junction[u] && T.capableHere(u)) dsu.union(x, J(u));
      for (const b of adj[u]) {
        const r = T.nearOf(u, b);
        if (r !== null && H(u, b) - 1 - r[1] >= thr[r[0]]) dsu.union(x, J(r[0]));
      }
    }

    // Consecutive junctions w1 - ... - w2: join them if a token behind one of them (seen
    // from the other) is capable at both. Tokens on w1, w2 or strictly between them were
    // already joined to both above: their nearest junctions in the two directions are w1, w2.
    const top = new Map(); // junction -> [best, argmax neighbour, second best] of best(c -> w)
    const behind = (w, exclude) => {
      if (!top.has(w)) {
        let b1 = NEG, b2 = NEG, arg = -1;
        for (const c of adj[w]) {
          const val = best(c, w);
          if (val > b1) {
            b2 = b1; b1 = val; arg = c;
          } else if (val > b2) {
            b2 = val;
          }
        }
        top.set(w, [b1, arg, b2]);
      }
      const t = top.get(w);
      return exclude === t[1] ? t[2] : t[0];
    };
    for (let w1 = 0; w1 < n; w1++) {
      if (!T.junction[w1]) continue;
      for (const p1 of adj[w1]) {
        const path = [w1, p1];
        while (!T.junction[path[path.length - 1]] && adj[path[path.length - 1]].length === 2) {
          const a = path[path.length - 2], b = path[path.length - 1];
          const nb = adj[b];
          path.push(nb[0] !== a ? nb[0] : nb[1]);
        }
        const w2 = path[path.length - 1];
        if (!T.junction[w2] || w2 < w1) continue; // dead end, or handled from the other side
        const ell = path.length - 1;
        if (behind(w1, p1) - ell >= thr[w2] || behind(w2, path[path.length - 2]) - ell >= thr[w1]) {
          dsu.union(J(w1), J(w2));
        }
      }
    }
    return dsu.classes(toks);
  }

  // -------------------------------------------------------------------------
  // Helpers shared by PMG and PMR (_shared.py)
  // -------------------------------------------------------------------------

  // Vertices of a cycle in order, from start (default: smallest) toward its smaller neighbour.
  function cycleOrder(G, vertices, start) {
    const vs = vertices == null ? toSet(range(G.n)) : toSet(vertices);
    const s = start == null ? Math.min.apply(null, Array.from(vs)) : start;
    const nbrs = G.adj[s].filter((w) => vs.has(w));
    const order = [s];
    let prev = s, cur = nbrs[0];
    while (cur !== s) {
      order.push(cur);
      const nxt = G.adj[cur].filter((w) => vs.has(w) && w !== prev);
      prev = cur;
      cur = nxt[0];
    }
    return order;
  }

  // Whether goal keeps the cyclic order of start along order: [ok, shift].
  function cyclicShift(order, start, goal) {
    const occupied = toSet(start);
    const slots = order.filter((v) => occupied.has(v));
    const atS = new Map(), atG = new Map();
    start.forEach((v, i) => atS.set(v, i));
    goal.forEach((v, i) => atG.set(v, i));
    const a = slots.map((v) => atS.get(v));
    const b = slots.map((v) => atG.get(v));
    const m = a.length;
    if (m === 0) return [true, 0];
    const k = a.indexOf(b[0]);
    for (let t = 0; t < m; t++) if (b[t] !== a[(t + k) % m]) return [false, k];
    return [true, k];
  }

  // Feasible iff every pebble is equivalent to the pebble on its goal: [ok, witness].
  function checkClasses(classes, start, goal) {
    const cls = new Map();
    classes.forEach((c, k) => { for (const i of c) cls.set(i, k); });
    const at = new Map();
    start.forEach((v, i) => at.set(v, i));
    for (let i = 0; i < goal.length; i++) {
      const j = at.get(goal[i]);
      if (cls.get(i) !== cls.get(j)) return [false, { pebble: i, occupant: j }];
    }
    return [true, null];
  }

  function oneClass(p) {
    return p ? [range(p)] : [];
  }

  // Label per vertex of its nontrivial 2-edge-connected component (or -1), and those components.
  function teccInfo(G) {
    const comps = twoEdgeConnectedComponents(G)[1];
    const big = comps.filter((c) => c.length >= 3);
    const lab = fill(G.n, -1);
    big.forEach((c, k) => { for (const v of c) lab[v] = k; });
    return [lab, big];
  }

  // Target vertex set that fills the given components (Corollary 5 / Section 4.4).
  function chooseFill(n, p, comps, goal, holesAllowed) {
    const inComp = new Set();
    for (const c of comps) for (const v of c) inComp.add(v);
    const goalSet = toSet(goal);
    const nc = inComp.size;
    if (p >= nc) {
      const extra = p - nc;
      let others = sortNum(Array.from(goalSet)).filter((v) => !inComp.has(v));
      others = others.concat(range(n).filter((v) => !inComp.has(v) && !goalSet.has(v)));
      const out = new Set(inComp);
      for (const v of others.slice(0, extra)) out.add(v);
      return sortNum(Array.from(out));
    }
    if (!holesAllowed || nc - p > comps.length) throw new Error("cannot fill the components");
    const holes = new Set();
    for (const c of comps.slice(0, nc - p)) {
      const free = c.filter((v) => !goalSet.has(v));
      holes.add(free.length ? free[0] : c[0]);
    }
    return sortNum(Array.from(inComp).filter((v) => !holes.has(v)));
  }

  // tree_classes on a contracted tree, composite tokens expanded via members (a Map).
  function contractedClasses(nNodes, edges, occupant, composite, members, p) {
    const adj = [];
    for (let k = 0; k < nNodes; k++) adj.push([]);
    for (const [a, b] of edges) {
      adj[a].push(b);
      adj[b].push(a);
    }
    const tokClasses = treeClasses(adj.map(sortNum), occupant, composite);
    const out = [];
    for (const tc of tokClasses) {
      let pebs = [];
      for (const t of tc) pebs = pebs.concat(members.has(t) ? members.get(t) : [t]);
      if (pebs.length) out.push(sortNum(pebs));
    }
    const seen = new Set();
    for (const c of out) for (const q of c) seen.add(q);
    for (let q = 0; q < p; q++) if (!seen.has(q)) out.push([q]);
    return out.sort(byFirst);
  }

  function bfsDist(G, src) {
    const dist = fill(G.n, -1);
    dist[src] = 0;
    const dq = [src];
    for (let h = 0; h < dq.length; h++) {
      const v = dq[h];
      for (const w of G.adj[v]) {
        if (dist[w] < 0) {
          dist[w] = dist[v] + 1;
          dq.push(w);
        }
      }
    }
    return dist;
  }

  // Shortest path from src to the nearest vertex in targets (inclusive).
  function bfsPath(G, src, targets) {
    const tset = toSet(targets);
    const par = new Map([[src, src]]);
    const dq = [src];
    for (let h = 0; h < dq.length; h++) {
      const v = dq[h];
      if (tset.has(v)) {
        const path = [v];
        while (path[path.length - 1] !== src) path.push(par.get(path[path.length - 1]));
        return path.reverse();
      }
      for (const w of G.adj[v]) {
        if (!par.has(w)) {
          par.set(w, v);
          dq.push(w);
        }
      }
    }
    throw new Error("no target reachable");
  }

  // Wilson's puzzle group of a small block (brute force over hole walks from root back
  // to root). Returns a set of keys of tuples t, t[k] = final position of the pebble
  // that started on P[k], P the sorted positions other than root.
  function puzzleGroupOneHole(G, vertices, rootV) {
    const vs = sortNum(vertices);
    const P = vs.filter((v) => v !== rootV);
    const inside = toSet(vs);
    const key = (conf, hole) => conf.join(",") + "|" + hole;
    const seen = new Set([key(P, rootV)]);
    const dq = [[P, rootV]];
    const out = new Set();
    for (let h = 0; h < dq.length; h++) {
      const [conf, hole] = dq[h];
      if (hole === rootV) out.add(conf.join(","));
      for (const w of G.adj[hole]) {
        if (!inside.has(w)) continue;
        const k = conf.indexOf(w);
        const nc = conf.slice();
        nc[k] = hole;
        const st = key(nc, w);
        if (!seen.has(st)) {
          seen.add(st);
          dq.push([nc, w]);
        }
      }
    }
    return out;
  }

  // Verdict.to_json(): keys whose Python value is None are omitted.
  function verdict(ok, kase, reason, opt) {
    const out = { feasible: ok, case: kase, reason: reason };
    opt = opt || {};
    for (const k of ["classes", "groups", "witness", "reduction", "parts"]) {
      if (opt[k] != null) out[k] = opt[k];
    }
    return out;
  }

  const BLOCK_WHAT = {
    false: {
      cycle: "is not a cyclic shift", theta0: "is not in the order-120 group of theta-0",
      alternating: "is odd, but the block is bipartite", leaves: "moves a pebble out of the block",
    },
    true: { cycle: "is not a rotation of the cycle", alternating: "is odd, but every cycle of the component is odd" },
  };

  // The reason sentence of an infeasible verdict, built from its witness only (so it can be
  // rebuilt after pebble and vertex ids are mapped back from a connected component).
  function explain(rotations, kase, w) {
    if ("occupant" in w) {
      return "pebble " + w.pebble + " is not equivalent to pebble " + w.occupant +
        ", which sits on its goal vertex after the reduction";
    }
    if ("class" in w) return "pebble " + w.pebble + " would have to leave its equivalence class";
    if ("cyclic_order" in w) return "on a cycle the cyclic order of the pebbles never changes, and the goal changes it";
    if ("leaves_component" in w) {
      if (kase === "components") return "pebble " + w.pebble + " would have to change connected component";
      return "pebble " + w.pebble + " would have to leave its 2-edge-connected component";
    }
    if ("block" in w) {
      const where = rotations ? "component" : "block";
      return "the permutation required on " + where + " " + pyList(w.block) + " " + BLOCK_WHAT[!!rotations][w.kind];
    }
    if ("fixed" in w) {
      if (kase === "one-hole") {
        return "pebble " + w.pebble + " sits on a vertex that no block can permute " +
          "with a single hole, but its goal is elsewhere";
      }
      return "pebble " + w.pebble + " is on no cycle, so it can never move";
    }
    if (rotations) return "a tree has no cycles, so a full tree is frozen";
    return "every vertex is occupied, so no pebble can move";
  }

  function addSingletons(classes, p) {
    const seen = new Set();
    for (const c of classes) for (const q of c) seen.add(q);
    for (let q = 0; q < p; q++) if (!seen.has(q)) classes.push([q]);
    return classes.sort(byFirst);
  }

  // -------------------------------------------------------------------------
  // PMG: simple moves only (pmg.py)
  // -------------------------------------------------------------------------

  function infeasibleReason(w) {
    return explain(false, "tree", w);
  }

  function treeCase(G, Sp, D, red) {
    const classes = treeClasses(G.adj, invert(G.n, Sp));
    const [ok, wit] = checkClasses(classes, Sp, D);
    const reason = ok ? "every pebble can be exchanged with the pebble on its goal" : infeasibleReason(wit);
    return verdict(ok, "tree", reason, { classes: classes, witness: wit, reduction: red });
  }

  function cycleCase(G, Sp, D, red) {
    const order = cycleOrder(G);
    const ok = cyclicShift(order, Sp, D)[0];
    const p = D.length;
    const classes = p <= 2 ? oneClass(p) : range(p).map((i) => [i]);
    const reason = ok ? "the goal keeps the cyclic order of the pebbles"
      : explain(false, "cycle", { cyclic_order: true });
    return verdict(ok, "cycle", reason, {
      classes: classes,
      groups: [{ kind: "cycle", vertices: order, ok: ok }],
      witness: ok ? null : { cyclic_order: true },
      reduction: red,
    });
  }

  function blockKind(G, vs) {
    if (isCycleGraph(G, vs)) return "cycle";
    if (isTheta0(G, vs)) return "theta0";
    if (isBipartite(G, vs)) return "alternating";
    return "symmetric";
  }

  // p = n - 1: direct product of Wilson's groups of the blocks, rooted toward the hole.
  function pmgOneHoleCase(G, Sp, D, red) {
    const n = G.n;
    const occupied = toSet(D);
    const hole = range(n).find((v) => !occupied.has(v));
    const dist = bfsDist(G, hole);
    const tau = new Map();
    for (let i = 0; i < D.length; i++) tau.set(Sp[i], D[i]);
    const at = invert(n, Sp);
    const groups = [], covered = new Set();
    let classes = [];
    let witness = null;
    for (const b of biconnectedComponents(G)) {
      const vs = b.vertices;
      if (vs.length < 3) continue;
      let rootV = vs[0];
      for (const v of vs) if (dist[v] < dist[rootV]) rootV = v; // ties: smallest vertex
      const P = vs.filter((v) => v !== rootV);
      const Pset = toSet(P);
      for (const v of P) covered.add(v);
      const kind = blockKind(G, vs);
      const stays = P.every((v) => Pset.has(tau.get(v)));
      let ok = stays;
      if (ok && kind === "cycle") {
        const order = cycleOrder(G, vs, rootV).slice(1);
        const m = order.length;
        const k = order.indexOf(tau.get(order[0]));
        for (let t = 0; t < m; t++) if (tau.get(order[t]) !== order[(t + k) % m]) ok = false;
      } else if (ok && kind === "theta0") {
        ok = puzzleGroupOneHole(G, vs, rootV).has(sortNum(P).map((v) => tau.get(v)).join(","));
      } else if (ok && kind === "alternating") {
        const idx = new Map();
        P.forEach((v, k) => idx.set(v, k));
        ok = parity(P.map((v) => idx.get(tau.get(v)))) === 0;
      }
      groups.push({ kind: kind, vertices: vs, root: rootV, ok: ok });
      if (kind === "symmetric" || (kind === "cycle" && P.length === 2)) {
        classes.push(sortNum(P.map((v) => at[v])));
      }
      if (!ok && witness === null) witness = { block: vs, kind: stays ? kind : "leaves" };
    }
    for (const v of sortNum(Array.from(occupied).filter((v) => !covered.has(v)))) {
      if (tau.get(v) !== v && witness === null) witness = { pebble: at[v], fixed: true };
    }
    const ok = witness === null;
    classes = addSingletons(classes, D.length);
    const reason = ok ? "the required permutation lies in the puzzle group of every block"
      : explain(false, "one-hole", witness);
    return verdict(ok, "one-hole", reason, {
      classes: classes, groups: groups, witness: witness,
      reduction: Object.assign({}, red, { hole: hole }),
    });
  }

  // n_M - 2 <= p <= n - 2 (Lemmas 16 and 17): contract every MTEC to an edge.
  function contractionCase(G, S, D, lab, mtecs) {
    const n = G.n, p = S.length;
    const A = chooseFill(n, p, mtecs, D, true);
    const SA = reconfigure(G, S, A), DA = reconfigure(G, D, A);
    const Aset = toSet(A);
    const at = invert(n, SA);

    // Holes per branch around each MTEC, on the bridge tree (2-edge-connected comps).
    const [clab, comps] = twoEdgeConnectedComponents(G);
    const nc = comps.length;
    const cadj = comps.map(() => []);
    for (const [u, v] of G.edges) {
      if (clab[u] !== clab[v]) {
        cadj[clab[u]].push([clab[v], u, v]);
        cadj[clab[v]].push([clab[u], v, u]);
      }
    }
    const holesC = comps.map((c) => c.filter((v) => !Aset.has(v)).length);
    const par = fill(nc, -1);
    const order = [0];
    par[0] = 0;
    for (let h = 0; h < order.length; h++) {
      const c = order[h];
      for (const e of sortLex(cadj[c])) {
        if (par[e[0]] < 0) {
          par[e[0]] = c;
          order.push(e[0]);
        }
      }
    }
    const sub = holesC.slice();
    for (let k = order.length - 1; k >= 1; k--) sub[par[order[k]]] += sub[order[k]];
    const total = sub[0];
    const beyond = (c, d) => (par[d] === c && d !== c ? sub[d] : total - sub[c]);

    // Contracted tree: non-MTEC vertices keep a node; MTEC k becomes v1 - v2.
    const node = fill(n, -1), v1 = fill(mtecs.length, -1), v2 = fill(mtecs.length, -1);
    const kind = [], origin = [];
    for (let v = 0; v < n; v++) {
      const k = lab[v];
      if (k < 0) {
        node[v] = kind.length;
        kind.push("vertex");
        origin.push(v);
      } else if (v1[k] < 0) {
        v1[k] = kind.length;
        v2[k] = kind.length + 1;
        kind.push("v1", "v2");
        origin.push(mtecs[k], mtecs[k]);
      }
    }
    const nd = (x) => (lab[x] < 0 ? node[x] : v1[lab[x]]);
    const edges = mtecs.map((_, k) => [v1[k], v2[k]]);
    for (const [u, v] of G.edges) {
      if (lab[u] < 0 || lab[v] < 0 || lab[u] !== lab[v]) edges.push([nd(u), nd(v)]);
    }
    const occupant = fill(kind.length, -1);
    const members = new Map();
    for (let v = 0; v < n; v++) if (lab[v] < 0 && Aset.has(v)) occupant[node[v]] = at[v];
    const boundary = {};
    mtecs.forEach((Hk, k) => {
      let onH = Hk.filter((v) => Aset.has(v));
      if (onH.length === Hk.length) { // full MTEC: one pebble goes on v1
        const c = clab[Hk[0]];
        const holey = sortLex(cadj[c].filter((e) => beyond(c, e[0]) > 0).map((e) => [e[1], e[2]]));
        const b = holey.length >= 2 ? Hk[0] : holey[0][0];
        boundary[String(k)] = b;
        occupant[v1[k]] = at[b];
        onH = onH.filter((v) => v !== b);
      }
      members.set(p + k, sortNum(onH.map((v) => at[v])));
      occupant[v2[k]] = p + k;
    });
    const classes = contractedClasses(kind.length, edges, occupant, fill(kind.length, false), members, p);
    const [ok, wit] = checkClasses(classes, SA, DA);
    const tokens = {};
    members.forEach((m, t) => { tokens[String(t)] = m; });
    const red = {
      target_set: A, start_reduced: SA, goal_reduced: DA,
      tree: {
        n: kind.length, edges: sortLex(edges), kind: kind, origin: origin,
        occupant: occupant, tokens: tokens, boundary: boundary,
      },
    };
    const reason = ok ? "every pebble can be exchanged with the pebble on its goal" : infeasibleReason(wit);
    return verdict(ok, "contraction", reason, { classes: classes, witness: wit, reduction: red });
  }

  function pmgConnected(G, S, D) {
    const n = G.n, p = S.length;
    if (p === 0) return verdict(true, "trivial", "there are no pebbles", { classes: [] });
    if (p === n) {
      const ok = sameArray(S, D);
      const wit = ok ? null : { pebble: range(p).find((i) => S[i] !== D[i]) };
      return verdict(ok, "full", explain(false, "full", {}),
        { classes: range(p).map((i) => [i]), witness: wit });
    }
    const Sp = reconfigure(G, S, D);
    const red = { start_reduced: Sp, goal_reduced: D.slice() };
    if (G.m === n - 1) return treeCase(G, Sp, D, red);
    if (isCycleGraph(G)) return cycleCase(G, Sp, D, red);
    if (p === n - 1) return pmgOneHoleCase(G, Sp, D, red);
    const [lab, mtecs] = teccInfo(G);
    const nM = mtecs.reduce((s, c) => s + c.length, 0);
    if (mtecs.length === 1 && nM === n) {
      return verdict(true, "two-edge-connected",
        "a 2-edge-connected graph that is not a cycle, with at least two holes, " +
        "allows every permutation (Theorem 8)", { classes: oneClass(p), reduction: red });
    }
    if (p <= nM - 3 || (mtecs.length === 1 && p === nM - 2)) {
      return verdict(true, "sparse",
        "p = " + p + " <= n_M - 3 = " + (nM - 3) + " (or a single MTEC with two holes): " +
        "every permutation is reachable (Theorem 11, Lemma 17)", { classes: oneClass(p), reduction: red });
    }
    return contractionCase(G, S, D, lab, mtecs);
  }

  // -------------------------------------------------------------------------
  // PMR: slides and rotations (pmr.py)
  // -------------------------------------------------------------------------

  // p = n (Proposition 2): only rotations are possible.
  function fullCase(G, S, D, lab, teccs) {
    const atS = invert(G.n, S), atD = invert(G.n, D);
    let witness = null;
    const groups = [];
    let classes = [];
    for (let v = 0; v < G.n; v++) {
      if (lab[v] < 0 && atS[v] !== atD[v] && witness === null) witness = { pebble: atS[v], fixed: true };
    }
    for (const C of teccs) {
      const pebs = sortNum(C.map((v) => atS[v]));
      if (!sameArray(pebs, sortNum(C.map((v) => atD[v])))) {
        groups.push({ kind: "component", vertices: C, ok: false });
        if (witness === null) {
          const moved = pebs.find((i) => lab[D[i]] !== lab[C[0]]);
          witness = { pebble: moved, leaves_component: C };
        }
        continue;
      }
      let kind, ok;
      if (isCycleGraph(G, C)) {
        kind = "cycle";
        ok = cyclicShift(cycleOrder(G, C), pebs.map((i) => S[i]), pebs.map((i) => D[i]))[0];
      } else if (!hasEvenCycle(G, C)) {
        kind = "alternating";
        const idx = new Map();
        C.forEach((v, k) => idx.set(v, k));
        ok = parity(C.map((v) => idx.get(D[atS[v]]))) === 0;
      } else {
        kind = "symmetric";
        ok = true;
        classes.push(pebs);
      }
      groups.push({ kind: kind, vertices: C, ok: ok });
      if (!ok && witness === null) witness = { block: C, kind: kind };
    }
    const ok = witness === null;
    classes = addSingletons(classes, S.length);
    const reason = ok ? "every 2-edge-connected component can realize its permutation by rotations"
      : explain(true, "full", witness);
    return verdict(ok, "full", reason, { classes: classes, groups: groups, witness: witness });
  }

  // p = n - 1 (Proposition 3): classes grow from the hole's TECC outward.
  function pmrOneHoleCase(G, Sp, D, lab, teccs, red0) {
    const n = G.n;
    const occupied = toSet(D);
    let hole = range(n).find((v) => !occupied.has(v));
    const red = Object.assign({}, red0, { hole: hole });
    if (lab[hole] < 0) {
      const path = bfsPath(G, hole, range(n).filter((v) => lab[v] >= 0));
      const f = new Map();
      for (let j = 1; j < path.length; j++) f.set(path[j], path[j - 1]);
      const shift = (v) => (f.has(v) ? f.get(v) : v);
      Sp = Sp.map(shift);
      D = D.map(shift);
      hole = path[path.length - 1];
      Object.assign(red, { hole_path: path, start_shifted: Sp, goal_shifted: D });
    }
    // TECCs joined by a bridge merge.
    const grp = range(teccs.length);
    const find = (a) => {
      while (grp[a] !== a) {
        grp[a] = grp[grp[a]];
        a = grp[a];
      }
      return a;
    };
    for (const [u, v] of G.edges) {
      if (lab[u] >= 0 && lab[v] >= 0 && lab[u] !== lab[v]) {
        const a = find(lab[u]), b = find(lab[v]);
        grp[Math.max(a, b)] = Math.min(a, b);
      }
    }
    const region = new Map();
    teccs.forEach((C, t) => {
      const g = find(t);
      if (!region.has(g)) region.set(g, new Set());
      const r = region.get(g);
      for (const v of C) {
        r.add(v);
        for (const w of G.adj[v]) r.add(w);
      }
    });
    const claim = fill(n, -1);
    const claimedGroups = new Set();
    const posClasses = [];
    const seen = fill(n, false);
    seen[hole] = true;
    const dq = [hole];
    for (let h = 0; h < dq.length; h++) {
      const v = dq[h];
      if (lab[v] >= 0 && !claimedGroups.has(find(lab[v]))) {
        const g = find(lab[v]);
        claimedGroups.add(g);
        const cls = sortNum(Array.from(region.get(g)).filter((u) => claim[u] < 0 && u !== hole));
        for (const u of cls) claim[u] = posClasses.length;
        posClasses.push(cls);
      } else if (claim[v] < 0 && v !== hole) {
        claim[v] = posClasses.length;
        posClasses.push([v]);
      }
      for (const w of G.adj[v]) {
        if (!seen[w]) {
          seen[w] = true;
          dq.push(w);
        }
      }
    }
    const atS = invert(n, Sp), atD = invert(n, D);
    let witness = null;
    let classes = [];
    for (const P of posClasses) {
      const ps = sortNum(P.map((v) => atS[v])), pd = sortNum(P.map((v) => atD[v]));
      classes.push(ps);
      if (!sameArray(ps, pd) && witness === null) {
        const pdSet = toSet(pd);
        witness = { pebble: ps.find((q) => !pdSet.has(q)), class: ps };
      }
    }
    classes = classes.filter((c) => c.length).sort(byFirst);
    const ok = witness === null;
    const reason = ok ? "every pebble stays inside its class, where all permutations are reachable"
      : explain(true, "one-hole", witness);
    red.position_classes = posClasses;
    return verdict(ok, "one-hole", reason, { classes: classes, witness: witness, reduction: red });
  }

  // N(TECCs) <= p <= n - 2 (Section 4.4): fill every TECC, collapse it to a composite vertex.
  function skeletonCase(G, S, D, lab, teccs) {
    const n = G.n, p = S.length;
    const A = chooseFill(n, p, teccs, D, false);
    const SA = reconfigure(G, S, A), DA = reconfigure(G, D, A);
    const Aset = toSet(A);
    const at = invert(n, SA);
    const node = fill(n, -1), cnode = fill(teccs.length, -1);
    const kind = [], origin = [];
    for (let v = 0; v < n; v++) {
      const t = lab[v];
      if (t < 0) {
        node[v] = kind.length;
        kind.push("vertex");
        origin.push(v);
      } else if (cnode[t] < 0) {
        cnode[t] = kind.length;
        kind.push("composite");
        origin.push(teccs[t]);
      }
    }
    const nd = (x) => (lab[x] < 0 ? node[x] : cnode[lab[x]]);
    const edges = [];
    for (const [u, v] of G.edges) {
      if (lab[u] < 0 || lab[v] < 0 || lab[u] !== lab[v]) edges.push([nd(u), nd(v)]);
    }
    const occupant = fill(kind.length, -1);
    const composite = kind.map((k) => k === "composite");
    const members = new Map();
    for (let v = 0; v < n; v++) if (lab[v] < 0 && Aset.has(v)) occupant[node[v]] = at[v];
    teccs.forEach((C, t) => {
      members.set(p + t, sortNum(C.map((v) => at[v])));
      occupant[cnode[t]] = p + t;
    });
    const classes = contractedClasses(kind.length, edges, occupant, composite, members, p);
    const [ok, wit] = checkClasses(classes, SA, DA);
    const tokens = {};
    members.forEach((m, t) => { tokens[String(t)] = m; });
    const red = {
      target_set: A, start_reduced: SA, goal_reduced: DA,
      tree: { n: kind.length, edges: sortLex(edges), kind: kind, origin: origin, occupant: occupant, tokens: tokens },
    };
    const reason = ok ? "every pebble can be exchanged with the pebble on its goal" : infeasibleReason(wit);
    return verdict(ok, "skeleton", reason, { classes: classes, witness: wit, reduction: red });
  }

  function pmrConnected(G, S, D) {
    const n = G.n, p = S.length;
    if (p === 0) return verdict(true, "trivial", "there are no pebbles", { classes: [] });
    if (G.m === n - 1) {
      if (p === n) {
        const ok = sameArray(S, D);
        return verdict(ok, "full", explain(true, "full", {}), {
          classes: range(p).map((i) => [i]),
          witness: ok ? null : { pebble: range(p).find((i) => S[i] !== D[i]) },
        });
      }
      const Sp = reconfigure(G, S, D);
      return treeCase(G, Sp, D, { start_reduced: Sp, goal_reduced: D.slice() });
    }
    if (isCycleGraph(G)) {
      if (p === n) return cycleCase(G, S, D, null);
      const Sp = reconfigure(G, S, D);
      return cycleCase(G, Sp, D, { start_reduced: Sp, goal_reduced: D.slice() });
    }
    const [lab, teccs] = teccInfo(G);
    if (p === n) return fullCase(G, S, D, lab, teccs);
    const Sp = reconfigure(G, S, D);
    const red = { start_reduced: Sp, goal_reduced: D.slice() };
    if (p === n - 1) return pmrOneHoleCase(G, Sp, D, lab, teccs, red);
    const N = teccs.reduce((s, c) => s + c.length, 0);
    if (p < N) {
      return verdict(true, "sparse",
        "p = " + p + " < N(TECCs) = " + N + ": every permutation is reachable (Theorem 5)",
        { classes: oneClass(p), reduction: red });
    }
    return skeletonCase(G, S, D, lab, teccs);
  }

  // -------------------------------------------------------------------------
  // Public entry points (feasibility.py)
  // -------------------------------------------------------------------------

  // Map a component verdict back to global pebble and vertex ids (drops the reduction).
  function relabel(v, pebs, verts, rotations) {
    const classes = v.classes != null ? v.classes.map((c) => sortNum(c.map((i) => pebs[i]))) : null;
    let groups = null;
    if (v.groups != null) {
      groups = v.groups.map((g) => {
        const out = Object.assign({}, g, { vertices: g.vertices.map((x) => verts[x]) });
        if ("root" in g) out.root = verts[g.root];
        return out;
      });
    }
    let wit = null;
    if (v.witness != null) {
      wit = Object.assign({}, v.witness);
      for (const key of ["pebble", "occupant"]) if (key in wit) wit[key] = pebs[wit[key]];
      for (const key of ["block", "leaves_component"]) if (key in wit) wit[key] = wit[key].map((x) => verts[x]);
      if ("class" in wit) wit.class = wit.class.map((i) => pebs[i]);
    }
    const reason = v.feasible ? v.reason : explain(rotations, v.case, wit);
    return verdict(v.feasible, v.case, reason, { classes: classes, groups: groups, witness: wit });
  }

  function feasible(graph, start, goal, rotations) {
    const G = toGraph(graph);
    const [S, D] = checkInstance(G, start, goal);
    const solve = rotations ? pmrConnected : pmgConnected;
    const [cid, comps] = components(G);
    if (comps.length <= 1) return solve(G, S, D);
    const parts = [];
    let classes = [], witness = null;
    comps.forEach((comp, k) => {
      const pebs = range(S.length).filter((i) => cid[S[i]] === k);
      if (!pebs.length) return;
      const [sub, verts] = subgraph(G, comp);
      const loc = new Map();
      verts.forEach((v, j) => loc.set(v, j));
      const Sk = pebs.map((i) => loc.get(S[i]));
      const leaving = pebs.filter((i) => cid[D[i]] !== k);
      if (leaving.length) {
        // The goal is unreachable; the classes of this component still come from its start.
        if (witness === null) witness = { pebble: leaving[0], leaves_component: comp };
        classes = classes.concat(relabel(solve(sub, Sk, Sk), pebs, verts, rotations).classes);
        return;
      }
      const v = relabel(solve(sub, Sk, pebs.map((i) => loc.get(D[i]))), pebs, verts, rotations);
      parts.push(v);
      classes = classes.concat(v.classes);
      if (!v.feasible && witness === null) witness = Object.assign({}, v.witness, { component: comp });
    });
    const ok = witness === null;
    let reason;
    if (ok) {
      reason = "every connected component is feasible on its own";
    } else if (!("component" in witness)) {
      reason = explain(rotations, "components", witness);
    } else {
      reason = "a connected component is infeasible: " + parts.find((p) => !p.feasible).reason;
    }
    return verdict(ok, "components", reason,
      { classes: classes.sort(byFirst), witness: witness, parts: parts });
  }

  function equivalenceClasses(graph, config, rotations) {
    const G = toGraph(graph);
    const c = checkConfig(G, config);
    return feasible(G, c, c, rotations).classes;
  }

  function structure(graph) {
    const G = toGraph(graph);
    const [lab, teccs] = teccInfo(G);
    return { teccLabel: lab, teccs: teccs, bridges: bridgesOf(G) };
  }

  const PebbleEngine = {
    version: "1.0.0",
    feasible: feasible,
    equivalenceClasses: equivalenceClasses,
    applyMove: applyMove,
    simpleCycles: function (graph) { return simpleCycles(graph); },
    structure: structure,
    // lower-level pieces, for the demo and the tests
    _internal: {
      makeGraph: makeGraph, components: components, biconnectedComponents: biconnectedComponents,
      twoEdgeConnectedComponents: twoEdgeConnectedComponents, isBipartite: isBipartite,
      isCycleGraph: isCycleGraph, isTheta0: isTheta0, hasEvenCycle: hasEvenCycle,
      reconfigure: reconfigure, treeClasses: treeClasses, parity: parity,
    },
  };

  root.PebbleEngine = PebbleEngine;
  if (typeof module !== "undefined" && module.exports) module.exports = PebbleEngine;
})(typeof globalThis !== "undefined" ? globalThis : this);
