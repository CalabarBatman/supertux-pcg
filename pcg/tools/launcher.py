"""
The generator window: sliders for every control, a preview, and buttons to
open the game.

    python -m pcg.tools.launcher        (play.bat opens this)
"""
import os
import queue
import threading
import tkinter as tk
from tkinter import ttk

from pcg import game, pipeline
from pcg.model import TIMES_OF_DAY, LevelParams
from pcg.settings import LEVELSET_DIR, MENU_PATH
from pcg.supertux.themes import THEMES

PRESETS = {
    "Easy":             dict(difficulty=0.2, length=250, coins=1.2),
    "Medium":           dict(difficulty=0.5, length=300),
    "Hard":             dict(difficulty=0.8, length=350, coins=0.8),
    "Marathon":         dict(difficulty=0.5, length=700),
    "Platforming only": dict(difficulty=0.6, length=300, enemies=0.0, gaps=1.5, verticality=1.5),
    "Enemy rush":       dict(difficulty=0.6, length=300, enemies=2.0, gaps=0.3, verticality=0.5),
}
PRESET_BASE = dict(enemies=1.0, gaps=1.0, verticality=1.0, coins=1.0, decoration=1.0)

SLIDERS = [  # (field, label, low, high, step, hint)
    ("difficulty", "Difficulty", 0.0, 1.0, 0.05, "Sets the baseline for everything below"),
    ("length", "Length (tiles)", 100, 1000, 25, "Official levels are about 300-500 tiles"),
    ("enemies", "Enemies", 0.0, 3.0, 0.1, "x normal amount for this difficulty"),
    ("gaps", "Pits & hazards", 0.0, 3.0, 0.1, "x normal amount for this difficulty"),
    ("verticality", "Hills & steps", 0.0, 3.0, 0.1, "x normal amount for this difficulty"),
    ("coins", "Coins", 0.0, 3.0, 0.1, "1 = about as many as official levels"),
    ("decoration", "Scenery", 0.0, 3.0, 0.1, "Trees, rocks, bushes..."),
]
POLL_MS = 100
CONTROLS_WIDTH = 330           # pixels; the controls column scrolls vertically


class ScrollFrame(ttk.Frame):
    """A frame whose contents scroll vertically. Put widgets in `.inner`."""

    def __init__(self, parent, width, **kwargs):
        super().__init__(parent, **kwargs)
        self.canvas = tk.Canvas(self, width=width, highlightthickness=0)
        bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = ttk.Frame(self.canvas, padding=10)
        window = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        # keep the scroll area the size of the contents, and the contents the canvas width
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(window, width=e.width))


class Launcher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SuperTux PCG — level generator")
        self.geometry("1200x860")
        self.minsize(800, 500)
        self.sliders = {}            # field -> (variable, set_function)
        self.choices = {}            # field -> StringVar
        self.counts = {}             # field -> (auto BooleanVar, IntVar)
        self.seed = tk.StringVar()
        self.messages = queue.Queue()
        self.preview_image = None

        controls = ScrollFrame(self, CONTROLS_WIDTH)
        controls.pack(side="left", fill="y")
        output = ttk.Frame(self, padding=(0, 10, 10, 10))
        output.pack(side="left", fill="both", expand=True)
        self._build_controls(controls.inner)
        self._build_output(output)
        self.wheel_targets = {controls.canvas: "y", self.canvas: "y"}
        self._bind_mouse_wheel()
        self.after(POLL_MS, self._poll)

    # ── layout ───────────────────────────────────────────────────────────
    def _build_controls(self, parent):
        ttk.Label(parent, text="Presets").pack(anchor="w")
        grid = ttk.Frame(parent)
        grid.pack(anchor="w", pady=(0, 8))
        for i, name in enumerate(PRESETS):
            ttk.Button(grid, text=name, command=lambda n=name: self.apply_preset(n)).grid(
                row=i // 3, column=i % 3, sticky="ew", padx=1, pady=1)

        actions = ttk.Frame(parent)
        actions.pack(fill="x", pady=(0, 6))
        for text, command in (("Generate", self.on_generate),
                              ("Generate + open game", lambda: self.on_generate(play=True)),
                              ("Open game", self.on_play),
                              ("Open levels folder", self.on_open_folder)):
            ttk.Button(actions, text=text, command=command).pack(fill="x", pady=1)
        ttk.Label(parent, text="In game: " + MENU_PATH.replace(" > User", " >\nUser"),
                  foreground="#555").pack(anchor="w", pady=8)

        defaults = LevelParams()
        for spec in SLIDERS:
            self._slider(parent, *spec, getattr(defaults, spec[0]))
        self._choice(parent, "theme", "Theme", ["auto", *THEMES], defaults.theme)
        self._choice(parent, "time_of_day", "Time of day", list(TIMES_OF_DAY), defaults.time_of_day)
        self._count(parent, "powerups", "Power-up blocks", 0, 20)
        self._count(parent, "checkpoints", "Checkpoints", 0, 10)

        row = ttk.Frame(parent)
        row.pack(anchor="w", fill="x", pady=4)
        ttk.Label(row, text="Seed (blank = random)").pack(side="left")
        ttk.Entry(row, textvariable=self.seed, width=10).pack(side="left", padx=6)

    def _build_output(self, parent):
        # preview image: scrolls both ways (wheel = up/down, Shift + wheel = sideways)
        preview = ttk.Frame(parent)
        preview.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(preview, bg="#222", height=430, highlightthickness=0)
        down = ttk.Scrollbar(preview, orient="vertical", command=self.canvas.yview)
        across = ttk.Scrollbar(preview, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=across.set, yscrollcommand=down.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        down.grid(row=0, column=1, sticky="ns")
        across.grid(row=1, column=0, sticky="ew")
        preview.rowconfigure(0, weight=1)
        preview.columnconfigure(0, weight=1)

        # log: scrolls up/down
        log = ttk.Frame(parent)
        log.pack(fill="both", pady=(8, 0))
        self.log_box = tk.Text(log, height=12, wrap="word")
        log_bar = ttk.Scrollbar(log, orient="vertical", command=self.log_box.yview)
        self.log_box.configure(yscrollcommand=log_bar.set)
        log_bar.pack(side="right", fill="y")
        self.log_box.pack(side="left", fill="both", expand=True)

    # ── mouse wheel ──────────────────────────────────────────────────────
    def _bind_mouse_wheel(self):
        """Scroll whichever scrollable area is under the mouse."""
        for sequence, horizontal in (("<MouseWheel>", False), ("<Shift-MouseWheel>", True)):
            self.bind_all(sequence, lambda e, h=horizontal: self._on_wheel(e, h))
        for sequence, steps in (("<Button-4>", -1), ("<Button-5>", 1)):          # Linux
            self.bind_all(sequence, lambda e, s=steps: self._on_wheel(e, False, s))
            self.bind_all(f"<Shift-{sequence[1:]}", lambda e, s=steps: self._on_wheel(e, True, s))

    def _on_wheel(self, event, horizontal, steps=None):
        widget = self.winfo_containing(event.x_root, event.y_root)
        while widget is not None and widget not in self.wheel_targets:
            if widget is self.log_box:          # the log scrolls itself
                return
            widget = widget.master
        if widget is None:
            return
        if steps is None:                        # Windows: 120 per notch; macOS: small values
            steps = -int(event.delta / 120) or (-1 if event.delta > 0 else 1)
        if horizontal:
            widget.xview_scroll(steps, "units")
        elif widget.yview() != (0.0, 1.0):       # only scroll if there is something to scroll
            widget.yview_scroll(steps, "units")

    # ── widgets ──────────────────────────────────────────────────────────
    def _slider(self, parent, field, label, low, high, step, hint, default):
        frame = ttk.Frame(parent)
        frame.pack(fill="x", pady=2)
        var = tk.DoubleVar(value=default)
        header = ttk.Frame(frame)
        header.pack(fill="x")
        ttk.Label(header, text=label).pack(side="left")
        shown = ttk.Label(header, width=6, anchor="e")
        shown.pack(side="right")

        def set_value(v):
            v = round(round(float(v) / step) * step, 6)
            var.set(v)
            shown.config(text=f"{int(v)}" if step >= 1 else f"{v:.2f}")

        ttk.Scale(frame, from_=low, to=high, variable=var, command=set_value,
                  length=300).pack(fill="x")
        ttk.Label(frame, text=hint, foreground="#777").pack(anchor="w")
        self.sliders[field] = (var, set_value)
        set_value(default)

    def _choice(self, parent, field, label, options, default):
        frame = ttk.Frame(parent)
        frame.pack(fill="x", pady=2)
        ttk.Label(frame, text=label, width=16).pack(side="left")
        var = tk.StringVar(value=default)
        ttk.Combobox(frame, textvariable=var, values=options, state="readonly",
                     width=12).pack(side="left")
        self.choices[field] = var

    def _count(self, parent, field, label, low, high):
        frame = ttk.Frame(parent)
        frame.pack(fill="x", pady=2)
        ttk.Label(frame, text=label, width=16).pack(side="left")
        auto, number = tk.BooleanVar(value=True), tk.IntVar(value=2)
        spin = ttk.Spinbox(frame, from_=low, to=high, textvariable=number, width=5,
                           state="disabled")
        ttk.Checkbutton(frame, text="auto", variable=auto).pack(side="left")
        spin.pack(side="left", padx=4)
        auto.trace_add("write", lambda *_: spin.config(state="disabled" if auto.get() else "normal"))
        self.counts[field] = (auto, number)

    # ── reading the controls ─────────────────────────────────────────────
    def apply_preset(self, name):
        for field, v in {**PRESET_BASE, **PRESETS[name]}.items():
            self.sliders[field][1](v)

    def params(self):
        values = {f: var.get() for f, (var, _) in self.sliders.items()}
        values["length"] = int(values["length"])
        values.update({f: var.get() for f, var in self.choices.items()})
        values.update({f: None if auto.get() else int(num.get())
                       for f, (auto, num) in self.counts.items()})
        seed = self.seed.get().strip()
        values["seed"] = int(seed) if seed.isdigit() else None
        return LevelParams(**values)

    # ── actions ──────────────────────────────────────────────────────────
    def log(self, text):
        self.messages.put(("log", text))      # safe from worker threads

    def on_generate(self, play=False):
        params = self.params()

        def work():
            try:
                level = pipeline.generate(params, preview=True, log=self.log)
                self.messages.put(("preview", level.preview))
                self.log(f"Measured difficulty {level.layout.difficulty:.2f}  "
                         f"(features {level.layout.features})")
                if play:
                    game.launch(log=self.log)
            except Exception as e:           # show any failure in the window
                self.log(f"ERROR: {e}")
        threading.Thread(target=work, daemon=True).start()

    def on_play(self):
        try:
            game.launch(log=self.log)
        except game.GameNotFound as e:
            self.log(f"ERROR: {e}")

    def on_open_folder(self):
        if hasattr(os, "startfile"):
            game.ensure_levelset()
            os.startfile(LEVELSET_DIR)

    def _poll(self):
        while not self.messages.empty():
            kind, data = self.messages.get()
            if kind == "log":
                self.log_box.insert("end", data.strip("\n") + "\n")
                self.log_box.see("end")
            elif kind == "preview" and data:
                self.preview_image = tk.PhotoImage(file=data)
                self.canvas.delete("all")
                self.canvas.create_image(0, 0, image=self.preview_image, anchor="nw")
                self.canvas.configure(scrollregion=(0, 0, self.preview_image.width(),
                                                    self.preview_image.height()))
        self.after(POLL_MS, self._poll)


def main():
    Launcher().mainloop()


if __name__ == "__main__":
    main()
