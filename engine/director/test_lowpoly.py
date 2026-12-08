"""Low-poly shorts director checks (no LLM, no render): motion guarantee, model-junk tolerance, music fallback.

    cd engine && ../.venv/bin/python -m director.test_lowpoly
"""
import json

from director import stage3d as S3
from director.lowpoly import pick_cast_voices, pick_music, voice_hints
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
    places_and_names()
    voices_fit_the_cast()
    money_overlay()
    scripted_worlds()


def places_and_names():
    """Place names resolve by the runtime's own rules (exact, alias, contained name), never by a guess; role names stay."""
    v = S3.Vocab()
    town = S3.map_set("town", v)
    for want, got in [("market", "market"), ("market stall", "market"), ("bakery", "Bakery"), ("hat shop", "Hat Shop"), ("bus stop", "bus stop"),
                      ("town hall", "town hall"), ("moon base", None)]:
        assert (S3.resolve_place(town, want, v) or "").lower() == (got or "").lower(), (want, S3.resolve_place(town, want, v))
    rt = (S3.ENGINE / "runtime" / "src" / "46c-scene3d-sets.js").read_text()
    for name in S3.TOWN_ALIASES:   # the town table mirrors the runtime's town places
        assert f"'{name}'" in rt or f'"{name}"' in rt, f"town place {name} not in the runtime"
    for kind, want, got in [("boardroom", "head of the table", "head of the table"), ("coffee_chat", "coffee chat", "coffee chat"),
                            ("gym", "gym floor", "gym floor"), ("campus", "quad", "quad"), ("office", "desk", "desks"), ("office", "the moon", None)]:
        assert S3.resolve_place(S3.map_set(kind, v), want, v) == got, (kind, want, S3.resolve_place(S3.map_set(kind, v), want, v))
    script = {"title": "t", "cast": [{"name": "Theo", "preset": "friend", "role": "hero"}, {"name": "Mayor", "preset": "mayor"}, {"name": "Baker", "preset": "shopkeeper"}],
              "scenes": [{"lines": [{"who": "Mayor", "say": "The council has voted."}, {"who": "Baker", "say": "Then where is your hat?"}]}]}
    for scripted in (False, True):
        sc = json.loads(json.dumps(script))
        if scripted:
            sc["scripted"] = True
            sc["scenes"][0].update({"set": "town", "on": ["Theo", "Mayor", "Baker"], "at": {"Theo": "plaza", "Mayor": "town hall", "Baker": "Bakery"},
                                    "shots": [{"type": "medium", "subject": "Mayor"}], "actions": [{"who": "Mayor", "do": "point", "to": "Theo"}]})
        scenes, ci, rep = S3.stage(sc, get_lowpoly("town-rule-story"), v, None, 1.1, log=lambda *a: None)
        assert ci["names"] == ["Theo", "Mayor", "Baker"], (scripted, ci["names"])
        assert {l.get("who") for s in scenes for l in s["lines"]} == {"Mayor", "Baker"}, scripted
    # scripted: exactly the script's one shot and one action, people at their places, unknown targets dropped
    vis = scenes[0]["visual"]
    assert len(vis["shots"]) == 1 and vis["shots"][0]["exact"] and vis["actions"] == [{"who": "Mayor", "do": "point", "to": "Theo"}], vis
    assert {c["name"]: str(c.get("at")).lower() for c in vis["cast"]} == {"Theo": "plaza", "Mayor": "town hall", "Baker": "bakery"}, vis["cast"]
    print("ok places and names")


def voices_fit_the_cast():
    """Character voices come from the cast fields (kind / role / voice hint / name) against the presets' metadata, all distinct."""
    from voice import presets as VP
    assert voice_hints({"name": "Ruth", "kind": "elder"})["sex"] == "f" and voice_hints({"name": "Ruth", "kind": "elder"})["age"] == "elder"
    assert voice_hints({"name": "Sam", "kind": "dad"})["sex"] == "m" and voice_hints({"name": "Pat", "voice": "an old woman"})["sex"] == "f"
    got = pick_cast_voices("ps2-hustle-parody", [{"name": "Brick", "kind": "hustler", "role": "hero"}, {"name": "Kevin", "kind": "intern"}, {"name": "Dana", "kind": "investor"}],
                           "cutscene-monologue")
    assert got == {"Brick": "finance-bro", "Kevin": "ps2-intern", "Dana": "ps2-boss"}, got
    got = pick_cast_voices("town-rule-story", [{"name": "Theo", "kind": "friend", "role": "hero"}, {"name": "Mayor", "kind": "mayor"}, {"name": "Ruth", "kind": "elder"},
                                               {"name": "Gwen", "kind": "shopkeeper", "voice": "a young woman"}], "town-narrator")
    assert VP.PRESETS[got["Ruth"]]["sex"] == "f" and VP.PRESETS[got["Gwen"]]["sex"] == "f", got
    assert got["Mayor"] == "ps2-boss", got
    vs = list(got.values()) + ["town-narrator"]
    assert all(not VP.too_close(a, b) for i, a in enumerate(vs) for b in vs[i + 1:]), got
    print("ok voices:", got)


def money_overlay():
    v = S3.Vocab()
    _, h = S3.hud_element("money", "NET WORTH: $0.25", v, state={})
    assert h["to"] == 0.25 and h["prefix"] == "NET WORTH: $", h
    _, h = S3.hud_element("money", "TOTAL PORTFOLIO VALUE: $2,000,000", v, state={})
    assert h["to"] == 2000000 and len(h["prefix"]) <= 12, h
    print("ok money overlay")



def scripted_worlds():
    """Scripted staging: a world prop appears only in its own set (never carried into the next set); a pile is a neat stack
    with the script's count; everyone's group photo is one action with the banner text; a set place is not a prop."""
    v = S3.Vocab()
    sc = lambda st, who, say, acts, props=(), at=None, sees="": {"set": st, "lines": [{"who": who, "say": say}], "on": [a["who"] for a in acts],
                                                                "at": at or {}, "actions": acts, "shots": [{"type": "medium", "subject": acts[0]["who"]}],
                                                                "props": list(props), "sees": sees}
    script = {"scripted": True, "title": "t", "cast": [{"name": "Ann", "preset": "analyst", "role": "hero"}, {"name": "Bo", "preset": "student"}],
              "scenes": [sc("office", "Ann", "Here are my notes.", [{"who": "Ann", "do": "pile", "item": None}],
                            [{"name": "pile of paper", "mode": "pile", "value": "paper"}, {"name": "whiteboard", "mode": "world", "value": "whiteboard"}],
                            at={"Ann": "desks"}),
                         sc("office", "Ann", "All 120 of them.", [{"who": "Ann", "do": "nod"}], [{"name": "pile of paper", "mode": "pile", "value": "paper"}]),
                         sc("campus", None, "The club.", [{"who": "Ann", "do": "group_photo"}, {"who": "Bo", "do": "group_photo"}],
                            [{"name": "banner", "mode": "world", "value": "banner"}], at={"Ann": "quad", "Bo": "quad"}, sees="posed under a QUAD CLUB banner"),
                         sc("campus", "Bo", "Cheese.", [{"who": "Bo", "do": "wave", "to": "camera"}], [{"name": "poster", "mode": "world", "value": "poster"}])]}
    scenes, ci, rep = S3.stage(script, get_lowpoly("mockumentary-cutscene"), v, None, 1.1, log=lambda *a: None)
    vis = [s["visual"] for s in scenes]
    assert not vis[0].get("props"), vis[0].get("props")                       # the whiteboard is a place of the office set
    piles = [a for a in vis[0]["actions"] + vis[1]["actions"] if a["do"] == "pile"]
    assert piles[0]["stack"] is True and piles[0]["count"] == 40 and piles[1]["count"] == 120, piles
    photo = [a for a in vis[2]["actions"] if a["do"] == "group_photo"]
    assert len(photo) == 1 and photo[0]["who"] == ["Ann", "Bo"] and photo[0]["banner"] == "QUAD CLUB", photo
    assert [p["kind"] for p in vis[2].get("props") or []] == ["poster"] and not vis[3].get("props") and not vis[1].get("props"), [x.get("props") for x in vis]
    assert {c["name"]: c.get("at") for c in vis[2]["cast"]} == {"Ann": "quad", "Bo": "Ann"}, vis[2]["cast"]   # the second at a place stands with the first
    assert all(len(x["shots"]) == 1 and x["shots"][0]["exact"] for x in vis)
    print("ok scripted worlds")


if __name__ == "__main__":
    main()
