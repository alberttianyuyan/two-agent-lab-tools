"""Desktop chat window. Work runs in WSL; this process is the UI only."""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path

import tkinter as tk
from tkinter import font as tkfont

ROOT = Path(__file__).resolve().parent
TASK_FILE = ROOT / "outputs" / "_ui_task.txt"
CREATE_NO_WINDOW = 0x08000000

BG = "#f4f1ea"
PANEL = "#fffdf8"
INK = "#1c2833"
MUTED = "#5d6d7e"
ACCENT = "#1f4e79"
YOU = "#1a5276"
LAB = "#1e6b4f"
LINE = "#d5d0c7"


def env_has_keys() -> bool:
    values: dict[str, str] = {}
    for path in (ROOT / ".env", ROOT.parent / "00two-agent-lab" / ".env"):
        if not path.is_file():
            continue
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values.setdefault(key.strip(), value.strip())
    deepseek = values.get("DEEPSEEK_API_KEY", "")
    openai = values.get("OPENAI_API_KEY", "")
    return bool(deepseek) and bool(openai) and "your_" not in deepseek and "your_" not in openai


def check_runtime() -> str:
    if os.name == "nt":
        try:
            completed = subprocess.run(
                ["wsl.exe", "-e", "true"],
                capture_output=True,
                text=True,
                timeout=20,
                creationflags=CREATE_NO_WINDOW,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RuntimeError(f"WSL is not available: {error}") from error
        if completed.returncode != 0:
            raise RuntimeError("WSL is not available. Install WSL, then try again.")
        if not (ROOT / ".venv-linux" / "pyvenv.cfg").exists():
            raise RuntimeError("Missing .venv-linux. Set up the WSL venv first (see README).")
    if not env_has_keys():
        raise RuntimeError("API keys missing. Copy .env.example to .env and add the keys.")
    return "Ready. Type a task, or run the CSV demo. Files stay in workspace/."


def newest_output_json(after_ts: float) -> Path | None:
    newest: Path | None = None
    newest_mtime = after_ts
    for path in (ROOT / "outputs").glob("*.json"):
        if path.name.startswith("_"):
            continue
        mtime = path.stat().st_mtime
        if mtime >= newest_mtime:
            newest = path
            newest_mtime = mtime
    return newest


def run_in_wsl(wsl_args: list[str], on_status) -> tuple[bool, str, list[str]]:
    started = time.time() - 1.0
    (ROOT / "outputs").mkdir(parents=True, exist_ok=True)
    command = ["wsl.exe", "--cd", str(ROOT), "bash", "lab", *wsl_args]
    flags = CREATE_NO_WINDOW if os.name == "nt" else 0
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=flags,
    )
    assert process.stdout is not None
    hiding = False
    for raw in process.stdout:
        line = raw.rstrip()
        if not line:
            continue
        if line.startswith("FINAL RESULT"):
            hiding = True
            continue
        if hiding:
            if line.startswith("Saved "):
                hiding = False
            continue
        if line.startswith("SDK Runner") or line.startswith("  "):
            continue
        if line.startswith("Workspace files:") or line.startswith("Saved "):
            continue
        on_status(line)
    code = process.wait()
    record_path = newest_output_json(started)
    if record_path and record_path.is_file():
        data = json.loads(record_path.read_text(encoding="utf-8"))
        approved = bool(data.get("approved"))
        result = str(data.get("final_result") or "").strip()
        files = [str(item) for item in data.get("workspace_files") or []]
        if result:
            return approved, result, files
    if code != 0:
        raise RuntimeError(f"WSL run failed (exit {code}). Check that ./lab works in WSL.")
    raise RuntimeError("The run finished without a saved result.")


class ChatApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Two Agent Lab")
        self.root.geometry("760x620")
        self.root.minsize(560, 440)
        self.root.configure(bg=BG)
        self.busy = False

        title_font = tkfont.Font(family="Segoe UI", size=16, weight="bold")
        body_font = tkfont.Font(family="Segoe UI", size=11)
        small_font = tkfont.Font(family="Segoe UI", size=9)

        header = tk.Frame(root, bg=ACCENT)
        header.pack(fill="x")
        tk.Label(
            header,
            text="Two Agent Lab",
            font=title_font,
            bg=ACCENT,
            fg="white",
            anchor="w",
            padx=18,
        ).pack(fill="x", pady=(14, 0))
        tk.Label(
            header,
            text="Worker uses tools in WSL. Reviewer inspects the files.",
            font=small_font,
            bg=ACCENT,
            fg="#d6eaf8",
            anchor="w",
            padx=18,
        ).pack(fill="x", pady=(2, 14))

        wrap = tk.Frame(root, bg=BG)
        wrap.pack(fill="both", expand=True, padx=16, pady=16)

        self.log = tk.Text(
            wrap,
            wrap="word",
            state="disabled",
            font=body_font,
            bg=PANEL,
            fg=INK,
            relief="flat",
            bd=0,
            padx=14,
            pady=12,
            highlightthickness=1,
            highlightbackground=LINE,
            highlightcolor=ACCENT,
        )
        scroll = tk.Scrollbar(wrap, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.log.tag_configure("you_name", foreground=YOU, font=tkfont.Font(family="Segoe UI", size=9, weight="bold"))
        self.log.tag_configure("lab_name", foreground=LAB, font=tkfont.Font(family="Segoe UI", size=9, weight="bold"))
        self.log.tag_configure("body", foreground=INK)
        self.log.tag_configure("status", foreground=MUTED)
        self.log.tag_configure("error", foreground="#922b21")

        composer = tk.Frame(root, bg=BG)
        composer.pack(fill="x", padx=16, pady=(0, 16))
        self.entry = tk.Entry(
            composer,
            font=body_font,
            relief="flat",
            bg="white",
            fg=INK,
            highlightthickness=1,
            highlightbackground=LINE,
            highlightcolor=ACCENT,
        )
        self.entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self.demo = tk.Button(
            composer,
            text="Demo",
            font=small_font,
            command=self.send_demo,
            bg=PANEL,
            fg=ACCENT,
            relief="flat",
            padx=12,
            pady=6,
            cursor="hand2",
        )
        self.demo.pack(side="left", padx=(0, 8))
        self.send = tk.Button(
            composer,
            text="Send",
            font=small_font,
            command=self.send_task,
            bg=ACCENT,
            fg="white",
            relief="flat",
            padx=16,
            pady=6,
            cursor="hand2",
        )
        self.send.pack(side="left")

        self.entry.bind("<Return>", lambda _event: self.send_task())
        self.entry.focus_set()
        self.write("Lab", "Opening…", kind="status")
        threading.Thread(target=self.preload, daemon=True).start()

    def write(self, who: str, text: str, kind: str = "body") -> None:
        self.log.configure(state="normal")
        name_tag = "you_name" if who == "You" else "lab_name"
        self.log.insert("end", who + "\n", name_tag)
        self.log.insert("end", text.strip() + "\n\n", kind)
        self.log.see("end")
        self.log.configure(state="disabled")

    def set_busy(self, busy: bool) -> None:
        self.busy = busy
        state = "disabled" if busy else "normal"
        self.send.configure(state=state)
        self.demo.configure(state=state)
        self.entry.configure(state=state)

    def preload(self) -> None:
        try:
            message = check_runtime()
        except Exception as error:
            self.root.after(0, self.write, "Lab", str(error), "error")
            return
        self.root.after(0, self.write, "Lab", message, "status")

    def send_demo(self) -> None:
        self._start(
            "Analyze workspace/sample_data.csv. Identify the three most important patterns. "
            "Write a short report to analysis_report.md and generate one useful chart as chart.png.",
            ["--demo"],
        )

    def send_task(self) -> None:
        task = self.entry.get().strip()
        if not task:
            return
        self.entry.delete(0, "end")
        TASK_FILE.parent.mkdir(parents=True, exist_ok=True)
        TASK_FILE.write_text(task, encoding="utf-8")
        self._start(task, ["--task-file", "outputs/_ui_task.txt"])

    def _start(self, display_task: str, wsl_args: list[str]) -> None:
        if self.busy:
            return
        self.write("You", display_task)
        self.set_busy(True)
        self.write("Lab", "Worker is starting in WSL. This can take a few minutes.", "status")

        def on_status(message: str) -> None:
            self.root.after(0, self.write, "Lab", message, "status")

        def work() -> None:
            try:
                if os.name == "nt":
                    approved, result, files = run_in_wsl(wsl_args, on_status)
                else:
                    from main import execute_task

                    record, _md, _json = execute_task(display_task, on_status=on_status)
                    approved, result, files = (
                        record.approved,
                        record.final_result,
                        record.workspace_files,
                    )
            except Exception as error:
                self.root.after(0, self.finish_error, f"{type(error).__name__}: {error}")
                return
            self.root.after(0, self.finish_ok, approved, result, files)

        threading.Thread(target=work, daemon=True).start()

    def finish_error(self, message: str) -> None:
        self.write("Lab", message, "error")
        self.set_busy(False)
        self.entry.focus_set()

    def finish_ok(self, approved: bool, result: str, files: list[str]) -> None:
        label = "PASS" if approved else "NOT APPROVED"
        extra = ""
        if files:
            extra = "\n\nWorkspace files:\n" + "\n".join(f"• {name}" for name in files)
        self.write("Lab", f"{label}\n\n{result}{extra}")
        self.set_busy(False)
        self.entry.focus_set()


def main() -> None:
    root = tk.Tk()
    ChatApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
