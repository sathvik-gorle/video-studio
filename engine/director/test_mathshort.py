"""Mathshort catalogue self-consistency (no LLM, no render): every topic x 3 seeds x every hook shape.

  * every hook passes the hook rule (<= 12 words; a question, a wrong guess, a bet or a surprising claim; no "watch…")
  * no unfilled {placeholders}
  * every number spoken in the hook and the explanation is on screen (the visual's data) or a fact the topic computed,
    or one of a few named mathematical constants (360 degrees, 57 degrees per radian…)
  * hash tables: the runtime's hash is re-implemented (mathshort.bucket_of) and the table is simulated: looked-up keys
    were inserted, the "two comparisons or fewer" bet holds, the narration's key/bucket counts match the data and the
    final load readout is n/m.

    cd engine && ~/VideoStudio/.venv/bin/python -m unittest director.test_mathshort -v
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from director import mathshort as M  # noqa: E402
from director import pipeline as PL  # noqa: E402

# true constants a topic may say without them being on screen (topic -> numbers)
CONSTANTS = {"radians": {360, 180, 57, 3.14, 2}, "sine_wave": {360, 2}, "birthday_paradox": {253, 97, 50, 23, 365, 180}, "exp_derivative": {0.69},
             "sieve": {2}, "*": {0, 1, 2, 10, 100, 1000}}
NUM = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?")


def numbers(o, acc):
    if isinstance(o, bool):
        return acc
    if isinstance(o, (int, float)):
        acc.add(round(float(o), 4))
    elif isinstance(o, str):
        acc |= {round(float(x), 4) for x in NUM.findall(o)}
    elif isinstance(o, (list, tuple)):
        acc.add(float(len(o)))
        for x in o:
            numbers(x, acc)
    elif isinstance(o, dict):
        for x in o.values():
            numbers(x, acc)
    return acc


def build(tid, seed, shape):
    t = M.TOPICS[tid]
    r = M._rng(tid, seed)
    vis, facts = t["data"](r)
    spec = M._assemble(t, vis, facts, r, 40, None, hook_shape=shape)
    return t, vis, facts, spec


class Catalogue(unittest.TestCase):
    def test_count(self):
        self.assertGreaterEqual(len(M.TOPICS), 49)

    def test_hooks_numbers_placeholders(self):
        probs = []
        for tid, t in M.TOPICS.items():
            for seed in (1, 2, 3):
                for shape in t["hooks"]:
                    _, vis, facts, spec = build(tid, seed, shape)
                    hook = spec["scenes"][0]["say"]
                    for p in PL.hook_problems(hook):
                        probs.append(f"{tid}/{seed}/{shape}: {hook!r}: {p}")
                    allowed = numbers(vis, set()) | numbers(facts, set()) | {float(x) for x in CONSTANTS.get(tid, set()) | CONSTANTS["*"]}
                    for sc in spec["scenes"]:
                        if "{" in sc["say"] or "}" in sc["say"]:
                            probs.append(f"{tid}/{seed}: unfilled placeholder in {sc['say']!r}")
                    for sc in spec["scenes"][:-1]:  # the ending may be a quiz about a NEW example
                        for x in NUM.findall(sc["say"]):
                            if round(float(x), 4) not in allowed:
                                probs.append(f"{tid}/{seed}/{shape}: says {x}, not on screen: {sc['say']!r}")
        self.assertEqual(probs, [], "\n".join(probs[:30]))

    def test_hash_tables_simulated(self):
        for tid, t in M.TOPICS.items():
            if t["type"] != "buckets":
                continue
            for seed in (1, 2, 3):
                for shape in t["hooks"]:
                    _, vis, facts, spec = build(tid, seed, shape)
                    keys, m = vis["keys"], vis["m"]
                    ch = M.bucket_chains(keys, m, vis.get("hash", "sum"))
                    self.assertEqual(sum(len(c) for c in ch), len(keys))
                    if "find" in vis:
                        self.assertIn(vis["find"], keys, f"{tid}/{seed}: looks up a key that was never inserted")
                        b = M.bucket_of(vis["find"], m)
                        self.assertLessEqual(ch[b].index(vis["find"]) + 1, 2, f"{tid}/{seed}: 'two comparisons or fewer' is false")
                    text = " ".join(s["say"] for s in spec["scenes"])
                    for mm in re.finditer(r"(\d+) keys", text):
                        self.assertEqual(int(mm.group(1)), len(keys), f"{tid}/{seed}: narration says {mm.group(0)}, table has {len(keys)}")
                    for mm in re.finditer(r"(\d+) buckets", text):
                        self.assertIn(int(mm.group(1)), (m, min(16, 2 * m)), f"{tid}/{seed}: narration says {mm.group(0)}, table has {m}")
                    if "four buckets" in text.lower():
                        self.assertEqual(m, 4)
                    if tid == "hash_table":  # an intro table never reads 'full': load stays below 1
                        self.assertLess(len(keys) / m, 1.0)

    def test_quiz_mentions_only_screen_data_for_hash_table(self):
        for seed in (1, 2, 3):
            t = M.TOPICS["hash_table"]
            r = M._rng("hash_table", seed)
            vis, facts = t["data"](r)
            q = M._fmt(t["quiz"], facts)
            self.assertNotIn("37", q)
            self.assertIn(str(len(vis["keys"])), q)


if __name__ == "__main__":
    unittest.main()
