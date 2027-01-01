# Agent Instructions

## Python

- When running Python commands in this repository, use the local virtual environment if it exists.
- On Windows/PowerShell, prefer `.\.venv\Scripts\python.exe` when present.
- On POSIX shells, prefer `./.venv/bin/python` when present.
- Fall back to `python` only when no local `.venv` interpreter exists.
- Prefer invoking the interpreter directly, for example `.\.venv\Scripts\python.exe -m pytest`, instead of relying on shell activation.

## Automatic main quests

When a main quest stalls, notify the player and yield control. Keep the task enabled while the player gets unstuck. Resume automatically as soon as the task can take over again, without requiring a click on Continue. Each time automation actually regains control, send “已自动接管” once through the same notification channel used for errors. Do not repeat it on each polling cycle.
