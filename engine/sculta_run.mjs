// Minimal Sculta runner for untrusted model source (ours; Sculta itself is GPL and is only *called*, never vendored).
// usage: node sculta_run.mjs <sculta-3d package dir> <out dir>   (Pipe source on stdin)
// Writes <out>/model.glb, <out>/poster.png and prints the evaluation observation as one JSON line.
// Boundary: the WASM is instantiated with an EMPTY import object (checked below) and no file loader or
// assets are attached to the session, so a script's load()/import has nothing to read. The script never
// chooses an output path. prebuild also runs this under node --permission and, on macOS, sandbox-exec.
import { readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const [pkg, outDir] = process.argv.slice(2);
const fail = (msg, code = 1) => { process.stdout.write(JSON.stringify({ ok: false, error: String(msg) }) + "\n"); process.exit(code); };
if (!pkg || !outDir) fail("usage: sculta_run.mjs <pkg> <out>", 2);

const chunks = [];
for await (const c of process.stdin) chunks.push(c);
const src = Buffer.concat(chunks).toString("utf-8");
if (src.length > 60000) fail("model source too long");

const wasm = await readFile(join(pkg, "wasm", "sculta.wasm"));
const mod = await WebAssembly.compile(wasm);
if (WebAssembly.Module.imports(mod).length) fail("refusing: Sculta WASM declares host imports");
// edge.mjs has no Node built-in imports; importing it (not index.mjs) means no default file loader is installed.
const { loadSculta } = await import(pathToFileURL(join(pkg, "lib", "edge.mjs")).href);
const engine = await loadSculta(mod, { fresh: true });
const s = engine.createSession();
try {
  const obs = s.eval(src, { dialect: "pipe", strict: true });
  if (!obs.ok) fail(obs.error || obs.text || "evaluation failed");
  await writeFile(join(outDir, "model.glb"), s.exportSceneBytes("glb"));
  try { await writeFile(join(outDir, "poster.png"), s.exportScenePngBytes(768, "iso")); } catch { /* poster is optional */ }
  process.stdout.write(JSON.stringify({ ok: true, parts: obs.parts, warnings: obs.warnings || [], text: obs.text }) + "\n");
} catch (e) {
  fail(e instanceof Error ? e.message : e);
} finally {
  s.free();
}
