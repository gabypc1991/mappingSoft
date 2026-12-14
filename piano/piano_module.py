import bisect
import copy
import json
import os
import shutil
import threading

from piano.anticipation_renderer import render_anticipation
from piano.midi_audio import MidiAudio
from piano.midi_engine import MidiEngine
from piano.midi_manager import load_midi_file
from piano.piano_renderer import render_keyboard, keyboard_upcoming_seconds, hand_for_pitch
from piano.piano_settings import PianoSettings
from piano.score_model import (
    DEFAULT_TEMPO,
    MEASURES_PER_SYSTEM,
    NOTE_TYPES,
    SYSTEMS_PER_PAGE,
    copy_score,
    default_score,
    sanitize_score,
    sanitize_scores,
    score_summary,
    score_to_notes
)


class PianoSession:
    def __init__(self, project_dir=None):
        self._lock = threading.RLock()
        self.project_dir = None
        self.settings = PianoSettings()
        self.midi_file = None
        self.engine = MidiEngine()
        self.load_warning = ""
        self._render_notes = ()
        self._note_starts = ()
        self._note_events = ()
        self._active_note_indices = set()
        self._event_cursor = 0
        self._last_frame_time = None
        self.audio = MidiAudio(self._audio_snapshot)
        self.scores = []
        self.active_score_id = None
        self.source_mode = "midi"
        self._loaded = False
        if project_dir:
            self.load_project(project_dir)

    @property
    def loaded(self):
        if self._loaded:
            return True
        if self.source_mode == "score":
            return self._active_score() is not None
        return self.midi_file is not None

    def _active_score(self):
        if not self.active_score_id:
            return None
        return next(
            (score for score in self.scores if score["id"] == self.active_score_id),
            None
        )

    def _set_source_mode(self, mode):
        self.source_mode = "score" if mode == "score" else "midi"

    def _midi_library_dir(self):
        if not self.project_dir:
            raise ValueError("Abrí un proyecto antes de administrar archivos MIDI.")
        directory = os.path.join(self.project_dir, "assets", "midi")
        os.makedirs(directory, exist_ok=True)
        return directory

    def _resolve_project_midi(self, midi_reference):
        if not isinstance(midi_reference, str) or not midi_reference.strip():
            raise ValueError("Seleccioná un archivo MIDI del proyecto.")
        reference = midi_reference.replace("\\", "/").strip().lstrip("/")
        if reference.startswith("assets/midi/"):
            relative = reference
        else:
            relative = "assets/midi/" + os.path.basename(reference)
        midi_dir = os.path.abspath(self._midi_library_dir())
        absolute = os.path.abspath(os.path.join(self.project_dir, relative))
        if absolute != midi_dir and not absolute.startswith(midi_dir + os.sep):
            raise ValueError("El archivo MIDI seleccionado está fuera del proyecto.")
        return relative, absolute

    def _use_project_midi_unlocked(self, relative_path, parsed=None):
        relative, absolute = self._resolve_project_midi(relative_path)
        if not os.path.isfile(absolute):
            raise FileNotFoundError(f"No se encontró el MIDI seleccionado: {relative}")
        if parsed is None:
            parsed = load_midi_file(absolute)
        self.stop()
        self.audio.error = ""
        self.midi_file = parsed
        self.settings.update(
            midi_file=relative.replace("\\", "/"),
            selected_tracks=[track.index for track in self.midi_file.tracks]
        )
        self.load_warning = ""
        self._set_source_mode("midi")
        self._apply_source()
        self.audio.request_reset()
        return self.midi_file

    def list_project_midis(self):
        with self._lock:
            if not self.project_dir:
                return []
            midi_dir = self._midi_library_dir()
            items = []
            for name in sorted(os.listdir(midi_dir)):
                extension = os.path.splitext(name)[1].lower()
                if extension in (".mid", ".midi"):
                    path = os.path.join(midi_dir, name)
                    if os.path.isfile(path):
                        items.append(f"assets/midi/{name}")
            return items

    def use_project_midi(self, midi_reference):
        with self._lock:
            return self._use_project_midi_unlocked(midi_reference)

    def _apply_source(self):
        selected = ()
        duration = 0.0
        self._loaded = False
        self.load_warning = self.load_warning or ""

        if self.source_mode == "score":
            score = self._active_score()
            if score is not None:
                selected, duration = score_to_notes(score)
                self._loaded = True
            else:
                self.active_score_id = None
        elif self.midi_file is not None:
            valid = {track.index for track in self.midi_file.tracks}
            selected_tracks = [
                track for track in self.settings.selected_tracks
                if track in valid
            ]
            if not selected_tracks:
                selected_tracks = [track.index for track in self.midi_file.tracks]
                self.settings.update(selected_tracks=selected_tracks)
            selected_index = set(selected_tracks)
            selected = tuple(
                note for note in self.midi_file.notes
                if note.track in selected_index and note.end > note.start
            )
            duration = self.midi_file.duration
            self._loaded = True

        self.engine = MidiEngine(duration)
        self._rebuild_schedule(selected)

    def load_project(self, project_dir):
        with self._lock:
            self.stop()
            self.audio.error = ""
            self.project_dir = os.path.abspath(project_dir)
            self.settings = PianoSettings()
            self.midi_file = None
            self.engine = MidiEngine()
            self.load_warning = ""
            self.scores = []
            self.active_score_id = None
            self._set_source_mode("midi")
            self._loaded = False
            self._rebuild_schedule(())
            path = os.path.join(self.project_dir, "piano.json")
            if not os.path.isfile(path):
                return
            with open(path, "r", encoding="utf-8") as source:
                data = json.load(source)
            settings_data = copy.deepcopy(data if isinstance(data, dict) else {})
            for key in ("scores", "active_score_id", "source_mode"):
                settings_data.pop(key, None)
            self.settings = PianoSettings(settings_data)
            self.scores = sanitize_scores(data.get("scores", []))
            stored_mode = data.get("source_mode", "midi")
            stored_score_id = data.get("active_score_id")
            if isinstance(stored_score_id, str):
                self.active_score_id = stored_score_id
            midi_path = self.settings.midi_file
            if midi_path:
                if not os.path.isabs(midi_path):
                    midi_path = os.path.join(self.project_dir, midi_path)
                if os.path.isfile(midi_path):
                    self.midi_file = load_midi_file(midi_path)
                    self.load_warning = ""
                else:
                    self.midi_file = None
                    self.load_warning = (
                        f"No se encontró el MIDI asociado: {midi_path}"
                    )
            self._set_source_mode(stored_mode)
            if self.source_mode == "score" and self._active_score() is None:
                self.active_score_id = self.scores[0]["id"] if self.scores else None
                if self.active_score_id is None:
                    self._set_source_mode("midi")
            self._apply_source()

    def save_project(self):
        with self._lock:
            if not self.project_dir:
                raise ValueError("Abrí un proyecto antes de guardar la configuración MIDI.")
            path = os.path.join(self.project_dir, "piano.json")
            temporary_path = path + ".tmp"
            payload = self.settings.to_dict()
            payload.update({
                "scores": copy.deepcopy(self.scores),
                "active_score_id": self.active_score_id or "",
                "source_mode": self.source_mode
            })
            with open(temporary_path, "w", encoding="utf-8") as target:
                json.dump(
                    payload,
                    target,
                    ensure_ascii=False,
                    indent=2
                )
            os.replace(temporary_path, path)

    def import_midi(self, source_path):
        extension = os.path.splitext(source_path)[1].lower()
        if extension not in (".mid", ".midi"):
            raise ValueError("Seleccioná un archivo .mid o .midi.")
        parsed = load_midi_file(source_path)
        if not self.project_dir:
            raise ValueError("Abrí un proyecto antes de importar un MIDI.")

        midi_dir = os.path.join(self.project_dir, "assets", "midi")
        os.makedirs(midi_dir, exist_ok=True)
        base_name = os.path.basename(source_path)
        destination = os.path.join(midi_dir, base_name)
        stem, suffix = os.path.splitext(base_name)
        version = 1
        while os.path.exists(destination) and os.path.normcase(destination) != os.path.normcase(source_path):
            destination = os.path.join(midi_dir, f"{stem}_{version:02d}{suffix}")
            version += 1
        if os.path.normcase(os.path.abspath(source_path)) != os.path.normcase(os.path.abspath(destination)):
            shutil.copy2(source_path, destination)

        relative = os.path.relpath(destination, self.project_dir).replace("\\", "/")
        with self._lock:
            mapped = parsed.__class__(
                path=os.path.abspath(destination),
                format=parsed.format,
                division=parsed.division,
                duration=parsed.duration,
                notes=parsed.notes,
                chords=parsed.chords,
                tracks=parsed.tracks
            )
            result = self._use_project_midi_unlocked(relative, parsed=mapped)
            self.settings.update(manual_hands={})
            return result

    def clear_midi(self):
        with self._lock:
            self.stop()
            self.audio.error = ""
            self.midi_file = None
            self.settings.update(midi_file="", selected_tracks=[], manual_hands={})
            self.load_warning = ""
            if self.source_mode == "midi":
                self._apply_source()

    def delete_project_midi(self, midi_reference):
        with self._lock:
            relative, absolute = self._resolve_project_midi(midi_reference)
            if not os.path.isfile(absolute):
                raise FileNotFoundError(f"No se encontró el MIDI seleccionado: {relative}")
            current_path = os.path.abspath(getattr(self.midi_file, "path", ""))
            if current_path and os.path.normcase(current_path) == os.path.normcase(absolute):
                self.midi_file = None
            if self.settings.midi_file == relative:
                self.settings.update(midi_file="", selected_tracks=[])
            os.remove(absolute)
            if self.source_mode == "midi":
                self._apply_source()

    def set_tracks(self, tracks):
        with self._lock:
            if self.midi_file is None:
                return
            valid = {track.index for track in self.midi_file.tracks}
            self.settings.update(
                selected_tracks=sorted({int(index) for index in tracks if int(index) in valid})
            )
            if self.source_mode == "midi":
                self._apply_source()
            self.audio.request_reset()

    def note_hands(self):
        return {pitch: hand_for_pitch(self.settings, pitch) for pitch in range(128)}

    def _rebuild_schedule(self, notes):
        self._render_notes = tuple(notes)
        self._note_starts = tuple(note.start for note in self._render_notes)
        events = []
        for index, note in enumerate(self._render_notes):
            events.append((note.start, 1, index))
            events.append((note.end, 0, index))
        self._note_events = tuple(sorted(events))
        self._active_note_indices.clear()
        self._event_cursor = 0
        self._last_frame_time = None

    def _notes_for_time(self, now):
        if self._last_frame_time is not None and now < self._last_frame_time:
            self._active_note_indices.clear()
            self._event_cursor = 0
        while (
            self._event_cursor < len(self._note_events)
            and self._note_events[self._event_cursor][0] <= now
        ):
            _, event_type, note_index = self._note_events[self._event_cursor]
            if event_type:
                self._active_note_indices.add(note_index)
            else:
                self._active_note_indices.discard(note_index)
            self._event_cursor += 1
        self._last_frame_time = now

        window = max(
            keyboard_upcoming_seconds(self.settings),
            self.settings.anticipation_seconds / max(0.1, self.settings.anticipation_scale)
        )
        upcoming_limit = bisect.bisect_right(self._note_starts, now + window)
        upcoming_start = bisect.bisect_right(self._note_starts, now)
        note_indices = self._active_note_indices.union(
            range(upcoming_start, upcoming_limit)
        )
        return tuple(self._render_notes[index] for index in sorted(note_indices))

    def get_frame(self, role, width, height, playback=False):
        with self._lock:
            now = self.engine.current_time()
            notes = self._notes_for_time(now)
            if role == "piano_keyboard":
                return render_keyboard(
                    width,
                    height,
                    notes,
                    now,
                    self.settings,
                    selected_tracks=None,
                    show_keys=not playback
                )
            if role == "piano_anticipation":
                return render_anticipation(
                    width,
                    height,
                    notes,
                    now,
                    self.settings,
                    self.note_hands(),
                    selected_tracks=None,
                    show_guides=not playback
                )
            return None

    def stop(self):
        self.engine.stop()
        self.audio.stop()

    def start(self):
        if not self.loaded:
            raise ValueError("Importá un MIDI o seleccioná una partitura antes de iniciar la sesión.")
        if self.settings.sound_enabled:
            self.set_sound(True)
        self.engine.play()

    def pause(self):
        self.engine.pause()

    def seek(self, seconds):
        self.engine.seek(seconds)
        self.audio.request_reset()

    def set_speed(self, speed):
        self.engine.set_speed(speed)

    def set_sound(self, enabled):
        if enabled:
            try:
                self.audio.start()
            except (OSError, RuntimeError) as error:
                self.audio.error = str(error)
                self.settings.update(sound_enabled=False)
                raise
        else:
            self.audio.stop()
        self.settings.update(sound_enabled=enabled)

    def _audio_snapshot(self):
        if not self._lock.acquire(blocking=False):
            return None
        try:
            now = self.engine.current_time()
            if not self.engine.playing:
                return ()
            return tuple(
                note for note in self._notes_for_time(now)
                if note.start <= now < note.end
            )
        finally:
            self._lock.release()

    def list_scores(self):
        with self._lock:
            return [score_summary(score) for score in self.scores]

    def get_score(self, score_id):
        with self._lock:
            score = next((item for item in self.scores if item["id"] == score_id), None)
            if score is None:
                return None
            return copy_score(score)

    def create_score(self, name):
        with self._lock:
            score = default_score(name)
            self.scores.append(score)
            if self.active_score_id is None:
                self.active_score_id = score["id"]
            return copy_score(score)

    def update_score(self, score_data):
        with self._lock:
            score = sanitize_score(score_data)
            for index, current in enumerate(self.scores):
                if current["id"] == score["id"]:
                    self.scores[index] = score
                    if self.source_mode == "score" and self.active_score_id == score["id"]:
                        self._apply_source()
                    return copy_score(score)
            raise ValueError("La partitura seleccionada ya no existe.")

    def delete_score(self, score_id):
        with self._lock:
            for index, score in enumerate(self.scores):
                if score["id"] == score_id:
                    self.scores.pop(index)
                    if self.active_score_id == score_id:
                        self.active_score_id = self.scores[0]["id"] if self.scores else None
                        if self.source_mode == "score":
                            if self.active_score_id is None:
                                self._set_source_mode("midi")
                            self._apply_source()
                    return
            raise ValueError("La partitura seleccionada ya no existe.")

    def use_score(self, score_id):
        with self._lock:
            score = next((item for item in self.scores if item["id"] == score_id), None)
            if score is None:
                raise ValueError("La partitura seleccionada ya no existe.")
            self.active_score_id = score_id
            self._set_source_mode("score")
            self._apply_source()
            self.audio.request_reset()
            return copy_score(score)

    def score_catalog(self):
        with self._lock:
            return {
                "scores": [copy_score(score) for score in self.scores],
                "active_score_id": self.active_score_id,
                "source_mode": self.source_mode,
                "note_types": [
                    {
                        "key": key,
                        "label": label,
                        "beats": beats,
                        "is_rest": is_rest
                    }
                    for key, label, beats, is_rest in NOTE_TYPES
                ],
                "defaults": {
                    "tempo": DEFAULT_TEMPO,
                    "systems_per_page": SYSTEMS_PER_PAGE,
                    "measures_per_system": MEASURES_PER_SYSTEM
                }
            }

    def get_state(self):
        with self._lock:
            position = self.engine.current_time()
            score = self._active_score()
            source_name = ""
            if self.source_mode == "score" and score is not None:
                source_name = score["name"]
            elif self.source_mode == "midi" and self.midi_file is not None:
                path = getattr(self.midi_file, "path", "")
                source_name = os.path.basename(path) if path else "MIDI"
            return {
                "loaded": self.loaded,
                "position": position,
                "duration": self.engine.duration,
                "playing": self.engine.playing,
                "speed": self.engine.speed,
                "sound_enabled": self.settings.sound_enabled and not self.audio.error,
                "error": self.audio.error or self.load_warning,
                "source_mode": self.source_mode,
                "source_name": source_name,
                "active_score_id": self.active_score_id,
                "scores_count": len(self.scores)
            }
