import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "route.py"
H, S, O = "claude-haiku-5-5", "claude-sonnet-5-6", "claude-opus-5-6"

class Route(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
    def raw(self, data, tmp=None):
        p = subprocess.run([sys.executable, str(SCRIPT)], input=data, text=True, capture_output=True,
                           env={**os.environ, "TMPDIR": tmp or self.tmp.name})
        self.assertEqual(p.returncode, 0); return p.stdout
    def held(self, tool="start_thread", session="s", **args):
        out = self.raw(json.dumps({"session_id": session, "tool_name": "mcp__hearthbot__" + tool, "tool_input": args}))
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
        a = dict(model=O, effort="high", instructions="Fix the typo in the README")
        self.assertIn("light work", self.held(**a)); self.assertIsNone(self.held(**a))
    def test_real_work_on_opus_not_questioned(self):
        self.assertIsNone(self.held(model=O, effort="high", instructions="Debug the solver and summarise what you find"))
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
if __name__ == "__main__": unittest.main()
