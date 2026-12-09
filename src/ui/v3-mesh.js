/* ============================================================
   3D view (2/3): meshes. The static scene comes from S.shapes (a box per rectangle, a cylinder per circle; painted
   cells are already merged into rectangles), with the obstacles' edges, the floor, its 1 m grid and ambient occlusion
   at the obstacles' bases baked into floor vertex colours. It is built again only when S.shapes is another list, the
   world's size or the theme changed, never per frame, in chunks of at most 65,535 vertices (16-bit indices).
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
// Builds the scene when the shapes, the world's size or the theme changed; its time in ms, or -1 when nothing was due
function meshScene(gl) {
  if (MESH.key && MESH.shapes === S.shapes && MESH.w === W && MESH.h === H && MESH.tk === TK.key) return -1;
  const t0 = performance.now(),
    shapes = S.shapes;
  for (const c of MESH.chunks) (gl.deleteBuffer(c.vb), gl.deleteBuffer(c.ib));
  for (const b of [MESH.edges, MESH.floor, MESH.grid]) if (b) gl.deleteBuffer(b);
  // chunks of whole shapes, each under 65,536 vertices
  const plan = [];
  let cur = null,
    nEdge = 0,
    nf = 6;
  for (const s of shapes) {
    const [nv, ni, ne] = shapeSize(s);
    if (!cur || cur.nv + nv > 65535) plan.push((cur = {nv: 0, ni: 0, list: []}));
    cur.nv += nv;
    cur.ni += ni;
    cur.list.push(s);
    nEdge += ne;
    nf += s.t === 'c' ? 6 * circleN(s.r) : 120;
  }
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
  for (const s of shapes) skirt(F, s, dark);
  MESH.floor = glBuffer(gl, F.v);
  MESH.nFloor = F.n;
  const G = [];
  for (let x = 1; x < W; x++) G.push(x, 0, 0, x, H, 0);
  for (let y = 1; y < H; y++) G.push(0, y, 0, W, y, 0);
  MESH.grid = glBuffer(gl, new Float32Array(G));
  MESH.nGrid = G.length / 3;
  Object.assign(MESH, {key: 'built', shapes, w: W, h: H, tk: TK.key, nShapes: shapes.length, ms: performance.now() - t0});
  return MESH.ms;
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
