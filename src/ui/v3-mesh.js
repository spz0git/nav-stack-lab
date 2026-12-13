/* ============================================================
   3D view (2/3): meshes. The static scene comes from S.shapes (a box per rectangle, a cylinder per circle; painted
   cells are already merged into rectangles), with the obstacles' edges, the floor, its 1 m grid and ambient occlusion
   at the obstacles' bases baked into floor vertex colours. It is built again only when S.shapes is another list, the
   world's size or the theme changed, never per frame, in chunks of at most 65,535 vertices (16-bit indices). Each
   block's index range is kept, so that one can be left out and drawn faded (s15). In mapping mode (s16) the robot's
   map is shown instead: its cells as a texture on the floor, the occupied ones merged into blocks, rebuilt from S.lo.
   ============================================================ */
const MESH = {
  key: '',
  shapes: null,
  w: 0,
  h: 0,
  tk: '',
  chunks: [],
  edges: null,
  nEdge: 0,
  floor: null,
  nFloor: 0,
  grid: null,
  nGrid: 0,
  nShapes: 0,
  ms: 0
};
const FLAT_FS = 7, // a flat vertex: x y, ox oy, u v, rgba (one 32-bit slot)
  AO_W = 0.35; // how far the darkening at an obstacle's base reaches [m]
const circleN = r => clamp(Math.round(r * 40), 16, 48),
  arcPt = (k, n) => [Math.cos((k * TAU) / n), Math.sin((k * TAU) / n)];
// A box's faces (top and four sides) and a cylinder's (side and top) as quads q(4 corners, normal) and triangles
// t(3 corners, normal); edges e(a, b) along the top and the box's corners. Shared by the scene and the unit meshes.
function boxFaces(x0, y0, x1, y1, h, q, e) {
  const c = [
    [x0, y0],
    [x1, y0],
    [x1, y1],
    [x0, y1]
  ];
  q(c[0], c[1], c[2], c[3], h, h, [0, 0, 1]);
  for (let i = 0; i < 4; i++) {
    const a = c[i],
      b = c[(i + 1) % 4];
    q(a, b, b, a, 0, h, [Math.sign(b[1] - a[1]), Math.sign(a[0] - b[0]), 0]);
    if (e) (e(a, h, b, h), e(a, 0, a, h));
  }
}
function cylFaces(x, y, r, h, n, q, t, e) {
  for (let k = 0; k < n; k++) {
    const [c0, s0] = arcPt(k, n),
      [c1, s1] = arcPt(k + 1, n),
      a = [x + r * c0, y + r * s0],
      b = [x + r * c1, y + r * s1];
    q(a, b, b, a, 0, h, [c0, s0, 0], [c1, s1, 0]);
    t([x, y], a, b, h, [0, 0, 1]);
    if (e) e(a, h, b, h);
  }
}
// ---------- the static scene ----------
// a chunk's writer over typed arrays: vertices x y z nx ny nz, 16-bit indices
function litWriter(nv, ni) {
  const L = {v: new Float32Array(nv * 6), i: new Uint16Array(ni), nv: 0, ni: 0};
  const v = (p, z, n) => (L.v.set([p[0], p[1], z, n[0], n[1], n[2]], L.nv * 6), L.nv++);
  L.q = (a, b, c, d, za, zc, n, n2) => {
    const o = L.nv;
    (v(a, za, n), v(b, za, n2 || n), v(c, zc, n2 || n), v(d, zc, n));
    L.i.set([o, o + 1, o + 2, o, o + 2, o + 3], L.ni);
    L.ni += 6;
  };
  L.t = (a, b, c, z, n) => {
    const o = L.nv;
    (v(a, z, n), v(b, z, n), v(c, z, n));
    L.i.set([o, o + 1, o + 2], L.ni);
    L.ni += 3;
  };
  return L;
}
const shapeTop = s => (s.border ? HEIGHTS.wall : HEIGHTS.obstacle),
  shapeSize = s => (s.t === 'r' ? [20, 30, 16] : [7 * circleN(s.r), 9 * circleN(s.r), 2 * circleN(s.r)]); // vertices, indices, edge ends
function shapeMesh(L, E, s) {
  const h = shapeTop(s);
  if (s.t === 'r') boxFaces(s.x, s.y, s.x + s.w, s.y + s.h, h, L.q, E);
  else cylFaces(s.x, s.y, s.r, h, circleN(s.r), L.q, L.t, E);
}
// the floor: one quad, then each obstacle's skirt (dark at its base, clear AO_W out), clipped to the world
function floorQuad(F, a, b, c, d, ca, cc) {
  for (const [p, col] of [
    [a, ca],
    [b, ca],
    [c, cc],
    [a, ca],
    [c, cc],
    [d, cc]
  ]) {
    F.v.set([clamp(p[0], 0, W), clamp(p[1], 0, H), 0, 0, GLTEX.su, GLTEX.sv], F.n * FLAT_FS);
    F.u[F.n * FLAT_FS + 6] = col;
    F.n++;
  }
}
function skirt(F, s, dark) {
  const out = (p, dx, dy) => [p[0] + dx * AO_W, p[1] + dy * AO_W];
  if (s.t === 'c') {
    const n = circleN(s.r);
    for (let k = 0; k < n; k++) {
      const [c0, s0] = arcPt(k, n),
        [c1, s1] = arcPt(k + 1, n),
        a = [s.x + s.r * c0, s.y + s.r * s0],
        b = [s.x + s.r * c1, s.y + s.r * s1];
      floorQuad(F, a, b, out(b, c1, s1), out(a, c0, s0), dark, 0);
    }
    return;
  }
  const c = [
    [s.x, s.y],
    [s.x + s.w, s.y],
    [s.x + s.w, s.y + s.h],
    [s.x, s.y + s.h]
  ];
  for (let i = 0; i < 4; i++) {
    const a = c[i],
      b = c[(i + 1) % 4],
      nx = Math.sign(b[1] - a[1]),
      ny = Math.sign(a[0] - b[0]),
      a0 = Math.atan2(ny, nx);
    floorQuad(F, a, b, out(b, nx, ny), out(a, nx, ny), dark, 0);
    // the corner after b: a quarter fan out from it
    for (let k = 0; k < 4; k++) {
      const u = a0 + (k * Math.PI) / 8,
        w = a0 + ((k + 1) * Math.PI) / 8;
      floorQuad(F, b, b, out(b, Math.cos(w), Math.sin(w)), out(b, Math.cos(u), Math.sin(u)), dark, 0);
    }
  }
}
// a block list's per-block arrays: its chunk, first index and index count, and how far it is faded (0–1)
function blockArrays(B, list) {
  const n = list.length;
  Object.assign(B, {list, ch: new Int32Array(n), i0: new Int32Array(n), ni: new Int32Array(n), p: new Float32Array(n), snap: true});
}
// Builds the scene when the shapes, the world's size, the theme or the mapping mode changed; its time in ms, or -1
// when nothing was due
function meshScene(gl) {
  const map = P.per === 'mapping';
  if (MESH.key && MESH.shapes === S.shapes && MESH.w === W && MESH.h === H && MESH.tk === TK.key && MESH.map === map) return -1;
  const t0 = performance.now(),
    shapes = S.shapes;
  for (const c of MESH.chunks) (gl.deleteBuffer(c.vb), gl.deleteBuffer(c.ib));
  for (const b of [MESH.edges, MESH.floor, MESH.grid, MESH.ghost]) if (b) gl.deleteBuffer(b);
  // chunks of whole shapes, each under 65,536 vertices
  const plan = [];
  let cur = null,
    nEdge = 0,
    nf = 6;
  blockArrays(MESH, shapes);
  shapes.forEach((s, k) => {
    const [nv, ni, ne] = shapeSize(s);
    if (!cur || cur.nv + nv > 65535) plan.push((cur = {nv: 0, ni: 0, list: []}));
    MESH.ch[k] = plan.length - 1;
    MESH.i0[k] = cur.ni;
    MESH.ni[k] = ni;
    cur.nv += nv;
    cur.ni += ni;
    cur.list.push(s);
    nEdge += ne;
    nf += s.t === 'c' ? 6 * circleN(s.r) : 120;
  });
  const E = {v: new Float32Array(nEdge * 3), n: 0},
    edge = (a, za, b, zb) => (E.v.set([a[0], a[1], za, b[0], b[1], zb], E.n * 3), (E.n += 2));
  MESH.chunks = plan.map(p => {
    const L = litWriter(p.nv, p.ni);
    for (const s of p.list) shapeMesh(L, edge, s);
    return {vb: glBuffer(gl, L.v), ib: glBuffer(gl, L.i, true), n: L.ni};
  });
  MESH.edges = glBuffer(gl, E.v);
  MESH.nEdge = E.n;
  const fb = new ArrayBuffer(nf * FLAT_FS * 4),
    F = {v: new Float32Array(fb), u: new Uint32Array(fb), n: 0},
    bg = tkc('map-bg', 1),
    dark = (Math.round((TK.dark ? 0.34 : 0.16) * 255) << 24) >>> 0;
  floorQuad(F, [0, 0], [W, 0], [W, H], [0, H], bg, bg);
  if (!map) for (const s of shapes) skirt(F, s, dark);
  MESH.floor = glBuffer(gl, F.v);
  MESH.nFloor = F.n;
  const G = [];
  for (let x = 1; x < W; x++) G.push(x, 0, 0, x, H, 0);
  for (let y = 1; y < H; y++) G.push(0, y, 0, W, y, 0);
  MESH.grid = glBuffer(gl, new Float32Array(G));
  MESH.nGrid = G.length / 3;
  // in mapping mode the true shapes' outlines, dashed, for the Ghost layer (s16 r3), written through the marks'
  // writers (their buffer is refilled after any build)
  fN = 0;
  if (map)
    for (const s of shapes) {
      const c = tkc('muted', 0.7),
        lw = DRAW.lw,
        on = 4 * lw;
      if (s.t === 'c') fring(s.x, s.y, s.r, lw, c, on, 0);
      else {
        dPh = 0;
        for (let i = 0, q = [s.x, s.y, s.x + s.w, s.y, s.x + s.w, s.y + s.h, s.x, s.y + s.h, s.x, s.y]; i < 8; i += 2)
          fdash(q[i], q[i + 1], q[i + 2], q[i + 3], lw, c, on, 0.75 * on);
      }
    }
  MESH.ghost = glBuffer(gl, FV.subarray(0, Math.max(1, fN) * FLAT_FS));
  MESH.nGhost = fN;
  Object.assign(MESH, {key: 'built', shapes, map, w: W, h: H, tk: TK.key, nShapes: shapes.length, ms: performance.now() - t0});
  return MESH.ms;
}
// ---------- the robot's map (s16): S.lo as the 2D map paints it, occupied cells raised as merged blocks ----------
const MAPV = {key: '', t: -1e9, due: false, pend: false, list: [], chunks: [], edges: null, nEdge: 0, tex: null, ms: 0, px: null};
// a unit box's 20 vertices and 30 indices ([0, 1]² × [0, 1]), scaled into each mapped block
const BOX1 = unitMesh(q => boxFaces(0, 0, 1, 1, 1, q));
// Builds the map's texture and blocks when dirty.occ was set at least 0.5 s after the last build (s16 r4), or the
// world's size or the theme changed; its time in ms, or -1. On a frame that refills the marks (busy) a due build
// waits up to 100 ms more for one that does not, so the two do not add up. Only the rows of cells that changed are
// painted again, and the blocks only when a cell changed sides of S.lo = 0, from the rows' runs of occupied cells
// (found again in the rows where one did, M.rd); while the map grows, the blocks follow on the next quiet frame
// (M.pend), so no one frame carries the whole build (s11 r1). Both from M.prev, the map the floor shows. M.ms is the
// build's whole time. dirty.occ is the 2D map's flag: the 3D view takes it while shown, sets it again when it hides.
function meshMap(gl, busy) {
  const M = MAPV,
    now = performance.now(),
    key = GW + 'x' + GH + TK.key;
  if (dirty.occ) ((M.due = true), (dirty.occ = false));
  if (M.pend && M.key === key) {
    if (busy && now - M.t < 100) return -1;
    M.pend = false;
    mapSolid(gl, M);
    return (M.ms += performance.now() - now);
  }
  if (M.key === key && !(M.due && now - M.t >= (busy ? 600 : 500))) return -1;
  const fresh = !M.px || M.px.length !== 4 * NC || M.gw !== GW,
    full = fresh || !M.tex || M.key !== key,
    lo = S.lo;
  Object.assign(M, {key, t: now, due: false});
  if (fresh) {
    Object.assign(M, {
      px: new Uint8ClampedArray(4 * NC),
      rd: new Uint8Array(GH),
      runs: [],
      open: new Int32Array(GW),
      up: new Int32Array(GW + 1),
      ur: new Int32Array(GW + 1),
      gw: GW,
      prev: new Float32Array(NC)
    });
  }
  // what changed since the last build: the rows to paint again, and whether a cell crossed 0 (the blocks change)
  const P0 = M.prev;
  let j0 = full ? 0 : GH,
    j1 = full ? GH - 1 : -1,
    side = full;
  for (let k = 0; k < NC; k++) {
    const l = lo[k],
      p = P0[k];
    if (l === p) continue;
    const j = (k / GW) | 0;
    if (j < j0) j0 = j;
    if (j > j1) j1 = j;
    if (l > 0 !== p > 0) side = M.rd[j] = 1;
    P0[k] = l;
  }
  if (full) (P0.set(lo), M.rd.fill(1));
  if (j1 >= j0) mapFloor(gl, M, lo, j0, j1, full);
  M.pend = side && !full;
  if (side && full) mapSolid(gl, M);
  return (M.ms = performance.now() - now);
}
// the blocks and their edges from the rows' runs
function mapSolid(gl, M) {
  mapRuns(M, M.prev);
  mapBlocks(gl, M, mapMerge(M));
  mapEdges(gl, M);
}
// (in parts, each a small function: the page's JIT optimises each one soon, not the whole as one large function)
// the floor's rows j0 to j1: unknown, blended toward free or occupied by the log-odds, as paintOcc (ui/map.js); the
// texture's storage is made once per context and world size, later builds only replace those rows' texels
function mapFloor(gl, M, lo, j0, j1, full) {
  const [U, Fr, O] = ['unknown', 'map-bg', 'occ'].map(n => [0, 1, 2].map(i => Math.round(TK.f[n][i] * 255))),
    d = M.px;
  for (let k = j0 * GW; k < (j1 + 1) * GW; k++) {
    const l = lo[k],
      t = Math.min(1, Math.abs(l) / 2),
      c = l < 0 ? Fr : O;
    d[4 * k] = U[0] + (c[0] - U[0]) * t;
    d[4 * k + 1] = U[1] + (c[1] - U[1]) * t;
    d[4 * k + 2] = U[2] + (c[2] - U[2]) * t;
    d[4 * k + 3] = 255;
  }
  const u8 = new Uint8Array(d.buffer);
  if (full) {
    M.tex = M.tex || gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, M.tex);
    for (const k of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, k, gl.CLAMP_TO_EDGE);
    for (const k of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, k, gl.NEAREST);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, GW, GH, 0, gl.RGBA, gl.UNSIGNED_BYTE, u8);
  } else {
    gl.bindTexture(gl.TEXTURE_2D, M.tex);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, j0, GW, j1 - j0 + 1, gl.RGBA, gl.UNSIGNED_BYTE, u8.subarray(4 * j0 * GW, 4 * (j1 + 1) * GW));
  }
}
// each changed row's runs of occupied cells (lo > 0), [start, end, …] in cell columns
function mapRuns(M, lo) {
  for (let j = 0; j < GH; j++) {
    if (!M.rd[j]) continue;
    const R = M.runs[j] || (M.runs[j] = []),
      o = j * GW;
    R.length = M.rd[j] = 0;
    for (let i = 0; i < GW; i++)
      if (lo[o + i] > 0) {
        R.push(i);
        while (++i < GW && lo[o + i] > 0);
        R.push(i);
      }
  }
}
// the runs as rectangles: a run under one of the same span in the row before joins it
function mapMerge(M) {
  const open = M.open.fill(-1),
    list = [];
  for (let j = 0; j < GH; j++)
    for (let R = M.runs[j], k = 0; k < R.length; k += 2) {
      const i = R[k],
        e = R[k + 1],
        b = list[open[i]];
      if (b && b.e === e && b.j1 === j) ((b.j1 = j + 1), (b.h += RES));
      else ((open[i] = list.length), list.push({t: 'r', x: i * RES, y: j * RES, w: (e - i) * RES, h: RES, e, j1: j + 1}));
    }
  return list;
}
// the blocks, in chunks of 3276 (65,520 vertices): one vertex scratch and one index buffer (the same boxes in every
// chunk), made once per context; each chunk's vertex buffer refilled
function mapBlocks(gl, M, list) {
  blockArrays(M, list);
  const [BV, BI] = BOX1,
    per = 3276,
    hb = HEIGHTS.obstacle;
  if (!M.ib) {
    const ix = new Uint16Array(per * 30);
    for (let k = 0; k < per; k++) for (let j = 0; j < 30; j++) ix[k * 30 + j] = BI[j] + k * 20;
    Object.assign(M, {ib: glBuffer(gl, ix, true), v: new Float32Array(per * 120), vbs: []});
  }
  M.chunks = [];
  for (let c0 = 0; c0 < list.length; c0 += per) {
    const n = Math.min(per, list.length - c0),
      v = M.v,
      vb = M.vbs[M.chunks.length] || (M.vbs[M.chunks.length] = gl.createBuffer());
    for (let k = 0; k < n; k++) {
      const s = list[c0 + k];
      for (let j = 0; j < 20; j++) {
        const a = BV[j],
          o = (k * 20 + j) * 6;
        v[o] = s.x + a[0] * s.w;
        v[o + 1] = s.y + a[1] * s.h;
        v[o + 2] = a[2] * hb;
        v[o + 3] = a[3];
        v[o + 4] = a[4];
        v[o + 5] = a[5];
      }
      M.ch[c0 + k] = M.chunks.length;
      M.i0[c0 + k] = k * 30;
      M.ni[c0 + k] = 30;
    }
    gl.bindBuffer(gl.ARRAY_BUFFER, vb);
    gl.bufferData(gl.ARRAY_BUFFER, v.subarray(0, n * 120), gl.DYNAMIC_DRAW);
    M.chunks.push({vb, ib: M.ib, n: n * 30});
  }
}
// the edges: the map's outline along the top, where an occupied cell meets a free one (not each block's seams, nor an
// upright at every step of a jagged wall). One pass along the rows' runs: the lines across x at each row's lower
// side where it and the row before differ, and across y at its runs' ends, each joined to the one from the row before
// (up[i], when ur[i] says there is one). Into a scratch that only grows and one buffer per context.
function mapEdges(gl, M) {
  const h = HEIGHTS.obstacle,
    Z = [],
    up = M.up,
    ur = M.ur.fill(-2),
    put = (x0, y0, x1, y1) => {
      if (ne + 6 > E.length) ((E = new Float32Array(2 * E.length)).set(M.e), (M.e = E));
      E[ne] = x0;
      E[ne + 1] = y0;
      E[ne + 3] = x1;
      E[ne + 4] = y1;
      E[ne + 2] = E[ne + 5] = h;
      ne += 6;
    };
  let E = M.e || (M.e = new Float32Array(6144)),
    ne = 0;
  for (let j = 0; j <= GH; j++) {
    const A = M.runs[j - 1] || Z,
      B = (j < GH && M.runs[j]) || Z;
    // both rows' run ends in order, but not one in both: they open and close the lines
    for (let a = 0, b = 0, i0 = -1, x; a < A.length || b < B.length;) {
      if (b >= B.length || A[a] < B[b]) x = A[a++];
      else if (a >= A.length || B[b] < A[a]) x = B[b++];
      else {
        (a++, b++);
        continue;
      }
      if (i0 < 0) i0 = x;
      else (put(i0 * RES, j * RES, x * RES, j * RES), (i0 = -1));
    }
    for (let k = 0; k < B.length; k++) {
      const i = B[k];
      if (ur[i] === j - 1) E[up[i] + 4] = (j + 1) * RES;
      else ((up[i] = ne), put(i * RES, j * RES, i * RES, (j + 1) * RES));
      ur[i] = j;
    }
  }
  gl.bindBuffer(gl.ARRAY_BUFFER, (M.edges = M.edges || gl.createBuffer()));
  gl.bufferData(gl.ARRAY_BUFFER, E.subarray(0, Math.max(3, ne)), gl.DYNAMIC_DRAW);
  M.nEdge = ne / 3;
}
// ---------- the unit meshes of the instanced shapes, each copied INST_K times with its instance id ----------
// Vertex: x y z, nx ny nz, lift, id. Box: [-½, ½]² × [0, 1]; cylinder: r 1, z 0–1; capsule: r 1, a bottom half sphere
// about z = 1 and a top one lifted by the instance's ez (so it stays round at any height).
function unitMesh(build) {
  const V = [],
    I = [],
    v = (p, z, n, lift) => V.push([p[0], p[1], z, n[0], n[1], n[2], lift || 0]) - 1;
  build(
    (a, b, c, d, za, zc, n, n2) => {
      const o = v(a, za, n);
      (v(b, za, n2 || n), v(c, zc, n2 || n), v(d, zc, n));
      I.push(o, o + 1, o + 2, o, o + 2, o + 3);
    },
    (a, b, c, z, n) => I.push(v(a, z, n), v(b, z, n), v(c, z, n)),
    v,
    I
  );
  return [V, I];
}
function unitCapsule(v, I) {
  const n = 16,
    m = 4;
  // rings from the bottom pole to the top pole; the two equators are both at z = 1, the upper one lifted
  for (let h = 0; h < 2; h++)
    for (let j = 0; j <= m; j++) {
      const ph = ((h ? j : j - m) * Math.PI) / 2 / m,
        r = Math.cos(ph);
      for (let k = 0; k <= n; k++) {
        const [c, s] = arcPt(k, n);
        v([r * c, r * s], 1 + Math.sin(ph), [r * c, r * s, Math.sin(ph)], h);
      }
    }
  for (let j = 0; j < 2 * m + 1; j++)
    for (let k = 0; k < n; k++) {
      const a = j * (n + 1) + k,
        b = a + n + 1;
      I.push(a, a + 1, b + 1, a, b + 1, b);
    }
}
function meshUnits(gl) {
  const T = 1, // v3-not-z: the unit shapes' top, scaled by a height from HEIGHTS when drawn
    make = ([V, I]) => {
      const nv = V.length,
        vb = new Float32Array(nv * INST_K * 8),
        ib = new Uint16Array(I.length * INST_K);
      for (let k = 0; k < INST_K; k++) {
        V.forEach((x, j) => (vb.set(x, (k * nv + j) * 8), (vb[(k * nv + j) * 8 + 7] = k)));
        I.forEach((x, j) => (ib[k * I.length + j] = x + k * nv));
      }
      return {vb: glBuffer(gl, vb), ib: glBuffer(gl, ib, true), ni: I.length};
    };
  V3.unit = {
    box: make(unitMesh(q => boxFaces(-0.5, -0.5, 0.5, 0.5, T, q))),
    cyl: make(unitMesh((q, t) => cylFaces(0, 0, 1, T, 24, q, t))),
    cap: make(unitMesh((q, t, v, I) => unitCapsule(v, I)))
  };
}
