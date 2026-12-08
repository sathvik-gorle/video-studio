"""Low-poly shorts director checks (no LLM, no render): motion guarantee, model-junk tolerance, music fallback.

    cd engine && ../.venv/bin/python -m director.test_lowpoly
"""
import json

from director import stage3d as S3
from director.lowpoly import pick_music
from director.presets import get_lowpoly, lowpoly_ids

JUNK = {
    "title": "Test",
    "cast": [{"name": "am_fenrir", "role": "hustler"}, {"name": "Gertie", "role": "grandma"}, {"name": "Gertie", "role": "x"}],
    "scenes": [
        {"set": "kitchen", "lines": [{"who": "hero", "say": "Mission start: sell forty cookies before noon."}],
         "actions": ["moonwalk", {"verb": "carry", "who": "hero"}, 7], "shot": "drone shot", "hud": {"kind": "mission", "text": "SELL 40"},
         "sfx": "kaboom", "html": "<script>alert(1)</script>", "allowScripts": True},
        {"lines": [{"who": "Gertie", "say": "Those are my cookies, dear."}, {"who": "Gertie", "say": "Those are my cookies, dear."},
                   {"who": "narrator", "say": "She was not consulted."}],   # a line pasted twice in a row
         "hud": {"kind": "dialogue", "text": "Gertie: Those are my cookies, dear."}},
        {"lines": [{"who": "hero", "say": "Valuation is up forty percent since breakfast, which is huge for a sale this size."}],
         "hud": {"kind": "money", "text": "$40", "value": 40}, "bogus_field": {"a": 1}},
        {"lines": [{"who": "hero", "say": "Mission start: sell forty cookies before noon."}]},  # a later callback (kept)
    ],
}


def main():
    vocab = S3.Vocab()
    voices = ["am_fenrir", "af_bella", "bm_daniel", "am_liam"]
    for pid in ["ps2-hustle-parody", "town-rule-story", "mockumentary-cutscene"]:
        scenes, castinfo, rep = S3.stage(json.loads(json.dumps(JUNK)), get_lowpoly(pid), vocab, voices, 1.05, log=lambda *a: None)
        blob = json.dumps(scenes)
        assert "<script" not in blob and "allowScripts" not in blob and "bogus_field" not in blob, pid
        assert "am_fenrir" not in json.dumps(castinfo.get("cast", [])), "voice id leaked as a character name"
        says = [l["say"] for s in scenes for l in s.get("lines", [])]
        assert says.count("Those are my cookies, dear.") == 1, "a line pasted twice in a row must be dropped"
        assert says.count("Mission start: sell forty cookies before noon.") == 2, "a deliberate callback line must be kept"
        assert rep["max_same_run"] <= 3 and rep["camera_moving_pct"] >= 80 and rep["max_scene_s"] <= 6.5, (pid, rep)
        assert rep["actions_per_s"] >= 0.6, (pid, rep)
        if get_lowpoly(pid).get("frame") and vocab.has_field("frame"):
            assert all(s["visual"].get("frame") for s in scenes), "4:3 frame must hold on every scene"
        huds = [h for s in scenes for h in (s["visual"].get("hud") or [])]
        for h in huds:
            if h.get("kind") == "dialogue":
                assert not h["text"].startswith("Gertie:") and h["who"] == "Gertie", h
        print(f"ok {pid}: {rep}")
    assert "ps2-cutscene-monologue" in lowpoly_ids() and get_lowpoly("ps2-cutscene-monologue")["id"] == "mockumentary-cutscene"
    assert pick_music({}, "none") == {"mood": "none"}
    assert pick_music({"mood": "no_such_mood", "fallback": ["also_not"]})["mood"] == "upbeat"
    print("ok music fallback:", pick_music(get_lowpoly("ps2-hustle-parody")["music"]))


if __name__ == "__main__":
    main()
