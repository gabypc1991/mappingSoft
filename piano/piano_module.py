import json
import bisect
import os
import shutil
import threading
from dataclasses import replace

from piano.anticipation_renderer import render_anticipation
from piano.midi_engine import MidiEngine
from piano.midi_audio import MidiAudio
from piano.midi_manager import load_midi_file
from piano.piano_renderer import hand_for_pitch, render_keyboard
from piano.piano_settings import PianoSettings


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
        if project_dir:
            self.load_project(project_dir)

    @property
    def loaded(self):
        return self.midi_file is not None

    def load_project(self, project_dir):
        with self._lock:
            self.stop()
            self.audio.error = ""
            self.project_dir = os.path.abspath(project_dir)
            self.settings = PianoSettings()
            self.midi_file = None
            self.engine = MidiEngine()
            self.load_warning = ""
            self._rebuild_schedule()
            path = os.path.join(self.project_dir, "piano.json")
            if not os.path.isfile(path):
                return
            with open(path, "r", encoding="utf-8") as source:
                data = json.load(source)
            self.settings = PianoSettings(data)
            midi_path = self.settings.midi_file
            if midi_path:
                if not os.path.isabs(midi_path):
                    midi_path = os.path.join(self.project_dir, midi_path)
                if os.path.isfile(midi_path):
                    self.midi_file = load_midi_file(midi_path)
                    self.load_warning = ""
                    selected_tracks = [
                        index for index in self.settings.selected_tracks
                        if index < len(self.midi_file.tracks)
                    ]
                    self.settings.update(
                        selected_tracks=(
                            selected_tracks
                            or [track.index for track in self.midi_file.tracks]
                        )
                    )
                else:
                    self.midi_file = None
                    self.load_warning = (
                        f"No se encontró el MIDI asociado: {midi_path}"
                    )
            else:
                self.midi_file = None
            self.engine = MidiEngine(
                self.midi_file.duration if self.midi_file else 0.0
            )
            self._rebuild_schedule()

    def save_project(self):
        with self._lock:
            if not self.project_dir:
                raise ValueError("Abrí un proyecto antes de guardar la configuración MIDI.")
            path = os.path.join(self.project_dir, "piano.json")
            temporary_path = path + ".tmp"
            with open(temporary_path, "w", encoding="utf-8") as target:
                json.dump(
                    self.settings.to_dict(),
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

        with self._lock:
            self.stop()
            self.audio.error = ""
            self.midi_file = replace(parsed, path=os.path.abspath(destination))
            self.load_warning = ""
            self.settings.update(
                midi_file=os.path.relpath(destination, self.project_dir).replace("\\", "/"),
                selected_tracks=[track.index for track in self.midi_file.tracks],
                manual_hands={}
            )
            self.engine = MidiEngine(self.midi_file.duration)
            self._rebuild_schedule()
        return self.midi_file

    def clear_midi(self):
        with self._lock:
            self.stop()
            self.audio.error = ""
            self.midi_file = None
            self.load_warning = ""
            self.settings.update(midi_file="", selected_tracks=[], manual_hands={})
            self.engine = MidiEngine()
            self._rebuild_schedule()

    def set_tracks(self, tracks):
        with self._lock:
            valid = {track.index for track in self.midi_file.tracks} if self.midi_file else set()
            self.settings.update(selected_tracks=sorted({int(index) for index in tracks if int(index) in valid}))
            self._rebuild_schedule()
            self.audio.request_reset()

    def note_hands(self):
        return {pitch: hand_for_pitch(self.settings, pitch) for pitch in range(128)}

    def _rebuild_schedule(self):
        selected = set(self.settings.selected_tracks)
        self._render_notes = tuple(
            note for note in (self.midi_file.notes if self.midi_file else ())
            if note.track in selected and note.end > note.start
        )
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

        upcoming_limit = bisect.bisect_right(
            self._note_starts,
            now + max(
                self.settings.anticipation_seconds,
                self.settings.anticipation_seconds / self.settings.anticipation_scale
            )
        )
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
        if self.midi_file is None:
            raise ValueError("Importá un archivo MIDI antes de iniciar la sesión.")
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

    def get_state(self):
        with self._lock:
            position = self.engine.current_time()
            return {
                "loaded": self.loaded,
                "position": position,
                "duration": self.engine.duration,
                "playing": self.engine.playing,
                "speed": self.engine.speed,
                "sound_enabled": self.settings.sound_enabled and not self.audio.error,
                "error": self.audio.error or self.load_warning
            }
