import json
import tempfile
import unittest
from pathlib import Path

from main import ReviewResult, RunRecord, run_review_loop, save_run
from workspace_tools import Workspace


class ScriptedAgentRunner:
    def __init__(self, outputs):
        self.outputs = iter(outputs)
        self.calls = []

    def __call__(self, agent, prompt):
        self.calls.append((getattr(agent, "name", agent), prompt))
        return next(self.outputs)


class ReviewLoopTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.workspace = Workspace(Path(self.temp.name))
        (self.workspace.root / "result.txt").write_text("42\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_passes_without_revision(self) -> None:
        runner = ScriptedAgentRunner(
            [
                "Wrote result.txt",
                ReviewResult(decision="PASS", reason="File exists.", suggested_fix=""),
            ]
        )
        worker = type("Agent", (), {"name": "Worker"})()
        reviewer = type("Agent", (), {"name": "Reviewer"})()

        record = run_review_loop(
            "Write the answer",
            worker,
            reviewer,
            self.workspace,
            run_agent=runner,
            on_status=lambda _m: None,
        )

        self.assertTrue(record.approved)
        self.assertEqual(record.revisions_used, 0)
        self.assertIn("result.txt", record.workspace_files[0])
        self.assertIn("result.txt", runner.calls[1][1])

    def test_stops_when_revision_limit_is_reached(self) -> None:
        fail = ReviewResult(
            decision="FAIL",
            reason="Chart is missing.",
            suggested_fix="Create chart.png.",
        )
        runner = ScriptedAgentRunner(
            ["Draft 1", fail, "Draft 2", fail, "Draft 3", fail]
        )
        worker = type("Agent", (), {"name": "Worker"})()
        reviewer = type("Agent", (), {"name": "Reviewer"})()

        record = run_review_loop(
            "Make a chart",
            worker,
            reviewer,
            self.workspace,
            run_agent=runner,
            on_status=lambda _m: None,
        )

        self.assertFalse(record.approved)
        self.assertEqual(record.revisions_used, 2)
        self.assertEqual(len(record.reviews), 3)


class OutputTests(unittest.TestCase):
    def test_saves_markdown_and_json(self) -> None:
        record = RunRecord(
            task="Analyze the csv",
            final_result="Created analysis_report.md",
            reviews=[{"decision": "PASS", "reason": "Looks good.", "suggested_fix": ""}],
            revisions_used=0,
            approved=True,
            tool_calls=["Worker:read_file"],
            workspace_files=["analysis_report.md (12 bytes)"],
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            markdown_path, json_path = save_run(record, Path(temp_dir))
            text = markdown_path.read_text(encoding="utf-8")
            self.assertIn("analysis_report.md", text)
            saved = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertTrue(saved["approved"])
            self.assertEqual(saved["tool_calls"], ["Worker:read_file"])


if __name__ == "__main__":
    unittest.main()
