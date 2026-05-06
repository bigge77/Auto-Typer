import random
import string
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

try:
    import pyautogui
except Exception:  # pragma: no cover
    pyautogui = None

try:
    import keyboard  # global hotkeys (optional)
except Exception:  # pragma: no cover
    keyboard = None


class AutoTyperEngine:
    """Background typing engine that can type to external focused windows.

    This engine supports:
    - configurable per-character delays
    - punctuation-specific extra delays
    - optional human-like mistakes with correction (backspace + retype)
    - pause/resume/stop controls via thread-safe events
    """

    def __init__(self, on_event):
        self.on_event = on_event
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self.pause_event.set()
        self.thread = None

    def start(self, text, config):
        self.stop_event.clear()
        self.pause_event.set()
        self.thread = threading.Thread(target=self._run, args=(text, config), daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        self.pause_event.set()

    def pause(self):
        self.pause_event.clear()

    def resume(self):
        self.pause_event.set()

    def _run(self, text, config):
        total = len(text)
        typed = []

        for i, ch in enumerate(text):
            if self.stop_event.is_set():
                self.on_event("stopped", {"typed": "".join(typed), "index": i, "total": total})
                return

            while not self.pause_event.is_set():
                if self.stop_event.is_set():
                    self.on_event("stopped", {"typed": "".join(typed), "index": i, "total": total})
                    return
                time.sleep(0.05)

            simulate = config["human_mode"] and self._should_make_mistake(config["mistake_frequency"])
            if simulate and ch.strip():
                self.on_event("status", {"status": "Correcting"})
                wrong = self._mistake_char(ch)
                self._emit_char(wrong)
                self.on_event("preview_append", {"text": wrong})
                self._sleep(config["base_delay"] * random.uniform(0.4, 0.9))

                # backspace incorrect char and optionally simulate missing letter cases
                self._emit_key("backspace")
                self.on_event("preview_backspace", {})
                self._sleep(config["correction_delay"])

                # random accidental extra/repeated letter effect
                if random.random() < 0.2:
                    extra = random.choice(string.ascii_lowercase)
                    self._emit_char(extra)
                    self.on_event("preview_append", {"text": extra})
                    self._sleep(config["base_delay"] * random.uniform(0.3, 0.6))
                    self._emit_key("backspace")
                    self.on_event("preview_backspace", {})
                    self._sleep(config["correction_delay"] * 0.5)

            self.on_event("status", {"status": "Typing"})
            self._emit_char(ch)
            typed.append(ch)
            self.on_event("preview_append", {"text": ch})

            extra_pause = config["punctuation_pauses"].get(ch, 0)
            self._sleep(config["base_delay"] + extra_pause)

            self.on_event(
                "progress",
                {
                    "index": i + 1,
                    "total": total,
                    "typed": "".join(typed),
                    "remaining_s": (total - (i + 1)) * config["base_delay"],
                },
            )

        self.on_event("done", {"typed": "".join(typed), "total": total})

    def _emit_char(self, ch):
        if pyautogui is not None:
            pyautogui.write(ch, interval=0)

    def _emit_key(self, key):
        if pyautogui is not None:
            pyautogui.press(key)

    def _sleep(self, seconds):
        end = time.time() + max(0, seconds)
        while time.time() < end:
            if self.stop_event.is_set():
                return
            while not self.pause_event.is_set() and not self.stop_event.is_set():
                time.sleep(0.05)
            time.sleep(0.01)

    @staticmethod
    def _should_make_mistake(level):
        mapping = {"None": 0.0, "Low": 0.03, "Medium": 0.08, "High": 0.16}
        return random.random() < mapping.get(level, 0.0)

    @staticmethod
    def _mistake_char(ch):
        if not ch.isalpha():
            return random.choice(string.ascii_lowercase)
        offset = random.choice([-1, 1])
        base = ord('a') if ch.islower() else ord('A')
        idx = ord(ch) - base
        return chr(base + ((idx + offset) % 26))


class AutoTyperApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Auto-Typer")
        self.geometry("1100x760")
        self.configure(bg="#111315")

        self.engine = AutoTyperEngine(self._queue_event)
        self.event_queue = []
        self.state_value = tk.StringVar(value="Waiting")
        self.progress_value = tk.DoubleVar(value=0)
        self.char_count_value = tk.StringVar(value="0 / 0")
        self.remaining_value = tk.StringVar(value="ETA: 0.0s")

        self._build_ui()
        self._bind_hotkeys()
        self.after(50, self._drain_queue)
        self.after(500, self._blink_cursor)

    def _build_ui(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#111315")
        style.configure("TLabel", background="#111315", foreground="#d5dbe2")
        style.configure("TButton", background="#2a2f35", foreground="#d5dbe2")
        style.configure("TCheckbutton", background="#111315", foreground="#d5dbe2")

        header = ttk.Label(self, text="Auto-Typer", font=("Segoe UI", 24, "bold"))
        header.pack(pady=(12, 6))
        ttk.Label(self, text="Document Reconstruction • Memory Correction Active • Output Verification").pack()

        main = ttk.Frame(self)
        main.pack(fill="both", expand=True, padx=10, pady=10)

        left = ttk.Frame(main)
        right = ttk.Frame(main)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        right.pack(side="left", fill="both", expand=True)

        ttk.Label(left, text="Input Text").pack(anchor="w")
        self.input_text = tk.Text(left, wrap="word", bg="#1b1f24", fg="#f2f4f8", insertbackground="white")
        self.input_text.pack(fill="both", expand=True)

        ttk.Label(right, text="Preview Output").pack(anchor="w")
        self.preview_text = tk.Text(right, wrap="word", bg="#12161a", fg="#91f7a5", state="disabled")
        self.preview_text.pack(fill="both", expand=True)

        controls = ttk.Frame(self)
        controls.pack(fill="x", padx=10, pady=8)

        self.start_btn = ttk.Button(controls, text="Start", command=self.start_typing)
        self.pause_btn = ttk.Button(controls, text="Pause", command=self.pause_typing)
        self.resume_btn = ttk.Button(controls, text="Resume", command=self.resume_typing)
        self.stop_btn = ttk.Button(controls, text="Stop", command=self.stop_typing)
        self.reset_btn = ttk.Button(controls, text="Reset", command=self.reset_preview)
        self.clear_btn = ttk.Button(controls, text="Clear", command=self.clear_all)
        for b in [self.start_btn, self.pause_btn, self.resume_btn, self.stop_btn, self.reset_btn, self.clear_btn]:
            b.pack(side="left", padx=3)

        config = ttk.Frame(self)
        config.pack(fill="x", padx=10, pady=6)

        self.countdown_var = tk.IntVar(value=3)
        self.delay_var = tk.IntVar(value=90)
        self.human_mode_var = tk.BooleanVar(value=True)
        self.mistake_freq_var = tk.StringVar(value="Low")
        self.correction_delay_var = tk.IntVar(value=120)
        self.blink_cursor_var = tk.BooleanVar(value=True)
        self.terminal_font_var = tk.BooleanVar(value=False)

        ttk.Label(config, text="Countdown (s)").grid(row=0, column=0, sticky="w")
        ttk.Spinbox(config, from_=0, to=10, textvariable=self.countdown_var, width=5).grid(row=0, column=1)
        ttk.Label(config, text="Delay per char (ms)").grid(row=0, column=2)
        tk.Scale(config, from_=20, to=500, orient="horizontal", variable=self.delay_var, bg="#111315", fg="#d5dbe2", highlightthickness=0).grid(row=0, column=3, sticky="ew")

        ttk.Label(config, text="Preset").grid(row=0, column=4)
        preset = ttk.Combobox(config, values=["Slow", "Normal", "Fast", "Dramatic", "Custom"], state="readonly", width=10)
        preset.set("Normal")
        preset.grid(row=0, column=5)
        preset.bind("<<ComboboxSelected>>", self._apply_preset)

        ttk.Checkbutton(config, text="Human Typing Simulation", variable=self.human_mode_var).grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Label(config, text="Mistake Frequency").grid(row=1, column=2)
        ttk.Combobox(config, values=["None", "Low", "Medium", "High"], textvariable=self.mistake_freq_var, state="readonly", width=10).grid(row=1, column=3)

        ttk.Label(config, text="Correction Delay (ms)").grid(row=1, column=4)
        tk.Scale(config, from_=50, to=600, orient="horizontal", variable=self.correction_delay_var, bg="#111315", fg="#d5dbe2", highlightthickness=0).grid(row=1, column=5, sticky="ew")
        ttk.Checkbutton(config, text="Blinking Cursor", variable=self.blink_cursor_var).grid(row=2, column=0, sticky="w")
        ttk.Checkbutton(config, text="Terminal Font", variable=self.terminal_font_var, command=self._toggle_font).grid(row=2, column=1, sticky="w")

        config.columnconfigure(3, weight=1)
        config.columnconfigure(5, weight=1)

        status = ttk.Frame(self)
        status.pack(fill="x", padx=10, pady=(0, 8))
        ttk.Label(status, textvariable=self.state_value).pack(side="left")
        ttk.Progressbar(status, variable=self.progress_value, maximum=100).pack(side="left", fill="x", expand=True, padx=10)
        ttk.Label(status, textvariable=self.char_count_value).pack(side="left", padx=6)
        ttk.Label(status, textvariable=self.remaining_value).pack(side="left")

        self.bind("<Escape>", lambda _e: self.stop_typing())

    def _apply_preset(self, _event):
        preset = _event.widget.get()
        mapping = {"Slow": 220, "Normal": 90, "Fast": 45, "Dramatic": 160}
        if preset in mapping:
            self.delay_var.set(mapping[preset])

    def _toggle_font(self):
        font = ("Consolas", 11) if self.terminal_font_var.get() else ("Segoe UI", 11)
        self.input_text.configure(font=font)
        self.preview_text.configure(font=font)

    def _bind_hotkeys(self):
        if keyboard is not None:
            keyboard.add_hotkey("ctrl+shift+s", self.stop_typing)
            keyboard.add_hotkey("ctrl+shift+p", self.pause_resume_toggle)

    def _queue_event(self, event_type, payload):
        self.event_queue.append((event_type, payload))

    def _drain_queue(self):
        while self.event_queue:
            event_type, payload = self.event_queue.pop(0)
            if event_type == "preview_append":
                self.preview_text.configure(state="normal")
                self.preview_text.insert("end", payload["text"])
                self.preview_text.see("end")
                self.preview_text.configure(state="disabled")
            elif event_type == "preview_backspace":
                self.preview_text.configure(state="normal")
                content = self.preview_text.get("1.0", "end-1c")
                self.preview_text.delete("1.0", "end")
                self.preview_text.insert("1.0", content[:-1])
                self.preview_text.configure(state="disabled")
            elif event_type == "progress":
                pct = (payload["index"] / max(1, payload["total"])) * 100
                self.progress_value.set(pct)
                self.char_count_value.set(f"{payload['index']} / {payload['total']}")
                self.remaining_value.set(f"ETA: {payload['remaining_s']:.1f}s")
            elif event_type == "status":
                self.state_value.set(payload["status"])
            elif event_type == "done":
                self.state_value.set("Complete")
                self.char_count_value.set(f"{payload['total']} / {payload['total']}")
                self.remaining_value.set("ETA: 0.0s")
            elif event_type == "stopped":
                self.state_value.set("Stopped")

        self.after(40, self._drain_queue)

    def _blink_cursor(self):
        if self.blink_cursor_var.get():
            self.preview_text.configure(state="normal")
            content = self.preview_text.get("1.0", "end-1c")
            if content.endswith("▋"):
                self.preview_text.delete("end-2c", "end-1c")
            else:
                self.preview_text.insert("end", "▋")
            self.preview_text.configure(state="disabled")
        self.after(500, self._blink_cursor)

    def _build_config(self):
        return {
            "base_delay": self.delay_var.get() / 1000.0,
            "human_mode": self.human_mode_var.get(),
            "mistake_frequency": self.mistake_freq_var.get(),
            "correction_delay": self.correction_delay_var.get() / 1000.0,
            "punctuation_pauses": {",": 0.05, ".": 0.15, "?": 0.2, "!": 0.2, "\n": 0.25},
        }

    def start_typing(self):
        text = self.input_text.get("1.0", "end-1c")
        if not text.strip():
            messagebox.showerror("No input", "Please paste text into the input box before starting.")
            return

        if pyautogui is None:
            messagebox.showerror("Missing dependency", "pyautogui is required for external typing output.")
            return

        self.state_value.set("Countdown")
        self.reset_preview()
        countdown = self.countdown_var.get()
        self.after(100, lambda: threading.Thread(target=self._countdown_then_start, args=(countdown, text), daemon=True).start())

    def _countdown_then_start(self, seconds, text):
        for sec in range(seconds, 0, -1):
            self._queue_event("status", {"status": f"Countdown ({sec})"})
            time.sleep(1)
            if self.engine.stop_event.is_set():
                return
        self._queue_event("status", {"status": "Typing"})
        self.engine.start(text, self._build_config())

    def pause_typing(self):
        self.engine.pause()
        self.state_value.set("Paused")

    def resume_typing(self):
        self.engine.resume()
        self.state_value.set("Typing")

    def pause_resume_toggle(self):
        if self.state_value.get() == "Paused":
            self.resume_typing()
        else:
            self.pause_typing()

    def stop_typing(self):
        self.engine.stop()
        self.state_value.set("Stopped")

    def reset_preview(self):
        self.progress_value.set(0)
        self.char_count_value.set("0 / 0")
        self.remaining_value.set("ETA: 0.0s")
        self.preview_text.configure(state="normal")
        self.preview_text.delete("1.0", "end")
        self.preview_text.configure(state="disabled")

    def clear_all(self):
        self.stop_typing()
        self.input_text.delete("1.0", "end")
        self.reset_preview()
        self.state_value.set("Waiting")


if __name__ == "__main__":
    app = AutoTyperApp()
    app.mainloop()
