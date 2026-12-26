import tkinter as tk
from tkinter import messagebox, ttk


class PianoTransport(tk.Frame):
    def __init__(self, parent, mapper):
        super().__init__(parent, bg="#202020")
        self.mapper = mapper
        self.seeking = False
        self.after_id = None
        self.position = tk.DoubleVar(value=0.0)
        self.speed = tk.DoubleVar(value=1.0)
        self.sound = tk.BooleanVar(value=False)
        actions = tk.Frame(self, bg="#202020")
        actions.pack(fill="x")
        for label, action in (
            ("Play", "play"), ("Pausa", "pause"),
            ("Detener", "stop"), ("Reiniciar", "restart")
        ):
            tk.Button(
                actions, text=label,
                command=lambda command=action: self.command(command)
            ).pack(side="left", padx=3, pady=4)
        tk.Checkbutton(
            actions, text="Sonido", variable=self.sound,
            command=lambda: self.command("sound", self.sound.get()),
            bg="#202020", fg="white", selectcolor="#111111"
        ).pack(side="left", padx=6)
        tk.Button(
            actions,
            text="🔊",
            command=self.open_audio_settings
        ).pack(side="left", padx=3, pady=4)
        row = tk.Frame(self, bg="#202020")
        row.pack(fill="x")
        tk.Label(row, text="Velocidad", bg="#202020", fg="white").pack(side="left")
        ttk.Scale(
            row, from_=0.25, to=2.5, variable=self.speed,
            command=lambda value: self.command("speed", float(value))
        ).pack(side="left", fill="x", expand=True, padx=6)
        self.speed_label = tk.Label(row, bg="#202020", fg="white", width=7)
        self.speed_label.pack(side="left")
        self.slider = ttk.Scale(
            self, from_=0, to=1, variable=self.position,
            command=lambda value: self.command("seek", float(value))
        )
        self.slider.pack(fill="x", padx=4, pady=4)
        self.slider.bind("<ButtonPress-1>", self.begin_seek)
        self.slider.bind("<ButtonRelease-1>", self.end_seek)
        self.status = tk.Label(self, bg="#202020", fg="#f1fa8c", anchor="w", wraplength=520)
        self.status.pack(fill="x", padx=4)
        self.refresh()

    def command(self, action, value=None):
        try:
            self.mapper.piano_command(action, value)
        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror("Piano MIDI", str(error), parent=self.winfo_toplevel())

    def begin_seek(self, _event=None):
        self.seeking = True

    def end_seek(self, _event=None):
        self.command("seek", self.position.get())
        self.seeking = False

    @staticmethod
    def time_label(seconds):
        minutes, ticks = divmod(max(0, round(seconds * 100)), 6000)
        return f"{minutes:02d}:{ticks / 100:05.2f}"

    def refresh(self):
        state = self.mapper.piano_session.get_state()
        self.slider.configure(to=max(state["duration"], 0.01))
        if not self.seeking:
            self.position.set(state["position"])
        self.speed.set(state["speed"])
        self.sound.set(state["sound_enabled"])
        self.speed_label.configure(text=f'{state["speed"]:.2f}x')
        mode = "Play" if state["playing"] else "Pausa"
        self.status.configure(text=(
            f'{mode} | {self.time_label(state["position"])} / '
            f'{self.time_label(state["duration"])}'
            + (f'\n{state["error"]}' if state["error"] else "")
        ))
        self.after_id = self.after(100, self.refresh)

    def open_audio_settings(self):
        if hasattr(self.mapper, "open_piano_settings"):
            self.mapper.open_piano_settings(initial_tab="audio")

    def destroy(self):
        if self.after_id is not None:
            self.after_cancel(self.after_id)
            self.after_id = None
        super().destroy()
