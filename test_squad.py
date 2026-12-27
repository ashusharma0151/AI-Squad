"""Run python -m unittest -v. No real keys, networks or downloads are used."""

import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import debate
import main
import providers
from providers import Router, ProviderError, Unavailable, Blocked


def google(text):
    return {"candidates": [{"content": {"parts": [
        {"text": "private", "thought": True}, {"text": text}]}}]}


def groq(text):
    return {"choices": [{"message": {"content": text}}]}


class Tests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "sessions"
        self.path = self.root / "one.json"
        self.log = []
        self.router = Router(report=self.log.append, cloud=True,
                             keys={"Gemini": "fake-key-1", "Groq": "fake-key-2"})
        self.router.models = {"Gemini": ["primary", "secondary"], "Groq": ["challenger"]}
        self.router.local.chat = Mock(return_value="Local reply")
        mock = patch("providers.post", side_effect=AssertionError("Unexpected cloud call"))
        self.api = mock.start()
        self.addCleanup(mock.stop)

    def test_offline_with_keys(self):
        self.router.cloud = False
        self.assertEqual(self.router.answer("Gemini", "sys", "q")["provider"], "Ollama")
        self.api.assert_not_called()

    def test_missing_keys(self):
        self.router.keys.clear()
        self.assertEqual(self.router.answer("Groq", "sys", "q")["provider"], "Ollama")
        self.api.assert_not_called()

    def test_five_turn_debate_shares_replies(self):
        self.api.side_effect = [google("proposal"), groq("objection"), google("revision"),
                                groq("final critique"), google("verdict")]
        d = debate.create("Topic", 2, True)
        debate.run(d, self.path, self.router, self.log.append, self.log.append)
        self.assertEqual([a["provider"] for a in d["answers"]],
                         ["Gemini", "Groq", "Gemini", "Groq", "Gemini"])
        self.assertIn("proposal", self.api.call_args_list[1].args[-1]["messages"][-1]["content"])
        self.assertIn("final critique", self.api.call_args.args[-1]["contents"][0]["parts"][0]["text"])
        data = self.path.read_text(encoding="utf-8")
        self.assertNotIn("private", data)
        self.assertNotIn("fake-key", data)
        self.assertEqual(debate.load(self.path), d)

    def test_switch_model_then_cooldown_then_recover(self):
        self.api.side_effect = [ProviderError(429, 90), google("A"), google("B"), google("C")]
        with patch("providers.time.monotonic", return_value=20) as now:
            for i in range(2):
                self.assertEqual(self.router.answer("Gemini", "s", "q")["model"], "secondary")
            now.return_value = 111
            self.assertEqual(self.router.answer("Gemini", "s", "q")["model"], "primary")

    def test_failed_key_skips_other_models_with_same_key(self):
        self.api.side_effect = [ProviderError(401), groq("yes"), groq("again")]
        for i in range(2):
            self.assertEqual(self.router.answer("Gemini", "s", "q")["provider"], "Groq")
        self.assertEqual(self.api.call_count, 3)
        self.assertNotIn("fake-key", str(self.log))

    def test_broken_cloud_responses(self):
        self.api.side_effect = [TimeoutError(), google(" "), {"choices": []}]
        self.assertEqual(self.router.answer("Gemini", "sys", "question")["text"], "Local reply")
        self.assertEqual(self.api.call_count, 3)
        self.router.local.chat.assert_called_once_with("sys", "question")

    def test_declined_prompt_stops(self):
        self.api.side_effect = [{"promptFeedback": {"blockReason": "SAFETY"}}]
        with self.assertRaises(Blocked):
            self.router.answer("Gemini", "s", "q")
        self.router.local.chat.assert_not_called()

    def test_resume_after_interruption(self):
        self.router.cloud = False
        self.router.local.chat.side_effect = ["Opening", TimeoutError(), "Challenge", "Verdict"]
        first = debate.create("question", 1, False)
        with self.assertRaises(Unavailable):
            debate.run(first, self.path, self.router, self.log.append, self.log.append)
        restored = debate.load(self.path)
        self.assertEqual(len(restored["answers"]), 1)
        debate.run(restored, self.path, self.router, self.log.append, self.log.append)
        self.assertEqual([a["text"] for a in restored["answers"]], ["Opening", "Challenge", "Verdict"])
        self.assertEqual(self.router.local.chat.call_count, 4)
        debate.run(restored, self.path, self.router, self.log.append, self.log.append)
        self.assertEqual(self.router.local.chat.call_count, 4)

    def test_cli_keeps_private_history_local(self):
        self.api.side_effect = [google("online response")]
        args = SimpleNamespace(rounds=0, spicy=False, cloud=False, topic=None, resume=False)
        inputs = ["my local question", "follow-up", "/cloud", "online question", "/exit"]
        with patch("builtins.input", side_effect=inputs), redirect_stdout(io.StringIO()):
            self.assertEqual(main.converse(args, self.router, self.root), 0)
        self.assertIn("my local question", self.router.local.chat.call_args.args[1])
        self.assertNotIn("local question", json.dumps(self.api.call_args.args))
        self.assertNotIn("follow-up", json.dumps(self.api.call_args.args))
        self.assertEqual(len(main.history(self.root / "local")), 2)
        self.assertEqual(len(main.history(self.root / "cloud")), 1)

    def test_bad_transcript(self):
        self.root.mkdir()
        self.path.write_text('{"answers": []}', encoding="utf-8")
        with self.assertRaises(ValueError):
            debate.load(self.path)

    def test_groq_host_and_key(self):
        self.api.side_effect = [groq("reply")]
        self.assertEqual(providers.groq("qwen/qwen3.8-27b", "token", "s", "q"), "reply")
        host, path, headers, body = self.api.call_args.args
        self.assertEqual(host, "api.groq.com")
        self.assertEqual(headers["Authorization"], "Bearer token")
        self.assertNotIn("token", path)
        self.assertEqual(body["reasoning_effort"], "none")


if __name__ == "__main__":
    unittest.main()
