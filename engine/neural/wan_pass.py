"""Neural restyle of one rendered shot with Wan2.2-TI2V-5B (FastMetal-5B-QAD, MLX) as a video-to-video pass.

Runs inside the FastVideo venv (~/VideoStudio/tools/fastvideo/.venv, FastVideo source on PYTHONPATH), never in the studio
venv: engine/neural/__init__.py starts it as a subprocess with a job JSON.

What it does (SDEdit on a video model, chunked with first-frame conditioning):
  - the shot's caption-free render is resized to the model grid (multiple of 32) and cut into chunks of 1+4k frames
    (<= 121); consecutive chunks share one frame;
  - each chunk is encoded with the Wan2.2 VAE (diffusers AutoencoderKLWan, safetensors), noised to the first sigma of
    the chosen schedule (strength) and denoised by the distilled DiT in 1-3 steps; the render keeps the layout, the
    motion and the mouth shapes (they survive at sigma <~ .7), the model repaints materials, light and faces;
  - chunk k+1's first latent frame is the re-encoded last output frame of chunk k, held clean with a per-token
    timestep of 0 (Wan2.2 TI2V conditioning), so chunks continue without a seam; the first chunk can be conditioned on
    a keyframe image the same way;
  - everything is seeded: same input + job -> same output.

Job JSON keys: video, out, prompt, width, height, steps (list of 1000-scale DMD step indices, e.g. [600, 400]),
seed, chunk (frames, 1+4k), keyframe (optional png), model (FastMetal dir), fps (output), stats (optional json path).
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np


def read_frames(path, w, h):
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def write_frames(path, frames, fps):
    h, w = frames.shape[1:3]
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
           "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(cmd, input=np.ascontiguousarray(frames).tobytes(), check=True)


def plan_chunks(n, chunk):
    """[(start, end_exclusive)] covering n frames, each 1+4k long (the last one may run past n: padded), sharing one frame."""
    out, s = [], 0
    while True:
        e = s + chunk
        out.append((s, e))
        if e >= n:
            return out
        s = e - 1


class VAE:
    def __init__(self, vae_dir, device):
        import torch
        from diffusers import AutoencoderKLWan
        self.torch = torch
        self.device = device
        self.vae = AutoencoderKLWan.from_pretrained(vae_dir, torch_dtype=torch.float32, local_files_only=True).to(device).eval()
        self.vae.enable_tiling()   # tiled encode / decode: the full-frame Wan2.2 VAE is the memory peak of this pass
        cfg = json.loads((Path(vae_dir) / "config.json").read_text())
        self.mean = torch.tensor(cfg["latents_mean"], dtype=torch.float32).view(1, -1, 1, 1, 1).to(device)
        self.std = torch.tensor(cfg["latents_std"], dtype=torch.float32).view(1, -1, 1, 1, 1).to(device)

    def encode(self, frames):   # uint8 [T,H,W,3] -> normalised latents np [1,C,t,h,w]
        t = self.torch
        x = t.from_numpy(np.ascontiguousarray(frames)).to(self.device).float().div(127.5).sub(1.0)
        x = x.permute(3, 0, 1, 2).unsqueeze(0)
        with t.no_grad():
            z = self.vae.encode(x).latent_dist.mode()
        z = (z - self.mean) / self.std
        out = z.float().cpu().numpy()
        if self.device == "mps":
            t.mps.empty_cache()
        return out

    def decode(self, lat):      # normalised latents np -> uint8 [T,H,W,3]
        t = self.torch
        z = t.from_numpy(lat.astype(np.float32)).to(self.device) * self.std + self.mean
        with t.no_grad():
            v = self.vae.decode(z, return_dict=False)[0]
        v = ((v[0].permute(1, 2, 3, 0).clamp(-1, 1) + 1) * 127.5).round().byte().cpu().numpy()
        if self.device == "mps":
            t.mps.empty_cache()
        return v


def main(job_path):
    job = json.loads(Path(job_path).read_text())
    t_all = time.perf_counter()
    import mlx.core as mx
    import torch
    sys.path.insert(0, str(Path(job["fastvideo_src"])))
    from examples.inference.basic.mlx_wan_prompt_to_video import encode_prompt_subprocess, make_rotary_embeddings
    from fastvideo.mlx_runtime.prompt_cache import load_prompt_cache, save_prompt_cache, text_encoder_fingerprint
    from fastvideo.mlx_runtime.sampling import add_noise, pred_noise_to_pred_video
    from fastvideo.mlx_runtime.wan22 import mlx_wan22_dit_from_mlx_checkpoint
    from fastvideo.mlx_runtime.wan22_sample import build_wan22_dmd_schedule

    model = Path(job["model"])
    W, H = int(job["width"]), int(job["height"])
    chunk = int(job.get("chunk", 121))
    assert W % 32 == 0 and H % 32 == 0 and (chunk - 1) % 4 == 0
    steps = [int(s) for s in job.get("steps", [600, 400])]
    seed = int(job.get("seed", 7))
    stats = {"steps": steps, "size": [W, H]}

    frames = read_frames(job["video"], W, H)
    n = len(frames)
    stats["frames"] = n

    # prompt embeddings (cached by content in the job's cache dir)
    t0 = time.perf_counter()
    fp = {"prompt": job["prompt"], "text_encoder": text_encoder_fingerprint(model), "max_sequence_length": 512, "dtype": "fp16"}
    cache = Path(job.get("cache", Path(job["out"]).parent)) / ("embeds-" + str(abs(hash(job["prompt"])) % 10**12) + ".npy")
    emb = load_prompt_cache(cache, fp)
    if emb is None:
        # in a child process: the 11 GB text encoder is gone before the DiT and the VAE load (one stage in memory at a time)
        emb = encode_prompt_subprocess(model_root=model, prompt=job["prompt"], max_sequence_length=512, device_arg="mps", dtype_arg="fp16").cpu().numpy()
        save_prompt_cache(cache, emb, fp)
    ehs = mx.array(emb).astype(mx.float16)
    stats["prompt_s"] = round(time.perf_counter() - t0, 1)

    t0 = time.perf_counter()
    dit = mlx_wan22_dit_from_mlx_checkpoint(model)
    config = json.loads((model / "mlx_dit.json").read_text())["config"]
    vae = VAE(model / "vae", "mps")
    stats["load_s"] = round(time.perf_counter() - t0, 1)
    schedule, tsteps = build_wan22_dmd_schedule(steps, flow_shift=float(job.get("flow_shift", 5.0)), warp_denoising_step=True)
    sig0 = schedule.sigma_for(tsteps[0])
    stats["sigmas"] = [round(schedule.sigma_for(t), 3) for t in tsteps]

    out = np.zeros_like(frames)
    cond = None
    if job.get("keyframe"):
        from PIL import Image
        kf = np.asarray(Image.open(job["keyframe"]).convert("RGB").resize((W, H), Image.LANCZOS))
        cond = vae.encode(kf[None])[:, :, :1]
    rng = np.random.default_rng(seed)
    t_dit = t_vae = 0.0
    mx.reset_peak_memory()
    for ci, (s, e) in enumerate(plan_chunks(n, chunk)):
        seg = frames[s:min(e, n)]
        pad = e - s - len(seg)
        if pad:
            seg = np.concatenate([seg, np.repeat(seg[-1:], pad, 0)])
        t0 = time.perf_counter()
        z = vae.encode(seg)
        t_vae += time.perf_counter() - t0
        _, C, T, h, w = z.shape
        pt, ph, pw = dit.patch_size
        per_frame = (h // ph) * (w // pw)
        tokens = T * per_frame
        freqs = make_rotary_embeddings(config, latent_frames=T, latent_height=h, latent_width=w)
        noise = rng.standard_normal(z.shape).astype(np.float32)
        x = mx.array(add_noise(z, noise, sig0))
        c = mx.array(cond) if cond is not None else None
        t0 = time.perf_counter()
        for i, tt in enumerate(tsteps):
            if c is not None:
                x = mx.concatenate([c, x[:, :, 1:]], axis=2)
            ts = np.full((1, tokens), float(tt), np.float32)
            if c is not None:
                ts[:, :per_frame] = 0.0
            pred = dit(x.astype(mx.float16), ehs, mx.array(ts), freqs).astype(mx.float32)
            x0 = pred_noise_to_pred_video(pred, x, schedule.sigma_for(float(tt)))
            if i < len(tsteps) - 1:
                nz = mx.array(rng.standard_normal(z.shape).astype(np.float32))
                x = add_noise(x0, nz, schedule.sigma_for(float(tsteps[i + 1])))
            else:
                x = x0
            mx.eval(x)
        if c is not None:
            x = mx.concatenate([c, x[:, :, 1:]], axis=2)
        t_dit += time.perf_counter() - t0
        t0 = time.perf_counter()
        dec = vae.decode(np.array(x))
        t_vae += time.perf_counter() - t0
        k = min(e, n) - s
        out[s:s + k] = dec[:k]
        # the next chunk starts on this chunk's last real frame: hold it as the clean conditioning frame
        cond = vae.encode(dec[k - 1:k])[:, :, :1] if e < n else None
        print(f"[wan] chunk {ci + 1}: frames {s}-{s + k - 1} latent {C}x{T}x{h}x{w}", flush=True)
    stats.update(dit_s=round(t_dit, 1), vae_s=round(t_vae, 1), peak_mlx_gb=round(mx.get_peak_memory() / 1e9, 2),
                 total_s=round(time.perf_counter() - t_all, 1))
    write_frames(job["out"], out, job.get("fps", 30))
    if job.get("stats"):
        Path(job["stats"]).write_text(json.dumps(stats, indent=1))
    print("[wan] " + json.dumps(stats), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
