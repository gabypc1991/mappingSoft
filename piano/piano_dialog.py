import os
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

from piano.piano_renderer import note_name
from piano.piano_transport import PianoTransport


class PianoSettingsDialog:
    COLORS = (
        ("left_color", "Izquierda: anticipación"),
        ("left_upcoming_color", "Izquierda: próxima"),
        ("left_active_color", "Izquierda: activa"),
        ("left_black_upcoming_color", "Izquierda: próxima negra"),
        ("left_black_active_color", "Izquierda: activa negra"),
        ("right_color", "Derecha: anticipación"),
        ("right_upcoming_color", "Derecha: próxima"),
        ("right_active_color", "Derecha: activa"),
        ("right_black_upcoming_color", "Derecha: próxima negra"),
        ("right_black_active_color", "Derecha: activa negra"),
        ("incorrect_color", "Nota incorrecta")
    )

    def __init__(self, parent, mapper, session, initial_tab=None):
        self.mapper = mapper
        self.session = session
        self.settings = session.settings
        self.window = tk.Toplevel(parent)
        self.window.title("Piano Projection Trainer - Ajustes MIDI")
        self.window.configure(bg="#202020")
        self.window.transient(parent)
        self.window.geometry("760x700")
        self.window.minsize(620, 560)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<Escape>", lambda _event: self.close())
        self.track_list = None
        self.midi_files_list = None
        self.project_midis = []
        self.status_label = None
        self.key_width_vars = {}
        self.scene_var = tk.StringVar()
        self.keyboard_face_var = tk.StringVar()
        self.anticipation_face_var = tk.StringVar()
        self.width_canvas = None
        self.width_frame = None
        self._refreshing_tracks = False
        self.notebook = None
        self.audio_output_combo = None
        self.audio_output_var = tk.StringVar()
        self.audio_output_values = []
        self.audio_enabled_var = tk.BooleanVar(value=self.settings.sound_enabled)
        self.audio_muted_var = tk.BooleanVar(
            value=getattr(self.settings, "audio_muted", False)
        )
        self.audio_volume_var = tk.DoubleVar(
            value=float(getattr(self.settings, "audio_volume_percent", 100.0))
        )
        self._audio_tab = None

        self._build()
        self._refresh_midi()
        self._refresh_scene_choices()
        self.select_tab(initial_tab)
        self.window.grab_set()
        self.window.focus_force()

    def _build(self):
        notebook = ttk.Notebook(self.window)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        self.notebook = notebook

        midi_tab = tk.Frame(notebook, bg="#202020")
        hand_tab = tk.Frame(notebook, bg="#202020")
        keyboard_tab = tk.Frame(notebook, bg="#202020")
        anticipation_tab = tk.Frame(notebook, bg="#202020")
        audio_tab = tk.Frame(notebook, bg="#202020")
        mapping_tab = tk.Frame(notebook, bg="#202020")
        notebook.add(midi_tab, text="MIDI")
        notebook.add(hand_tab, text="Manos")
        notebook.add(keyboard_tab, text="Teclado")
        notebook.add(anticipation_tab, text="Anticipación")
        notebook.add(audio_tab, text="Audio")
        notebook.add(mapping_tab, text="Mapping")
        self._audio_tab = audio_tab

        self._build_midi_tab(midi_tab)
        self._build_hands_tab(hand_tab)
        self._build_keyboard_tab(keyboard_tab)
        self._build_anticipation_tab(anticipation_tab)
        self._build_audio_tab(audio_tab)
        self._build_mapping_tab(mapping_tab)

        actions = tk.Frame(self.window, bg="#202020")
        actions.pack(fill="x", padx=10, pady=(0, 10))
        tk.Button(
            actions,
            text="Guardar ajustes",
            command=self._save
        ).pack(side="right", padx=4)
        tk.Button(
            actions,
            text="Cerrar",
            command=self.close
        ).pack(side="right", padx=4)

    def _label(self, parent, text, row, column=0):
        tk.Label(
            parent,
            text=text,
            bg="#202020",
            fg="white",
            anchor="w"
        ).grid(row=row, column=column, sticky="w", padx=6, pady=4)

    def _build_midi_tab(self, parent):
        parent.grid_columnconfigure(1, weight=1)
        tk.Button(
            parent,
            text="Agregar MIDI…",
            command=self._import_midi
        ).grid(row=0, column=0, padx=6, pady=8, sticky="w")
        tk.Button(
            parent,
            text="Partituras…",
            command=self._open_scores
        ).grid(row=0, column=1, padx=6, pady=8, sticky="w")
        tk.Button(
            parent,
            text="Quitar MIDI",
            command=self._clear_midi
        ).grid(row=0, column=2, padx=6, pady=8, sticky="w")
        self.status_label = tk.Label(
            parent,
            text="No hay archivo MIDI",
            bg="#202020",
            fg="#f1fa8c",
            justify="left",
            anchor="w"
        )
        self.status_label.grid(
            row=1, column=0, columnspan=3, sticky="ew", padx=6, pady=6
        )
        self._label(parent, "MIDIs del proyecto:", 2)
        self.midi_files_list = tk.Listbox(
            parent,
            selectmode=tk.SINGLE,
            height=5,
            bg="#111111",
            fg="white",
            selectbackground="#2d6cdf",
            activestyle="none",
            exportselection=False
        )
        self.midi_files_list.grid(
            row=3, column=0, columnspan=3, sticky="nsew", padx=6, pady=(0, 6)
        )
        midi_actions = tk.Frame(parent, bg="#202020")
        midi_actions.grid(row=4, column=0, columnspan=3, sticky="w", padx=6, pady=(0, 6))
        tk.Button(
            midi_actions,
            text="Usar MIDI seleccionado",
            command=self._use_selected_midi
        ).pack(side="left", padx=4)
        tk.Button(
            midi_actions,
            text="Eliminar archivo MIDI",
            command=self._delete_selected_midi
        ).pack(side="left", padx=4)
        tk.Button(
            midi_actions,
            text="Renombrar archivo MIDI",
            command=self._rename_selected_midi
        ).pack(side="left", padx=4)
        self.track_list = tk.Listbox(
            parent,
            selectmode=tk.EXTENDED,
            height=12,
            bg="#111111",
            fg="white",
            selectbackground="#2d6cdf",
            activestyle="none",
            exportselection=False
        )
        self.track_list.grid(
            row=5, column=0, columnspan=3, sticky="nsew", padx=6, pady=6
        )
        self.track_list.bind("<<ListboxSelect>>", self._tracks_changed)
        parent.grid_rowconfigure(5, weight=1)

        transport = PianoTransport(parent, self.mapper)
        transport.grid(row=6, column=0, columnspan=3, sticky="ew", padx=6, pady=6)

    def _build_hands_tab(self, parent):
        parent.grid_columnconfigure(1, weight=1)
        self._label(parent, "La mano izquierda llega hasta la nota MIDI:", 0)
        self.left_max_var = tk.IntVar(value=self.settings.left_max_pitch)
        ttk.Spinbox(
            parent,
            from_=0,
            to=127,
            textvariable=self.left_max_var,
            width=8
        ).grid(row=0, column=1, sticky="w", padx=6, pady=4)
        self._label(parent, "Las notas superiores se asignan a la mano derecha.", 1)

        self._label(parent, "Corregir asignación por nota:", 2)
        self.manual_pitch_var = tk.IntVar(value=60)
        ttk.Combobox(
            parent,
            textvariable=self.manual_pitch_var,
            values=list(range(128)),
            state="readonly",
            width=10
        ).grid(row=2, column=1, sticky="w", padx=6, pady=4)
        self.manual_hand_var = tk.StringVar(value="Automático")
        ttk.Combobox(
            parent,
            textvariable=self.manual_hand_var,
            values=("Automático", "Izquierda", "Derecha"),
            state="readonly",
            width=14
        ).grid(row=2, column=2, sticky="w", padx=6, pady=4)
        tk.Button(
            parent,
            text="Aplicar",
            command=self._set_manual_hand
        ).grid(row=2, column=3, padx=6, pady=4)

        self.manual_list = tk.Listbox(
            parent,
            height=14,
            bg="#111111",
            fg="white",
            selectbackground="#2d6cdf",
            exportselection=False
        )
        self.manual_list.grid(
            row=3, column=0, columnspan=3, sticky="nsew", padx=6, pady=6
        )
        tk.Button(
            parent,
            text="Quitar corrección seleccionada",
            command=self._remove_manual_hand
        ).grid(row=4, column=0, columnspan=2, sticky="w", padx=6, pady=6)
        parent.grid_rowconfigure(3, weight=1)
        self._refresh_manual_hands()

    def _build_keyboard_tab(self, parent):
        parent.grid_columnconfigure(1, weight=1)
        self.show_names_var = tk.BooleanVar(value=self.settings.show_note_names)
        self.show_numbers_var = tk.BooleanVar(value=self.settings.show_midi_numbers)
        self.progressive_upcoming_fill_var = tk.BooleanVar(
            value=getattr(self.settings, "keyboard_progressive_upcoming_fill", True)
        )
        self.notation_var = tk.StringVar(value=self.settings.note_notation)
        tk.Checkbutton(
            parent,
            text="Mostrar nombres de notas",
            variable=self.show_names_var,
            bg="#202020",
            fg="white",
            selectcolor="#111111",
            activebackground="#202020",
            activeforeground="white"
        ).grid(row=0, column=0, sticky="w", padx=6, pady=4)
        tk.Checkbutton(
            parent,
            text="Mostrar números MIDI",
            variable=self.show_numbers_var,
            bg="#202020",
            fg="white",
            selectcolor="#111111",
            activebackground="#202020",
            activeforeground="white"
        ).grid(row=0, column=1, sticky="w", padx=6, pady=4)
        tk.Checkbutton(
            parent,
            text="Relleno progresivo en teclas próximas",
            variable=self.progressive_upcoming_fill_var,
            bg="#202020",
            fg="white",
            selectcolor="#111111",
            activebackground="#202020",
            activeforeground="white"
        ).grid(row=1, column=0, columnspan=2, sticky="w", padx=6, pady=4)
        self._label(parent, "Nomenclatura:", 2)
        ttk.Combobox(
            parent,
            textvariable=self.notation_var,
            values=("C", "DO"),
            state="readonly",
            width=10
        ).grid(row=2, column=1, sticky="w", padx=6, pady=4)
        self._label(parent, "Rango MIDI del teclado:", 3)
        range_row = tk.Frame(parent, bg="#202020")
        range_row.grid(row=3, column=1, sticky="w")
        self.keyboard_min_var = tk.IntVar(value=self.settings.keyboard_min_pitch)
        self.keyboard_max_var = tk.IntVar(value=self.settings.keyboard_max_pitch)
        ttk.Spinbox(
            range_row, from_=0, to=127, textvariable=self.keyboard_min_var, width=6
        ).pack(side="left", padx=3)
        tk.Label(range_row, text="a", bg="#202020", fg="white").pack(side="left")
        ttk.Spinbox(
            range_row, from_=0, to=127, textvariable=self.keyboard_max_var, width=6
        ).pack(side="left", padx=3)

        self._label(parent, "Compensación afinación (+2 baja 2):", 4)
        self.keyboard_semitone_offset_var = tk.IntVar(
            value=getattr(self.settings, "keyboard_semitone_offset", 0)
        )
        ttk.Spinbox(
            parent,
            from_=-4,
            to=4,
            textvariable=self.keyboard_semitone_offset_var,
            width=8
        ).grid(row=4, column=1, sticky="w", padx=6, pady=4)

        self._label(parent, "Proporción horizontal por tecla:", 5)
        holder = tk.Frame(parent, bg="#202020")
        holder.grid(row=6, column=0, columnspan=2, sticky="nsew", padx=6, pady=6)
        parent.grid_rowconfigure(6, weight=1)
        self.width_canvas = tk.Canvas(
            holder, bg="#202020", highlightthickness=0, height=280
        )
        scrollbar = ttk.Scrollbar(
            holder, orient="vertical", command=self.width_canvas.yview
        )
        self.width_frame = tk.Frame(self.width_canvas, bg="#202020")
        self.width_frame.bind(
            "<Configure>",
            lambda _event: self.width_canvas.configure(
                scrollregion=self.width_canvas.bbox("all")
            )
        )
        self.width_canvas.create_window(
            (0, 0), window=self.width_frame, anchor="nw"
        )
        self.width_canvas.configure(yscrollcommand=scrollbar.set)
        self.width_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self._populate_key_widths()

        color_frame = tk.Frame(parent, bg="#202020")
        color_frame.grid(row=7, column=0, columnspan=2, sticky="ew", padx=4, pady=4)
        self.color_buttons = {}
        for index, (key, label) in enumerate(self.COLORS):
            button = tk.Button(
                color_frame,
                text=label,
                command=lambda setting=key: self._choose_color(setting)
            )
            button.grid(row=index // 3, column=index % 3, padx=4, pady=4, sticky="ew")
            self.color_buttons[key] = button
        self._refresh_color_buttons()

    def _build_anticipation_tab(self, parent):
        parent.grid_columnconfigure(1, weight=1)
        values = (
            ("anticipation_seconds", "Ventana de anticipación (s)", 0.25, 30, 0.25),
            ("anticipation_scale", "Escala temporal", 0.1, 5, 0.1),
            ("note_spacing", "Separación entre notas", 0.1, 4, 0.1),
            ("indicator_size", "Tamaño de indicadores", 0.1, 1, 0.05)
        )
        self.anticipation_vars = {}
        for row, (key, label, low, high, increment) in enumerate(values):
            self._label(parent, label, row)
            variable = tk.DoubleVar(value=getattr(self.settings, key))
            self.anticipation_vars[key] = variable
            ttk.Spinbox(
                parent,
                from_=low,
                to=high,
                increment=increment,
                textvariable=variable,
                width=12
            ).grid(row=row, column=1, sticky="w", padx=6, pady=4)
        row = len(values)
        self._label(parent, "Orientación:", row)
        self.orientation_var = tk.StringVar(
            value=self.settings.anticipation_orientation
        )
        ttk.Combobox(
            parent,
            textvariable=self.orientation_var,
            values=("vertical", "horizontal"),
            state="readonly",
            width=14
        ).grid(row=row, column=1, sticky="w", padx=6, pady=4)
        row += 1
        self._label(parent, "Zona de ingreso al teclado:", row)
        zone_value = int(getattr(self.settings, "keyboard_entry_zone_eighths", 4))
        self.entry_zone_var = tk.StringVar(value=f"{zone_value}/8")
        ttk.Combobox(
            parent,
            textvariable=self.entry_zone_var,
            values=tuple(f"{step}/8" for step in range(1, 8)),
            state="readonly",
            width=14
        ).grid(row=row, column=1, sticky="w", padx=6, pady=4)
        row += 1
        self._label(parent, "Separación mínima próximas notas (px):", row)
        self.upcoming_segment_gap_var = tk.IntVar(
            value=int(getattr(self.settings, "keyboard_upcoming_segment_gap_pixels", 1))
        )
        ttk.Spinbox(
            parent,
            from_=0,
            to=12,
            textvariable=self.upcoming_segment_gap_var,
            width=12
        ).grid(row=row, column=1, sticky="w", padx=6, pady=4)

    def _build_mapping_tab(self, parent):
        parent.grid_columnconfigure(1, weight=1)
        self._label(parent, "Escena:", 0)
        self.scene_combo = ttk.Combobox(
            parent, textvariable=self.scene_var, state="readonly"
        )
        self.scene_combo.grid(row=0, column=1, sticky="ew", padx=6, pady=4)
        self.scene_combo.bind("<<ComboboxSelected>>", self._refresh_scene_faces)

        self._label(parent, "Superficie del teclado:", 1)
        self.keyboard_face_combo = ttk.Combobox(
            parent, textvariable=self.keyboard_face_var, state="readonly"
        )
        self.keyboard_face_combo.grid(row=1, column=1, sticky="ew", padx=6, pady=4)
        tk.Button(
            parent,
            text="Asignar teclado",
            command=lambda: self._assign_surface("piano_keyboard")
        ).grid(row=1, column=2, padx=4, pady=4)
        tk.Button(
            parent,
            text="Crear superficie",
            command=lambda: self._create_surface("piano_keyboard")
        ).grid(row=1, column=3, padx=4, pady=4)

        self._label(parent, "Superficie de anticipación:", 2)
        self.anticipation_face_combo = ttk.Combobox(
            parent, textvariable=self.anticipation_face_var, state="readonly"
        )
        self.anticipation_face_combo.grid(row=2, column=1, sticky="ew", padx=6, pady=4)
        tk.Button(
            parent,
            text="Asignar anticipación",
            command=lambda: self._assign_surface("piano_anticipation")
        ).grid(row=2, column=2, padx=4, pady=4)
        tk.Button(
            parent,
            text="Crear superficie",
            command=lambda: self._create_surface("piano_anticipation")
        ).grid(row=2, column=3, padx=4, pady=4)

        tk.Label(
            parent,
            text=(
                "Las caras asignadas conservan los puntos y la perspectiva del mapping. "
                "Podés seleccionarlas y ajustar sus esquinas desde el editor."
            ),
            bg="#202020",
            fg="#cccccc",
            wraplength=600,
            justify="left"
        ).grid(row=3, column=0, columnspan=4, sticky="w", padx=6, pady=12)

    def _build_audio_tab(self, parent):
        parent.grid_columnconfigure(1, weight=1)
        tk.Checkbutton(
            parent,
            text="Habilitar acompañamiento MIDI",
            variable=self.audio_enabled_var,
            bg="#202020",
            fg="white",
            selectcolor="#111111",
            activebackground="#202020",
            activeforeground="white"
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=6, pady=6)

        self._label(parent, "Salida MIDI:", 1)
        self.audio_output_combo = ttk.Combobox(
            parent,
            textvariable=self.audio_output_var,
            state="readonly",
            width=56
        )
        self.audio_output_combo.grid(row=1, column=1, sticky="ew", padx=6, pady=4)
        tk.Button(
            parent,
            text="Actualizar salidas",
            command=self._refresh_audio_outputs
        ).grid(row=1, column=2, padx=6, pady=4)

        tk.Checkbutton(
            parent,
            text="Mute",
            variable=self.audio_muted_var,
            bg="#202020",
            fg="white",
            selectcolor="#111111",
            activebackground="#202020",
            activeforeground="white"
        ).grid(row=2, column=0, sticky="w", padx=6, pady=6)

        self._label(parent, "Volumen (%):", 3)
        ttk.Spinbox(
            parent,
            from_=0,
            to=100,
            increment=1,
            textvariable=self.audio_volume_var,
            width=10
        ).grid(row=3, column=1, sticky="w", padx=6, pady=4)
        tk.Label(
            parent,
            text=(
                "0% silencia la reproducción. 100% conserva la velocidad original de cada nota. "
                "La salida seleccionada se guarda aunque no esté disponible."
            ),
            bg="#202020",
            fg="#cccccc",
            wraplength=620,
            justify="left"
        ).grid(row=4, column=0, columnspan=3, sticky="w", padx=6, pady=10)
        self._refresh_audio_outputs()

    def _refresh_audio_outputs(self):
        if self.audio_output_combo is None:
            return
        outputs = list(self.session.list_audio_outputs())
        selected = str(getattr(self.settings, "audio_output_name", "") or "").strip()
        values = ["Automática (predeterminada)"]
        for name in outputs:
            if self.session.is_probably_silent_audio_output(name):
                values.append(f"{name} (reenvío)")
            else:
                values.append(name)
        if selected and selected not in outputs:
            values.append(f"{selected} (no disponible)")
        self.audio_output_values = values
        self.audio_output_combo["values"] = values
        if selected and selected in outputs:
            if self.session.is_probably_silent_audio_output(selected):
                self.audio_output_var.set(f"{selected} (reenvío)")
            else:
                self.audio_output_var.set(selected)
        elif selected:
            self.audio_output_var.set(f"{selected} (no disponible)")
        else:
            self.audio_output_var.set("Automática (predeterminada)")

    def _selected_audio_output_name(self):
        raw = str(self.audio_output_var.get() or "").strip()
        unavailable_suffix = " (no disponible)"
        relay_suffix = " (reenvío)"
        if not raw or raw == "Automática (predeterminada)":
            return ""
        if raw.endswith(unavailable_suffix):
            return raw[:-len(unavailable_suffix)].strip()
        if raw.endswith(relay_suffix):
            return raw[:-len(relay_suffix)].strip()
        return raw

    def select_tab(self, tab_name):
        if self.notebook is None:
            return
        target = str(tab_name or "").strip().lower()
        if target == "audio" and self._audio_tab is not None:
            self.notebook.select(self._audio_tab)

    def _populate_key_widths(self):
        for child in self.width_frame.winfo_children():
            child.destroy()
        self.key_width_vars.clear()
        for pitch in range(21, 109):
            row = pitch - 21
            tk.Label(
                self.width_frame,
                text=f"{pitch}  {note_name(pitch, self.settings.note_notation)}",
                bg="#202020",
                fg="white",
                width=12,
                anchor="w"
            ).grid(row=row, column=0, padx=4, pady=1)
            value = tk.DoubleVar(
                value=float(self.settings.key_widths.get(str(pitch), 1.0))
            )
            self.key_width_vars[pitch] = value
            ttk.Spinbox(
                self.width_frame,
                from_=0.25,
                to=4.0,
                increment=0.05,
                textvariable=value,
                width=9
            ).grid(row=row, column=1, padx=4, pady=1)
            tk.Button(
                self.width_frame,
                text="Restablecer",
                command=lambda note=pitch: self.key_width_vars[note].set(1.0)
            ).grid(row=row, column=2, padx=4, pady=1)

    def _refresh_midi(self):
        self._refresh_project_midis()
        midi = self.session.midi_file
        self.track_list.delete(0, tk.END)
        state = self.session.get_state()
        if self.session.source_mode == "score" and self.session.active_score_id:
            self.track_list.insert(
                tk.END,
                "La fuente activa es una partitura."
            )
            self.track_list.configure(state="disabled")
            source_name = state.get("source_name", "Partitura")
            self.status_label.configure(
                text=(
                    f"Partitura activa: {source_name}\n"
                    f"Duración: {self._time_label(state['duration'])}"
                )
            )
            return
        self.track_list.configure(state="normal")
        if midi is None:
            label = self.session.load_warning or "No hay archivo MIDI"
            if self.session.scores:
                label += "\nPodés usar una partitura desde Partituras…"
            self.status_label.configure(text=label)
            return
        self.status_label.configure(
            text=(
                f"{os.path.basename(getattr(midi, 'path', 'MIDI'))}\n"
                f"Formato {midi.format} | {len(midi.tracks)} pistas | "
                f"{len(midi.notes)} notas | {len(midi.chords)} acordes | "
                f"{self._time_label(midi.duration)}"
            )
        )
        selected = set(self.settings.selected_tracks)
        if not selected:
            selected = {track.index for track in midi.tracks}
        self._refreshing_tracks = True
        for track in midi.tracks:
            channels = ", ".join(str(channel + 1) for channel in track.channels) or "—"
            self.track_list.insert(
                tk.END,
                f"{track.index + 1}. {track.name} | canales {channels} | {track.note_count} notas"
            )
            if track.index in selected:
                self.track_list.selection_set(track.index)
        self._refreshing_tracks = False

    def _refresh_project_midis(self):
        if self.midi_files_list is None:
            return
        self.project_midis = self.session.list_project_midis()
        self.midi_files_list.delete(0, tk.END)
        current = self.settings.midi_file
        selected_index = None
        for index, path in enumerate(self.project_midis):
            marker = " ✓" if path == current and self.session.source_mode == "midi" else ""
            self.midi_files_list.insert(
                tk.END,
                f"{os.path.basename(path)}{marker}"
            )
            if path == current:
                selected_index = index
        if selected_index is not None:
            self.midi_files_list.selection_set(selected_index)
        elif self.project_midis:
            self.midi_files_list.selection_set(0)

    def _selected_project_midi(self):
        if self.midi_files_list is None:
            return None
        selection = self.midi_files_list.curselection()
        if not selection:
            return None
        index = selection[0]
        if not 0 <= index < len(self.project_midis):
            return None
        return self.project_midis[index]

    def _open_scores(self):
        from piano.score_editor import ScoreLibraryDialog

        def on_changed():
            self._refresh_midi()
            self.mapper.redraw()
            if self.mapper.player_windows and not self.mapper.execution_mode:
                self.mapper.show_edit_outputs()

        ScoreLibraryDialog(self.window, self.session, on_changed)

    @staticmethod
    def _time_label(seconds):
        seconds = max(0, int(seconds))
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    def _import_midi(self):
        path = filedialog.askopenfilename(
            parent=self.window,
            title="Seleccionar archivo MIDI",
            filetypes=[("Archivos MIDI", "*.mid *.midi")]
        )
        if not path:
            return
        suggested_name = os.path.basename(path)
        target_name = simpledialog.askstring(
            "Piano MIDI",
            "Nombre del archivo en la biblioteca:",
            initialvalue=suggested_name,
            parent=self.window
        )
        if target_name is None:
            return
        target_name = target_name.strip() or suggested_name
        try:
            self.session.import_midi(path, target_name=target_name)
            self._refresh_midi()
        except (OSError, ValueError) as error:
            messagebox.showerror("Piano MIDI", str(error), parent=self.window)

    def _clear_midi(self):
        self.session.clear_midi()
        self._refresh_midi()

    def _use_selected_midi(self):
        midi_file = self._selected_project_midi()
        if midi_file is None:
            messagebox.showinfo(
                "Piano MIDI",
                "Seleccioná un archivo MIDI del proyecto.",
                parent=self.window
            )
            return
        try:
            self.session.use_project_midi(midi_file)
            self._refresh_midi()
            self.mapper.redraw()
        except (OSError, ValueError) as error:
            messagebox.showerror("Piano MIDI", str(error), parent=self.window)

    def _delete_selected_midi(self):
        midi_file = self._selected_project_midi()
        if midi_file is None:
            messagebox.showinfo(
                "Piano MIDI",
                "Seleccioná un archivo MIDI del proyecto.",
                parent=self.window
            )
            return
        if not messagebox.askyesno(
            "Piano MIDI",
            f"¿Eliminar {os.path.basename(midi_file)} del proyecto?",
            parent=self.window
        ):
            return
        try:
            self.session.delete_project_midi(midi_file)
            self._refresh_midi()
            self.mapper.redraw()
        except (OSError, ValueError) as error:
            messagebox.showerror("Piano MIDI", str(error), parent=self.window)

    def _rename_selected_midi(self):
        midi_file = self._selected_project_midi()
        if midi_file is None:
            messagebox.showinfo(
                "Piano MIDI",
                "Seleccioná un archivo MIDI del proyecto.",
                parent=self.window
            )
            return
        suggested_name = os.path.basename(midi_file)
        target_name = simpledialog.askstring(
            "Piano MIDI",
            "Nuevo nombre del archivo MIDI:",
            initialvalue=suggested_name,
            parent=self.window
        )
        if target_name is None:
            return
        target_name = target_name.strip() or suggested_name
        try:
            self.session.rename_project_midi(midi_file, target_name)
            self.session.save_project()
            self._refresh_midi()
            self.mapper.redraw()
        except (OSError, ValueError) as error:
            messagebox.showerror("Piano MIDI", str(error), parent=self.window)

    def _tracks_changed(self, _event=None):
        if self._refreshing_tracks or self.session.midi_file is None:
            return
        selection = self.track_list.curselection()
        if not selection:
            self._refreshing_tracks = True
            for track in self.session.midi_file.tracks:
                self.track_list.selection_set(track.index)
            self._refreshing_tracks = False
            selection = self.track_list.curselection()
        self.session.set_tracks(selection)

    def _refresh_manual_hands(self):
        self.manual_list.delete(0, tk.END)
        for pitch, hand in sorted(
            self.settings.manual_hands.items(),
            key=lambda item: int(item[0])
        ):
            hand_label = "izquierda" if hand == "left" else "derecha"
            self.manual_list.insert(
                tk.END,
                f"{pitch}  {note_name(int(pitch), self.settings.note_notation)} → {hand_label}"
            )

    def _set_manual_hand(self):
        pitch = int(self.manual_pitch_var.get())
        hand = self.manual_hand_var.get()
        manual = dict(self.settings.manual_hands)
        if hand == "Automático":
            manual.pop(str(pitch), None)
        else:
            manual[str(pitch)] = "left" if hand == "Izquierda" else "right"
        self.settings.update(manual_hands=manual)
        self._refresh_manual_hands()

    def _remove_manual_hand(self):
        selection = self.manual_list.curselection()
        if not selection:
            return
        pitch = self.manual_list.get(selection[0]).split()[0]
        manual = dict(self.settings.manual_hands)
        manual.pop(pitch, None)
        self.settings.update(manual_hands=manual)
        self._refresh_manual_hands()

    def _choose_color(self, key):
        color = colorchooser.askcolor(
            color=getattr(self.settings, key),
            parent=self.window,
            title="Seleccionar color"
        )[1]
        if color:
            self.settings.update(**{key: color})
            self._refresh_color_buttons()

    def _refresh_color_buttons(self):
        for key, button in self.color_buttons.items():
            button.configure(
                bg=getattr(self.settings, key),
                activebackground=getattr(self.settings, key)
            )

    def _refresh_scene_choices(self):
        scenes = self.mapper.scenes
        values = [f"{index + 1}. {scene.name}" for index, scene in enumerate(scenes)]
        self.scene_combo["values"] = values
        if scenes:
            current_index = scenes.index(self.mapper.current_scene) if self.mapper.current_scene in scenes else 0
            self.scene_var.set(values[current_index])
        self._refresh_scene_faces()

    def _selected_scene(self):
        value = self.scene_var.get()
        try:
            index = int(value.split(".", 1)[0]) - 1
            return self.mapper.scenes[index]
        except (ValueError, IndexError):
            return None

    def _refresh_scene_faces(self, _event=None):
        scene = self._selected_scene()
        if scene is None:
            return
        options = ["Sin asignar"]
        for index, face in enumerate(scene.faces):
            if face.content_source == "piano_keyboard":
                label = "Teclado MIDI"
            elif face.content_source == "piano_anticipation":
                label = "Anticipación MIDI"
            else:
                label = os.path.basename(face.filename) or "Cara vacía"
            options.append(f"{index + 1}. {label}")
        self.keyboard_face_combo["values"] = options
        self.anticipation_face_combo["values"] = options
        keyboard_index = next(
            (index for index, face in enumerate(scene.faces)
             if face.content_source == "piano_keyboard"),
            None
        )
        anticipation_index = next(
            (index for index, face in enumerate(scene.faces)
             if face.content_source == "piano_anticipation"),
            None
        )
        self.keyboard_face_var.set(
            options[keyboard_index + 1] if keyboard_index is not None else options[0]
        )
        self.anticipation_face_var.set(
            options[anticipation_index + 1]
            if anticipation_index is not None else options[0]
        )

    def _assign_surface(self, role):
        scene = self._selected_scene()
        if scene is None:
            return
        variable = (
            self.keyboard_face_var
            if role == "piano_keyboard"
            else self.anticipation_face_var
        )
        selected = variable.get()
        face_index = None
        if selected != "Sin asignar":
            try:
                face_index = int(selected.split(".", 1)[0]) - 1
            except ValueError:
                return
        self.mapper.assign_piano_surface(scene, face_index, role)
        self._refresh_scene_faces()

    def _create_surface(self, role):
        scene = self._selected_scene()
        if scene is None:
            return
        self.mapper.create_piano_surface(role, scene)
        self._refresh_scene_faces()

    def _save(self):
        try:
            if self.session.midi_file is not None:
                self.session.set_tracks(self.track_list.curselection())
            self.settings.update(
                left_max_pitch=int(self.left_max_var.get()),
                show_note_names=bool(self.show_names_var.get()),
                show_midi_numbers=bool(self.show_numbers_var.get()),
                keyboard_progressive_upcoming_fill=bool(self.progressive_upcoming_fill_var.get()),
                sound_enabled=bool(self.audio_enabled_var.get()),
                audio_output_name=self._selected_audio_output_name(),
                audio_muted=bool(self.audio_muted_var.get()),
                audio_volume_percent=float(self.audio_volume_var.get()),
                note_notation=self.notation_var.get(),
                keyboard_min_pitch=int(self.keyboard_min_var.get()),
                keyboard_max_pitch=int(self.keyboard_max_var.get()),
                keyboard_semitone_offset=int(self.keyboard_semitone_offset_var.get()),
                anticipation_orientation=self.orientation_var.get(),
                keyboard_entry_zone_eighths=int(self.entry_zone_var.get().split("/", 1)[0]),
                keyboard_upcoming_segment_gap_pixels=int(self.upcoming_segment_gap_var.get()),
                **{
                    key: variable.get()
                    for key, variable in self.anticipation_vars.items()
                },
                key_widths={
                    str(pitch): variable.get()
                    for pitch, variable in self.key_width_vars.items()
                }
            )
            self.session.apply_audio_preferences()
            self.session.save_project()
            if not self.mapper.save_project(notify=False):
                return
            self.mapper.redraw()
            if self.mapper.player_windows and not self.mapper.execution_mode:
                self.mapper.show_edit_outputs()
        except (OSError, TypeError, ValueError, RuntimeError) as error:
            messagebox.showerror("Piano MIDI", str(error), parent=self.window)
            return
        messagebox.showinfo(
            "Piano MIDI", "Ajustes guardados en el proyecto.",
            parent=self.window
        )

    def close(self):
        try:
            if self.window.winfo_exists():
                self.window.grab_release()
                self.window.destroy()
        except tk.TclError:
            pass
        self.mapper.piano_dialog = None
