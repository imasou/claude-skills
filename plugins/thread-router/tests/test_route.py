import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "route.py"
H, S, O = "claude-haiku-5-5", "claude-sonnet-5-6", "claude-opus-5-6"

class Route(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
    def raw(self, data, tmp=None):
        p = subprocess.run([sys.executable, str(SCRIPT)], input=data, text=True, capture_output=True,
                           env={**os.environ, "TMPDIR": tmp or self.tmp.name, "HOME": self.tmp.name})
        self.assertEqual(p.returncode, 0); return p.stdout
    def held(self, tool="start_thread", session="s", main=None, **args):
        out = self.raw(json.dumps({"session_id": session, "tool_name": "mcp__hearthbot__" + tool, "tool_input": args, **({"model": main} if main else {})}))
        if not out: return None
        h = json.loads(out)["hookSpecificOutput"]; self.assertEqual(h["permissionDecision"], "deny")
        return h["permissionDecisionReason"]
    def test_missing_model_held_with_choices(self):
        r = self.held(instructions="x")
        for m in (H, S, O): self.assertIn(m, r)
    def test_missing_effort_held(self): self.assertIn("effort", self.held(model=S))
    def test_chosen_passes(self):
        self.assertIsNone(self.held(model=S, effort="medium", instructions="add a page"))
        self.assertIsNone(self.held(model=H, instructions="summarise the log"))
    def test_never_locks_out(self):
        self.assertEqual([bool(self.held()) for _ in range(4)], [True]*3 + [False])
    def test_good_call_resets_count(self):
        self.held(); self.held(); self.held(model=H)
        self.assertEqual([bool(self.held()) for _ in range(4)], [True]*3 + [False])
    def test_weak_questioned_once(self):
        a = dict(model=H, instructions="Find the race condition in the driver")
        self.assertIn("too hard", self.held(**a)); self.assertIsNone(self.held(**a))
    def test_strong_questioned_once(self):
        a = dict(model=O, effort="medium", instructions="Fix the typo in the README")
        self.assertIn("light work", self.held(**a)); self.assertIsNone(self.held(**a))
    def test_real_work_on_opus_not_questioned(self):
        self.assertIsNone(self.held(model=O, effort="medium", instructions="Debug the solver and summarise what you find"))
    def test_opus_above_medium_questioned_once(self):
        for tool, model in (("start_thread", O), ("Agent", "opus")):
            a = dict(tool=tool, model=model, effort="high", prompt="design the sync protocol")
            self.assertIn("would likely fail", self.held(**a)); self.assertIsNone(self.held(**a))
        self.assertIsNone(self.held(model=S, effort="high", prompt="add a page"))
    def test_price_check_questioned_once(self):
        a = dict(tool="Agent", model="sonnet", effort="medium", prompt="add a page", main="claude-sonnet-5-6")
        self.assertIn("costs as much", self.held(**a)); self.assertIsNone(self.held(**a))
        self.assertIn("costs as much", self.held(tool="Agent", model="opus", effort="medium", main="claude-sonnet-5-6"))
    def test_price_check_allows_cheaper_or_unknown(self):
        for main, model in (("claude-opus-5-6[1m]", "sonnet"), ("claude-haiku-5-5", "haiku"), ("other-model", "opus"), (None, "opus")):
            self.assertIsNone(self.held(tool="Agent", model=model, effort="medium", main=main), (main, model))
        self.assertIsNone(self.held(model=O, effort="medium", main="claude-sonnet-5-6"))
    def log(self):
        p = Path(self.tmp.name) / ".claude" / "thread-router" / "decisions.jsonl"
        return [json.loads(line) for line in p.read_text().splitlines()]
    def nested(self, **extra):
        out = self.raw(json.dumps({"session_id": "s", "tool_name": "Agent", "tool_input": {"model": "haiku"}, **extra}))
        return "cannot start another" in out
    def test_nested_subagent_always_blocked(self):
        self.assertTrue(all(self.nested(agent_id="a1") for _ in range(5)))
        self.assertFalse(self.nested(agent_type="my-reviewer"))
    def test_log_records_results_without_task_text(self):
        for _ in range(4): self.held(prompt="secret words")
        self.held(model=H, instructions="secret words"); self.nested(agent_id="a1")
        self.assertEqual([e["result"] for e in self.log()],
                         ["held: missing"] * 3 + ["let through: missing", "passed", "blocked: nested"])
        self.assertNotIn("secret", json.dumps(self.log()))
    def test_unwritable_log_changes_nothing(self):
        (Path(self.tmp.name) / ".claude").write_text("")
        self.assertTrue(self.held()); self.assertIsNone(self.held(model=H))
    def test_costly_questioned_once(self):
        a = dict(model="claude-fable-5-2", effort="high")
        self.assertTrue(self.held(**a)); self.assertIsNone(self.held(**a))
    def test_sessions_separate(self):
        for _ in range(4): self.held()
        self.assertTrue(self.held(session="other"))
    def test_computer_thread(self):
        self.assertTrue(self.held(tool="start_remote_control"))
        self.assertIsNone(self.held(tool="start_remote_control", model=S))
    def test_other_tool_ignored(self): self.assertIsNone(self.held(tool="post_message"))
    def test_faults_fail_open(self):
        self.assertEqual(self.raw("not json"), "")
        call = json.dumps({"tool_name": "mcp__hearthbot__start_thread", "tool_input": {}})
        blocker = Path(self.tmp.name) / "thread-router"; blocker.write_text("")
        self.assertEqual(self.raw(call), "")
    def test_subagent_without_model_held(self):
        r = self.held(tool="Agent", prompt="x")
        for m in ('"haiku"', '"sonnet"', '"opus"'): self.assertIn(m, r)
        self.assertIn('effort "medium"', r); self.assertIn("leave effort out", r)
    def test_subagent_with_model_and_effort_passes(self):
        self.assertIsNone(self.held(tool="Agent", model="sonnet", effort="medium", prompt="add a page"))
        self.assertIsNone(self.held(tool="Agent", model="haiku", prompt="list files"))
    def test_subagent_without_effort_asked_once(self):
        a = dict(tool="Agent", model="sonnet", prompt="add a page")
        self.assertIn("no effort level", self.held(**a)); self.assertIsNone(self.held(**a))
    def test_subagent_types_with_own_model_ignored(self):
        for t in ("fork", "web-fetch", "my-reviewer"): self.assertIsNone(self.held(tool="Agent", subagent_type=t))
        self.assertTrue(self.held(tool="Agent", subagent_type="Explore"))
    def test_parallel_subagents_each_held(self):
        self.assertTrue(all(self.held(tool="Agent", prompt=str(i)) for i in range(6)))
        self.assertEqual([bool(self.held(tool="Agent", prompt="0")) for _ in range(3)], [True, True, False])
    def test_subagent_default_model_respected(self):
        os.environ["CLAUDE_CODE_SUBAGENT_MODEL"] = "haiku"; self.addCleanup(os.environ.pop, "CLAUDE_CODE_SUBAGENT_MODEL")
        self.assertIsNone(self.held(tool="Agent", prompt="x"))
    def test_subagent_effort_switch(self):
        sys.path.insert(0, str(SCRIPT.parent)); self.addCleanup(sys.path.pop, 0)
        import route
        routes = json.loads((SCRIPT.parent.parent / "routes.json").read_text())
        routes["subagent_effort"] = False
        self.assertIsNone(route.check("Agent", {"model": "sonnet"}, routes))
        self.assertNotIn('effort "', route.check("Agent", {}, routes)[1])
    def transcript(self, *entries):
        p = Path(self.tmp.name) / "t.jsonl"; p.write_text("".join(json.dumps(e) + "\n" for e in entries)); return str(p)
    def on_message(self, path, **args):
        out = self.raw(json.dumps({"session_id": "s", "transcript_path": path, "tool_name": "mcp__hearthbot__start_thread",
                                   "tool_input": {"title": "Sort out the app", "model": H, **args}}))
        return "too hard" in out
    def wake(self, text, mid="cmsg_1", who="human"):
        return f'<wake reason="mention">\n<message trigger="true" from="{who}" author-id="u" id="{mid}" mention="true">{text}</message>\n</wake>'
    def test_reads_user_message(self):
        w = self.wake("there&#39;s a deadlock")
        for i, e in enumerate(({"type": "user", "message": {"content": w}}, {"type": "queue-operation", "content": w},
                               {"type": "user", "message": {"content": [{"type": "text", "text": w}]}},
                               {"type": "attachment", "attachment": {"prompt": w}})):
            self.assertTrue(self.on_message(self.transcript(e), message_id="cmsg_1", title=f"t{i}"), e["type"])
        self.assertTrue(self.on_message(self.transcript(e), context_message_ids=["cmsg_1"]))
    def test_ignores_other_text(self):
        for e in ({"type": "user", "message": {"content": [{"type": "tool_result", "content": self.wake("deadlock")}]}},
                  {"type": "user", "message": {"content": "pasted: " + self.wake("deadlock")}},
                  {"type": "user", "message": {"content": self.wake("deadlock", who="agent")}},
                  {"type": "user", "message": {"content": self.wake("deadlock", mid="cmsg_2") + " cmsg_1"}}):
            self.assertFalse(self.on_message(self.transcript(e), message_id="cmsg_1"), e)
    def test_unreadable_transcript(self):
        self.assertFalse(self.on_message("/nonexistent", message_id="cmsg_1"))
        self.assertFalse(self.on_message(self.transcript(["cmsg_1"]), message_id="cmsg_1"))
if __name__ == "__main__": unittest.main()
