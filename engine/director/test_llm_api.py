"""The "Claude (API key)" director backend (`--llm api`): llm.AnthropicAPIBackend over claude_writer's key lookup, ledger
and token cap. Every test uses a mocked Anthropic client or a mocked key lookup: nothing reaches the real API.

    cd engine && python -m unittest director.test_llm_api
"""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from director import claude_writer as CW  # noqa: E402
from director import llm  # noqa: E402

FAKE_KEY = "sk-ant-api03-" + "TESTONLY" * 6           # an invented test value: never a real key, never sent anywhere
SCHEMA = {"type": "object", "properties": {"title": {"type": "string", "minLength": 3}, "n": {"type": "integer"}},
          "required": ["title", "n"]}


def usage(i=1000, o=500):
    return SimpleNamespace(input_tokens=i, output_tokens=o, cache_creation_input_tokens=0, cache_read_input_tokens=0)


def reply(obj, u=None, stop="end_turn"):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=json.dumps(obj))], usage=u or usage(), stop_reason=stop,
                           model="claude-opus-5-5")


class FakeClient:
    """Stands in for anthropic.Anthropic: answers from a queue (or raises)."""

    def __init__(self, answers=(), raise_=None):
        self.answers, self.raise_, self.requests = list(answers), raise_, []
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **kw):
        self.requests.append(kw)
        if self.raise_ is not None:
            raise self.raise_
        a = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        return a if isinstance(a, SimpleNamespace) else reply(a)


def api_error(cls, code, msg="boom"):
    try:
        import httpx2 as httpx
    except ImportError:
        import httpx
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    return cls(msg, response=httpx.Response(code, request=req), body=None)


class FakeLocal:
    name = "ollama"

    def __init__(self):
        self.calls, self.cache_dir = [], None

    def model(self, role):
        return "qwen3:14b"

    def ask_json(self, system, user, schema, role="strong", **kw):
        self.calls.append(role)
        return {"title": "local answer", "n": 1}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = CW.Ledger(Path(self.tmp.name) / "writer_usage.json")
        self.logs, self.notices, self.local = [], [], FakeLocal()

    def tearDown(self):
        self.tmp.cleanup()

    def backend(self, client, budget=40.0, cap=400_000, fallback=True, settings=None):
        w = CW.ClaudeWriter(client=client, log=self.logs.append, ledger=self.ledger, prefs={}, budget_usd=budget, run_token_cap=cap)
        s = dict(llm.llm_settings(), **(settings or {}))
        return llm.AnthropicAPIBackend(s, writer=w, fallback=(lambda: self.local) if fallback else None,
                                       notice=self.notices.append, log=self.logs.append)


class Success(Base):
    def test_strong_and_fast_models_and_ledger(self):
        client = FakeClient([{"title": "Hello", "n": 2}])
        b = self.backend(client, settings={"api_strong": None, "api_fast": None})
        self.assertTrue(b.available())
        self.assertEqual(b.ask_json("sys", "user", SCHEMA, role="strong"), {"title": "Hello", "n": 2})
        b.ask_json("sys", "user 2", SCHEMA, role="fast")
        r0, r1 = client.requests
        self.assertEqual((r0["model"], r1["model"]), ("claude-opus-5-5", "claude-haiku-5-5"))
        self.assertEqual(r0["output_config"]["format"]["type"], "json_schema")
        self.assertFalse(r0["output_config"]["format"]["schema"]["additionalProperties"])
        self.assertNotIn("minLength", json.dumps(r0["output_config"]["format"]["schema"]))     # strict_schema from claude_writer
        self.assertEqual(r0["system"][0]["cache_control"], {"type": "ephemeral"})
        self.assertEqual((r0["output_config"]["effort"], r1["output_config"]["effort"]), ("medium", "low"))
        self.assertNotIn("temperature", r0)
        self.assertGreater(self.ledger.spent(), 0)                                             # same monthly ledger
        self.assertEqual(self.ledger.load()["months"][self.ledger.month()]["calls"], 2)
        self.assertEqual(self.notices, [])

    def test_prefs_override_models(self):
        client = FakeClient([{"title": "Hello", "n": 2}])
        b = self.backend(client, settings={"api_strong": "claude-sonnet-5-5", "api_fast": "claude-sonnet-5-5"})
        b.ask_json("sys", "u", SCHEMA, role="fast")
        self.assertEqual(client.requests[0]["model"], "claude-sonnet-5-5")

    def test_schema_repair(self):
        client = FakeClient([{"title": "Hi", "n": 2}, {"title": "Hello there", "n": 2}])   # first one fails minLength
        b = self.backend(client)
        self.assertEqual(b.ask_json("sys", "user", SCHEMA), {"title": "Hello there", "n": 2})
        self.assertEqual(len(client.requests), 2)
        self.assertIn("too short", client.requests[1]["messages"][0]["content"])
        self.assertEqual(b.stats["retries"], 1)

    def test_array_root_schema_is_wrapped(self):
        sch = {"type": "array", "items": {"type": "string"}, "minItems": 2}
        client = FakeClient([{"value": ["a", "b"]}])
        b = self.backend(client)
        self.assertEqual(b.ask_json("sys", "u", sch), ["a", "b"])
        self.assertEqual(client.requests[0]["output_config"]["format"]["schema"]["type"], "object")


class Fallback(Base):
    def test_budget_exhausted_mid_run(self):
        client = FakeClient([reply({"title": "Hello", "n": 2}, u=usage(i=1_000_000, o=100_000))])     # $6 in one call
        b = self.backend(client, budget=5.0)
        self.assertEqual(b.ask_json("s", "u", SCHEMA)["title"], "Hello")
        self.assertEqual(b.ask_json("s", "u2", SCHEMA)["title"], "local answer")
        self.assertEqual(b.ask_json("s", "u3", SCHEMA)["title"], "local answer")
        self.assertEqual(len(client.requests), 1)
        self.assertEqual(len(self.notices), 1, self.notices)
        self.assertTrue(self.notices[0].startswith("Claude API unavailable (monthly writer budget reached"), self.notices)
        self.assertTrue(self.notices[0].endswith("), using local model"))
        self.assertEqual(b.model("strong"), "qwen3:14b")

    def test_token_cap(self):
        client = FakeClient([{"title": "Hello", "n": 2}])
        b = self.backend(client, cap=1000)
        b.ask_json("s", "u", SCHEMA)                            # 1500 tokens: over the cap afterwards
        self.assertEqual(b.ask_json("s", "u2", SCHEMA)["title"], "local answer")
        self.assertIn("token cap", self.notices[0])

    def test_bad_key_401(self):
        import anthropic
        client = FakeClient(raise_=api_error(anthropic.AuthenticationError, 401))
        b = self.backend(client)
        self.assertEqual(b.ask_json("s", "u", SCHEMA)["title"], "local answer")
        self.assertEqual(self.notices, ["Claude API unavailable (API key rejected (401)), using local model"])
        b.ask_json("s", "u2", SCHEMA)
        self.assertEqual(len(client.requests), 1)               # not tried again this run

    def test_403_without_fallback_raises(self):
        import anthropic
        b = self.backend(FakeClient(raise_=api_error(anthropic.PermissionDeniedError, 403)), fallback=False)
        with self.assertRaises(llm.LLMUnavailable) as cm:
            b.ask_json("s", "u", SCHEMA)
        self.assertIn("403", str(cm.exception))
        self.assertIsNone(cm.exception.__context__)

    def test_selection_without_key_prints_one_line_and_uses_local(self):
        out = io.StringIO()
        with mock.patch.object(CW, "find_key", return_value=(None, None, CW.NO_KEY_HINT)), \
                mock.patch.object(llm.OllamaBackend, "available", return_value=True), \
                mock.patch.object(llm.OllamaBackend, "installed", return_value=["qwen3:14b"]), redirect_stdout(out):
            b = llm.get_backend("api")
        self.assertIsInstance(b, llm.OllamaBackend)
        lines = out.getvalue().strip().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("Claude API unavailable (no API key") and lines[0].endswith("using local model"), lines)

    def test_selection_budget_exhausted(self):
        self.ledger.add("claude-opus-5-5", usage(i=2_000_000, o=0))                      # $8 this month
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": FAKE_KEY}), mock.patch.object(CW, "USAGE_FILE", self.ledger.path), \
                mock.patch.object(CW, "load_prefs", return_value={"writer": {"monthly_budget_usd": 5}}), \
                mock.patch.object(llm.OllamaBackend, "available", return_value=True), \
                mock.patch.object(llm.OllamaBackend, "installed", return_value=["qwen3:14b"]), redirect_stdout(out):
            b = llm.get_backend("claude-api")
        self.assertIsInstance(b, llm.OllamaBackend)
        self.assertIn("Claude API unavailable (monthly writer budget reached: $8.00 of $5.00", out.getvalue())
        self.assertNotIn(FAKE_KEY, out.getvalue())

    def test_selection_with_key_returns_api_backend(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": FAKE_KEY}), mock.patch.object(CW, "USAGE_FILE", self.ledger.path), \
                mock.patch.object(CW, "load_prefs", return_value={}):
            b = llm.get_backend("api")
        self.assertIsInstance(b, llm.AnthropicAPIBackend)
        self.assertNotIn(FAKE_KEY, b.describe() + repr(b.writer))

    def test_auto_never_picks_api(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": FAKE_KEY, "STUDIO_LLM": ""}), \
                mock.patch.object(llm, "claude_works", return_value=False), \
                mock.patch.object(llm.AnthropicAPIBackend, "__init__", side_effect=AssertionError("api must not be built")), \
                mock.patch.object(llm.OllamaBackend, "available", return_value=True), \
                mock.patch.object(llm.OllamaBackend, "installed", return_value=["qwen3:14b"]):
            self.assertIsInstance(llm.get_backend("auto"), llm.OllamaBackend)


class Secrets(Base):
    def test_key_never_in_logs_or_errors(self):
        import anthropic
        leaky = api_error(anthropic.BadRequestError, 400, f"invalid x-api-key {FAKE_KEY}")
        b = self.backend(FakeClient(raise_=leaky), fallback=False)
        with self.assertRaises(llm.LLMUnavailable) as cm:
            b.ask_json("s", "u", SCHEMA)
        self.assertNotIn(FAKE_KEY, str(cm.exception))
        self.assertIn("400", str(cm.exception))
        b2 = self.backend(FakeClient(raise_=RuntimeError(f"weird failure with {FAKE_KEY}")))
        b2.ask_json("s", "u", SCHEMA)
        everything = " ".join(map(str, self.logs + self.notices)) + (self.ledger.path.read_text() if self.ledger.path.exists() else "")
        self.assertNotIn(FAKE_KEY, everything)
        self.assertEqual(len(self.notices), 1)
        self.assertIn("sk-ant-[redacted]", self.notices[0])


if __name__ == "__main__":
    unittest.main()
