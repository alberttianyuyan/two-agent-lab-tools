# Two Agent Lab — Lecture 1

From answering questions to doing work.

```text
Task → Worker (tools) → workspace files → Reviewer (inspects files)
              ↑ FAIL                              | PASS
              └── revise (max 2)                  └── save
```

Same two agents as Lecture 0. The Worker can now use tools. The Reviewer
reads the actual files, not just the Worker's summary.

The OpenAI Agents SDK `Runner` runs the model ↔ tools loop.
Python only owns Worker → Reviewer → stop.

## Requirements

- [WSL](https://learn.microsoft.com/windows/wsl/install) with Python 3.10+
  (the agents run in Linux)
- [DeepSeek API key](https://platform.deepseek.com/api_keys) for the Worker
- [OpenAI API key](https://platform.openai.com/api-keys) for the Reviewer

Defaults: `deepseek-v4-flash` and `gpt-5.6-sol`.

Desktop chat is optional. It needs Windows Python with Tcl/Tk (`pythonw`).

## Setup

In **WSL**, from this folder:

```bash
python3 -m pip install --user virtualenv
python3 -m virtualenv .venv-linux
.venv-linux/bin/python -m pip install -r requirements.txt
cp .env.example .env
chmod +x lab
```

Put both keys in `.env`. Never commit `.env`.

If Lecture 0 already has a `.env` next door in `00two-agent-lab`, this lab
can read that file too.

## Run

**Desktop (Windows):** double-click `start.vbs` or `start.bat`.
Type a task, or click Demo. The window is Windows; the agents run in WSL.

**Terminal (WSL):**

```bash
./lab --demo
```

```bash
./lab --task "Analyze workspace/sample_data.csv and write a short report."
```

Finished files land in `workspace/`. Run logs land in `outputs/`.
The chat has no memory. Each send is a new task.

## Test

```bash
.venv-linux/bin/python -m unittest discover -s tests -v
```

Offline tests do not call any API.

## Files

| File | Role |
| --- | --- |
| `start.vbs` / `start.bat` | Open the desktop chat |
| `app.py` | Chat window |
| `lab` | WSL command (`./lab --demo`) |
| `main.py` | Agents, SDK Runner, review loop |
| `workspace_tools.py` | `list_files` / `read_file` / `write_file` / `run_python` |
| `workspace/sample_data.csv` | Demo dataset |
| `.env.example` | Key template |
| `tests/` | Offline tests |

## Limits

- Reviewer PASS is a model judgment after file inspection, not a proof.
- `run_python` runs on your machine, inside `workspace/`, with a timeout.
- Tools cannot read or write files outside `workspace/`.
- No shared memory between sends.
