import copy
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from piano.score_model import (
    MEASURES_PER_SYSTEM,
    NOTE_TYPE_MAP,
    NOTE_TYPES,
    beats_per_measure,
    beats_per_page,
    copy_score,
    default_score,
    sanitize_score,
    score_summary,
    systems_per_page
)


_NATURAL_PITCHES = [
    pitch for pitch in range(0, 128)
    if pitch % 12 in (0, 2, 4, 5, 7, 9, 11)
]
_NATURAL_INDEX = {pitch: index for index, pitch in enumerate(_NATURAL_PITCHES)}
OFICIO_PAGE_ASPECT = 216.0 / 330.0


def _pitch_from_steps(base_pitch, steps):
    base = _NATURAL_INDEX.get(base_pitch, _NATURAL_INDEX[60])
    index = max(0, min(len(_NATURAL_PITCHES) - 1, base + steps))
    return _NATURAL_PITCHES[index]


def _steps_from_pitch(base_pitch, pitch):
    base = _NATURAL_INDEX.get(base_pitch, _NATURAL_INDEX[60])
    closest = min(_NATURAL_PITCHES, key=lambda value: abs(value - pitch))
    return _NATURAL_INDEX[closest] - base


class ScoreEditorDialog:
    def __init__(self, parent, score, on_save):
        self.on_save = on_save
        self.score = copy_score(score)
        self.note_type_keys = [item[0] for item in NOTE_TYPES]
        self.note_type_label_by_key = {item[0]: item[1] for item in NOTE_TYPES}
        self.note_type_key_by_label = {item[1]: item[0] for item in NOTE_TYPES}
        self.current_page = 0
        self.canvas_geometry = []
        self.window = tk.Toplevel(parent)
        self.window.title("Editor de partitura")
        self.window.transient(parent)
        self.window.configure(bg="#1f1f1f")
        self.window.geometry("980x760")
        self.window.minsize(860, 680)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self._build()
        self._refresh_page_controls()
        self.redraw()
        self.window.grab_set()
        self.window.focus_force()

    def _build(self):
        header = tk.Frame(self.window, bg="#1f1f1f")
        header.pack(fill="x", padx=10, pady=(10, 4))

        tk.Label(header, text="Nombre", bg="#1f1f1f", fg="white").grid(row=0, column=0, padx=4, pady=4, sticky="w")
        self.name_var = tk.StringVar(value=self.score.get("name", "Partitura"))
        tk.Entry(header, textvariable=self.name_var, width=26).grid(row=0, column=1, padx=4, pady=4, sticky="w")

        tk.Label(header, text="Tempo", bg="#1f1f1f", fg="white").grid(row=0, column=2, padx=4, pady=4, sticky="w")
        self.tempo_var = tk.IntVar(value=int(self.score.get("tempo", 120)))
        ttk.Spinbox(header, from_=20, to=280, textvariable=self.tempo_var, width=7).grid(row=0, column=3, padx=4, pady=4, sticky="w")

        tk.Label(header, text="Compás", bg="#1f1f1f", fg="white").grid(row=0, column=4, padx=4, pady=4, sticky="w")
        time_signature = self.score.get("time_signature", [4, 4])
        self.measure_num_var = tk.IntVar(value=int(time_signature[0]))
        self.measure_den_var = tk.IntVar(value=int(time_signature[1]))
        compas = tk.Frame(header, bg="#1f1f1f")
        compas.grid(row=0, column=5, padx=4, pady=4, sticky="w")
        ttk.Spinbox(compas, from_=1, to=12, textvariable=self.measure_num_var, width=5).pack(side="left")
        tk.Label(compas, text="/", bg="#1f1f1f", fg="white").pack(side="left", padx=4)
        ttk.Combobox(compas, values=(1, 2, 4, 8, 16, 32, 64), state="readonly", textvariable=self.measure_den_var, width=5).pack(side="left")

        tk.Label(header, text="Clave", bg="#1f1f1f", fg="white").grid(row=0, column=6, padx=4, pady=4, sticky="w")
        tk.Label(header, text="Estándar (Sol/Fa)", bg="#1f1f1f", fg="#9fd7ff").grid(row=0, column=7, padx=4, pady=4, sticky="w")

        tk.Label(header, text="Figura", bg="#1f1f1f", fg="white").grid(row=1, column=0, padx=4, pady=4, sticky="w")
        self.note_type_var = tk.StringVar(value=self.note_type_label_by_key["quarter"])
        ttk.Combobox(
            header,
            values=[item[1] for item in NOTE_TYPES],
            textvariable=self.note_type_var,
            state="readonly",
            width=24
        ).grid(row=1, column=1, columnspan=2, padx=4, pady=4, sticky="w")

        tk.Label(
            header,
            text="Click izquierdo: agregar | Click derecho: eliminar nota cercana",
            bg="#1f1f1f",
            fg="#f1fa8c"
        ).grid(row=1, column=3, columnspan=5, padx=6, pady=4, sticky="w")

        page_row = tk.Frame(self.window, bg="#1f1f1f")
        page_row.pack(fill="x", padx=10, pady=(0, 8))
        tk.Button(page_row, text="◀ Página", command=self.prev_page).pack(side="left", padx=4)
        self.page_label = tk.Label(page_row, bg="#1f1f1f", fg="white")
        self.page_label.pack(side="left", padx=8)
        tk.Button(page_row, text="Página ▶", command=self.next_page).pack(side="left", padx=4)
        tk.Button(page_row, text="Nueva hoja", command=self.add_page).pack(side="left", padx=12)

        self.canvas = tk.Canvas(
            self.window,
            bg="white",
            highlightthickness=1,
            highlightbackground="#999999"
        )
        self.canvas.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.canvas.bind("<Configure>", lambda _event: self.redraw())
        self.canvas.bind("<Button-1>", self.on_left_click)
        self.canvas.bind("<Button-3>", self.on_right_click)

        actions = tk.Frame(self.window, bg="#1f1f1f")
        actions.pack(fill="x", padx=10, pady=(0, 10))
        tk.Button(actions, text="Guardar partitura", command=self.save).pack(side="right", padx=4)
        tk.Button(actions, text="Cancelar", command=self.close).pack(side="right", padx=4)

    def _page_count(self):
        explicit = self.score.get("page_count", 1)
        try:
            pages = max(1, int(explicit))
        except (TypeError, ValueError):
            pages = 1
        events = self.score.get("events", [])
        if not events:
            return pages
        return max(pages, max(event.get("page", 0) for event in events) + 1)

    def _refresh_page_controls(self):
        pages = self._page_count()
        self.current_page = max(0, min(self.current_page, pages - 1))
        systems = systems_per_page(self.score)
        self.page_label.configure(
            text=f"Hoja {self.current_page + 1} de {pages} ({systems} sistemas)"
        )

    def prev_page(self):
        self.current_page = max(0, self.current_page - 1)
        self._refresh_page_controls()
        self.redraw()

    def next_page(self):
        self.current_page = min(self._page_count() - 1, self.current_page + 1)
        self._refresh_page_controls()
        self.redraw()

    def add_page(self):
        next_page = self._page_count() + 1
        self.score["page_count"] = next_page
        self.current_page = next_page - 1
        self._refresh_page_controls()
        self.redraw()

    def _time_signature(self):
        numerator = max(1, min(12, int(self.measure_num_var.get())))
        denominator = int(self.measure_den_var.get())
        if denominator not in (1, 2, 4, 8, 16, 32, 64):
            denominator = 4
        return [numerator, denominator]

    def _system_from_y(self, y):
        for geometry in self.canvas_geometry:
            if geometry["top"] <= y <= geometry["bottom"]:
                return geometry
        return None

    def _beat_from_x(self, geometry, x):
        x_left = geometry["x_left"]
        x_right = geometry["x_right"]
        span = max(1.0, x_right - x_left)
        ratio = max(0.0, min(1.0, (x - x_left) / span))
        beats_in_system = geometry["beats_in_system"]
        raw_beat = ratio * beats_in_system
        note_key = self.note_type_key_by_label.get(self.note_type_var.get(), "quarter")
        snap = NOTE_TYPE_MAP[note_key]["beats"]
        return round(round(raw_beat / snap) * snap, 4)

    @staticmethod
    def _staff_pitch(geometry, y):
        spacing = geometry["line_spacing"]
        treble_bottom = geometry["treble_bottom"]
        bass_bottom = geometry["bass_bottom"]
        if y <= geometry["divider"]:
            steps = round((treble_bottom - y) / (spacing / 2.0))
            return "treble", _pitch_from_steps(64, steps)
        steps = round((bass_bottom - y) / (spacing / 2.0))
        return "bass", _pitch_from_steps(43, steps)

    def _event_visual_position(self, event):
        signature = self._time_signature()
        measure_beats = beats_per_measure(signature)
        systems = systems_per_page(self.score)
        beats_in_system = measure_beats * MEASURES_PER_SYSTEM
        events_page = int(event.get("page", 0))
        if events_page != self.current_page:
            return None
        system = int(event.get("start_beat", 0.0) // beats_in_system)
        if system < 0 or system >= systems:
            return None
        if system >= len(self.canvas_geometry):
            return None
        geometry = self.canvas_geometry[system]
        beat = float(event.get("start_beat", 0.0)) - system * beats_in_system
        ratio = beat / max(0.001, beats_in_system)
        x = geometry["x_left"] + ratio * (geometry["x_right"] - geometry["x_left"])
        if NOTE_TYPE_MAP.get(event.get("note_type"), {}).get("is_rest"):
            y = geometry["divider"]
        elif event.get("staff") == "bass":
            steps = _steps_from_pitch(43, int(event.get("pitch", 50)))
            y = geometry["bass_bottom"] - steps * (geometry["line_spacing"] / 2.0)
        else:
            steps = _steps_from_pitch(64, int(event.get("pitch", 64)))
            y = geometry["treble_bottom"] - steps * (geometry["line_spacing"] / 2.0)
        return x, y

    def redraw(self):
        self.canvas.delete("all")
        self.canvas_geometry = []
        width = max(760, self.canvas.winfo_width())
        height = max(500, self.canvas.winfo_height())
        systems = systems_per_page(self.score)
        pad = 18
        available_width = max(240.0, width - 2 * pad)
        available_height = max(240.0, height - 2 * pad)
        page_width = min(available_width, available_height * OFICIO_PAGE_ASPECT)
        page_height = page_width / OFICIO_PAGE_ASPECT
        if page_height > available_height:
            page_height = available_height
            page_width = page_height * OFICIO_PAGE_ASPECT
        page_left = (width - page_width) / 2.0
        page_top = (height - page_height) / 2.0
        page_right = page_left + page_width
        page_bottom = page_top + page_height
        self.canvas.create_rectangle(
            0, 0, width, height,
            fill="#dbe2ea",
            outline=""
        )
        self.canvas.create_rectangle(
            page_left,
            page_top,
            page_right,
            page_bottom,
            fill="white",
            outline="#999999",
            width=1
        )

        top = page_top + max(26, page_height * 0.06)
        bottom = page_bottom - max(18, page_height * 0.04)
        system_height = (bottom - top) / systems
        signature = self._time_signature()
        measure_beats = beats_per_measure(signature)
        beats_in_system = measure_beats * MEASURES_PER_SYSTEM

        self.canvas.create_text(
            page_left + page_width / 2.0,
            page_top + 14,
            text=f"{self.name_var.get().strip() or 'Partitura'} - Tempo {self.tempo_var.get()} - Compás {signature[0]}/{signature[1]}",
            fill="#333333",
            font=("Arial", 11, "bold")
        )

        x_left = page_left + max(64, page_width * 0.1)
        x_right = page_right - max(24, page_width * 0.04)
        clef_gap_factor = 2.8

        for index in range(systems):
            y0 = top + index * system_height
            y1 = y0 + system_height - 6
            line_spacing = max(4.0, min(12.0, (y1 - y0) / 12.6))

            treble_top = y0 + line_spacing * 0.8
            treble_bottom = treble_top + 4 * line_spacing
            bass_top = treble_bottom + clef_gap_factor * line_spacing
            bass_bottom = bass_top + 4 * line_spacing
            divider = (treble_bottom + bass_top) / 2.0
            for line_index in range(5):
                y_line = treble_top + line_index * line_spacing
                self.canvas.create_line(x_left, y_line, x_right, y_line, fill="#454545")
                y_line = bass_top + line_index * line_spacing
                self.canvas.create_line(x_left, y_line, x_right, y_line, fill="#454545")

            total_beats = int(round(beats_in_system))
            for beat_index in range(total_beats + 1):
                ratio = beat_index / max(1, total_beats)
                x = x_left + ratio * (x_right - x_left)
                color = "#7a7a7a" if beat_index % int(max(1, measure_beats)) == 0 else "#d2d2d2"
                self.canvas.create_line(x, treble_top, x, bass_bottom, fill=color, dash=() if color == "#7a7a7a" else (2, 3))

            self.canvas.create_text(
                page_left + 24,
                divider,
                text=f"S{index + 1}",
                fill="#666666",
                font=("Arial", 9, "bold")
            )
            self.canvas_geometry.append({
                "top": y0,
                "bottom": y1,
                "x_left": x_left,
                "x_right": x_right,
                "line_spacing": line_spacing,
                "treble_bottom": treble_bottom,
                "bass_bottom": bass_bottom,
                "divider": divider,
                "beats_in_system": beats_in_system
            })

        for event in self.score.get("events", []):
            position = self._event_visual_position(event)
            if position is None:
                continue
            x, y = position
            info = NOTE_TYPE_MAP.get(event.get("note_type"), NOTE_TYPE_MAP["quarter"])
            if info["is_rest"]:
                self.canvas.create_text(x, y, text="R", fill="#6d2fb8", font=("Arial", 10, "bold"))
            else:
                self.canvas.create_oval(x - 5, y - 4, x + 5, y + 4, fill="#111111", outline="#111111")

    def on_left_click(self, event):
        geometry = self._system_from_y(event.y)
        if geometry is None:
            return
        note_key = self.note_type_key_by_label.get(self.note_type_var.get(), "quarter")
        info = NOTE_TYPE_MAP[note_key]
        beat = self._beat_from_x(geometry, event.x)
        system_index = self.canvas_geometry.index(geometry)
        absolute_beat = system_index * geometry["beats_in_system"] + beat
        staff, pitch = self._staff_pitch(geometry, event.y)
        if info["is_rest"]:
            pitch = None
        new_event = {
            "id": f"{self.score['id']}-evt-{len(self.score.get('events', [])) + 1}",
            "page": self.current_page,
            "start_beat": round(absolute_beat, 4),
            "duration_beats": info["beats"],
            "note_type": note_key,
            "staff": staff,
            "pitch": pitch,
            "velocity": 84
        }
        self.score.setdefault("events", []).append(new_event)
        self.score["events"] = sorted(
            self.score["events"],
            key=lambda item: (item.get("page", 0), item.get("start_beat", 0.0), item.get("id", ""))
        )
        self.redraw()

    def on_right_click(self, event):
        closest_index = None
        closest_distance = 18.0
        for index, note in enumerate(self.score.get("events", [])):
            position = self._event_visual_position(note)
            if position is None:
                continue
            x, y = position
            distance = ((event.x - x) ** 2 + (event.y - y) ** 2) ** 0.5
            if distance < closest_distance:
                closest_index = index
                closest_distance = distance
        if closest_index is not None:
            self.score["events"].pop(closest_index)
            self.redraw()

    def save(self):
        try:
            tempo = int(self.tempo_var.get())
        except (TypeError, ValueError):
            messagebox.showerror("Partitura", "Tempo inválido.", parent=self.window)
            return
        name = self.name_var.get().strip() or "Partitura"
        score = sanitize_score({
            "id": self.score["id"],
            "name": name,
            "tempo": tempo,
            "time_signature": self._time_signature(),
            "systems_per_page": systems_per_page(self.score),
            "page_count": self._page_count(),
            "key_signature": "C",
            "events": self.score.get("events", [])
        })
        self.on_save(score)
        self.close()

    def close(self):
        try:
            if self.window.winfo_exists():
                self.window.grab_release()
                self.window.destroy()
        except tk.TclError:
            pass


class ScoreLibraryDialog:
    def __init__(self, parent, session, on_changed):
        self.parent = parent
        self.session = session
        self.on_changed = on_changed
        self.window = tk.Toplevel(parent)
        self.window.title("Partituras del proyecto")
        self.window.transient(parent)
        self.window.configure(bg="#1f1f1f")
        self.window.geometry("640x420")
        self.window.minsize(560, 360)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self._build()
        self.refresh()
        self.window.grab_set()
        self.window.focus_force()

    def _build(self):
        frame = tk.Frame(self.window, bg="#1f1f1f")
        frame.pack(fill="both", expand=True, padx=10, pady=10)
        tk.Label(
            frame,
            text="Partituras del proyecto (una partitura puede tener muchas hojas)",
            bg="#1f1f1f",
            fg="white",
            anchor="w"
        ).pack(fill="x", pady=(0, 6))
        self.listbox = tk.Listbox(
            frame,
            bg="#111111",
            fg="white",
            selectbackground="#2d6cdf",
            exportselection=False
        )
        self.listbox.pack(fill="both", expand=True)
        buttons = tk.Frame(frame, bg="#1f1f1f")
        buttons.pack(fill="x", pady=(8, 0))
        tk.Button(buttons, text="Crear partitura", command=self.create_score).pack(side="left", padx=4)
        tk.Button(buttons, text="Usar seleccionada", command=self.use_score).pack(side="left", padx=4)
        tk.Button(buttons, text="Editar seleccionada", command=self.edit_score).pack(side="left", padx=4)
        tk.Button(buttons, text="Eliminar", command=self.delete_score).pack(side="left", padx=4)
        tk.Button(buttons, text="Cerrar", command=self.close).pack(side="right", padx=4)

    def refresh(self):
        self.catalog = self.session.score_catalog()
        self.listbox.delete(0, tk.END)
        for score in self.catalog["scores"]:
            summary = score_summary(score)
            active = " (activa)" if summary["id"] == self.catalog["active_score_id"] else ""
            self.listbox.insert(
                tk.END,
                f"{summary['name']} | {summary['tempo']} BPM | {summary['time_signature'][0]}/{summary['time_signature'][1]} | {summary['pages']} hoja(s){active}"
            )
        if self.catalog["scores"]:
            self.listbox.selection_set(0)

    def _selected_score(self):
        selection = self.listbox.curselection()
        if not selection:
            return None
        return self.catalog["scores"][selection[0]]

    def create_score(self):
        name = simpledialog.askstring(
            "Partitura",
            "Nombre de la nueva partitura:",
            parent=self.window
        )
        if name is None:
            return
        score = self.session.create_score(name.strip() or "Partitura")

        def persist(edited):
            self.session.update_score(edited)
            self.session.save_project()
            self.refresh()
            self.on_changed()

        ScoreEditorDialog(self.window, score, persist)

    def edit_score(self):
        score = self._selected_score()
        if score is None:
            return

        def persist(edited):
            self.session.update_score(edited)
            self.session.save_project()
            self.refresh()
            self.on_changed()

        ScoreEditorDialog(self.window, score, persist)

    def use_score(self):
        score = self._selected_score()
        if score is None:
            return
        self.session.use_score(score["id"])
        self.session.save_project()
        self.refresh()
        self.on_changed()

    def delete_score(self):
        score = self._selected_score()
        if score is None:
            return
        if not messagebox.askyesno(
            "Partituras",
            "¿Eliminar la partitura seleccionada?",
            parent=self.window
        ):
            return
        self.session.delete_score(score["id"])
        self.session.save_project()
        self.refresh()
        self.on_changed()

    def close(self):
        try:
            if self.window.winfo_exists():
                self.window.grab_release()
                self.window.destroy()
        except tk.TclError:
            pass
