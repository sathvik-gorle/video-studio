"""Who writes what: one router for the shorts writers' passes, local by default, Claude only when asked.

Jobs and the model role they use:

    job        default (local)   --quality best   --writer claude (when the CLI is logged in)
    draft      fast              strong           claude strong
    rewrite    fast              strong           claude strong
    extract    fast              strong           claude fast
    topic      strong            strong           claude strong
    premise    fast              strong           claude strong
    judge      strong            strong           claude strong
    critique   strong            strong           claude strong
    verify     strong            strong           claude strong
    check      strong            strong           claude strong   (premise / central-claim check)

The gates (fact sheet, verifier, refusals, length, hooks) are identical on every path: only the model changes.
Claude is never logged in, configured or given keys here: `claude -p` either works already or we say so and fall back.
Selection: `studio auto … --writer claude|local` > prefs.json {"llm": {"writer": "claude"}} > local.
"""
import time

from . import llm as llmmod

LOCAL_ROLE = {"default": {"draft": "fast", "rewrite": "fast", "extract": "fast", "premise": "fast", "topic": "strong", "judge": "strong",
                          "critique": "strong", "verify": "strong", "check": "strong"},
              "best": {}}  # best: everything strong
CLAUDE_ROLE = {"extract": "fast"}


def writer_pref():
    p = (llmmod.load_prefs().get("llm") or {})
    return (p.get("writer") or "local").lower(), (p.get("quality") or "default").lower()


class Roles:
    def __init__(self, local, quality="default", writer="local", log=None, claude_backend=None):
        self.local = local
        self.quality = quality if quality in ("default", "best") else "default"
        self.log = log or (lambda *a: None)
        self.timings = {}
        self.claude = None
        self.writer = "local"
        self.requested_writer = (writer or "local").lower()   # what was asked for (story.py reads it), even if it fell back
        if local is not None and getattr(local, "name", "") == "ollama" and self.quality == "default" and not local.s.get("fast"):
            fast = local.pick(llmmod.FAST_PREF)
            if fast and fast != local.model("strong"):
                local.s["fast"] = fast
        if (writer or "local").lower() == "claude":
            b = claude_backend
            if b is None:
                s = llmmod.llm_settings()
                if not llmmod.claude_works(s):
                    self.log("writer: the claude CLI is not installed or not logged in (run `claude` once and sign in yourself); "
                             "using the local models instead")
                else:
                    b = llmmod.ClaudeCLIBackend(s, cache_dir=getattr(local, "cache_dir", None), log=self.log)
            if b is not None:
                self.claude, self.writer = b, "claude"

    def route(self, job):
        if self.claude is not None:
            return self.claude, CLAUDE_ROLE.get(job, "strong")
        if self.local is None:
            raise llmmod.LLMUnavailable("no model available for " + job)
        role = "strong" if self.quality == "best" else LOCAL_ROLE["default"].get(job, "strong")
        return self.local, role

    def model(self, job):
        b, role = self.route(job)
        return f"{b.name}:{b.model(role)}"

    def ask(self, job, system, user, schema, tag=None, **kw):
        b, role = self.route(job)
        t0 = time.time()
        try:
            return b.ask_json(system, user, schema, role=role, tag=tag or job, **kw)
        except llmmod.LLMUnavailable as e:
            if b is self.claude and self.local is not None:
                self.log(f"writer: claude became unavailable ({str(e)[:120]}); continuing with the local models")
                self.claude, self.writer = None, "local"
                b, role = self.route(job)
                return b.ask_json(system, user, schema, role=role, tag=tag or job, **kw)
            raise
        finally:
            self.timings[job] = round(self.timings.get(job, 0) + time.time() - t0, 1)

    def describe(self):
        jobs = ["draft", "judge", "verify"]
        return f"writer={self.writer} quality={self.quality} " + " ".join(f"{j}={self.model(j)}" for j in jobs)
