// ---------- the "ps2-cutscene" (maxim) look: a PS2 cutscene as it left the console — output path, captions, car set ----------
// "look": "ps2cutscene2" | "maxim" | "ps2out" | "ps2capture" (on the video or a scene3d visual) = the ps2real cast and sets
// (46j-46l) drawn the way a 2005 PlayStation 2 put a cutscene on a TV (docs/research/maxim-style.md, ps2-graphics.md):
//   1. the world renders at the console's resolution (640 wide: 640x480 inside a 4:3 band), no MSAA (slight jaggies), into a
//      float target with its depth;
//   2. a quarter-size copy of that frame gives the era's two full-screen tricks: depth of field (the blurred copy blended in
//      behind the focus distance — close / medium framings only) and a soft "glare" (the blurred copy's highlights added back);
//   3. the grade (exposure, saturation, a cool-neutral balance, mid-tone gamma, black lift) in display space, then the Graphics
//      Synthesizer's 16-bit output: the 4x4 ordered dither matrix (DIMX, -4..+3) added in 0..255 units and the low 3 bits of
//      each channel dropped (RGB555 banding);
//   4. the video encoder: the vertical anti-flicker filter (rows weighted 1/4, 1/2, 1/4) and composite colour (YIQ: luma almost
//      sharp, I blurred ~2 px, Q ~4 px horizontally at 640 wide, a light luma peaking);
//   5. the bilinear upscale to the video size happens where the canvas is drawn (46d).
// Every step is a pure function of the frame (no feedback, no random, no clock). Other looks are untouched: the post chain runs
// only for a look with ps2out set. Also here: "captionLook": "ps2" (phrase cards, white regular sans with a thin dark edge, no
// trailing punctuation — the captions of the PS2 cutscene shorts) and the set "ps2_car_backseat" (a chauffeured car's rear
// cabin: two cream leather captain seats, a wood-and-chrome centre console, a starlit headliner, windows onto the sky).
if (typeof S3_LOOK_PRESETS === 'object' && S3_LOOK_PRESETS.ps2real) {
  // material side: the ps2real Gouraud conversion with every in-material picture step neutral (the post chain grades, dithers
  // and quantises in display space; quantising the float target in linear space would band the shadows)
  S3_LOOK_PRESETS.ps2out = { ...S3_LOOK_PRESETS.ps2real, pixel: 1.6875, levels: 65536, dither: 0, sat: 1, gamma: 1, lift: 0, grade: [1, 1, 1], grain: 0, fog: 1.1,
    ps2out: 1, expo: 1.22, pSat: 1.3, pGamma: .9, pLift: .02, pGrade: [.965, 1, 1.045], gs: 1, deflicker: 1, chroma: 1, peak: .42, bloom: .2, bloomThr: .78, dof: .9 };
  Object.assign(S3_LOOK_ALIAS, { ps2out: 'ps2out', maxim: 'ps2out', ps2maxim: 'ps2out', ps2capture: 'ps2out', ps2cutscene2: 'ps2out', ps2tv: 'ps2out' });
  Object.assign(S3_LOOK_NUM, { expo: [.5, 2], pSat: [0, 2], pGamma: [.5, 2], pLift: [0, .15], peak: [0, 1], bloom: [0, 1.5], bloomThr: [0, 1.5], dof: [0, 2] });
  S3_LOOK_POST.push('expo', 'pSat', 'pGamma', 'pLift', 'peak', 'bloom', 'bloomThr', 'dof');
}

// ---------------- the post chain ----------------
const PS2O_VS = 'varying vec2 vUv;\nvoid main() { vUv = uv; gl_Position = vec4( position.xy, 0.0, 1.0 ); }';
// 4x4 box (four bilinear taps) to quarter size
const PS2O_DOWN = `
uniform sampler2D tA; uniform vec2 uTexel; varying vec2 vUv;
void main() {
  vec3 s = texture2D( tA, vUv + vec2( -1.0, -1.0 ) * uTexel ).rgb + texture2D( tA, vUv + vec2( 1.0, -1.0 ) * uTexel ).rgb
         + texture2D( tA, vUv + vec2( -1.0, 1.0 ) * uTexel ).rgb + texture2D( tA, vUv + vec2( 1.0, 1.0 ) * uTexel ).rgb;
  gl_FragColor = vec4( s * 0.25, 1.0 );
}`;
// depth of field + glare + grade + GS 16-bit dither/truncation (output: display-space values, already quantised)
const PS2O_GRADE = `
uniform sampler2D tA; uniform sampler2D tD; uniform sampler2D tQ; uniform vec2 uTexel; uniform vec2 uTexelQ;
uniform float uNear; uniform float uFar; uniform float uFocus; uniform float uDof; uniform float uBloom; uniform float uThr;
uniform float uExpo; uniform float uSat; uniform float uGamma; uniform float uLift; uniform vec3 uGrade; uniform float uGs;
varying vec2 vUv;
const float GS_DIM[ 16 ] = float[ 16 ]( -4.0, 2.0, -3.0, 3.0, 0.0, -2.0, 1.0, -1.0, -3.0, 3.0, -4.0, 2.0, 1.0, -1.0, 0.0, -2.0 );
vec3 enc( vec3 c ) { c = max( c, 0.0 ); return mix( c * 12.92, 1.055 * pow( c, vec3( 0.41666 ) ) - 0.055, step( 0.0031308, c ) ); }
void main() {
  vec3 col = texture2D( tA, vUv ).rgb;
  vec3 q = vec3( 0.0 ); float wt = 0.0;
  for ( int y = -1; y <= 1; y ++ ) for ( int x = -1; x <= 1; x ++ ) { float w = ( x == 0 ? 2.0 : 1.0 ) * ( y == 0 ? 2.0 : 1.0 ); q += texture2D( tQ, vUv + vec2( float( x ), float( y ) ) * uTexelQ * 1.5 ).rgb * w; wt += w; }
  q /= wt;
  if ( uDof > 0.0 ) {
    // the blur radius is the smallest over the blur's own taps: a background pixel next to an in-focus figure stays sharp,
    // so the quarter-res blur never smears the figure's colours out into a bright halo around its silhouette
    float coc = 1.0;
    for ( int y = -1; y <= 1; y ++ ) for ( int x = -1; x <= 1; x ++ ) {
      float d = texture2D( tD, vUv + vec2( float( x ), float( y ) ) * uTexelQ * 2.0 ).r, z = ( uNear * uFar ) / ( uFar - ( uFar - uNear ) * d );
      coc = min( coc, clamp( ( z - uFocus * 1.15 ) / ( uFocus * 1.3 ), 0.0, 1.0 ) );
    }
    col = mix( col, q, coc * uDof );
  }
  if ( uBloom > 0.0 ) col += max( q - vec3( uThr ), 0.0 ) * uBloom;
  col *= uExpo;
  vec3 c = clamp( enc( col ), 0.0, 1.0 );
  float l = dot( c, vec3( 0.299, 0.587, 0.114 ) );
  c = max( mix( vec3( l ), c, uSat ), 0.0 ) * uGrade;
  c = pow( clamp( c, 0.0, 1.0 ), vec3( uGamma ) );
  c = c + uLift * ( 1.0 - c );
  if ( uGs > 0.5 ) {
    ivec2 p = ivec2( mod( floor( gl_FragCoord.xy ), 4.0 ) );
    vec3 c255 = clamp( floor( c * 255.0 + GS_DIM[ p.y * 4 + p.x ] + 4.0 ), 0.0, 255.0 );
    c = floor( c255 / 8.0 ) * 8.0 / 255.0;
  }
  gl_FragColor = vec4( c, 1.0 );
}`;
// the video encoder: vertical anti-flicker [1/4 1/2 1/4] + composite chroma bandwidth (YIQ) + luma peaking
const PS2O_TV = `
uniform sampler2D tB; uniform vec2 uTexel; uniform float uFlick; uniform float uChroma; uniform float uPeak;
varying vec2 vUv;
const mat3 RGB2YIQ = mat3( 0.299, 0.5959, 0.2115, 0.587, -0.2746, -0.5227, 0.114, -0.3213, 0.3112 );
const mat3 YIQ2RGB = mat3( 1.0, 1.0, 1.0, 0.956, -0.272, -1.106, 0.621, -0.647, 1.703 );
vec3 row( vec2 uv ) {
  vec3 a = texture2D( tB, uv ).rgb;
  if ( uFlick < 0.5 ) return a;
  return 0.5 * a + 0.25 * texture2D( tB, uv + vec2( 0.0, uTexel.y ) ).rgb + 0.25 * texture2D( tB, uv - vec2( 0.0, uTexel.y ) ).rgb;
}
void main() {
  vec3 yiq0 = RGB2YIQ * row( vUv );
  if ( uChroma < 0.5 ) { gl_FragColor = vec4( row( vUv ), 1.0 ); return; }
  float ys = 0.0, yw = 0.0, yb = 0.0, ybw = 0.0; vec2 iq = vec2( 0.0 ); vec2 iqw = vec2( 0.0 );
  for ( int k = -5; k <= 5; k ++ ) {
    float x = float( k );
    vec3 s = RGB2YIQ * row( vUv + vec2( x * uTexel.x, 0.0 ) );
    float wy = exp( -x * x / ( 2.0 * 0.6 * 0.6 ) ), wb = exp( -x * x / ( 2.0 * 1.6 * 1.6 ) );
    float wi = exp( -x * x / ( 2.0 * 1.8 * 1.8 ) ), wq = exp( -x * x / ( 2.0 * 3.4 * 3.4 ) );
    ys += s.x * wy; yw += wy; yb += s.x * wb; ybw += wb; iq += s.yz * vec2( wi, wq ); iqw += vec2( wi, wq );
  }
  float Y = ys / yw; Y += uPeak * ( Y - yb / ybw );
  vec3 c = YIQ2RGB * vec3( Y, iq / iqw );
  gl_FragColor = vec4( clamp( c, 0.0, 1.0 ), 1.0 );
}`;
function ps2oQuadMat(T3, frag, U, key) {
  const m = new T3.MeshBasicMaterial(); m.depthTest = false; m.depthWrite = false;
  m.onBeforeCompile = sh => { for (const k in U) sh.uniforms[k] = U[k]; sh.vertexShader = PS2O_VS; sh.fragmentShader = frag; };
  m.customProgramCacheKey = () => 'ps2o' + key; m.userData.rx = 1; return m;
}
function ps2oGL(T3, r) {
  if (r.__ps2o !== undefined) return r.__ps2o;
  r.__ps2o = null;
  const G0 = typeof s3InkGL === 'function' ? s3InkGL(T3, r) : null;   // (46f) borrows three's render-target classes
  if (!G0) { s3warn('ps2 output look: render targets unavailable, drawing without the output pass'); return null; }
  const U = { tA: { value: null }, tD: { value: null }, tQ: { value: null }, tB: { value: null }, uTexel: { value: new T3.Vector2() }, uTexelQ: { value: new T3.Vector2() },
    uNear: { value: .1 }, uFar: { value: 400 }, uFocus: { value: 4 }, uDof: { value: 0 }, uBloom: { value: 0 }, uThr: { value: .7 }, uExpo: { value: 1 }, uSat: { value: 1 },
    uGamma: { value: 1 }, uLift: { value: 0 }, uGrade: { value: new T3.Vector3(1, 1, 1) }, uGs: { value: 1 }, uFlick: { value: 1 }, uChroma: { value: 1 }, uPeak: { value: .3 } };
  const quad = new T3.Mesh(new T3.PlaneGeometry(2, 2)); quad.frustumCulled = false;
  const qs = new T3.Scene(); qs.add(quad);
  const G = { RT: G0.RT, DT: G0.DT, U, quad, qs, qc: new T3.OrthographicCamera(-1, 1, 1, -1, 0, 1), w: 0, h: 0,
    down: ps2oQuadMat(T3, PS2O_DOWN, U, 'down'), grade: ps2oQuadMat(T3, PS2O_GRADE, U, 'grade'), tv: ps2oQuadMat(T3, PS2O_TV, U, 'tv') };
  r.__ps2o = G; return G;
}
function ps2oTargets(G, w, h) {
  if (G.w === w && G.h === h) return;
  ['A', 'Q', 'B'].forEach(k => { if (G[k]) { if (G[k].depthTexture) G[k].depthTexture.dispose(); G[k].dispose(); } });
  const dt = new G.DT(w, h); dt.type = 1015;   // FloatType depth
  const HF = 1016;   // HalfFloatType
  G.A = new G.RT(w, h, { type: HF, depthTexture: dt });   // no MSAA: the console drew aliased edges
  G.Q = new G.RT(Math.max(8, w >> 2), Math.max(8, h >> 2), { type: HF, depthBuffer: false });
  G.B = new G.RT(w, h, { type: HF, depthBuffer: false });
  G.w = w; G.h = h;
}
// focus distance for the depth of field: the shot's first visible person subject, close / medium framings only (46f's focus rule)
function ps2oFocus(T3, Wd, cam, L, h) {
  if (!(L.dof > 0) || typeof s3InkFocus !== 'function') return 0;
  const k = s3InkFocus(T3, Wd, cam, { dof: 1 }, h); if (!(k > 0)) return 0;
  return clamp(k / 9, 0, 1) * L.dof;
}
function ps2oRender(T3, r, scene, cam, Wd, L) {
  const G = ps2oGL(T3, r); if (!G) return false;
  const w = r.__w || W, h = r.__h || H; ps2oTargets(G, w, h);
  const U = G.U;
  cam.layers.set(0);
  r.setRenderTarget(G.A); r.render(scene, cam);
  U.tA.value = G.A.texture; U.tD.value = G.A.depthTexture; U.uTexel.value.set(1 / w, 1 / h);
  G.quad.material = G.down; r.setRenderTarget(G.Q); r.render(G.qs, G.qc);
  U.tQ.value = G.Q.texture; U.uTexelQ.value.set(1 / G.Q.width, 1 / G.Q.height);
  const dof = ps2oFocus(T3, Wd, cam, L, h);
  U.uNear.value = cam.near; U.uFar.value = cam.far; U.uFocus.value = Wd.__inkFocus || 4; U.uDof.value = dof;
  U.uBloom.value = L.bloom ?? 0; U.uThr.value = L.bloomThr ?? .7; U.uExpo.value = L.expo ?? 1; U.uSat.value = L.pSat ?? 1; U.uGamma.value = L.pGamma ?? 1; U.uLift.value = L.pLift ?? 0;
  const g = L.pGrade || [1, 1, 1]; U.uGrade.value.set(g[0], g[1], g[2]); U.uGs.value = L.gs === 0 ? 0 : 1;
  G.quad.material = G.grade; r.setRenderTarget(G.B); r.render(G.qs, G.qc);
  U.tB.value = G.B.texture; U.uFlick.value = L.deflicker === 0 ? 0 : 1; U.uChroma.value = L.chroma === 0 ? 0 : 1; U.uPeak.value = L.peak ?? .3;
  G.quad.material = G.tv; r.setRenderTarget(null); r.render(G.qs, G.qc);
  S3.ps2o = { w, h, dof: +dof.toFixed(3), focus: +(Wd.__inkFocus || 0).toFixed(2) };
  return true;
}
if (typeof s3InkFrame === 'function') {
  const baseInkO = s3InkFrame;
  s3InkFrame = function (T3, r, scene, cam, Wd, L) {
    if (baseInkO(T3, r, scene, cam, Wd, L)) return true;
    if (!Wd || !L || !L.ps2out || !(Wd.look && Wd.look.ps2out)) return false;
    try { return ps2oRender(T3, r, scene, cam, Wd, L); }
    catch (e) { if (!Wd.__ps2oErr) { Wd.__ps2oErr = 1; s3warn('ps2 output look: ' + (e && e.message || e)); console.error(e); } r.setRenderTarget(null); return false; }
  };
}

// ---------------- captions: "captionLook": "ps2" (aliases maxim, ps2cutscene, phrase) ----------------
(function ps2oCaps() {
  const k = s3n(SPEC.captionLook || ''); if (!/^(ps2|maxim|ps2cutscene|ps2phrase|phrase)$/.test(k) || typeof stage === 'undefined' || !stage) return;
  stage.classList.add('ps2-caps');
  const st = document.createElement('style');
  st.textContent = `.ps2-caps .captions .cap-in{font:600 calc(var(--u)*74)/1.1 'Helvetica Neue',Helvetica,Arial,'Liberation Sans',sans-serif;color:#fff;letter-spacing:0;text-transform:none;
background:none;padding:0;border-radius:0;max-width:84%;text-wrap:balance;-webkit-text-stroke:calc(var(--u)*3) rgba(18,18,22,.92);paint-order:stroke fill;
text-shadow:0 calc(var(--u)*1.5) calc(var(--u)*3) rgba(0,0,0,.55)}
.ps2-caps .captions .cw,.ps2-caps .captions .cw.now,.ps2-caps .captions .cw.on{color:#fff;opacity:1}`;
  document.head.appendChild(st);
})();
// the cards drop trailing commas / full stops / colons (the references' captions carry no sentence punctuation; ? and ! stay)
if (typeof capDecorate === 'function') {
  const baseCapO = capDecorate;
  capDecorate = function (el, c, t) {
    if (stage.classList.contains('ps2-caps') && el.__ps2k !== el.__k) {
      el.__ps2k = el.__k;
      (el.__spans || []).forEach(sp => { const s0 = sp.textContent, s1 = s0.replace(/[.,;:…]+$/, '').replace(/^["“]|["”]$/g, ''); if (s1 && s1 !== s0) sp.textContent = s1; });
    }
    return baseCapO(el, c, t);
  };
}

// ---------------- leather / headliner surfaces (procedural canvas tiles for the car set) ----------------
if (typeof S3_CUT_SURF === 'object') {
  Object.assign(S3_CUT_SURF, {
    // quilted leather: diamond quilting with soft pillow shading, stitch dots along the seams, fine grain
    leather: (g, w, h, c, r) => {
      const n = 4, cw = w / n, ch = h / n;
      for (let j = -1; j <= n; j++) for (let i = -1; i <= n; i++) { const cx = (i + .5 + (j % 2 ? .5 : 0)) * cw, cy = (j + .5) * ch;
        const gr = g.createRadialGradient(cx - cw * .12, cy - ch * .15, 1, cx, cy, cw * .7); gr.addColorStop(0, s3mix(c, '#ffffff', .1)); gr.addColorStop(1, s3dark(c, .1));
        g.fillStyle = gr; g.beginPath(); g.moveTo(cx, cy - ch * .55); g.lineTo(cx + cw * .55, cy); g.lineTo(cx, cy + ch * .55); g.lineTo(cx - cw * .55, cy); g.closePath(); g.fill(); }
      g.strokeStyle = s3dark(c, .22); g.lineWidth = 1.2;
      for (let k = -n; k <= 2 * n; k++) { g.beginPath(); g.moveTo(k * cw, 0); g.lineTo(k * cw + h, h); g.stroke(); g.beginPath(); g.moveTo(k * cw, 0); g.lineTo(k * cw - h, h); g.stroke(); }
      for (let k = 0; k < 900; k++) { g.fillStyle = s3mix(c, r() < .5 ? '#000000' : '#ffffff', .03 + r() * .04); g.fillRect(r() * w, r() * h, 1, 1); }
    },
    // smooth leather: grain only
    hide: (g, w, h, c, r) => { for (let k = 0; k < 1600; k++) { g.fillStyle = s3mix(c, r() < .5 ? '#000000' : '#ffffff', .025 + r() * .04); g.fillRect(r() * w, r() * h, 1 + (r() < .2), 1); } },
    // starlight headliner: dark fabric weave with pin-point lights
    starlight: (g, w, h, c, r) => { S3_CUT_SURF.carpet(g, w, h, c, r); for (let k = 0; k < 26; k++) { const x = r() * w, y = r() * h, s = r() < .2 ? 2 : 1; g.fillStyle = 'rgba(255,250,235,.95)'; g.fillRect(x, y, s, s); g.fillStyle = 'rgba(255,250,235,.25)'; g.fillRect(x - 1, y - 1, s + 2, s + 2); } },
    // book-matched wood veneer
    veneer: (g, w, h, c, r) => { for (let y = 0; y < h; y++) { const v = Math.sin(y * .35 + Math.sin(y * .05) * 3) * .06 + (r() - .5) * .04; g.fillStyle = s3mix(c, v > 0 ? '#ffffff' : '#000000', Math.abs(v)); g.fillRect(0, y, w, 1); } },
  });
}

// ---------------- the set: "ps2_car_backseat" ----------------
// The rear cabin of a chauffeured saloon (an invented design, no maker's marks): floor at y 0, a low curved starlit headliner
// (1.44 at the centre), two quilted captain seats close together against the back (B) side facing +z with a narrow console
// between them, door panels with armrest / wood-and-chrome strip / speaker grille, framed side glass with pillars, a rear
// windscreen over a parcel shelf, and the two front seats (their backs toward the passengers) ahead. Places: "speaker spot"
// (left seat, aliases back seat / car / limo), "right seat", "console" (between them), "window" (left side glass).
const PS2O_CAB = { w: 1.7, d: 3.0, h: 1.44, spring: 1.12, sill: .8, seatX: .42, frontZ: .55 };
function ps2oCarSeat(K, p, x, z, leather, piping, chrome, place, Wd) {
  const g = K.grp(p, x, 0, z, 0);
  K.box(g, '#20242f', .48, .28, .46, 0, .14, .04, { cast: false });                     // pedestal
  K.cham(g, leather, .56, .15, .58, 0, .36, .05);                                         // cushion (top ~.44)
  [-1, 1].forEach(sd => K.cham(g, leather, .09, .2, .56, sd * .28, .39, .05));            // side bolsters
  K.box(g, piping, .58, .018, .6, 0, .44, .05, { cast: false });
  const back = K.grp(g, 0, .44, -.25); back.rotation.x = -.16;
  K.cham(back, leather, .56, .62, .15, 0, .31, 0); [-1, 1].forEach(sd => K.cham(back, leather, .09, .58, .19, sd * .28, .3, .02));
  K.box(back, piping, .58, .018, .16, 0, .62, 0, { cast: false });
  // a separate headrest on two chrome posts
  [-1, 1].forEach(sd => K.cyl(back, chrome, .012, .1, sd * .08, .66, -.01, 6, { cast: false }));
  K.cham(back, leather, .3, .17, .13, 0, .78, -.01);
  s3Bake(K, g); s3Reg(Wd, g, { solid: true, occ: false });
  s3Seat(Wd, x, z - .5, 0, .44, { place });   // (46d stands the sitter .55 ahead of this point: the pelvis lands on the cushion, back to the backrest)
  return g;
}
// a front seat (faces +z: its back, with a navy panel and a wood strip, toward the passengers)
function ps2oFrontSeat(K, p, x, z, leather, hideN, veneer, chrome) {
  const g = K.grp(p, x, 0, z, 0);
  K.box(g, '#1c2029', .44, .3, .44, 0, .15, .02, { cast: false });
  K.cham(g, leather, .52, .14, .52, 0, .37, .02);
  const back = K.grp(g, 0, .42, -.22); back.rotation.x = -.14;
  K.cham(back, leather, .52, .7, .14, 0, .36, 0); [-1, 1].forEach(sd => K.cham(back, leather, .08, .66, .17, sd * .26, .35, .01));
  K.cham(back, hideN, .44, .5, .03, 0, .34, -.075, { cast: false });
  K.box(back, veneer, .44, .035, .025, 0, .63, -.08, { cast: false });
  [-1, 1].forEach(sd => K.cyl(back, chrome, .012, .1, sd * .08, .74, 0, 6, { cast: false }));
  K.cham(back, leather, .3, .18, .12, 0, .87, 0);
  s3Bake(K, g);
  return g;
}
if (typeof S3SET_BUILD === 'object') {
  Object.assign(S3SET_SET_KINDS, { ps2carbackseat: 'ps2_car_backseat', carbackseat: 'ps2_car_backseat', backseat: 'ps2_car_backseat', limo: 'ps2_car_backseat', limousine: 'ps2_car_backseat',
    car: 'ps2_car_backseat', carinterior: 'ps2_car_backseat', chauffeur: 'ps2_car_backseat', rearseat: 'ps2_car_backseat', sedan: 'ps2_car_backseat' });
  S3SET_INTERIOR.add('ps2_car_backseat');
  S3SET_BUILD.ps2_car_backseat = (K, set) => {
    const { Wd, P } = s3SetCtx(K, set), T3 = K.T3, night = !!Wd.tod.stars, C = PS2O_CAB;
    const sh = s3SetShell(K, set, { w: C.w, d: C.d, h: C.h, floor: '#262c3c', wall: '#d9d2c4', base: '#20263a' }), S = sh.S, { B, L, F } = sh;
    { const og = S.children.find(o => o.isMesh && o.scale.x > 100); if (og) S.remove(og); }   // no flat outside ground: the sky / the street is the view
    const cream = '#d8cdb9', creamD = '#bfb39d', navy = '#232c44', wood = '#5a3422', chrome = '#c8ccd2';
    const leather = s3CutSurf(K, 'leather', '#c2b49b', 1, 1), hide = s3CutSurf(K, 'hide', cream, 2, 1), hideN = s3CutSurf(K, 'hide', navy, 2, 1), veneer = s3CutSurf(K, 'veneer', wood, 1, 1);
    const glass = s3SetGlass(K, night ? '#9aa6c0' : '#dfeaf2', night ? .14 : .08), nc = { cast: false };
    K.box(S, s3CutSurf(K, 'carpet', '#2a3044', 3, 5), sh.w, .02, sh.d, 0, .045, 0, nc);
    const wy0 = C.sill, wy1 = C.spring;
    // walls (wall-local x along the wall, +z into the cabin; on the left wall local x = -world z, on the right +world z)
    Object.entries(sh.walls).forEach(([k, wl]) => {
      const g = wl.g; [...g.children].forEach(ch => g.remove(ch));
      if (k === 'left' || k === 'right') {
        const lx = z => k === 'left' ? -z : z, span = (z0, z1) => [Math.min(lx(z0), lx(z1)), Math.max(lx(z0), lx(z1))];
        const len = wl.len;
        // door panel: smooth cream hide, a navy lower kick strip, the wood strip with a chrome line, the armrest roll, a grille
        K.box(g, '#2a2e38', len, wy0, .1, 0, wy0 / 2, -.1, nc);
        K.box(g, hide, len, wy0 - .14, .05, 0, .14 + (wy0 - .14) / 2, -.03, nc);
        K.box(g, hideN, len, .14, .06, 0, .07, -.02, nc);
        K.box(g, veneer, len, .06, .035, 0, .66, .005, nc); K.box(g, chrome, len, .01, .02, 0, .695, .01, nc);
        K.box(g, hideN, len, .06, .07, 0, wy0 - .01, -.005, nc);   // the sill under the glass
        [[C.frontZ - .05, B + .3], [F - .1, C.frontZ + .35]].forEach(([za, zb]) => {   // a door each: armrest roll and pull
          const [a, b] = span(za, zb), m = (a + b) / 2;
          K.cham(g, creamD, (b - a) * .62, .07, .1, m, .54, .06, nc);
          K.box(g, chrome, .14, .012, .02, m + (k === 'left' ? 1 : -1) * (b - a) * .18, .61, .04, nc);
          K.box(g, '#11131a', .006, wy0 - .2, .012, (k === 'left' ? Math.max(a, b) : Math.min(a, b)) + (k === 'left' ? .02 : -.02), (wy0 - .1) / 2 + .1, .0, nc);   // the door shut line
        });
        // speaker grilles low in the rear door, ahead of each seat
        { const gx = lx(-.55); const sp = K.grp(g, gx, .3, -.004); sp.rotation.x = Math.PI / 2;
          K.cyl(sp, chrome, .085, .015, 0, 0, 0, 20, nc); K.cyl(sp, '#15171d', .072, .02, 0, 0, 0, 20, nc); }
        // window band: pillars (C at the back, B between the doors, A at the front), chrome frames, tinted glass
        const pil = [span(B - .05, B + .3), span(C.frontZ - .02, C.frontZ + .2), span(F - .22, F + .05)];
        pil.forEach(([a, b]) => K.box(g, hideN, b - a, wy1 - wy0 + .03, .08, (a + b) / 2, (wy0 + wy1) / 2, -.03, nc));
        const opens = [span(B + .3, C.frontZ - .02), span(C.frontZ + .2, F - .22)];
        opens.forEach(([a, b]) => {
          K.mesh(g, K.G.box(), glass, b - a, wy1 - wy0, .01, (a + b) / 2, (wy0 + wy1) / 2, -.05, nc);
          K.box(g, chrome, b - a, .014, .02, (a + b) / 2, wy0 + .01, .0, nc); K.box(g, chrome, b - a, .014, .02, (a + b) / 2, wy1 - .008, -.01, nc);
          [a, b].forEach(e => K.box(g, chrome, .014, wy1 - wy0, .02, e, (wy0 + wy1) / 2, -.005, nc));
        });
        K.box(g, hideN, len, .05, .06, 0, wy1 + .02, -.02, nc);   // the roof rail the headliner springs from
      } else if (k === 'back') {
        // rear windscreen over the parcel shelf, the C-pillar fill either side, the headliner's back edge
        const gw = .62, sy0 = .96, sy1 = 1.33;
        K.box(g, hideN, wl.len, sy0, .06, 0, sy0 / 2, -.03, nc);
        [-1, 1].forEach(sd => K.box(g, hideN, sh.w / 2 - gw + .05, 1.5 - sy0, .06, sd * (gw + (sh.w / 2 - gw + .05) / 2), (sy0 + 1.5) / 2, -.03, nc));
        K.box(g, hideN, 2 * gw, 1.5 - sy1, .06, 0, (sy1 + 1.5) / 2, -.03, nc);
        const rg = K.grp(g, 0, sy0, -.02); rg.rotation.x = -.18;
        K.mesh(rg, K.G.box(), glass, 2 * gw, sy1 - sy0 + .02, .01, 0, (sy1 - sy0) / 2, 0, nc);
        K.box(g, chrome, 2 * gw, .012, .02, 0, sy0 + .01, .03, nc);
        K.box(S, hideN, sh.w - .04, .03, .3, 0, sy0 - .01, B + .15, nc);   // parcel shelf
        [-1, 1].forEach(sd => { K.cyl(S, chrome, .05, .012, sd * .62, sy0 + .01, B + .14, 16, nc); K.cyl(S, '#15171d', .042, .016, sd * .62, sy0 + .01, B + .14, 16, nc); });
      } else {
        // the front: dashboard (wood fascia, navy top), the windscreen above it, A-pillars
        K.box(g, navy, wl.len, .7, .5, 0, .35, .2, nc); K.box(g, veneer, wl.len, .1, .04, 0, .72, .47, nc); K.cham(g, hideN, wl.len, .1, .5, 0, .8, .22, nc);
        const ws = K.grp(g, 0, .85, .2); ws.rotation.x = -.6; K.mesh(ws, K.G.box(), glass, wl.len - .3, .55, .01, 0, .27, 0, nc);
        [-1, 1].forEach(sd => { const ap = K.grp(g, sd * (wl.len / 2 - .08), .85, .2); ap.rotation.x = -.6; K.box(ap, hideN, .14, .6, .06, 0, .3, 0, nc); });
        K.box(g, hideN, wl.len, .14, .06, 0, 1.38, -.03, nc);
      }
    });
    // the headliner: one low elliptical arch from roof rail to roof rail, the starlit fabric (pin-point lights) inside
    { const sm = s3CutSurf(K, 'starlight', '#1a2034', 2, 4).clone(); sm.side = T3.DoubleSide; if (sm.map) { sm.map = sm.map.clone(); sm.map.needsUpdate = true; }
      const a = Math.PI / 2, geo = new T3.CylinderGeometry(1, 1, 1, 28, 1, true, Math.PI - a, 2 * a);
      const m = K.mesh(Wd.scene, geo, sm, sh.w / 2 + .03, sh.d + .1, C.h - wy1, 0, wy1 + .02, 0, { cast: false, rx: Math.PI / 2 }); m.userData.headliner = 1; }
    // seats, close together, with the narrow console and its armrest between them
    const sz = B + .55;
    ps2oCarSeat(K, S, -C.seatX, sz, leather, creamD, chrome, 'speaker spot', Wd); ps2oCarSeat(K, S, C.seatX, sz, leather, creamD, chrome, 'right seat', Wd);
    const con = K.grp(S, 0, 0, sz - .02);
    K.box(con, hideN, .24, .5, .74, 0, .25, 0); K.box(con, veneer, .25, .025, .75, 0, .51, 0, nc); K.cham(con, creamD, .22, .08, .42, 0, .56, -.12);
    K.cyl(con, chrome, .045, .02, -.055, .525, .26, 14, nc); K.cyl(con, chrome, .045, .02, .055, .525, .26, 14, nc);
    K.cyl(con, '#121419', .037, .025, -.055, .528, .26, 14, nc); K.cyl(con, '#121419', .037, .025, .055, .528, .26, 14, nc);
    s3Bake(K, con); s3Reg(Wd, con, { solid: true, occ: false });
    // the front seats (hidden while the lens sits in one: 46m's cabin frame hook)
    // (their own groups in the scene, not under the shell: the shell is baked into one mesh per material)
    const fronts = [-C.seatX, C.seatX].map(x => ({ x, zb: C.frontZ - .3, g: ps2oFrontSeat(K, Wd.scene, x, C.frontZ, leather, hideN, veneer, chrome) }));
    { const fc = K.grp(Wd.scene, 0, 0, C.frontZ + .1); K.box(fc, hideN, .22, .55, .7, 0, .275, 0); K.box(fc, veneer, .23, .02, .71, 0, .56, 0, nc); s3Bake(K, fc); }
    // outside: by day the sky dome (sunk so the side glass shows the horizon, not the ground); by night a dark street with
    // passing lamps (emissive, so the look's bloom and depth of field turn them into soft discs)
    let sky = null; const lamps = [];
    if (!night) {
      sky = ps2lSky(K, set.sky === 'snow' ? 'sky_snowy_hillside' : 'sky_alps_field', Math.PI * .35, -40);
      // roadside posts passing the side glass (blurred by the look's depth of field: the car is moving)
      const r = rng(s3hash('ps2cab-posts') + (Wd.seed || 0)), pm = new T3.MeshLambertMaterial({ color: new T3.Color('#5a5e66') });
      for (let i = 0; i < 8; i++) { const m = new T3.Mesh(new T3.CylinderGeometry(.07, .07, 3, 6), pm), sd = i % 2 ? 1 : -1;
        m.userData.lamp = { x: sd * (5 + r() * 3), y: .5, z0: i * 7.5 + r() * 3 }; m.castShadow = m.receiveShadow = false; Wd.scene.add(m); lamps.push(m); }
    } else {
      const r = rng(s3hash('ps2cab-lamps') + (Wd.seed || 0)), lm = new T3.MeshBasicMaterial({ color: new T3.Color('#ffd9a0') }), lw = new T3.MeshBasicMaterial({ color: new T3.Color('#dfe8ff') });
      for (let i = 0; i < 26; i++) { const m = new T3.Mesh(new T3.SphereGeometry(.18 + r() * .12, 10, 8), r() < .7 ? lm : lw); const sd = i % 2 ? 1 : -1;
        m.userData.lamp = { x: sd * (3.5 + r() * 6), y: 2.2 + r() * 3, z0: r() * 60 }; m.castShadow = m.receiveShadow = false; Wd.scene.add(m); lamps.push(m); }
    }
    // light: a low soft key from the left (window) side, cool sky fill; 46m's frame hook adds the face key
    Wd.cutKeyDir = [-.72, .42, .55];
    s3CutAO(K, sh);
    s3CutBlob(K, S, 0, sz + .15, 1.5, 1.0, .7);
    sh.done();
    // a cabin is narrower than the lens's keep-out margins (46d s3Collide lifts a lens near a solid over its top, which here
    // means through the roof): 46m's cabin lens rig places the lens instead; nothing in here is a keep-out box
    Wd.solids.length = 0; Wd.cabin = { w: sh.w, d: sh.d, h: C.h, fronts, sky, skyYaw: Math.PI * .35, lamps, night };
    if (Array.isArray(Wd.anims)) Wd.anims.push(t => ps2oCabRide(Wd, t));
    if (Wd.scene.fog) { Wd.scene.fog.near = 40; Wd.scene.fog.far = 300; Wd.scene.fog.color && Wd.scene.fog.color.set(night ? '#0c1020' : '#d6dee6'); }
    Wd.scene.background = new T3.Color(night ? '#0b0f1c' : '#dfe6ee');
    P('speaker spot', [-C.seatX, sz + .7], 0, { aliases: ['back seat', 'backseat', 'rear seat', 'left seat', 'seat', 'car', 'limo', 'limousine', 'cabin', 'center', 'middle'], r: .6, view: .3 });
    P('right seat', [C.seatX, sz + .7], 0, { aliases: ['other seat', 'passenger seat', 'seat 2', 'next seat', 'beside'], r: .6, view: .3 });
    P('console', [0, sz + .9], Math.PI, { aliases: ['armrest', 'cup holder', 'speaker', 'controls'], r: .8, view: .2 });
    P('window', [L + .4, sz + 1.0], -Math.PI / 2, { aliases: ['windows', 'glass', 'view', 'outside', 'road', 'mountains'], r: .8, view: .1 });
    return { home: [0, sz + 1.3], yaw: Math.PI, lanes: { kind: 'loop', xs: [-.2, .2], zs: [sz + 1.1, sz + 1.4], y: 0 } };
  };
}

// ---------------- the cabin lens rig ----------------
// A cabin is a closed box three metres long: 46d's framing (its distances come from the shot's frame height) puts the lens
// outside the car or through the roof. In a cabin world the lens is placed here instead, from the shot type and its
// subjects (a pure function of t): "address" / "medium" = a waist-up single from the front-seat position at chest height,
// the narrator centred and the friend cut by the frame edge; "close" = head and shoulders; "full" / two subjects = the
// diagonal two-shot from the front passenger seat (the far door panel in view). "push" closes in, "drift" slides a little.
function ps2oCabRig(Wd, sh, t, aspect) {
  const T3 = Wd.T3, rm = Wd.cabin, cs = (sh.subs || []).filter(x => x.c).map(x => x.c);
  const hero = cs[0] || Wd.hero; if (!hero) return null;
  // "lock": a locked-off lens for the whole shot (the head is sampled once, no creep), so a keyframe repaint can be carried
  // through the shot by optical flow (engine/neural); without it the lens follows the head and creeps, as the reference does
  const lk = sh.lock === true, tq = lk ? Math.min(sh.t1, sh.t0 + .3) : t;
  const tw = Wd.warp ? Wd.warp(tq) : tq, dur = Math.max(.5, sh.t1 - sh.t0), u = lk ? .5 : clamp((t - sh.t0) / dur), e = lerp(u, E.inOutSine(u), .5);
  const hp = c => { const q = s3dSubjPt(c, tw); return new T3.Vector3(q.head[0], q.head[1], q.head[2]); };
  const H = hp(hero), sg = H.x < 0 ? 1 : -1, fwd = new T3.Vector3(Math.sin(s3dSubjPt(hero, tw).yaw || 0), 0, Math.cos(s3dSubjPt(hero, tw).yaw || 0));
  const push = sh.move === 'push' || sh.move === 'pushin' || sh.move === 'push_in', drift = sh.move === 'drift', zm = s3num(sh.zoom, 1) || 1;
  const two = sh.type === 'full' || sh.type === 'wide' || cs.length >= 2;
  const asp = aspect || 4 / 3;
  let pos, tgt, fh;
  if (two) {
    const Bc = cs[1] || Wd.chars.find(c => c !== hero && !c.extra && c.kind === 'person'), H2 = Bc ? hp(Bc) : H.clone().add(new T3.Vector3(sg * .84, 0, 0));
    const mid = H.clone().lerp(H2, .3);
    // (from just ahead of the front passenger seat, between it and the dashboard: the driver's seat back stays in frame at the edge)
    pos = new T3.Vector3(sg * (rm.w / 2 - .3), H.y - .04, rm.fronts && rm.fronts.length ? rm.fronts[0].zb + .72 : mid.z + 1.8);
    pos.x += sg * .1 * (e - .5); pos.z -= .12 * e; pos.y += .03 * (e - .5);   // always a slow creep in (a held frame reads as frozen)
    tgt = new T3.Vector3(mid.x + sg * .05, H.y - .32, mid.z + .05);
    fh = 1.5 / zm;
  } else {
    const close = sh.type === 'close' || sh.type === 'extreme' || sh.type === 'ecu';
    const D = (close ? .82 : 1.22) * (push ? lerp(1.06, .94, e) : 1) / Math.max(.6, Math.min(1.6, zm / (close ? 1 : 1.25)));
    const side = new T3.Vector3(fwd.z, 0, -fwd.x);   // (the hero's left; sg points toward the cabin centre)
    pos = H.clone().addScaledVector(fwd, D); pos.x += sg * (close ? .05 : .1); pos.y = H.y - (close ? .06 : .3);
    pos.addScaledVector(side, (drift ? .07 : .025) * (e - .5));
    if (close) pos.addScaledVector(fwd, -.08 * e);
    if (close) { fh = .58; tgt = H.clone(); tgt.y -= .04; }
    else { const top = H.y + .14, waist = .62, span = top - waist; fh = span / .6; tgt = H.clone(); tgt.x += sg * .03; tgt.y = top + .13 * fh - fh / 2; }
  }
  const dist = Math.hypot(pos.x - tgt.x, pos.z - tgt.z) || 1;
  const fov = clamp(2 * Math.atan(fh / 2 / dist) / D2R, 18, 80);
  return { pos, tgt, fov, fh, squeeze: 1 };
}
// safety clamp (a pose that still falls outside the walls is pulled in along its view line)
function ps2oCabK(Wd, P) {
  const rm = Wd && Wd.cabin;
  if (!P || !rm || !P.pos || !P.tgt) return 1;
  const hw = rm.w / 2 - .18, hd = rm.d / 2 - .2, top = rm.h - .12, p = P.pos, q = P.tgt, dx = p.x - q.x, dy = p.y - q.y, dz = p.z - q.z;
  let k = 1;
  if (Math.abs(p.x) > hw && Math.abs(dx) > 1e-6) k = Math.min(k, ((dx > 0 ? hw : -hw) - q.x) / dx);
  if (Math.abs(p.z) > hd && Math.abs(dz) > 1e-6) k = Math.min(k, ((dz > 0 ? hd : -hd) - q.z) / dz);
  if (p.y > top && dy > 1e-6) k = Math.min(k, (top - q.y) / dy);
  return clamp(k, .12, 1);
}
function ps2oPull(P, k) {
  if (!P || k >= 1) return P;
  const o = { ...P, pos: P.tgt.clone().addScaledVector(P.pos.clone().sub(P.tgt), k), squeeze: Math.min(P.squeeze ?? 1, k) };
  if (P.fov) o.fov = Math.min(90, 2 * Math.atan(Math.tan(P.fov * D2R / 2) / k) / D2R);
  return o;
}
function ps2oCabin(Wd, P) { return ps2oPull(P, ps2oCabK(Wd, P)); }
if (typeof s3CamPose === 'function') {
  const baseCamO = s3CamPose;
  s3CamPose = function (Wd, sh, t, aspect) {
    const P = baseCamO(Wd, sh, t, aspect); if (!P || !Wd || !Wd.cabin || !P.pos || !P.tgt) return P;
    const R = ps2oCabRig(Wd, sh, t, aspect);
    if (R) { P.pos.copy(R.pos); P.tgt.copy(R.tgt); P.fov = R.fov; P.fh = R.fh; P.squeeze = R.squeeze; }
    const o = ps2oCabin(Wd, P); if (o !== P) { P.pos.copy(o.pos); P.fov = o.fov; P.squeeze = o.squeeze; }
    return P;
  };
}
if (typeof S3 === 'object' && S3 && S3.camAtScene) {
  const inner = S3.camAtScene, store = {};
  const worldOfO = k => { try { const ch = s3Chains().find(c => c.scenes.some(x => x.i === +k)); return ch ? s3World(ch) : null; } catch (e) { return null; } };
  // (in a cabin 46h's slow arc is skipped: swung around a subject a metre away it would cross the cabin; the reference holds its shots)
  const wrapO = (k, f, g) => { if (typeof f !== 'function') return g; let Wd; return t => { Wd = Wd || worldOfO(k); return Wd && Wd.cabin ? ps2oCabin(Wd, f(t)) : (g || f)(t); }; };
  S3.camAtScene = new Proxy(store, { set(o, k, f) { inner[k] = f; o[k] = wrapO(k, f, inner[k]); return true; } });
}

// ---------------- cabin light and life (per frame, a pure function of t) ----------------
// a soft key on the narrator's face from the window side and a little ahead (faces are the brightest thing in frame), a cool
// blue sky fill, the front seat the lens sits in hidden, the street lamps passing by night, the sky turning slowly by day
function ps2oCabFrame(Wd, t) {
  const T3 = Wd.T3 || window.THREE, rm = Wd.cabin; if (!T3 || !rm) return;
  if (!rm.lit && Wd.hemi && Wd.key) {
    rm.lit = 1;
    Wd.hemi.color.set(rm.night ? '#6f86c4' : '#9db4e0'); Wd.hemi.groundColor.set('#3b3742'); Wd.hemi.intensity *= .9;
    Wd.key.color.set(rm.night ? '#ffd2a0' : '#fff0dc'); Wd.key.intensity *= rm.night ? .55 : .8;
    if (Wd.key.shadow) Wd.key.shadow.radius = 6;
    Wd.scene.traverse(o => { if (o.isMesh && o.userData && o.userData.headliner) o.castShadow = false; });
    rm.faceKey = new T3.PointLight(new T3.Color(rm.night ? '#ffe0bc' : '#fff4e6'), 0, 1.9, 2); rm.faceKey.castShadow = false; Wd.scene.add(rm.faceKey);
  }
  // the lens of the scene being rendered (S3.curCam, set by 46d's render): after a cut the outgoing scene still renders for
  // its transition tail first, and a global last-camera then hid the wrong front seat for half a second
  const cam = (typeof S3 === 'object' && S3.curCam) || (typeof S3F !== 'undefined' && S3F.cam) || window.__s3cam;
  const hero = Wd.hero;
  if (rm.faceKey && hero) {
    const q = s3dSubjPt(hero, Wd.warp ? Wd.warp(t) : t), sg = q.head[0] < 0 ? -1 : 1;   // the window is on the hero's own side
    rm.faceKey.position.set(q.head[0] + sg * .25, q.head[1] + .12, q.head[2] + .55); rm.faceKey.intensity = rm.night ? 1.8 : 1.6;
  }
  if (cam) (rm.fronts || []).forEach(f => { f.g.visible = !(cam.position.z > f.zb - .12 && Math.abs(cam.position.x - f.x) < .4); });
}
// the car is moving, in every look: the sky turns slowly by day, the street lamps pass by night
function ps2oCabRide(Wd, t) {
  const rm = Wd.cabin; if (!rm) return;
  if (rm.sky) rm.sky.rotation.y = rm.skyYaw + t * .006;
  (rm.lamps || []).forEach(m => { const L = m.userData.lamp, z = ((L.z0 + t * 14) % 60 + 60) % 60 - 30; m.position.set(L.x, L.y, z); });
}
if (typeof ps2rLightFrame === 'function') {
  const baseLFO = ps2rLightFrame;
  ps2rLightFrame = function (Wd, t) { baseLFO(Wd, t); if (Wd && Wd.cabin) ps2oCabFrame(Wd, t); };
}

// read-only view for tests / QA
if (typeof window !== 'undefined') window.__ps2o = { get last() { return S3.ps2o || null; }, preset: () => S3_LOOK_PRESETS.ps2out ? { ...S3_LOOK_PRESETS.ps2out } : null,
  shaders: { grade: PS2O_GRADE, tv: PS2O_TV } };
