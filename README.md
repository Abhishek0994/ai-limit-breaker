# AI Limit Breaker 2.1

Simple Windows desktop automation for everyone. Record a task once — clicks,
text, waits, keyboard shortcuts, window focus — then run it on demand or on a
schedule. No scripting, no technical language.

AI Limit Breaker (formerly ClickPilot) is a full visual rebuild of the
original MVP on the same proven automation engine, with a Material Design 3
dark interface in an electric-cyan palette matched to the bolt-through-ring
logo.

## What's inside

- **Automations** — a card for each recorded task, with one-click Run, Open, Duplicate, and Delete. Opening a card takes you to the editor (no separate tab needed).
- **Editor** — add actions manually or with Auto Record; rename, reorder, re-record targets. Reached from Open / New automation, with a back link to the list.
- **Schedules** — one-time, daily, or weekly runs with a countdown; toggle each schedule with a switch.
- **Activity** — the last 100 runs with success/failure at a glance.
- **Settings** — pre-run countdown and a global **emergency stop hotkey** (default `ctrl+alt+esc`) that stops the current run from anywhere.
- **System tray icon** — click to bring the window forward; right-click for Open/Quit.

## Run from source

```powershell
python -m pip install -r requirements.txt
.\run.ps1
```

Requires Python 3.11+ on Windows.

## Tests and checks

```powershell
$env:PYTHONPATH='src'
python -m unittest discover -s tests
python -m compileall src
```

## Portable build

```powershell
powershell -ExecutionPolicy Bypass -File .\build-portable.ps1
```

Output: `dist\AI Limit Breaker\AI Limit Breaker.exe`, plus a desktop shortcut.
Deliver the whole `dist\AI Limit Breaker` folder unzipped.

## Notes and limits

- The app must stay open for schedules to run; Windows must be awake and unlocked.
- The app relaunches as Administrator so elevated apps accept automation. UAC secure-desktop prompts still cannot be automated.
- Coordinates are recorded per monitor with DPI-aware physical pixels, so playback stays accurate across display scaling and multi-monitor setups (including negative coordinates). DPI configuration in `main.py` must stay before any PySide6 widget import.
- Data is stored locally in `%APPDATA%\ClickPilot\data.json` (kept from 1.x/2.0 for full backward compatibility). No cloud, no accounts, no network.
