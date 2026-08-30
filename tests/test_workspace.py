import tempfile
import unittest
from pathlib import Path

from workspace_tools import Workspace, WorkspaceError, build_tools


class WorkspacePathTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.workspace = Workspace(Path(self.temp.name) / "ws")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_rejects_parent_escape(self) -> None:
        with self.assertRaises(WorkspaceError):
            self.workspace.resolve("../secret.txt")

    def test_rejects_absolute_path(self) -> None:
        with self.assertRaises(WorkspaceError):
            self.workspace.resolve(str(Path(self.temp.name) / "outside.txt"))

    def test_write_and_read_round_trip(self) -> None:
        self.workspace.write_text("notes/hello.txt", "hi")
        self.assertEqual(self.workspace.read_text("notes/hello.txt"), "hi")
        self.assertIn("notes/hello.txt", self.workspace.snapshot())

    def test_run_python_stays_in_workspace(self) -> None:
        result = self.workspace.run_python(
            "from pathlib import Path; Path('out.txt').write_text('ok')"
        )
        self.assertIn("exit_code=0", result)
        self.assertTrue((self.workspace.root / "out.txt").exists())

    def test_tool_names(self) -> None:
        worker_tools, reviewer_tools = build_tools(self.workspace)
        self.assertEqual(
            [tool.name for tool in worker_tools],
            ["list_files", "read_file", "write_file", "run_python"],
        )
        self.assertEqual(
            [tool.name for tool in reviewer_tools],
            ["list_files", "read_file"],
        )


if __name__ == "__main__":
    unittest.main()
