/* ============================================================
   3D view (1/3): WebGL context, shaders, texture, matrices, the map's colours (docs/specs/3d-view.md s2, s10, s12).
   Own code, no library: WebGL2 when present, else WebGL1 with no extension (GLSL ES 1.00 runs on both). Everything
   here is made once per context; a lost one makes it again. Core (x, y) is scene (x, y), z up, θ a turn about +z.
   ============================================================ */
const V3 = {on: false, dirty: true, gl: null, kind: null, cv: null, lost: false, why: '', tried: false, loseExt: null};
Object.assign(V3, {prog: {}, buf: {}, tex: null, unit: null, mode: '2d', cam: 'orbit'});
// attribute locations shared by every program (bound before linking): a switch only toggles which are enabled
const A_POS = 0,
  A_B = 1,
  A_C = 2,
  A_COL = 3;
// Key light (ux s12 r2) from azimuth 135° (counter-clockwise from +x, like θ: north-west), elevation 50°, over a
// hemisphere: hemi(n.z) + k·max(0, n·L) gives a top face 100 % of its token, a side facing the light 85 %, away 70 %.
const LIGHT_EL = (50 * Math.PI) / 180,
  LIGHT_AZ = (135 * Math.PI) / 180,
  LIGHT_K = 0.15 / Math.cos(LIGHT_EL),
  LIGHT_SKY = 1 - LIGHT_K * Math.sin(LIGHT_EL),
  LIGHT_DIR = new Float32Array([Math.cos(LIGHT_EL) * Math.cos(LIGHT_AZ), Math.cos(LIGHT_EL) * Math.sin(LIGHT_AZ), Math.sin(LIGHT_EL)]),
  LIGHT_HEMI = new Float32Array([1.4 - LIGHT_SKY, LIGHT_SKY, LIGHT_K]);
const SH_LIGHT = 'uniform vec3 uL;uniform vec3 uK;float shade(vec3 n){return mix(uK.x,uK.y,0.5+0.5*n.z)+uK.z*max(dot(n,uL),0.0);}',
  SH_COL = 'precision mediump float;varying vec4 vC;void main(){gl_FragColor=vC;}';
// Instances: K shapes per draw, 3 vec4 each in uniforms (x y z0 θ; sx sy sz ez; r g b a), picked by a per-vertex id
// (WebGL1 guarantees 128 vertex uniform vectors; no instancing extension)
const INST_K = 32;
// [vertex, fragment, attributes]
const SHADERS = {
  lit: [
    `attribute vec3 aP;attribute vec3 aN;uniform mat4 uVP;uniform vec4 uCol;varying vec4 vC;${SH_LIGHT}
void main(){vC=vec4(uCol.rgb*shade(aN),uCol.a);gl_Position=uVP*vec4(aP,1.0);}`,
    SH_COL,
    ['aP', 'aN']
  ],
  inst: [
    `attribute vec3 aP;attribute vec3 aN;attribute vec2 aE;uniform mat4 uVP;uniform vec4 uI[${3 * INST_K}];varying vec4 vC;${SH_LIGHT}
void main(){int i=int(aE.y)*3;vec4 a=uI[i];vec4 b=uI[i+1];vec4 c=uI[i+2];float cs=cos(a.w);float sn=sin(a.w);
vec3 p=vec3(aP.x*b.x,aP.y*b.y,aP.z*b.z+aE.x*b.w);vC=vec4(c.rgb*shade(vec3(cs*aN.x-sn*aN.y,sn*aN.x+cs*aN.y,aN.z)),c.a);
gl_Position=uVP*vec4(a.x+cs*p.x-sn*p.y,a.y+sn*p.x+cs*p.y,a.z+p.z,1.0);}`,
    SH_COL,
    ['aP', 'aN', 'aE']
  ],
  // marks on the plane z = uZ; aO: an offset turned by uR to face the camera (numbers); aT: texture place
  flat: [
    `attribute vec2 aP;attribute vec2 aO;attribute vec2 aT;attribute vec4 aC;uniform mat4 uVP;uniform float uZ;uniform vec2 uR;
varying vec2 vT;varying vec4 vC;void main(){vT=aT;vC=aC;gl_Position=uVP*vec4(aP.x+uR.x*aO.x-uR.y*aO.y,aP.y+uR.y*aO.x+uR.x*aO.y,uZ,1.0);}`,
    'precision mediump float;uniform sampler2D uTex;varying vec2 vT;varying vec4 vC;void main(){gl_FragColor=vec4(vC.rgb,vC.a*texture2D(uTex,vT).a);}',
    ['aP', 'aO', 'aT', 'aC']
  ],
  // contact shadow (ux s12 r3): a rounded-box footprint (aH: half sizes, corner radius, opacity) blurred to 0.15 m past it
  shadow: [
    'attribute vec2 aP;attribute vec2 aO;attribute vec4 aH;uniform mat4 uVP;varying vec2 vL;varying vec4 vH;void main(){vL=aO;vH=aH;gl_Position=uVP*vec4(aP,0.0,1.0);}',
    `precision mediump float;varying vec2 vL;varying vec4 vH;void main(){vec2 q=abs(vL)-vH.xy+vH.z;
float d=length(max(q,0.0))+min(max(q.x,q.y),0.0)-vH.z;gl_FragColor=vec4(0.0,0.0,0.0,vH.w*(1.0-smoothstep(-0.05,0.15,d)));}`,
    ['aP', 'aO', 'aH']
  ],
  // round dots of uS.x px at depth 1 (at least uS.y px), on the plane z = uZ
  pts: [
    `attribute vec2 aP;attribute vec4 aC;uniform mat4 uVP;uniform float uZ;uniform vec2 uS;varying vec4 vC;
void main(){vC=aC;gl_Position=uVP*vec4(aP,uZ,1.0);gl_PointSize=clamp(uS.x/gl_Position.w,uS.y,24.0);}`,
    'precision mediump float;varying vec4 vC;void main(){gl_FragColor=vec4(vC.rgb,vC.a*(1.0-smoothstep(0.32,0.5,length(gl_PointCoord-0.5))));}',
    ['aP', null, null, 'aC']
  ],
  // the robot's map on the floor (s16 r1): one texel per grid cell, the world's size in uS
  occ: [
    'attribute vec2 aP;uniform mat4 uVP;uniform vec2 uS;varying vec2 vT;void main(){vT=aP/uS;gl_Position=uVP*vec4(aP,0.0,1.0);}',
    'precision mediump float;uniform sampler2D uTex;varying vec2 vT;void main(){gl_FragColor=texture2D(uTex,vT);}',
    ['aP']
  ],
  line: [
    'attribute vec3 aP;uniform mat4 uVP;void main(){gl_Position=uVP*vec4(aP,1.0);}',
    'precision mediump float;uniform vec4 uCol;void main(){gl_FragColor=uCol;}',
    ['aP']
  ]
};
function glProgram(gl, name) {
  const [vs, fs, at] = SHADERS[name],
    p = gl.createProgram();
  [vs, fs].forEach((src, i) => {
    const s = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) throw new Error(`the ${name} shader did not compile`);
    gl.attachShader(p, s);
  });
  let mask = 0;
  at.forEach((a, loc) => a && (gl.bindAttribLocation(p, loc, a), (mask |= 1 << loc)));
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS) && !gl.isContextLost()) throw new Error(`the ${name} shader did not link`);
  const u = {};
  for (const n of ['uVP', 'uCol', 'uL', 'uK', 'uI', 'uZ', 'uR', 'uTex', 'uS']) u[n] = gl.getUniformLocation(p, n);
  return {p, u, mask};
}
// The texture, drawn in code at start-up (s2 r2): digits 0–9 white on clear for the goals' numbers, and a solid white
// block whose centre every other flat mark samples
const GLTEX = {w: 512, h: 64, cell: 48, su: 504 / 512, sv: 56 / 64};
function glTexture(gl) {
  const c = document.createElement('canvas'),
    g = c.getContext('2d');
  c.width = GLTEX.w;
  c.height = GLTEX.h;
  g.fillStyle = '#fff';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.font = `700 40px ${getComputedStyle(document.body).getPropertyValue('--f-mono').trim() || 'monospace'}`;
  for (let d = 0; d < 10; d++) g.fillText(String(d), d * 48 + 24, 26);
  g.fillRect(GLTEX.w - 16, GLTEX.h - 16, 16, 16);
  const t = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, t);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c);
  for (const k of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, k, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  return t;
}
// a buffer from data, or of n bytes to be filled each frame
function glBuffer(gl, data, index) {
  const b = gl.createBuffer(),
    T = index ? gl.ELEMENT_ARRAY_BUFFER : gl.ARRAY_BUFFER;
  gl.bindBuffer(T, b);
  gl.bufferData(T, data, typeof data === 'number' ? gl.DYNAMIC_DRAW : gl.STATIC_DRAW);
  return b;
}
let glMask = 0; // the attribute locations enabled now
function glUse(gl, pr) {
  gl.useProgram(pr.p);
  for (let l = 0; l < 4; l++)
    if (((pr.mask ^ glMask) >> l) & 1) (pr.mask >> l) & 1 ? gl.enableVertexAttribArray(l) : gl.disableVertexAttribArray(l);
  glMask = pr.mask;
}
// #map3d, in the map's slot after #map, hidden until 3D is shown (its label and tab stop: ux s12 r6)
function glCanvas() {
  let c = $('#map3d');
  if (c) return c;
  c = document.createElement('canvas');
  c.id = 'map3d';
  c.hidden = true;
  c.tabIndex = 0;
  c.setAttribute(
    'aria-label',
    '3D view of the robot and its world. Drag to turn, pinch or scroll to zoom, tap the floor to add a goal; arrows turn, plus and minus zoom.'
  );
  $('#map').after(c);
  return c;
}
// The context and all that lives in it; '' or why there is no 3D view (s10 r1: no WebGL, or a shader that fails)
function glStart(cv) {
  let gl = null;
  for (const k of ['webgl2', 'webgl', 'experimental-webgl']) {
    try {
      gl = cv.getContext(k, {
        antialias: true,
        alpha: false,
        stencil: false,
        failIfMajorPerformanceCaveat: false,
        powerPreference: 'low-power',
        preserveDrawingBuffer: false
      });
    } catch (e) {
      gl = null;
    }
    if (gl) {
      V3.kind = k;
      break;
    }
  }
  if (!gl) return 'This browser does not offer WebGL.';
  if (!cv.dataset.v3) {
    cv.dataset.v3 = '1';
    cv.addEventListener('webglcontextlost', e => (e.preventDefault(), v3Lost()));
    cv.addEventListener('webglcontextrestored', () => v3Restored());
  }
  V3.gl = gl;
  V3.loseExt = gl.getExtension('WEBGL_lose_context');
  try {
    glSetup(gl);
  } catch (e) {
    V3.gl = null;
    return `Its graphics could not be set up: ${e.message}.`;
  }
  return '';
}
// programs, unit meshes, texture and dynamic buffers on a new or restored context; the static scene follows at the
// next draw (the old buffers belonged to the lost context)
function glSetup(gl) {
  for (const n in SHADERS) V3.prog[n] = glProgram(gl, n);
  for (let l = 0; l < 4; l++) gl.disableVertexAttribArray(l);
  glMask = 0;
  V3.tex = glTexture(gl);
  meshUnits(gl);
  Object.assign(MESH, {key: '', chunks: [], edges: null, floor: null, grid: null, ghost: null});
  Object.assign(MAPV, {key: '', chunks: [], edges: null, tex: null, ib: null});
  drawBuffers(gl);
  gl.depthFunc(gl.LEQUAL);
  gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
}
// ---------- matrices: column-major Float32Array(16), written in place ----------
function m4persp(o, fovy, asp, n, f) {
  const t = 1 / Math.tan(fovy / 2);
  o.fill(0);
  o[0] = t / asp;
  o[5] = t;
  o[10] = (f + n) / (n - f);
  o[11] = -1;
  o[14] = (2 * f * n) / (n - f);
}
// a camera at e looking at t, +z up (+y when it looks straight down)
function m4look(o, ex, ey, ez, tx, ty, tz) {
  let fx = tx - ex,
    fy = ty - ey,
    fz = tz - ez,
    l = Math.sqrt(fx * fx + fy * fy + fz * fz) || 1;
  fx /= l;
  fy /= l;
  fz /= l;
  const up = Math.abs(fz) > 0.9999;
  let sx = up ? -fz : fy,
    sy = up ? 0 : -fx,
    sz = up ? fx : 0;
  l = Math.sqrt(sx * sx + sy * sy + sz * sz) || 1;
  sx /= l;
  sy /= l;
  sz /= l;
  const ux = sy * fz - sz * fy,
    uy = sz * fx - sx * fz,
    uz = sx * fy - sy * fx;
  o[0] = sx;
  o[4] = sy;
  o[8] = sz;
  o[1] = ux;
  o[5] = uy;
  o[9] = uz;
  o[2] = -fx;
  o[6] = -fy;
  o[10] = -fz;
  o[3] = o[7] = o[11] = 0;
  o[12] = -(sx * ex + sy * ey + sz * ez);
  o[13] = -(ux * ex + uy * ey + uz * ez);
  o[14] = fx * ex + fy * ey + fz * ez;
  o[15] = 1;
}
function m4mul(o, a, b) {
  for (let c = 0; c < 4; c++)
    for (let r = 0; r < 4; r++)
      o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
}
// ---------- the map's colours (ux s12 r1), read again when the theme changes: packed 0xAABBGGRR and as floats ----------
const TK = {key: '', dark: false, packed: {}, f: {}},
  TK_NAMES = [
    'bg',
    'ink',
    'muted',
    'accent',
    'amber',
    'beacon',
    'rose',
    'radar',
    'ok',
    'warn',
    'bad',
    'map-bg',
    'obst',
    'obst-edge',
    'grid',
    'occ',
    'unknown'
  ];
function tkRead() {
  const cs = getComputedStyle(document.documentElement),
    vals = TK_NAMES.map(n => cs.getPropertyValue('--' + n).trim()),
    key = vals.join();
  if (key === TK.key) return false;
  TK.key = key;
  TK_NAMES.forEach((n, i) => {
    const [r, g, b] = rgb(vals[i] || '#888'); // ui/map.js
    TK.packed[n] = r | (g << 8) | (b << 16);
    TK.f[n] = new Float32Array([r / 255, g / 255, b / 255]);
  });
  const f = TK.f['map-bg'];
  TK.dark = 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2] < 0.5;
  return true;
}
// a token with an alpha 0–1, packed for a vertex
const tkc = (n, a) => (TK.packed[n] | (Math.round(a * 255) << 24)) >>> 0;
