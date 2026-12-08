"""Runner for ACE-Step 1.5 (MIT code + MIT weights, github.com/ACE-Step/ACE-Step-1.5, huggingface.co/ACE-Music/Ace-Step1.5),
executed with the ACE-Step venv's python by engine/music_library.py, never imported by the studio itself.

    <acestep venv python> music_acestep_run.py jobs.json

jobs.json: {"repo": <ACE-Step checkout>, "checkpoints": <dir with acestep-v15-turbo, vae, Qwen3-Embedding-0.6B>,
            "jobs": [{"caption", "bpm", "key", "duration", "seed", "out"}]}
Instrumental text-to-music with the turbo DiT only (no 5 Hz LM "thinking"), offline (HF_HUB_OFFLINE=1): it never downloads.
Memory: by default the PyTorch (MPS) DiT is used without the extra native-MLX copy ("mlx_dit": false) and cast to
bfloat16 ("half": true), and the MPS cache is emptied after every track; the caller runs this under memguard.
Prints one JSON line per job: {"out", "seconds", "ok", "error", "mps_mb"}.
"""
import json
import os
import sys
import time


def main(path):
    cfg = json.load(open(path))
    repo, ckpt = cfg["repo"], cfg["checkpoints"]
    os.environ["ACESTEP_CHECKPOINTS_DIR"] = ckpt
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    sys.path.insert(0, repo)
    from acestep.handler import AceStepHandler
    from acestep.llm_inference import LLMHandler
    from acestep.inference import GenerationParams, GenerationConfig, generate_music
    t0 = time.time()
    import torch
    half = bool(cfg.get("half", True)) and torch.backends.mps.is_available()

    class Handler(AceStepHandler):
        """Loads and runs the DiT in bfloat16 on MPS (upstream picks float32 there): half the memory, no fp32 copy."""
        @property
        def dtype(self):
            return self.__dict__.get("_dtype")

        @dtype.setter
        def dtype(self, v):
            self.__dict__["_dtype"] = torch.bfloat16 if (half and v == torch.float32) else v
    dit = Handler()
    msg, ok = dit.initialize_service(project_root=repo, config_path="acestep-v15-turbo", device="auto", offload_to_cpu=False,
                                     use_mlx_dit=bool(cfg.get("mlx_dit", False)))
    if not ok:
        print(json.dumps({"ok": False, "error": f"init: {msg}"}), flush=True)
        return 1
    mps = torch.backends.mps.is_available()

    def mps_mb():
        return round(torch.mps.driver_allocated_memory() / 1e6) if mps else None
    print(json.dumps({"init_seconds": round(time.time() - t0, 1), "mps_mb": mps_mb()}), flush=True)
    llm = LLMHandler()  # not initialised: thinking off
    for j in cfg["jobs"]:
        t1 = time.time()
        out_dir = os.path.dirname(j["out"])
        os.makedirs(out_dir, exist_ok=True)
        try:
            p = GenerationParams(task_type="text2music", caption=j["caption"], lyrics="[Instrumental]", instrumental=True,
                                 bpm=int(j["bpm"]) if j.get("bpm") else None, keyscale=j.get("key", ""), timesignature="4",
                                 duration=float(j["duration"]), inference_steps=int(j.get("steps", 8)), seed=int(j["seed"]),
                                 shift=float(j.get("shift", 3.0)), thinking=False, use_cot_metas=False, use_cot_caption=False,
                                 use_cot_language=False)
            c = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[int(j["seed"])], audio_format="wav")
            r = generate_music(dit, llm, p, c, save_dir=out_dir)
            if not r.success or not r.audios:
                raise RuntimeError(r.error or r.status_message)
            os.replace(r.audios[0]["path"], j["out"])
            print(json.dumps({"out": j["out"], "seconds": round(time.time() - t1, 1), "ok": True, "mps_mb": mps_mb()}), flush=True)
        except Exception as e:  # noqa: BLE001 - report and continue with the next job
            print(json.dumps({"out": j["out"], "seconds": round(time.time() - t1, 1), "ok": False, "error": str(e)[:400]}), flush=True)
        if mps:
            torch.mps.empty_cache()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
