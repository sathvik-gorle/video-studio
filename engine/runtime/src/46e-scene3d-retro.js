// ---------- scene3d looks (toon | ps2 | ps2-cutscene | ps1 | toy), inset frames and the game-UI HUD ----------
// "look": "ps2" | "ps1" | "toy" | "toon" (default) | "ps2-cutscene" | {"base": "ps2", "pixel": 3, ...}  — video level or on a
// scene3d visual. The look of a world (its materials: retro vertex-lit, plastic, toon) is fixed by the scene that starts it;
// later scenes in the same world may change only the picture fields (pixel, dither, grade, scanlines, ...).
// Retro looks render at a low internal resolution (no AA) and are upscaled with hard pixels; lighting is per vertex;
// colour is quantised with a 4x4 ordered (Bayer) dither in internal pixels; textures are tiny procedural greyscale tiles.
// Everything is a pure function of the frame: no Math.random, no clock, the grain is hashed from the frame number.
// Spec strings only ever reach the page through textContent; every number is clamped.
const S3_LOOK_PRESETS = {
  toon: { family: 'toon', pixel: 1 },
  // PS2-era: ~360x640, sharp pixels + slight softening, no wobble, perspective-correct bilinear textures, 64 levels with
  // light dither, per-vertex light, blob shadows, heavy fog, a colour grade with a small black lift, faint grain
  ps2: { family: 'retro', pixel: 3, jitter: 0, affine: 0, levels: 64, dither: .35, sat: .96, gamma: .97, lift: .03, grade: [1.03, 1, .95], tex: .5, texFilter: 'linear', fog: .62, shadow: 0, blob: .42, soft: .5, smooth: false, grain: .018, scanlines: false, scanAlpha: .15 },
  // the console-cutscene variant: higher internal res, bilinear upscale, muted colours, soft ambient, very subtle dither
  ps2cutscene: { family: 'retro', pixel: 2, jitter: 0, affine: 0, levels: 96, dither: .15, sat: .8, gamma: .95, lift: .04, grade: [1.02, 1, .97], tex: .42, texFilter: 'linear', fog: .7, shadow: 0, blob: .36, soft: .35, smooth: true, grain: .012, ambient: 1.25, scanlines: false, scanAlpha: .1 },
  // PS1-era: ~270x480, strong vertex wobble, affine texture swim, 5-bit colour with full dither, nearest textures
  ps1: { family: 'retro', pixel: 4, jitter: 1.25, affine: .7, levels: 32, dither: 1, sat: 1.04, gamma: 1.05, lift: 0, grade: [1, 1, 1], tex: .7, texFilter: 'nearest', fog: .42, shadow: 0, blob: .5, soft: 0, smooth: false, grain: 0, scanlines: false, scanAlpha: .09 },
  // glossy plastic toy: full res + AA, bright saturated flats, sheen, soft shadows + contact blobs, no outlines
  toy: { family: 'toy', pixel: 1, gloss: .8, sat: 1.4, shadow: 2048, blob: .3, ambient: 1.12 },
};
const S3_LOOK_ALIAS = { retro: 'ps2', ps2: 'ps2', playstation2: 'ps2', sixthgen: 'ps2', cutscene: 'ps2cutscene', ps2cutscene: 'ps2cutscene', ps2cinematic: 'ps2cutscene', ps2soft: 'ps2cutscene',
  ps1: 'ps1', psx: 'ps1', psone: 'ps1', playstation: 'ps1', playstation1: 'ps1', fifthgen: 'ps1', toy: 'toy', toys: 'toy', plastic: 'toy', blocky: 'toy', toon: 'toon', default: 'toon', cartoon: 'toon', cel: 'toon' };
const S3_LOOK_NUM = { pixel: [1, 8], jitter: [0, 3], affine: [0, 1], levels: [4, 256], dither: [0, 1.5], sat: [0, 2], gamma: [.5, 2], lift: [0, .15], tex: [0, 1], fog: [.2, 3],
  shadow: [0, 2048], blob: [0, 1], gloss: [0, 1], soft: [0, 2], grain: [0, .1], scanAlpha: [0, .5], ambient: [.5, 2] };
const S3_LOOK_POST = ['pixel', 'jitter', 'affine', 'levels', 'dither', 'sat', 'gamma', 'lift', 'grade', 'tex', 'soft', 'smooth', 'grain', 'scanlines', 'scanAlpha'];
const S3_LOOK_GRADES = { neutral: [1, 1, 1], warm: [1.06, 1, .9], cool: [.92, .99, 1.08], green: [.95, 1.05, .92], sunset: [1.1, .97, .86], night: [.88, .95, 1.1], sepia: [1.08, 1, .84] };
function s3LookResolve(x, base0) {
  let base = base0 || S3_LOOK_PRESETS.toon, o = {};
  if (typeof x === 'string') base = S3_LOOK_PRESETS[S3_LOOK_ALIAS[s3n(x)]] || base;
  else if (x && typeof x === 'object' && !Array.isArray(x)) { const k = S3_LOOK_ALIAS[s3n(x.base || x.preset || x.name || '')]; if (k) base = S3_LOOK_PRESETS[k]; o = x; }
  const L = { ...base };
  for (const k in S3_LOOK_NUM) if (o[k] != null && o[k] !== '') { const v = +o[k]; if (Number.isFinite(v)) L[k] = clamp(v, S3_LOOK_NUM[k][0], S3_LOOK_NUM[k][1]); }
  if (typeof o.shadow === 'boolean') L.shadow = o.shadow ? 1024 : 0;
  ['scanlines', 'smooth'].forEach(k => { if (o[k] != null) L[k] = !!o[k]; });
  if (o.outline != null) L.outline = !!o.outline;   // B-BAG: toy/retro looks may keep the ink outline (hull meshes are unlit, so they pass through)
  if (o.texFilter != null) L.texFilter = s3n(o.texFilter) === 'nearest' ? 'nearest' : 'linear';
  if (o.grade != null) { const g = Array.isArray(o.grade) ? o.grade.slice(0, 3).map(v => clamp(s3num(v, 1), .7, 1.3)) : S3_LOOK_GRADES[s3n(o.grade)]; if (g && g.length === 3) L.grade = g; }
  return L;
}
// a world's look: the first "look" among its scenes, else the video's, else toon. Tunes lights/fog/outline before building.
function s3LookWorld(Wd) {
  const own = Wd.chain ? Wd.chain.scenes.map(s => s.spec.visual && s.spec.visual.look).find(x => x != null) : null;
  const L = s3LookResolve(own ?? SPEC.look);
  Wd.look = L; Wd.scene.userData.s3W = Wd;
  if (L.family === 'toon') return;
  Wd.outline = !!L.outline && L.family === 'toy';
  const key = Wd.key;
  if (key) { if (L.shadow > 0) { const n = 1 << Math.round(Math.log2(Math.max(256, L.shadow))); key.shadow.mapSize.set(n, n); if (L.family === 'toy') key.shadow.radius = 5; } else key.castShadow = false; }
  const f = Wd.scene.fog; if (f && L.fog) { f.near *= L.fog; f.far *= Math.max(.5, L.fog * 1.1); }
  if (L.ambient && Wd.hemi) Wd.hemi.intensity *= L.ambient;
}
function s3LookScene(s, Wd) {
  if (s.__look && s.__look.W === Wd) return s.__look.L;
  let L = Wd.look || S3_LOOK_PRESETS.toon;
  const ov = s.spec.visual && s.spec.visual.look;
  if (ov != null) { const L2 = s3LookResolve(ov, L), out = { ...L }; S3_LOOK_POST.forEach(k => { out[k] = L2[k]; }); L = out; }
  s.__look = { W: Wd, L }; return L;
}
// inset frame ("frame": "4:3" | "1:1" | "16:9" | {"aspect":"4:3","title":…,"sub":…}): the 3D sits centred, black bars around
// (landscape / square output only: a vertical video ignores "frame" and fills the screen)
function s3LookFrameOf(v) {
  if (typeof s3CutFrame === 'function') { const cf = s3CutFrame(v); if (cf) return cf; }   // [cutscene hook] 46h-cutscene.js: "letterbox" band in a vertical video
  let f = v && v.frame != null ? v.frame : SPEC.frame; if (f == null || f === false) return null;
  if (VERT) return null;   // vertical: no inset / letterbox — the picture always fills the phone screen
  const o = typeof f === 'object' && !Array.isArray(f) ? f : { aspect: f };
  const m = String(o.aspect ?? '').match(/^\s*(\d{1,2}(?:\.\d+)?)\s*[:x/]\s*(\d{1,2}(?:\.\d+)?)\s*$/);
  const a = m ? clamp(+m[1] / Math.max(.01, +m[2]), .4, 2.5) : clamp(s3num(o.aspect, 0), 0, 2.5);
  if (!a || Math.abs(a - W / H) < .02) return null;
  let w = W, hh = Math.round(W / a); if (hh > H) { hh = H; w = Math.round(H * a); }
  return { a, x: Math.round((W - w) / 2), y: Math.round((H - hh) / 2), w, h: hh, title: o.title, sub: o.sub, color: o.color };
}

// ---------- renderer facade: picks the context and internal size per world/scene ----------
function s3LookRenderer(T3) {
  const F = { gl: { aa: s3LookGL(T3, true) }, domElement: null, render(scene, cam) { s3LookRender(T3, F, scene, cam); } };
  F.domElement = F.gl.aa.domElement;
  return F;
}
function s3LookRender(T3, F, scene, cam) {
  const Wd = scene.userData.s3W, sNow = S3.lookScene;
  const L = Wd ? (sNow && sNow.s3chain && sNow.s3chain.W === Wd ? s3LookScene(sNow, Wd) : Wd.look) : S3_LOOK_PRESETS.toon;
  const fr = sNow && sNow.__frame || null;
  const pix = Math.max(1, (L.pixel || 1) * Math.min(W, H) / 1080);
  const r = pix > 1.01 ? (F.gl.px || (F.gl.px = s3LookGL(T3, false))) : F.gl.aa;
  const fw = fr ? fr.w : W, fh = fr ? fr.h : H;
  const w = Math.max(16, Math.round(fw / pix)), h = Math.max(16, Math.round(fh / pix));
  if (r.__w !== w || r.__h !== h) { r.setSize(w, h, false); r.__w = w; r.__h = h; }
  if (Wd && Wd.look.family !== 'toon') s3LookApply(T3, Wd, scene);
  if (Wd && Wd.look.family === 'retro') {
    const U = s3LookU(T3), sp = L.jitter || 0;
    U.uRxSnap.value.set(sp ? w / 2 / sp : 0, sp ? h / 2 / sp : 0);
    U.uRxLevels.value = L.levels || 256; U.uRxDither.value = L.dither || 0; U.uRxSat.value = L.sat ?? 1; U.uRxGamma.value = L.gamma || 1;
    U.uRxAff.value = L.affine || 0; U.uRxTexAmt.value = L.tex || 0; U.uRxLift.value = L.lift || 0; U.uRxGrain.value = L.grain || 0;
    const g = L.grade || [1, 1, 1]; U.uRxGrade.value.set(g[0], g[1], g[2]);
    U.uRxFrame.value = Math.round((S3.lookT || 0) * FPS) % 4096;
  }
  if (Wd && Wd.look.blob) s3LookBlobs(T3, Wd);
  let asp = 0; if (fr) { asp = cam.aspect; cam.aspect = fr.a; cam.updateProjectionMatrix(); }
  // [ink hook] 46f-scene3d-ink.js: "glide" camera grammar, ink-cast cards and the "ink" look's post chain (true = it drew the frame)
  const inkDone = typeof s3InkFrame === 'function' && s3InkFrame(T3, r, scene, cam, Wd, L);
  if (!inkDone) r.render(scene, cam);
  if (fr) { cam.aspect = asp; cam.updateProjectionMatrix(); }
  F.domElement = r.domElement; F.last = { w, h, L, fr };
}

// ---------- shared uniforms + shader injection (onBeforeCompile on three's own Lambert/Basic/Standard programs) ----------
function s3LookU(T3) {
  if (!S3.rxU) S3.rxU = { uRxSnap: { value: new T3.Vector2() }, uRxLevels: { value: 64 }, uRxDither: { value: .5 }, uRxSat: { value: 1 }, uRxGamma: { value: 1 }, uRxAff: { value: 0 },
    uRxTexAmt: { value: .5 }, uRxLift: { value: 0 }, uRxGrade: { value: new T3.Vector3(1, 1, 1) }, uRxGrain: { value: 0 }, uRxFrame: { value: 0 }, uToyGloss: { value: .7 } };
  return S3.rxU;
}
const S3_LOOK_RX_VDECL = `
uniform vec2 uRxSnap;
#ifdef RX_LIT
varying vec3 vRxInd; varying vec3 vRxDir;
uniform vec3 ambientLightColor;
#if NUM_DIR_LIGHTS > 0
struct DirectionalLight { vec3 direction; vec3 color; };
uniform DirectionalLight directionalLights[ NUM_DIR_LIGHTS ];
#endif
#if NUM_POINT_LIGHTS > 0
struct PointLight { vec3 position; vec3 color; float distance; float decay; };
uniform PointLight pointLights[ NUM_POINT_LIGHTS ];
#endif
#if NUM_HEMI_LIGHTS > 0
struct HemisphereLight { vec3 direction; vec3 skyColor; vec3 groundColor; };
uniform HemisphereLight hemisphereLights[ NUM_HEMI_LIGHTS ];
#endif
#endif
#ifdef RX_TEX
uniform float uRxTexScale; varying vec2 vRxUv; varying vec3 vRxUvA;
#endif
void main() {`;
const S3_LOOK_RX_VEND = `#include <fog_vertex>
#ifdef RX_LIT
{
	vec3 rn = normalize( transformedNormal );
	vec3 ind = ambientLightColor, dir = vec3( 0.0 );
	#if NUM_HEMI_LIGHTS > 0
	for ( int i = 0; i < NUM_HEMI_LIGHTS; i ++ ) { float hw = 0.5 * dot( rn, hemisphereLights[ i ].direction ) + 0.5; ind += mix( hemisphereLights[ i ].groundColor, hemisphereLights[ i ].skyColor, hw ); }
	#endif
	#if NUM_DIR_LIGHTS > 0
	for ( int i = 0; i < NUM_DIR_LIGHTS; i ++ ) dir += max( dot( rn, directionalLights[ i ].direction ), 0.0 ) * directionalLights[ i ].color;
	#endif
	#if NUM_POINT_LIGHTS > 0
	for ( int i = 0; i < NUM_POINT_LIGHTS; i ++ ) { vec3 lv = pointLights[ i ].position - mvPosition.xyz; float d = max( length( lv ), 1e-3 ); float at = 1.0 / max( pow( d, pointLights[ i ].decay ), 0.01 );
		if ( pointLights[ i ].distance > 0.0 ) at *= pow2( saturate( 1.0 - pow4( d / pointLights[ i ].distance ) ) ); ind += max( dot( rn, lv / d ), 0.0 ) * pointLights[ i ].color * at; }
	#endif
	vRxInd = ind * RECIPROCAL_PI; vRxDir = dir * RECIPROCAL_PI;
}
#endif
#ifdef RX_TEX
{
	vec3 lp = position, ln = objectNormal;
	#ifdef USE_INSTANCING
	lp = ( instanceMatrix * vec4( lp, 1.0 ) ).xyz; ln = mat3( instanceMatrix ) * ln;
	#endif
	vec3 sc = vec3( length( modelMatrix[ 0 ].xyz ), length( modelMatrix[ 1 ].xyz ), length( modelMatrix[ 2 ].xyz ) );
	lp *= sc; ln = ln / max( sc, vec3( 1e-4 ) );
	vec3 an = abs( ln );
	vec2 tuv = ( an.y >= max( an.x, an.z ) ? lp.xz : ( an.x >= an.z ? lp.zy : lp.xy ) ) * uRxTexScale;
	vRxUv = tuv; vRxUvA = vec3( tuv * gl_Position.w, gl_Position.w );
}
#endif
if ( uRxSnap.x > 0.0 && gl_Position.w > 0.0 ) gl_Position.xy = floor( gl_Position.xy / gl_Position.w * uRxSnap + 0.5 ) / uRxSnap * gl_Position.w;`;
const S3_LOOK_RX_FDECL = `
uniform float uRxLevels; uniform float uRxDither; uniform float uRxSat; uniform float uRxGamma; uniform float uRxLift; uniform vec3 uRxGrade; uniform float uRxGrain; uniform float uRxFrame;
#ifdef RX_LIT
varying vec3 vRxInd; varying vec3 vRxDir;
#include <shadowmask_pars_fragment>
#endif
#ifdef RX_TEX
uniform sampler2D uRxTex; uniform float uRxTexAmt; uniform float uRxAff; varying vec2 vRxUv; varying vec3 vRxUvA;
#endif
const float RX_BAYER[ 16 ] = float[ 16 ]( 0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0 );
void main() {`;
const S3_LOOK_RX_LIGHT = `
#ifdef RX_TEX
	vec2 ruv = mix( vRxUv, vRxUvA.xy / vRxUvA.z, uRxAff );
	diffuseColor.rgb *= mix( 1.0, 0.55 + 0.9 * texture2D( uRxTex, ruv ).r, uRxTexAmt );
#endif
	float rsh = 1.0;
#ifdef USE_SHADOWMAP
	rsh = getShadowMask();
#endif
	vec3 outgoingLight = diffuseColor.rgb * ( vRxInd + vRxDir * rsh ) + totalEmissiveRadiance;`;
const S3_LOOK_RX_POST = `#include <dithering_fragment>
{
	vec3 rc = max( gl_FragColor.rgb, 0.0 );
	float rl = dot( rc, vec3( 0.299, 0.587, 0.114 ) );
	rc = max( mix( vec3( rl ), rc, uRxSat ), 0.0 ) * uRxGrade;
	rc = pow( rc, vec3( uRxGamma ) );
	rc = rc + uRxLift * ( 1.0 - rc );
	ivec2 bp = ivec2( mod( gl_FragCoord.xy, 4.0 ) );
	float bd = ( RX_BAYER[ bp.y * 4 + bp.x ] + 0.5 ) / 16.0 - 0.5;
	if ( uRxGrain > 0.0 ) { vec2 gp = floor( gl_FragCoord.xy ) + vec2( uRxFrame * 17.0, uRxFrame * 29.0 ); rc += ( fract( sin( dot( gp, vec2( 12.9898, 78.233 ) ) ) * 43758.5453 ) - 0.5 ) * uRxGrain; }
	float rn = uRxLevels - 1.0;
	rc = floor( rc * rn + 0.5 + bd * uRxDither ) / rn;
	gl_FragColor.rgb = clamp( rc, 0.0, 1.0 );
}`;
function s3LookRxInject(lit) {
  return function (sh) {
    const U = S3.rxU; for (const k in U) sh.uniforms[k] = U[k];
    if (this.userData.rxTexObj) { sh.uniforms.uRxTex = { value: this.userData.rxTexObj }; sh.uniforms.uRxTexScale = { value: this.userData.rxScale || 1 }; }
    sh.vertexShader = sh.vertexShader.replace('void main() {', S3_LOOK_RX_VDECL).replace('#include <fog_vertex>', S3_LOOK_RX_VEND);
    let fs = sh.fragmentShader.replace('void main() {', S3_LOOK_RX_FDECL).replace('#include <dithering_fragment>', S3_LOOK_RX_POST);
    if (lit) fs = fs.replace('#include <lights_fragment_begin>', '').replace('#include <lights_fragment_maps>', '').replace('#include <lights_fragment_end>', '')
      .replace('vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + totalEmissiveRadiance;', S3_LOOK_RX_LIGHT);
    sh.fragmentShader = fs;
  };
}
// toy: three's Standard (rough plastic) + a soft overhead "softbox" sheen and a fresnel rim, both from the view vector
const S3_LOOK_TOY_FRAG = `vec3 outgoingLight = totalDiffuse + totalSpecular + totalEmissiveRadiance;
	{ vec3 tv = normalize( vViewPosition ); vec3 tr = reflect( -tv, normal );
	  float sky = smoothstep( 0.35, 0.9, tr.y ) * uToyGloss, fr = pow( 1.0 - saturate( dot( normal, tv ) ), 4.0 ) * uToyGloss;
	  outgoingLight += ( 0.3 * sky + 0.2 * fr ) * ( 0.55 + 0.45 * diffuseColor.rgb );
	  #if NUM_DIR_LIGHTS > 0
	  vec3 th = normalize( directionalLights[ 0 ].direction + tv ); outgoingLight += vec3( 0.55 * pow( max( dot( normal, th ), 0.0 ), 48.0 ) * uToyGloss );
	  #endif
	}`;
function s3LookToyInject(sh) {
  sh.uniforms.uToyGloss = S3.rxU.uToyGloss;
  sh.fragmentShader = sh.fragmentShader.replace('void main() {', 'uniform float uToyGloss;\nvoid main() {').replace('vec3 outgoingLight = totalDiffuse + totalSpecular + totalEmissiveRadiance;', S3_LOOK_TOY_FRAG);
}

// ---------- procedural surface textures (32x32 greyscale, mean ~0.5, generated from integer hashes) ----------
const s3LookHash = (x, y, s) => { let n = (Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263) + Math.imul(s | 0, 1442695041)) | 0; n = Math.imul(n ^ (n >>> 13), 1274126177); return ((n ^ (n >>> 16)) >>> 0) / 4294967296; };
const S3_LOOK_TEX = {
  brick: { scale: 1, f: (x, y) => { const row = y >> 3, off = (row & 1) * 8, bx = (x + off) >> 4; const mortar = (y & 7) === 7 || ((x + off) & 15) === 15; return mortar ? .18 : .5 + (s3LookHash(bx, row, 1) - .5) * .35 + (s3LookHash(x, y, 2) - .5) * .12; } },
  asphalt: { scale: .5, f: (x, y) => { const n = s3LookHash(x, y, 3); return n > .965 ? .85 : n < .03 ? .22 : .5 + (n - .5) * .16 + (s3LookHash(x >> 2, y >> 2, 4) - .5) * .1; } },
  grass: { scale: .7, f: (x, y) => .5 + (s3LookHash(x, y >> 1, 5) - .5) * .45 + (s3LookHash(x >> 3, y >> 3, 6) - .5) * .2 },
  fabric: { scale: 3, f: (x, y) => .5 + (((x + y) & 3) < 2 ? .07 : -.07) + ((x & 1) ? .03 : -.03) + (s3LookHash(x, y, 7) - .5) * .06 },
  paving: { scale: 1, f: (x, y) => ((x & 15) === 15 || (y & 15) === 15) ? .25 : .5 + (s3LookHash(x >> 4, y >> 4, 8) - .5) * .2 + (s3LookHash(x, y, 9) - .5) * .1 },
  wood: { scale: 1, f: (x, y) => { const pl = y >> 3; return (y & 7) === 7 ? .2 : .5 + (s3LookHash(pl, 0, 10) - .5) * .25 + Math.sin((x + s3LookHash(pl, 1, 11) * 32) * .6 + pl) * .07; } },
  plaster: { scale: .5, f: (x, y) => .5 + (s3LookHash(x >> 2, y >> 2, 12) - .5) * .14 + (s3LookHash(x, y, 13) - .5) * .06 },
  tile: { scale: 2, f: (x, y) => { const row = y >> 3, off = (row & 1) * 4; return (y & 7) >= 6 ? .25 : .5 + ((x + off) & 7) * .025 - .08 + (s3LookHash((x + off) >> 3, row, 14) - .5) * .15; } },
  leaf: { scale: 1.2, f: (x, y) => .5 + (s3LookHash(x >> 1, y >> 1, 15) - .5) * .55 },
};
function s3LookTex(T3, kind, filter) {
  const key = 'rxtex|' + kind + '|' + filter, c = S3.mats.get(key); if (c) return c;
  const n = 32, d = new Uint8Array(n * n), f = S3_LOOK_TEX[kind].f;
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) d[y * n + x] = Math.round(clamp(f(x, y)) * 255);
  const t = new T3.DataTexture(d, n, n, T3.RedFormat);
  t.wrapS = t.wrapT = 1000;   // RepeatWrapping (constant; not re-exported by the vendored build)
  t.magFilter = filter === 'nearest' ? T3.NearestFilter : T3.LinearFilter;
  t.minFilter = filter === 'nearest' ? 1004 : 1008;   // NearestMipmapNearest / LinearMipmapLinear
  t.generateMipmaps = true; t.needsUpdate = true;
  S3.mats.set(key, t); return t;
}
function s3LookTexKind(src, Wd, isChar) {
  const t = src.userData.rxTex; if (t) return S3_LOOK_TEX[t] ? t : null;
  if (!Wd.texMap) {
    const m = new Map(), p = Wd.pal || {}, add = (cols, k) => asArr(cols).forEach((c, i) => { if (typeof c !== 'string') return; const kk = typeof k === 'function' ? k(i) : k; if (!m.has(c.toLowerCase())) m.set(c.toLowerCase(), kk); });
    add(p.road, 'asphalt'); add(p.grass, 'grass'); add([p.walk, p.curb, p.stone], 'paving'); add(p.walls, i => i % 2 ? 'plaster' : 'brick'); add(p.roofs, 'tile');
    add([p.wood, p.floor, p.trunk], 'wood'); add(p.leaf, 'leaf'); add(p.wall2, 'plaster');
    Wd.texMap = m; Wd.clothSet = new Set(asArr(p.cloth).map(c => String(c).toLowerCase()));
  }
  const hex = String(src.userData.hex || (src.color ? '#' + src.color.getHexString() : '')).toLowerCase();
  if (isChar) return Wd.clothSet.has(hex) ? 'fabric' : null;
  return Wd.texMap.get(hex) || null;
}
function s3LookMat(T3, src, Wd, isChar) {
  const L = Wd.look, ck = L.family + '|' + L.texFilter + '|' + src.uuid + (isChar ? '|c' : '');
  const cache = S3.lookMats || (S3.lookMats = new Map()); let m = cache.get(ck); if (m) return m;
  s3LookU(T3);
  const col = src.color ? src.color.clone() : new T3.Color('#ffffff');
  if (L.family === 'ink' && typeof s3InkMat === 'function') m = s3InkMat(T3, src, Wd, isChar);   // [ink hook] 46f-scene3d-ink.js: painted toon surfaces
  else if (L.family === 'toy') {
    if (src.isMeshBasicMaterial) m = src;
    else {
      const hsl = {}; col.getHSL(hsl); col.setHSL(hsl.h, clamp(hsl.s * L.sat), clamp(hsl.l * 1.04 + .02));
      m = new T3.MeshStandardMaterial({ color: col, roughness: lerp(.8, .24, L.gloss), metalness: 0, map: src.map || null, flatShading: !!src.flatShading });
      m.onBeforeCompile = s3LookToyInject; m.customProgramCacheKey = () => 's3toy';
    }
  } else {
    const lit = !src.isMeshBasicMaterial;
    m = lit ? new T3.MeshLambertMaterial({ color: col, map: src.map || null }) : new T3.MeshBasicMaterial({ color: col, map: src.map || null });
    m.defines = lit ? { RX_LIT: '' } : {};
    const tk = lit && L.tex > 0 ? s3LookTexKind(src, Wd, isChar) : null;
    if (tk) { m.defines.RX_TEX = ''; m.userData.rxTexObj = s3LookTex(T3, tk, L.texFilter || 'linear'); m.userData.rxScale = S3_LOOK_TEX[tk].scale; }
    m.onBeforeCompile = s3LookRxInject(lit); m.customProgramCacheKey = () => 's3rx' + (lit ? 'L' : 'B') + (tk ? 'T' : '');
  }
  if (m !== src) {
    ['side', 'transparent', 'opacity', 'depthWrite', 'depthTest', 'alphaTest', 'vertexColors', 'visible', 'polygonOffset', 'polygonOffsetFactor', 'polygonOffsetUnits'].forEach(k => { if (src[k] !== undefined) m[k] = src[k]; });
    m.userData.rx = 1; m.userData.src = src;
  }
  cache.set(ck, m); return m;
}
// convert every mesh of a world to its look (cached per source material); later-built meshes are picked up next frame
function s3LookApply(T3, Wd, scene) {
  if (Wd.__charMark !== Wd.chars.length) { Wd.__charMark = Wd.chars.length; Wd.chars.forEach(c => c.rig && c.rig.root && c.rig.root.traverse(o => { o.userData.rxChar = 1; })); }
  const retro = Wd.look.family === 'retro';
  scene.traverse(o => {
    if (!o.isMesh || o.userData.rxSkip) return;
    const cur = o.material;
    if (Array.isArray(cur)) { o.material = cur.map(mm => mm.userData.rx ? mm : s3LookMat(T3, mm, Wd, !!o.userData.rxChar)); return; }
    if (!cur.userData.rx) { if (cur.userData.src !== undefined || !cur.isMaterial) return; o.material = s3LookMat(T3, cur, Wd, !!o.userData.rxChar); return; }
    const src = cur.userData.src;   // keep later colour/opacity changes made on the source material
    if (retro && src) { if (src.color && !cur.color.equals(src.color)) cur.color.copy(src.color); if (cur.opacity !== src.opacity) cur.opacity = src.opacity; if (cur.visible !== src.visible) cur.visible = src.visible; }
  });
}
// blob shadows: a dark disc under every character, shrinking and fading while it is in the air
function s3LookBlobs(T3, Wd) {
  const L = Wd.look;
  if (!Wd.blobs) {
    const n = 32, d = new Uint8Array(n * n * 4), hard = L.family === 'retro' && L.texFilter === 'nearest';
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const r = Math.hypot(x + .5 - n / 2, y + .5 - n / 2) / (n / 2); d[(y * n + x) * 4 + 3] = Math.round(255 * (hard ? (r < .8 ? 1 : 0) : clamp(1 - Math.pow(r, 2.2)))); }
    const tex = new T3.DataTexture(d, n, n); tex.magFilter = hard ? T3.NearestFilter : T3.LinearFilter; tex.minFilter = tex.magFilter; tex.needsUpdate = true;
    Wd.blobMat = new T3.MeshBasicMaterial({ color: new T3.Color('#000000'), map: tex, transparent: true, depthWrite: false, opacity: L.blob, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    Wd.blobMat.userData.rx = 1; Wd.blobGeo = new T3.PlaneGeometry(1, 1); Wd.blobGeo.rotateX(-Math.PI / 2); Wd.blobs = [];
  }
  while (Wd.blobs.length < Wd.chars.length) { const m = new T3.Mesh(Wd.blobGeo, Wd.blobMat); m.userData.rxSkip = 1; m.renderOrder = 1; m.castShadow = m.receiveShadow = false; Wd.scene.add(m); Wd.blobs.push(m); }
  Wd.chars.forEach((c, i) => {
    const m = Wd.blobs[i], r = c.rig && c.rig.root; if (!r) { m.visible = false; return; }
    const p = r.position, gy = Wd.groundY ? s3num(Wd.groundY(p.x, p.z), 0) : 0, up = p.y - gy, k = clamp(1 - up / 1.6);
    m.visible = r.visible && r.parent === Wd.scene && k > .05;
    const sz = clamp((c.rig.height || 1.4) * .5, .25, 1.3) * (.55 + .45 * k);
    m.scale.set(sz, 1, sz); m.position.set(p.x, gy + .03, p.z);
  });
}

// ---------- scene wrapper: hard-pixel upscale, scanlines, inset frame, HUD ----------
{
  const st = document.createElement('style'); st.textContent = `
.s3-scan,.s3-bars{position:absolute;inset:0;pointer-events:none}
.s3-fbar{position:absolute;left:0;right:0;text-align:center;color:#fff;font:900 calc(var(--u)*60)/1.1 'Arial Black','Helvetica Neue',Arial,sans-serif;text-transform:uppercase;letter-spacing:.04em;padding:0 6%}
.s3-fbar small{display:block;font:700 calc(var(--u)*34)/1.3 'Helvetica Neue',Arial,sans-serif;letter-spacing:.06em;color:#cfcbd8;margin-top:calc(var(--u)*12)}
.s3h{position:absolute;inset:0;pointer-events:none;overflow:hidden;--hs:calc(var(--u)*4);font-family:'Arial Black','Helvetica Neue',Arial,sans-serif;font-weight:900;color:#fff}
.s3h .o{text-shadow:var(--hs) 0 0 #111,calc(var(--hs)*-1) 0 0 #111,0 var(--hs) 0 #111,0 calc(var(--hs)*-1) 0 #111,var(--hs) var(--hs) 0 #111,calc(var(--hs)*-1) var(--hs) 0 #111,var(--hs) calc(var(--hs)*-1) 0 #111,calc(var(--hs)*-1) calc(var(--hs)*-1) 0 #111}
.s3h>div{opacity:0}
/* vertical: the card sits below the faces (dialogue framing keeps heads in 20-45% of the height) */
.s3h-mission{position:absolute;left:0;right:0;top:47%;text-align:center}
.s3h-mband{background:#15131c;border-top:calc(var(--u)*6) solid var(--hc,#ffc83a);border-bottom:calc(var(--u)*6) solid var(--hc,#ffc83a);padding:calc(var(--u)*26) calc(var(--u)*40);transform-origin:50% 50%}
.s3h-mt{font-size:calc(var(--u)*72);line-height:1;color:var(--hc,#ffc83a);text-transform:uppercase;letter-spacing:.04em;font-style:italic}
.s3h-ms{font:700 calc(var(--u)*36)/1.25 'Helvetica Neue',Arial,sans-serif;margin-top:calc(var(--u)*14);letter-spacing:.14em;text-transform:uppercase;font-variant:small-caps}
.s3h-money{position:absolute;right:6%;top:calc(var(--u)*170);font-size:calc(var(--u)*78);line-height:1;color:var(--hc,#6fe36a);letter-spacing:.02em;font-variant-numeric:tabular-nums}
.s3h-delta{position:absolute;right:6%;top:calc(var(--u)*262);font-size:calc(var(--u)*44);color:var(--hc,#6fe36a)}
.s3h-bar{position:absolute;right:6%;top:calc(var(--u)*330);text-align:right}
.s3h-bl{font-size:calc(var(--u)*28);letter-spacing:.1em;text-transform:uppercase;margin-bottom:calc(var(--u)*8)}
.s3h-bt{display:inline-flex;gap:calc(var(--u)*5);background:#111;padding:calc(var(--u)*6);border:calc(var(--u)*3) solid #fff}
.s3h-bt i{display:block;width:calc(var(--u)*30);height:calc(var(--u)*24);background:#2b2833}
.s3h-bt i.on{background:var(--hc,#ff5a4e)}
.s3h-obj{position:absolute;left:6%;top:calc(var(--u)*175);max-width:58%;background:#15131c;color:#fff;font:800 calc(var(--u)*32)/1.25 'Helvetica Neue',Arial,sans-serif;padding:calc(var(--u)*12) calc(var(--u)*18);border-left:calc(var(--u)*10) solid var(--hc,#ffc83a)}
.s3h.has-map .s3h-obj{top:calc(var(--u)*480)}
.s3h-obj b{display:inline-block;width:calc(var(--u)*30);height:calc(var(--u)*30);border:calc(var(--u)*4) solid #fff;margin-right:calc(var(--u)*14);vertical-align:-12%;text-align:center;font:900 calc(var(--u)*24)/calc(var(--u)*24) 'Arial Black',sans-serif;color:var(--hc,#ffc83a)}
.s3h-obj.done span{text-decoration:line-through;text-decoration-thickness:calc(var(--u)*4);color:#bdb8cc}
.s3h-dlg{position:absolute;left:7%;right:7%;bottom:calc(var(--u)*560);background:rgba(16,16,24,.82);border:calc(var(--u)*4) solid #e9e6f2;padding:calc(var(--u)*30) calc(var(--u)*34) calc(var(--u)*34)}
.s3h-who{position:absolute;left:calc(var(--u)*24);top:calc(var(--u)*-36);background:var(--hc,#ffc83a);color:#101018;font-size:calc(var(--u)*32);padding:calc(var(--u)*6) calc(var(--u)*18);text-transform:uppercase;letter-spacing:.06em}
.s3h-dt{font:700 calc(var(--u)*40)/1.3 Menlo,Monaco,'Courier New',monospace;color:#fff}
.s3h-dt .r{visibility:hidden}
.s3h-adv{position:absolute;right:calc(var(--u)*22);bottom:calc(var(--u)*8);font-size:calc(var(--u)*28);color:var(--hc,#ffc83a)}
.s3h-load{position:absolute;inset:0;background:#0e0d14}
.s3h-lt{position:absolute;right:7%;bottom:53%;font-size:calc(var(--u)*60);letter-spacing:.08em}
.s3h-lb{position:absolute;left:7%;right:7%;bottom:49%;height:calc(var(--u)*22);display:flex;gap:calc(var(--u)*6)}
.s3h-lb i{flex:1;background:#2b2833}.s3h-lb i.on{background:var(--hc,#ffc83a)}
.s3h-tip{position:absolute;left:9%;right:9%;top:24%;font:700 calc(var(--u)*40)/1.35 'Helvetica Neue',Arial,sans-serif;text-align:center;color:#dedbe9}
.s3h-tip b{display:block;font:900 calc(var(--u)*30)/1.2 'Arial Black',sans-serif;color:var(--hc,#ffc83a);letter-spacing:.14em;margin-bottom:calc(var(--u)*16)}
.s3h-spin{position:absolute;left:7%;bottom:53%;width:calc(var(--u)*56);height:calc(var(--u)*56);background:var(--hc,#ffc83a)}
.s3h-loc{position:absolute;right:6%;top:57%;text-align:right;max-width:88%}
.s3h-loc.at-top{top:11%} .s3h-loc.at-bottom{top:auto;bottom:24%} .s3h-loc.at-left{right:auto;left:6%;text-align:left}
.s3h-lc{font-size:calc(var(--u)*78);line-height:1.02;font-style:italic;color:var(--hc,#fff);text-transform:uppercase;letter-spacing:.02em}
.s3h-ls{font:800 calc(var(--u)*34)/1.3 'Helvetica Neue',Arial,sans-serif;margin-top:calc(var(--u)*10);letter-spacing:.12em;text-transform:uppercase;color:#ffe9a8}
.s3h-map{position:absolute;left:6%;top:calc(var(--u)*170);width:calc(var(--u)*260);height:calc(var(--u)*260);border-radius:50%;overflow:hidden;background:#1b1a22;border:calc(var(--u)*6) solid #101018;box-shadow:0 0 0 calc(var(--u)*4) #f1eef8}
.s3h-map canvas{position:absolute;left:0;top:0;image-rendering:pixelated;transform-origin:0 0}
.s3h-me{position:absolute;left:50%;top:50%;width:0;height:0;margin:calc(var(--u)*-16) 0 0 calc(var(--u)*-13);border-left:calc(var(--u)*13) solid transparent;border-right:calc(var(--u)*13) solid transparent;border-bottom:calc(var(--u)*30) solid var(--hc,#ffc83a);transform-origin:50% 55%}
.s3h-dot{position:absolute;left:0;top:0;width:calc(var(--u)*16);height:calc(var(--u)*16);margin:calc(var(--u)*-8) 0 0 calc(var(--u)*-8);background:#ff5a4e;border:calc(var(--u)*3) solid #101018}
.s3h-pause{position:absolute;inset:0;background:rgba(8,8,14,.62)}
.s3h-pp{position:absolute;left:14%;right:14%;top:30%;background:#15131c;border:calc(var(--u)*6) solid #f1eef8;padding:calc(var(--u)*40) calc(var(--u)*30)}
.s3h-pt{font-size:calc(var(--u)*70);letter-spacing:.1em;text-align:center;margin-bottom:calc(var(--u)*28);color:var(--hc,#ffc83a);text-transform:uppercase}
.s3h-pi{font-size:calc(var(--u)*42);padding:calc(var(--u)*12) calc(var(--u)*24);letter-spacing:.06em;text-transform:uppercase;color:#cfcbe0}
.s3h-pi.on{background:#f1eef8;color:#15131c}
.s3h-pop{position:absolute;left:0;right:0;top:44%;text-align:center;font-size:calc(var(--u)*64);color:var(--hc,#6fe36a);text-transform:uppercase}
.s3h-box{position:absolute;left:0;right:0;background:#000}
.s3h.framed .s3h-money{top:calc(var(--u)*30)} .s3h.framed .s3h-delta{top:calc(var(--u)*118)} .s3h.framed .s3h-bar{top:calc(var(--u)*170)}
.s3h.framed .s3h-map{top:calc(var(--u)*30);width:calc(var(--u)*200);height:calc(var(--u)*200)} .s3h.framed .s3h-obj{top:calc(var(--u)*30)} .s3h.framed.has-map .s3h-obj{top:calc(var(--u)*270)}
.s3h.framed .s3h-dlg{bottom:calc(var(--u)*30)} .s3h.framed .s3h-mission{top:36%} .s3h.framed .s3h-money{font-size:calc(var(--u)*62)} .s3h.framed .s3h-loc{top:auto;bottom:calc(var(--u)*40)}
.landscape .s3h-money{top:calc(var(--u)*56)} .landscape .s3h-delta{top:calc(var(--u)*146)} .landscape .s3h-bar{top:calc(var(--u)*200)}
.landscape .s3h-map{top:calc(var(--u)*56);left:3%;width:calc(var(--u)*220);height:calc(var(--u)*220)} .landscape .s3h-obj{top:calc(var(--u)*60);left:3%;max-width:36%}
.landscape .s3h.has-map .s3h-obj{top:calc(var(--u)*320)} .landscape .s3h-dlg{left:20%;right:20%;bottom:calc(var(--u)*150)} .landscape .s3h-mission{top:28%}
.landscape .s3h-loc{top:auto;bottom:calc(var(--u)*170)} .landscape .s3h-pp{left:32%;right:32%;top:22%} .landscape .s3h-tip{left:20%;right:20%}
`; document.head.appendChild(st);
}
if (S.scene3d) {
  const base = S.scene3d;
  S.scene3d = (root, v, sc, ctx) => {
    const s = SCN[ctx.id];
    s.__frame = s3LookFrameOf(v);
    const upd = base(root, v, sc, ctx);
    const Wd = s.s3chain && s.s3chain.W;
    const cv = root.querySelector('canvas.s3-cv'), g2 = cv && cv.getContext('2d');
    const L = Wd ? s3LookScene(s, Wd) : null, fr = s.__frame;
    if (g2) g2.imageSmoothingEnabled = !!(L && L.smooth);
    if (cv && L && L.soft > 0 && L.pixel > 1) cv.style.filter = `blur(${(L.soft * Math.min(W, H) / 1080).toFixed(2)}px)`;
    let scan = null;
    if (cv && L && L.scanlines) {
      scan = document.createElement('div'); scan.className = 's3-scan'; cv.after(scan);
      const row = H / Math.max(16, Math.round((fr ? fr.h : H) / Math.max(1, L.pixel * Math.min(W, H) / 1080))), a = clamp(L.scanAlpha ?? .15, 0, .5);
      scan.style.background = `repeating-linear-gradient(to bottom, transparent 0, transparent ${(row * .62).toFixed(2)}px, rgba(0,0,0,${a}) ${(row * .62).toFixed(2)}px, rgba(0,0,0,${a}) ${row.toFixed(2)}px)`;
      if (fr) Object.assign(scan.style, { top: fr.y + 'px', height: fr.h + 'px', left: fr.x + 'px', width: fr.w + 'px', bottom: 'auto', right: 'auto' });
    }
    if (cv && fr) {   // black bars + optional title/sub in the top bar (captions sit in the bottom bar)
      const bars = document.createElement('div'); bars.className = 's3-bars'; cv.after(bars);
      if (fr.y > 0 && (fr.title != null || fr.sub != null)) {
        const tb = h('div', 's3-fbar', bars); Object.assign(tb.style, { top: '0', height: fr.y + 'px', display: 'flex', flexDirection: 'column', justifyContent: 'center' });
        if (fr.title != null) { const t1 = h('div', null, tb); t1.textContent = String(fr.title).slice(0, 80); if (s3HudHexOk(fr.color)) t1.style.color = fr.color; }
        if (fr.sub != null) { const t2 = h('small', null, tb); t2.textContent = String(fr.sub).slice(0, 120); }
      }
    }
    const hud = s3Hud(root, v, sc, s, Wd);
    return lt => {
      S3.lookScene = s; S3.lookT = s.a + lt + OFFSET;
      try { upd(lt); } finally { S3.lookScene = null; }
      if (fr && g2 && !REC) { const R = S3.renderer; g2.fillStyle = '#000'; g2.fillRect(0, 0, W, H); g2.drawImage(R.domElement, fr.x, fr.y, fr.w, fr.h); }
      hud(lt);
    };
  };
}
const s3HudHexOk = c => typeof c === 'string' && /^#[0-9a-fA-F]{3,8}$/.test(c);

// ---------- game-UI HUD: flat-colour HTML/CSS over the canvas, cued like everything else ----------
// "hud": [{"kind":"mission","title","sub"}, {"kind":"money","from","to","prefix"}, {"kind":"bar","label","from","to","max"},
//         {"kind":"dialogue","who","text"}, {"kind":"objective","text","done"}, {"kind":"loading","text","tip","label"},
//         {"kind":"location","text","sub","pos":"top|bottom|left"}, {"kind":"minimap"}, {"kind":"pause","title","items","select"},
//         {"kind":"pop","text"}, {"kind":"letterbox"}]  — each with "cue" (spoken word/phrase) or "at" (s), "dur", "color"
function s3HudCue(s, x) {
  if (typeof x === 'number' && Number.isFinite(x)) return x;
  if (typeof x !== 'string' || !x.trim()) return null;
  if (!isNaN(+x)) return +x;
  if (s.sc.cues && s.sc.cues[x] != null) return s.sc.cues[x];
  const want = x.toLowerCase().split(/\s+/).map(s3n).filter(Boolean); if (!want.length) return null;
  const ws = s3HudWords(s);
  let best = null, bk = 0;
  for (let i = 0; i < ws.length; i++) { let k = 0; while (k < want.length && i + k < ws.length && (ws[i + k].k === want[k] || (k === want.length - 1 && ws[i + k].k.startsWith(want[k])))) k++; if (k > bk) { bk = k; best = ws[i]; } }
  return best && bk >= Math.min(2, want.length) ? best.s : null;
}
function s3HudWords(s) {
  if (!s.__hw) { s.__hw = []; (TL.captions || []).forEach(c => (c.words || []).forEach(w => { if (w.s >= s.a - .01 && w.s < s.b + .01) s.__hw.push({ s: w.s - s.a, e: w.e - s.a, k: s3n(w.w) }); })); s.__hw.sort((a, b) => a.s - b.s); }
  return s.__hw;
}
const S3_HUD_DEF = { mission: [.3, 2.2], money: [.4, 0], bar: [.3, 0], dialogue: [.3, 0], objective: [.3, 0], loading: [0, 2.2], location: [.4, 2.6], minimap: [0, 0], pause: [.3, 2], pop: [.5, 1], letterbox: [0, 0] };
const S3_HUD_SFX = { mission: ['mission_card', .5], money: ['money_count', .4], location: ['whoosh', .35], dialogue: ['text_blip', .3], objective: ['objective_ding', .4], pause: ['pause_whoosh', .4], pop: ['pop', .35] };
function s3HudItems(v) {
  return asArr(v && v.hud).slice(0, 12).map(x => typeof x === 'string' ? { kind: x } : x).filter(x => x && typeof x === 'object' && S3_HUD_DEF[s3n(x.kind || x.type)])
    .map(x => ({ ...x, kind: s3n(x.kind || x.type) }));
}
function s3HudTime(s, it) {
  const d = S3_HUD_DEF[it.kind], dur = s.sc.dur;
  const t0 = clamp(s3HudCue(s, it.cue ?? it.at) ?? d[0], 0, Math.max(0, dur + T));
  const dd = it.dur != null && Number.isFinite(+it.dur) ? clamp(+it.dur, .2, 600) : (d[1] || Math.max(.5, dur + T + 1 - t0));
  return [t0, dd];
}
const s3HudTx = (el, x, n = 140) => { el.textContent = String(x ?? '').slice(0, n); return el; };
const s3HudStp = (p, n = 5) => p >= 1 ? 1 : p <= 0 ? 0 : Math.floor(p * n) / n;
const s3HudCl = (x, a, b, d) => { const v = +x; return Number.isFinite(v) ? clamp(v, a, b) : d; };
function s3Hud(root, v, sc, s, Wd) {
  const items = s3HudItems(v);
  if (!items.length) return () => { };
  const lay = h('div', 's3h', root), fr = s.__frame;
  if (fr) { lay.classList.add('framed'); Object.assign(lay.style, { left: fr.x + 'px', top: fr.y + 'px', width: fr.w + 'px', height: fr.h + 'px', right: 'auto', bottom: 'auto' }); }
  if (items.some(x => x.kind === 'minimap') && Wd) lay.classList.add('has-map');
  const ups = items.map(it => { try { const f = S3_HUD[it.kind]; const [t0, dur] = s3HudTime(s, it); const el = f ? f(lay, it, { s, sc, Wd, t0, dur }) : null; return el; } catch (e) { s3warn('hud ' + it.kind + ': ' + e.message); return null; } }).filter(Boolean);
  return lt => ups.forEach(f => f(lt));
}
// in/out envelope with stepped (frame-chunky) motion
const s3HudEnv = (lt, t0, dur, a = .2, b = .2) => { const pin = P(lt, t0, a), pout = P(lt, t0 + dur, b); return [pin, pout, pin * (1 - pout)]; };
const S3_HUD = {
  mission(lay, it, C) {
    if (it.title == null && it.text == null && it.sub == null) return null;
    const el = h('div', 's3h-mission', lay), band = h('div', 's3h-mband', el);
    if (s3HudHexOk(it.color)) el.style.setProperty('--hc', it.color);
    if (it.title != null || it.text != null) s3HudTx(h('div', 's3h-mt o', band), it.title ?? it.text, 60);
    if (it.sub != null) s3HudTx(h('div', 's3h-ms o', band), it.sub, 90);
    return lt => { const [pin, pout, vis] = s3HudEnv(lt, C.t0, C.dur, .25, .25); setOp(el, vis > 0 ? 1 : 0); setTf(band, `scaleY(${(s3HudStp(pin, 4) * (1 - s3HudStp(pout, 4))).toFixed(3)})`); };
  },
  money(lay, it, C) {
    // a prefix up to 12 characters ("NET WORTH: $"); cents when either end has them ($0.25 -> $0.30), or "decimals": 0..2
    const from = s3HudCl(it.from, -1e12, 1e12, 0), to = s3HudCl(it.to ?? it.value, -1e12, 1e12, from), pre = String(it.prefix ?? '$').slice(0, 12), cnt = s3HudCl(it.count, .2, 10, 1.2);
    const dec = Math.round(s3HudCl(it.decimals, 0, 2, [from, to].some(v => Math.abs(v - Math.round(v)) > 1e-9) ? 2 : 0));
    const fm = v => { const a = Math.abs(v), r = dec ? a.toFixed(dec) : String(Math.round(a)), [i, f] = r.split('.'); return (v < 0 && +r ? '-' : '') + fmtNum(+i) + (f ? '.' + f : ''); };
    const el = s3HudTx(h('div', 's3h-money o', lay), pre + fm(from)); if (s3HudHexOk(it.color)) el.style.setProperty('--hc', it.color);
    const dl = to !== from && it.delta !== false ? s3HudTx(h('div', 's3h-delta o', lay), (to > from ? '+' : '-') + pre + fm(Math.abs(to - from))) : null;
    if (dl && to < from) dl.style.setProperty('--hc', '#ff5a4e');
    return lt => {
      const [pin, , vis] = s3HudEnv(lt, C.t0 - .15, C.dur + .15, .15, .2); setOp(el, s3HudStp(vis, 3));
      const k = Math.pow(10, dec), val = Math.round((from + (to - from) * E.outCubic(P(lt, C.t0, cnt))) * k) / k;
      const txt = pre + fm(val); if (el.textContent !== txt) el.textContent = txt;
      setTf(el, pin < 1 ? `translateX(${((1 - s3HudStp(pin, 4)) * 40).toFixed(1)}px)` : 'none');
      if (dl) { const p = P(lt, C.t0, .9); setOp(dl, p > 0 && p < 1 ? 1 - s3HudStp(P(lt, C.t0 + .6, .3), 3) : 0); setTf(dl, `translateY(${(-s3HudStp(p, 6) * 50 * UNIT).toFixed(1)}px)`); }
    };
  },
  bar(lay, it, C) {
    const mx = s3HudCl(it.max, 1, 1e9, 100), from = s3HudCl(it.from, 0, mx, mx), to = s3HudCl(it.to ?? it.value, 0, mx, from), n = Math.round(s3HudCl(it.segments, 4, 20, 10));
    const el = h('div', 's3h-bar', lay); if (s3HudHexOk(it.color)) el.style.setProperty('--hc', it.color);
    if (it.label != null) s3HudTx(h('div', 's3h-bl o', el), it.label, 30);
    const tr = h('div', 's3h-bt', el), segs = Array.from({ length: n }, () => h('i', null, tr));
    return lt => {
      const [, , vis] = s3HudEnv(lt, C.t0, C.dur, .15, .2); setOp(el, s3HudStp(vis, 3));
      const val = from + (to - from) * E.outCubic(P(lt, C.t0 + .35, s3HudCl(it.count, .2, 10, 1))), on = Math.round(val / mx * n);
      segs.forEach((g, i) => g.classList.toggle('on', i < on));
    };
  },
  dialogue(lay, it, C) {
    const text = String(it.text ?? it.line ?? '').slice(0, 220); if (!text) return null;
    const el = h('div', 's3h-dlg', lay); if (s3HudHexOk(it.color)) el.style.setProperty('--hc', it.color);
    if (it.who != null) s3HudTx(h('div', 's3h-who', el), it.who, 24);
    const tx = h('div', 's3h-dt', el), shown = h('span', null, tx), rest = h('span', 'r', tx), adv = s3HudTx(h('div', 's3h-adv', el), '▼');
    // reveal: synced to the narration when the line is spoken (word by word), else a 38 chars/s typewriter from the cue
    const toks = text.split(/(\s+)/), ws = s3HudWords(C.s), hasCue = it.cue != null || it.at != null;
    const starts = []; let j = 0, hit = 0, pos = 0; const from0 = hasCue ? C.t0 - .3 : -1;
    toks.forEach(tk => { if (!tk.trim()) { starts.push(null); return; } const k = s3n(tk); let m = null;
      for (let q = j; q < Math.min(ws.length, j + 5); q++) if (ws[q].s >= from0 && ws[q].k === k && k) { m = ws[q]; j = q + 1; break; }
      if (m) hit++; starts.push(m ? [m.s, Math.max(m.s + .05, m.e)] : null); });
    const words = toks.filter(x => x.trim()).length, synced = words > 0 && hit >= Math.ceil(words * .5) && it.sync !== false;
    const cps = s3HudCl(it.cps, 5, 120, 38), times = []; let tcur = synced ? (starts.find(x => x) || [C.t0])[0] : C.t0;
    toks.forEach((tk, i) => { const n = tk.length; let a, b; if (synced && starts[i]) { a = starts[i][0]; b = starts[i][1]; } else { a = tcur; b = tcur + n / cps; } a = Math.max(a, tcur); b = Math.max(b, a + .02); times.push([a, b, pos, n]); pos += n; tcur = synced ? a : b; });
    const tStart = times.length ? Math.min(...times.map(x => x[0])) : C.t0, tEnd = times.length ? times[times.length - 1][1] : C.t0;
    const t0 = Math.min(C.t0, tStart - .2), dur = it.dur != null ? C.dur : Math.max(1, tEnd - t0 + 1.2);
    return lt => {
      const [pin, , vis] = s3HudEnv(lt, t0, dur, .12, .2); setOp(el, vis > 0 ? 1 : 0); setTf(el, `scaleY(${s3HudStp(pin, 3).toFixed(3)})`);
      let n = 0; times.forEach(([a, b, p0, len]) => { n = Math.max(n, p0 + Math.round(len * P(lt, a, b - a))); });
      if (shown.__n !== n) { shown.__n = n; shown.textContent = text.slice(0, n); rest.textContent = text.slice(n); }
      setOp(adv, n >= text.length && Math.floor(lt * 4) % 2 === 0 ? 1 : 0); step(lt, tEnd);
    };
  },
  objective(lay, it, C) {
    if (it.text == null) return null;
    const el = h('div', 's3h-obj', lay), box = h('b', null, el); s3HudTx(h('span', null, el), it.text, 90); if (s3HudHexOk(it.color)) el.style.setProperty('--hc', it.color);
    const td = it.done != null ? s3HudCue(C.s, it.done) : null;
    return lt => {
      const [pin, , vis] = s3HudEnv(lt, C.t0, C.dur, .15, .2); setOp(el, s3HudStp(vis, 3)); setTf(el, `translateX(${(-(1 - s3HudStp(pin, 4)) * 60).toFixed(1)}px)`);
      const dn = td != null && step(lt, td); el.classList.toggle('done', dn); box.textContent = dn ? '✓' : '';
      if (td != null) { const p = P(lt, td, .2); setTf(box, p > 0 && p < 1 ? `scale(${(1 + .4 * Math.sin(p * Math.PI)).toFixed(3)})` : 'none'); }
    };
  },
  loading(lay, it, C) {
    const el = h('div', 's3h-load', lay); if (s3HudHexOk(it.color)) el.style.setProperty('--hc', it.color);
    s3HudTx(h('div', 's3h-lt o', el), it.text ?? 'LOADING', 24);
    const sp = h('div', 's3h-spin', el), lb = h('div', 's3h-lb', el), segs = Array.from({ length: 16 }, () => h('i', null, lb));
    if (it.tip != null) { const tp = h('div', 's3h-tip', el); if (it.label != null) s3HudTx(h('b', null, tp), it.label, 24); s3HudTx(h('span', null, tp), it.tip, 160); }
    return lt => {
      const vis = step(lt, C.t0) && !step(lt, C.t0 + C.dur); setOp(el, vis ? 1 : 0);
      const on = Math.round(16 * s3HudStp(P(lt, C.t0 + .1, Math.max(.2, C.dur - .3)), 8)); segs.forEach((g, i) => g.classList.toggle('on', i < on));
      setTf(sp, `rotate(${(Math.floor(lt * 8) * 45) % 360}deg)`);
    };
  },
  location(lay, it, C) {
    if (it.text == null && it.title == null) return null;
    const el = h('div', 's3h-loc', lay), txt = String(it.text ?? it.title).slice(0, 40); if (s3HudHexOk(it.color)) el.style.setProperty('--hc', it.color);
    String(it.pos ?? it.position ?? '').toLowerCase().split(/[\s,-]+/).forEach(w => { if (['top', 'bottom', 'left'].includes(w)) el.classList.add('at-' + w); });   // "pos": "top"|"bottom"|"left" (e.g. "top left") moves the card off faces
    const lc = h('div', 's3h-lc o', el), sb = it.sub != null ? s3HudTx(h('div', 's3h-ls o', el), it.sub, 60) : null;
    return lt => {
      const [, pout, vis] = s3HudEnv(lt, C.t0, C.dur, .05, .3); setOp(el, vis > 0 ? 1 - s3HudStp(pout, 3) : 0);
      const n = Math.round(txt.length * P(lt, C.t0, Math.min(.8, txt.length * .05))); if (lc.__n !== n) { lc.__n = n; lc.textContent = txt.slice(0, n); }
      if (sb) setOp(sb, s3HudStp(P(lt, C.t0 + .5, .3), 3));
    };
  },
  minimap(lay, it, C) {
    const Wd = C.Wd; if (!Wd) return null;
    const el = h('div', 's3h-map', lay); if (s3HudHexOk(it.color)) el.style.setProperty('--hc', it.color);
    const box = new Wd.T3.Box3(); Wd.solids.forEach(b => box.union(b)); if (box.isEmpty()) box.set(new Wd.T3.Vector3(-20, 0, -20), new Wd.T3.Vector3(20, 0, 20));
    const ppm = 2, x0 = Math.max(-80, box.min.x - 12), z0 = Math.max(-80, box.min.z - 12), x1 = Math.min(80, box.max.x + 12), z1 = Math.min(80, box.max.z + 12);
    const cvm = h('canvas', null, el); cvm.width = Math.round((x1 - x0) * ppm); cvm.height = Math.round((z1 - z0) * ppm);
    const g = cvm.getContext('2d'), pal = Wd.pal || {}, X = x => (x - x0) * ppm, Z = z => (z - z0) * ppm;
    g.fillStyle = pal.grass || '#6a8a5a'; g.fillRect(0, 0, cvm.width, cvm.height);
    if (Wd.kind === 'town') { g.fillStyle = pal.walk || '#cfc6b4'; g.fillRect(0, Z(-5.3), cvm.width, 10.6 * ppm); g.fillStyle = pal.road || '#555'; g.fillRect(0, Z(-3.06), cvm.width, 6.12 * ppm); }
    else { g.fillStyle = pal.floor || '#b08a66'; g.fillRect(X(box.min.x), Z(box.min.z), (box.max.x - box.min.x) * ppm, (box.max.z - box.min.z) * ppm); }
    g.fillStyle = '#2a2733'; Wd.solids.forEach(b => { if (b.max.y > .9) g.fillRect(Math.floor(X(b.min.x)), Math.floor(Z(b.min.z)), Math.max(1, Math.round((b.max.x - b.min.x) * ppm)), Math.max(1, Math.round((b.max.z - b.min.z) * ppm))); });
    const me = h('div', 's3h-me', el), others = Wd.chars.filter(c => !c.extra && c !== Wd.hero).slice(0, 6).map(c => ({ c, d: h('div', 's3h-dot', el) }));
    const rad = s3HudCl(it.radius, 8, 60, 22); let k = 1;   // css px per map px (from the circle's laid-out size)
    return lt => {
      const [, , vis] = s3HudEnv(lt, C.t0, C.dur, .15, .2); setOp(el, s3HudStp(vis, 3));
      k = (el.clientWidth || 260 * UNIT) / 2 / rad / ppm;
      const last = S3.last, hero = Wd.hero && Wd.hero.rig.root;
      const fx = last ? last.tgt[0] - last.pos[0] : 0, fz = last ? last.tgt[2] - last.pos[2] : -1, th = -Math.PI / 2 - Math.atan2(fz, fx);
      const px = hero ? hero.position.x : (last ? last.tgt[0] : 0), pz = hero ? hero.position.z : (last ? last.tgt[2] : 0), cx = el.clientWidth / 2, cy = el.clientHeight / 2;
      setTf(cvm, `translate(${cx.toFixed(1)}px,${cy.toFixed(1)}px) rotate(${th.toFixed(4)}rad) translate(${(-X(px) * k).toFixed(1)}px,${(-Z(pz) * k).toFixed(1)}px) scale(${k.toFixed(4)})`);
      const yaw = hero ? hero.rotation.y : 0; setTf(me, `rotate(${(Math.atan2(Math.cos(yaw), Math.sin(yaw)) + th + Math.PI / 2).toFixed(4)}rad)`);
      const c = Math.cos(th), sn = Math.sin(th);
      others.forEach(({ c: ch, d }) => { const r = ch.rig.root.position, dx = (r.x - px) * ppm * k, dz = (r.z - pz) * ppm * k, rx = dx * c - dz * sn, rz = dx * sn + dz * c, inR = Math.hypot(rx, rz) < cx - 8;
        setOp(d, inR && ch.rig.root.visible ? 1 : 0); setTf(d, `translate(${(cx + rx).toFixed(1)}px,${(cy + rz).toFixed(1)}px)`); });
    };
  },
  pause(lay, it, C) {
    const el = h('div', 's3h-pause', lay), pp = h('div', 's3h-pp', el); if (s3HudHexOk(it.color)) el.style.setProperty('--hc', it.color);
    s3HudTx(h('div', 's3h-pt o', pp), it.title ?? 'PAUSED', 24);
    const lst = asArr(it.items ?? ['Resume', 'Options', 'Quit']).slice(0, 6).map(x => s3HudTx(h('div', 's3h-pi', pp), x, 28)), sel = Math.round(s3HudCl(it.select, 0, 5, 0));
    return lt => { const vis = step(lt, C.t0) && !step(lt, C.t0 + C.dur); setOp(el, vis ? 1 : 0); lst.forEach((x, i) => { x.classList.toggle('on', i === sel); setTf(x, i === sel ? `translateX(${(Math.floor(lt * 3) % 2 * 10 * UNIT).toFixed(1)}px)` : 'none'); }); };
  },
  pop(lay, it, C) {
    if (it.text == null) return null;
    const el = s3HudTx(h('div', 's3h-pop o', lay), it.text, 40); if (s3HudHexOk(it.color)) el.style.setProperty('--hc', it.color);
    return lt => { const p = P(lt, C.t0, C.dur); setOp(el, p > 0 && p < 1 ? 1 - s3HudStp(P(lt, C.t0 + C.dur * .65, C.dur * .35), 3) : 0); setTf(el, `translateY(${(-s3HudStp(p, 8) * 60 * UNIT).toFixed(1)}px)`); };
  },
  letterbox(lay, it, C) {
    if (VERT) return null;   // no bars in vertical
    const f = s3HudCl(it.size, .04, .25, .12), a = h('div', 's3h-box', lay), b = h('div', 's3h-box', lay);
    a.style.top = '0'; b.style.bottom = '0'; a.style.height = b.style.height = (f * 100) + '%';
    return lt => { const [pin, pout] = s3HudEnv(lt, C.t0, C.dur, .27, .27); const k = s3HudStp(pin, 8) * (1 - s3HudStp(pout, 8)); setTf(a, `translateY(${(-(1 - k) * 100).toFixed(1)}%)`); setTf(b, `translateY(${((1 - k) * 100).toFixed(1)}%)`); setOp(a, k > 0 ? 1 : 0); setOp(b, k > 0 ? 1 : 0); };
  },
};
// HUD sound cues for engine/sfx.py (same event shape as the rest of scene3d)
PRELOAD.push(async () => {
  if (!(SPEC.scenes || []).some(x => x && x.visual && x.visual.type === 'scene3d' && x.visual.hud)) return;
  const prev = window.__sfxEvents;
  window.__sfxEvents = () => {
    let a = []; try { a = prev ? prev() : []; } catch (e) { }
    const b = [];
    try { SCN.forEach(s => { const v = s.spec.visual; if (!v || v.type !== 'scene3d') return; s3HudItems(v).forEach(it => { const fx = S3_HUD_SFX[it.kind]; if (!fx || it.sfx === false) return; const [t0] = s3HudTime(s, it); if (t0 < s.b - s.a) b.push({ t: +(s.a + t0 + OFFSET).toFixed(4), name: fx[0], gain: fx[1], kind: 'hud', scene: s.i }); }); }); } catch (e) { console.error(e); }
    return a.concat(b).sort((x, y) => x.t - y.t);
  };
});
