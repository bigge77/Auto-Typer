# Auto-Typer

Auto-Typer is a **local Windows desktop simulation tool** that lets you paste text and replay it as progressive typing. It includes configurable speed, countdown, pause/resume/stop controls, and optional human-like mistake-and-correction effects while ensuring the final typed text matches your source input.

## Important Scope

- Runs locally on your machine.
- Sends no data to external APIs or cloud services.
- Intended for benign productivity/demo/testing uses.
- This project does **not** implement anti-detection, stealth bypass, or revision-history evasion features.

## Features

- Large input and preview panels
- Start / Pause / Resume / Stop / Reset / Clear controls
- 3-second default countdown
- Delay-per-character slider (20ms to 500ms)
- Presets: Slow, Normal, Fast, Dramatic, Custom
- Optional punctuation pause behavior (comma/period/question/exclamation/newline)
- Human Typing Simulation mode:
  - nearby wrong letter
  - extra/repeated letter
  - backspace + correction
- Progress bar, character counter, ETA
- Status states:
  - Waiting, Countdown, Typing, Correcting, Paused, Stopped, Complete
- Hotkeys:
  - `Ctrl+Shift+S` emergency stop
  - `Ctrl+Shift+P` pause/resume toggle
  - `Esc` stop (while app focused)
- Dark theme, optional terminal-style font, optional blinking cursor

## Requirements

- Windows 10 or 11
- Python 3.10+

## Install

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python main.py
```

## Packaging as Windows EXE (PyInstaller)

Install PyInstaller:

```bash
pip install pyinstaller
```

Build command:

```bash
pyinstaller --onefile --windowed main.py
```

The executable will be generated in `dist/`.

## Using speed controls

- Use **Delay per char (ms)** slider for raw typing speed.
- Choose a preset to quickly set an initial speed profile.
- Leave preset on **Custom** when manually tuning.

## Using mistake simulation

- Enable **Human Typing Simulation**.
- Choose mistake frequency: None / Low / Medium / High.
- Tune **Correction Delay** for how long mistakes remain before backspace correction.
- Final output always converges to the exact input text.

## External typing workflow

1. Paste text into Auto-Typer input.
2. Open your target app (Notepad, Word, browser editor, etc.).
3. Place cursor at destination.
4. Return to Auto-Typer and press Start.
5. Use countdown to refocus destination window before typing begins.

