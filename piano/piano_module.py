import bisect
import copy
import json
import math
import os
import shutil
import threading
import time
import zipfile
import xml.etree.ElementTree as ET

import cv2

from piano.anticipation_renderer import render_anticipation
from piano.midi_audio import (
    MidiAudio,
    available_output_names,
    is_probably_loopback_output
)
from piano.midi_engine import MidiEngine
from piano.midi_manager import MidiNote, load_midi_file
from piano.piano_renderer import (
    render_keyboard,
    render_keyboard_start_delay,
    keyboard_upcoming_seconds,
    hand_for_pitch
)
from piano.piano_settings import PianoSettings
from piano.score_model import (
    ACCIDENTAL_OPTIONS,
    CLEF_OPTIONS,
    DEFAULT_TEMPO,
    MEASURES_PER_SYSTEM,
    NOTE_TYPE_MAP,
    NOTE_TYPES,
    SYSTEMS_PER_PAGE,
    beats_per_measure,
    beats_per_page,
    copy_score,
    default_score,
    sanitize_score,
    sanitize_scores,
    score_summary,
    score_to_notes,
    systems_per_page
)


class PianoSession:
    START_DELAY_SECONDS = 5.0
    METRONOME_BPM_MIN = 20
    METRONOME_BPM_MAX = 280
    METRONOME_BPM_DEFAULT = DEFAULT_TEMPO
    METRONOME_NOTE_DURATION_SECONDS = 0.05
    METRONOME_NORMAL_PITCH = 105
    METRONOME_ACCENT_PITCH = 112
    METRONOME_NORMAL_VELOCITY = 84
    METRONOME_ACCENT_VELOCITY = 120
    METRONOME_SUBDIVISIONS = (
        ("whole", "1/1 · Redonda", 4.0),
        ("half", "1/2 · Blanca", 2.0),
        ("quarter", "1/4 · Negra", 1.0),
        ("eighth", "1/8 · Corchea", 0.5),
        ("eighth_triplet", "1/8T · Tresillo", 1.0 / 3.0),
        ("sixteenth", "1/16 · Semicorchea", 0.25),
        ("thirty_second", "1/32 · Fusa", 0.125)
    )
    METRONOME_SUBDIVISION_MAP = {
        key: beats for key, _label, beats in METRONOME_SUBDIVISIONS
    }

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
        self._start_note_pitches = ()
        self._active_note_indices = set()
        self._preview_highlight_pitches = ()
        self._event_cursor = 0
        self._last_frame_time = None
        self.audio = MidiAudio(self._audio_snapshot)
        self.scores = []
        self.active_score_id = None
        self.source_mode = "midi"
        self._start_delay_deadline = None
        self._start_delay_total_seconds = 0.0
        self._loaded = False
        self._state_meta_cache = {
            "loaded": False,
            "source_mode": "midi",
            "source_name": "",
            "active_score_id": None,
            "scores_count": 0,
            "sound_requested": False,
            "metronome_enabled": self.settings.metronome_enabled,
            "metronome_tempo_mode": self.settings.metronome_tempo_mode,
            "metronome_bpm": self.settings.metronome_bpm,
            "metronome_effective_bpm": float(self.settings.metronome_bpm),
            "metronome_subdivision": self.settings.metronome_subdivision,
            "start_delay_remaining": 0.0,
            "score_symbol_size_offset_percent": self.settings.score_symbol_size_offset_percent,
            "score_note_duration_line_enabled": self.settings.score_note_duration_line_enabled,
            "load_warning": "",
            "score_highlight_colors": {
                "left_upcoming_color": self.settings.left_upcoming_color,
                "left_active_color": self.settings.left_active_color,
                "right_upcoming_color": self.settings.right_upcoming_color,
                "right_active_color": self.settings.right_active_color
            }
        }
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

    @staticmethod
    def _normalize_midi_filename(name, fallback_extension=".mid"):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Ingresá un nombre de archivo MIDI.")
        filename = os.path.basename(name.replace("\\", "/").strip())
        if filename in ("", ".", ".."):
            raise ValueError("El nombre del archivo MIDI no es válido.")
        stem, extension = os.path.splitext(filename)
        if not extension:
            extension = str(fallback_extension or ".mid").lower()
            filename = filename + extension
        extension = extension.lower()
        if extension not in (".mid", ".midi"):
            raise ValueError("El nombre debe terminar en .mid o .midi.")
        if not stem.strip():
            raise ValueError("El nombre del archivo MIDI no es válido.")
        return filename

    @staticmethod
    def _midi_with_path(parsed, absolute_path):
        return parsed.__class__(
            path=os.path.abspath(absolute_path),
            format=parsed.format,
            division=parsed.division,
            duration=parsed.duration,
            notes=parsed.notes,
            chords=parsed.chords,
            tracks=parsed.tracks
        )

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

    def _apply_keyboard_semitone_offset_unlocked(self, notes):
        try:
            semitone_offset = int(getattr(self.settings, "keyboard_semitone_offset", 0))
        except (TypeError, ValueError):
            semitone_offset = 0
        semitone_offset = max(-4, min(4, semitone_offset))
        if semitone_offset == 0:
            return tuple(notes)
        adjusted = []
        for note in notes:
            shifted_pitch = max(0, min(127, int(note.pitch) - semitone_offset))
            adjusted.append(note.__class__(
                pitch=shifted_pitch,
                start=note.start,
                end=note.end,
                velocity=note.velocity,
                track=note.track,
                channel=note.channel
            ))
        return tuple(adjusted)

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

        selected = self._apply_keyboard_semitone_offset_unlocked(selected)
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

    def import_midi(self, source_path, target_name=None):
        extension = os.path.splitext(source_path)[1].lower()
        if extension not in (".mid", ".midi"):
            raise ValueError("Seleccioná un archivo .mid o .midi.")
        parsed = load_midi_file(source_path)
        if not self.project_dir:
            raise ValueError("Abrí un proyecto antes de importar un MIDI.")

        midi_dir = os.path.join(self.project_dir, "assets", "midi")
        os.makedirs(midi_dir, exist_ok=True)
        base_name = self._normalize_midi_filename(
            target_name if target_name is not None else os.path.basename(source_path),
            fallback_extension=extension
        )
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
            mapped = self._midi_with_path(parsed, destination)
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

    def rename_project_midi(self, midi_reference, new_name):
        with self._lock:
            relative, absolute = self._resolve_project_midi(midi_reference)
            if not os.path.isfile(absolute):
                raise FileNotFoundError(f"No se encontró el MIDI seleccionado: {relative}")
            fallback_extension = os.path.splitext(relative)[1].lower() or ".mid"
            filename = self._normalize_midi_filename(
                new_name,
                fallback_extension=fallback_extension
            )
            new_relative, new_absolute = self._resolve_project_midi(filename)
            if os.path.normcase(new_absolute) == os.path.normcase(absolute):
                return new_relative
            if os.path.exists(new_absolute):
                raise ValueError("Ya existe un MIDI con ese nombre.")

            os.replace(absolute, new_absolute)

            if self.settings.midi_file == relative:
                self.settings.update(midi_file=new_relative)

            current_path = os.path.abspath(getattr(self.midi_file, "path", ""))
            if current_path and os.path.normcase(current_path) == os.path.normcase(absolute):
                self.midi_file = self._midi_with_path(self.midi_file, new_absolute)

            return new_relative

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

    def set_preview_highlight_pitches(self, pitches):
        with self._lock:
            if pitches is None:
                self._preview_highlight_pitches = ()
                return
            normalized = set()
            for pitch in pitches:
                if isinstance(pitch, bool) or not isinstance(pitch, (int, float)):
                    continue
                if int(pitch) != pitch:
                    continue
                value = int(pitch)
                if 0 <= value <= 127:
                    normalized.add(value)
            self._preview_highlight_pitches = tuple(sorted(normalized))

    def set_transient_score(self, score_data, keep_position=True, keep_playback=True):
        with self._lock:
            previous_position = self.engine.current_time() if keep_position else 0.0
            previous_speed = self.engine.speed
            was_playing = bool(self.engine.playing) and bool(keep_playback)
            score = sanitize_score(score_data, index=0)
            self.scores = [score]
            self.active_score_id = score["id"]
            self._set_source_mode("score")
            self.midi_file = None
            self.load_warning = ""
            self._apply_source()
            self.engine.set_speed(previous_speed)
            self.engine.seek(previous_position)
            if was_playing and self.engine.duration > 0.0:
                self.engine.play()
            else:
                self.engine.pause()
            self.audio.request_reset()
            return copy_score(score)

    def active_pitches_at(self, seconds):
        with self._lock:
            position = max(0.0, min(self.engine.duration, float(seconds)))
            pitches = {
                int(note.pitch)
                for note in self._render_notes
                if note.start <= position < note.end
            }
            return tuple(sorted(pitches))

    def minimum_step_seconds(self, fallback_beats=0.25):
        with self._lock:
            score = self._active_score()
            if score is None:
                return max(0.01, float(fallback_beats))
            tempo = max(20.0, min(280.0, float(score.get("tempo", DEFAULT_TEMPO))))
            default_beats = max(0.0625, float(fallback_beats))
            min_beats = None
            for event in score.get("events", []):
                info = NOTE_TYPE_MAP.get(event.get("note_type"), {})
                beats = info.get("beats", event.get("duration_beats", default_beats))
                try:
                    beats_value = float(beats)
                except (TypeError, ValueError):
                    continue
                beats_value = max(0.0625, beats_value)
                if min_beats is None or beats_value < min_beats:
                    min_beats = beats_value
            if min_beats is None:
                min_beats = default_beats
            return max(0.01, min_beats * (60.0 / tempo))

    def _rebuild_schedule(self, notes):
        self._render_notes = tuple(notes)
        self._note_starts = tuple(note.start for note in self._render_notes)
        events = []
        for index, note in enumerate(self._render_notes):
            events.append((note.start, 1, index))
            events.append((note.end, 0, index))
        self._note_events = tuple(sorted(events))
        if self._render_notes:
            min_start = min(note.start for note in self._render_notes)
            tolerance = 1e-4
            self._start_note_pitches = tuple(sorted({
                int(note.pitch)
                for note in self._render_notes
                if abs(note.start - min_start) <= tolerance
            }))
        else:
            self._start_note_pitches = ()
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

    def _queue_start_delay_unlocked(self, delay_seconds):
        delay = max(0.0, float(delay_seconds))
        if delay <= 0.0:
            self._start_delay_deadline = None
            self._start_delay_total_seconds = 0.0
            return
        self._start_delay_total_seconds = delay
        self._start_delay_deadline = time.perf_counter() + delay

    def _clear_start_delay_unlocked(self):
        self._start_delay_deadline = None
        self._start_delay_total_seconds = 0.0

    def _start_delay_remaining_unlocked(self):
        if self._start_delay_deadline is None:
            return 0.0
        return max(0.0, self._start_delay_deadline - time.perf_counter())

    def _visible_start_note_pitches_unlocked(self):
        low = self.settings.keyboard_min_pitch
        high = self.settings.keyboard_max_pitch
        in_range_notes = [
            note for note in self._render_notes
            if low <= int(note.pitch) <= high
        ]
        if in_range_notes:
            min_start = min(note.start for note in in_range_notes)
            tolerance = 1e-4
            return tuple(sorted({
                int(note.pitch)
                for note in in_range_notes
                if abs(note.start - min_start) <= tolerance
            }))
        return tuple(sorted({
            int(pitch)
            for pitch in self._start_note_pitches
            if low <= int(pitch) <= high
        }))

    def _countdown_lit_keyboard_pitches_unlocked(self, remaining_seconds):
        total = max(0.001, float(self._start_delay_total_seconds or self.START_DELAY_SECONDS))
        ratio = max(0.0, min(1.0, float(remaining_seconds) / total))
        pitches = list(range(self.settings.keyboard_min_pitch, self.settings.keyboard_max_pitch + 1))
        total_pitches = len(pitches)
        initial = self._visible_start_note_pitches_unlocked()
        if total_pitches == 0:
            return {"lit": initial, "initial": initial}
        keep = int(math.ceil(total_pitches * ratio))
        keep = max(0, min(total_pitches, keep))
        center = (total_pitches - 1) / 2.0
        ordered_indexes = sorted(
            range(total_pitches),
            key=lambda index: (abs(index - center), index)
        )
        selected = ordered_indexes[:keep]
        dynamic = {pitches[index] for index in selected}
        lit = tuple(sorted(dynamic.union(initial)))
        return {"lit": lit, "initial": initial}

    def _resolve_delayed_start_unlocked(self):
        if self._start_delay_deadline is None:
            return
        if time.perf_counter() < self._start_delay_deadline:
            return
        self._start_delay_deadline = None
        self._start_delay_total_seconds = 0.0
        self.engine.play()

    @staticmethod
    def _draw_start_delay_overlay(frame, remaining_seconds):
        if frame is None:
            return frame
        number = max(1, int(math.ceil(max(0.0, float(remaining_seconds)))))
        text = str(number)
        height, width = frame.shape[:2]
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = max(1.0, min(width, height) / 160.0)
        thickness = max(2, int(round(font_scale * 1.8)))
        text_size, baseline = cv2.getTextSize(text, font, font_scale, thickness)
        text_width, text_height = text_size
        x = max(0, (width - text_width) // 2)
        y = max(text_height + 12, (height + text_height) // 2)

        pad_x = max(14, text_width // 5)
        pad_y = max(10, text_height // 4)
        left = max(0, x - pad_x)
        right = min(width, x + text_width + pad_x)
        top = max(0, y - text_height - pad_y)
        bottom = min(height, y + baseline + pad_y)
        if right > left and bottom > top:
            overlay = frame.copy()
            cv2.rectangle(overlay, (left, top), (right, bottom), (0, 0, 0), -1)
            alpha = 0.55
            frame[top:bottom, left:right] = cv2.addWeighted(
                overlay[top:bottom, left:right],
                alpha,
                frame[top:bottom, left:right],
                1.0 - alpha,
                0
            )
        cv2.putText(
            frame,
            text,
            (x, y),
            font,
            font_scale,
            (255, 255, 255),
            thickness,
            cv2.LINE_AA
        )
        return frame

    def get_frame(self, role, width, height, playback=False):
        with self._lock:
            self._resolve_delayed_start_unlocked()
            now = self.engine.current_time()
            start_delay_remaining = self._start_delay_remaining_unlocked()
            notes = self._notes_for_time(now)
            settings = self.settings
            hands = self.note_hands() if role == "piano_anticipation" else None
            highlight_pitches = (
                self._preview_highlight_pitches
                if role == "piano_keyboard"
                else ()
            )

        if role == "piano_keyboard":
            if playback and start_delay_remaining > 0.0:
                with self._lock:
                    lit_pitches = self._countdown_lit_keyboard_pitches_unlocked(start_delay_remaining)
                return render_keyboard_start_delay(
                    width,
                    height,
                    settings,
                    lit_pitches
                )
            frame = render_keyboard(
                width,
                height,
                notes,
                now,
                settings,
                selected_tracks=None,
                show_keys=not playback,
                highlight_pitches=highlight_pitches
            )
            return frame
        if role == "piano_anticipation":
            frame = render_anticipation(
                width,
                height,
                notes,
                now,
                settings,
                hands,
                selected_tracks=None,
                show_guides=not playback
            )
            if playback and start_delay_remaining > 0.0:
                return self._draw_start_delay_overlay(frame, start_delay_remaining)
            return frame
        return None

    def stop(self):
        with self._lock:
            self._clear_start_delay_unlocked()
            self.engine.stop()
        self.audio.stop()

    def start(self, delayed=False, delay_seconds=None):
        if not self.loaded:
            raise ValueError("Importá un MIDI o seleccioná una partitura antes de iniciar la sesión.")
        if self._should_output_audio_unlocked():
            self.apply_audio_preferences()
        with self._lock:
            if delayed:
                seconds = self.START_DELAY_SECONDS if delay_seconds is None else delay_seconds
                self.engine.pause()
                self._queue_start_delay_unlocked(seconds)
                self.audio.request_reset()
                return
            self._clear_start_delay_unlocked()
            self.engine.play()

    def pause(self):
        with self._lock:
            self._clear_start_delay_unlocked()
            self.engine.pause()

    def seek(self, seconds):
        with self._lock:
            self.engine.seek(seconds)
        self.audio.request_reset()

    def set_speed(self, speed):
        self.engine.set_speed(speed)

    def _should_output_audio_unlocked(self):
        return bool(self.settings.sound_enabled or self.settings.metronome_enabled)

    def _sync_audio_output_for_settings_unlocked(self):
        if self._should_output_audio_unlocked():
            self.audio.start(self.settings.audio_output_name)
        else:
            self.audio.stop()

    def set_sound(self, enabled):
        with self._lock:
            previous = bool(self.settings.sound_enabled)
            self.settings.update(sound_enabled=bool(enabled))
            try:
                self._sync_audio_output_for_settings_unlocked()
            except (OSError, RuntimeError) as error:
                self.audio.error = str(error)
                self.settings.update(sound_enabled=previous)
                raise

    def set_metronome_enabled(self, enabled):
        with self._lock:
            previous = bool(self.settings.metronome_enabled)
            self.settings.update(metronome_enabled=bool(enabled))
            try:
                self._sync_audio_output_for_settings_unlocked()
            except (OSError, RuntimeError) as error:
                self.audio.error = str(error)
                self.settings.update(metronome_enabled=previous)
                raise

    @classmethod
    def _clamp_metronome_bpm(cls, bpm):
        try:
            numeric = float(bpm)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("El BPM del metrónomo no es válido.")
        if not math.isfinite(numeric):
            raise ValueError("El BPM del metrónomo no es válido.")
        return max(cls.METRONOME_BPM_MIN, min(cls.METRONOME_BPM_MAX, numeric))

    @classmethod
    def _normalize_metronome_bpm(cls, bpm):
        return int(round(cls._clamp_metronome_bpm(bpm)))

    @classmethod
    def _normalize_metronome_tempo_mode(cls, mode):
        return "manual" if str(mode or "").strip().lower() == "manual" else "sync"

    def set_metronome_bpm(self, bpm):
        normalized = self._normalize_metronome_bpm(bpm)
        with self._lock:
            self.settings.update(
                metronome_bpm=normalized,
                metronome_tempo_mode="manual"
            )

    def sync_metronome_tempo(self):
        with self._lock:
            current_bpm = self._current_tempo_unlocked(self.engine.current_time())
            if current_bpm is None:
                current_bpm = self.settings.metronome_bpm
            normalized = self._normalize_metronome_bpm(current_bpm)
            self.settings.update(
                metronome_tempo_mode="sync",
                metronome_bpm=normalized
            )

    def set_metronome_subdivision(self, subdivision):
        key = str(subdivision or "").strip()
        if key not in self.METRONOME_SUBDIVISION_MAP:
            raise ValueError("La subdivisión del metrónomo no es válida.")
        with self._lock:
            self.settings.update(metronome_subdivision=key)

    @classmethod
    def metronome_subdivision_options(cls):
        return [
            {
                "key": key,
                "label": label,
                "beats": beats
            }
            for key, label, beats in cls.METRONOME_SUBDIVISIONS
        ]

    def apply_audio_preferences(self):
        with self._lock:
            self._sync_audio_output_for_settings_unlocked()

    def list_audio_outputs(self):
        return available_output_names()

    @staticmethod
    def is_probably_silent_audio_output(output_name):
        return is_probably_loopback_output(output_name)

    def _tempo_from_midi_time_unlocked(self, timeline_seconds):
        if self.source_mode != "midi" or self.midi_file is None:
            return None
        tempo_map = getattr(self.midi_file, "tempo_map", None)
        if not isinstance(tempo_map, (list, tuple)) or not tempo_map:
            return None
        starts = []
        valid_entries = []
        for item in tempo_map:
            if not isinstance(item, (list, tuple)) or len(item) < 3:
                continue
            try:
                start_seconds = float(item[0])
                bpm = float(item[2])
            except (TypeError, ValueError):
                continue
            if start_seconds < 0:
                continue
            starts.append(start_seconds)
            valid_entries.append((start_seconds, bpm))
        if not valid_entries:
            return None
        index = 0
        if timeline_seconds is not None:
            index = bisect.bisect_right(starts, float(timeline_seconds) + 1e-9) - 1
            index = max(0, min(index, len(valid_entries) - 1))
        return valid_entries[index][1]

    def _current_tempo_unlocked(self, timeline_seconds=None):
        score = self._active_score() if self.source_mode == "score" else None
        if score is not None:
            return max(20.0, min(280.0, float(score.get("tempo", DEFAULT_TEMPO))))
        tempo = self._tempo_from_midi_time_unlocked(timeline_seconds)
        if tempo is not None:
            return max(20.0, min(280.0, float(tempo)))
        return float(DEFAULT_TEMPO)

    def _timeline_beat_and_tempo_unlocked(self, timeline_seconds):
        if timeline_seconds is None or timeline_seconds < 0:
            return None, None
        score = self._active_score() if self.source_mode == "score" else None
        if score is not None:
            tempo = self._current_tempo_unlocked(timeline_seconds)
            beat = float(timeline_seconds) * (tempo / 60.0)
            return beat, tempo
        if self.source_mode == "midi" and self.midi_file is not None:
            tempo_map = getattr(self.midi_file, "tempo_map", None)
            if isinstance(tempo_map, (list, tuple)) and tempo_map:
                starts = []
                beats = []
                bpms = []
                for item in tempo_map:
                    if not isinstance(item, (list, tuple)) or len(item) < 3:
                        continue
                    try:
                        start_seconds = float(item[0])
                        start_beat = float(item[1])
                        bpm = float(item[2])
                    except (TypeError, ValueError):
                        continue
                    starts.append(start_seconds)
                    beats.append(start_beat)
                    bpms.append(bpm)
                if starts:
                    index = bisect.bisect_right(starts, float(timeline_seconds) + 1e-9) - 1
                    index = max(0, min(index, len(starts) - 1))
                    tempo = max(20.0, min(280.0, bpms[index]))
                    beat = beats[index] + max(0.0, float(timeline_seconds) - starts[index]) * (tempo / 60.0)
                    return beat, tempo
        tempo = self._current_tempo_unlocked(timeline_seconds)
        beat = float(timeline_seconds) * (tempo / 60.0)
        return beat, tempo

    def _current_beats_per_measure_unlocked(self):
        score = self._active_score() if self.source_mode == "score" else None
        signature = score.get("time_signature") if score is not None else (4, 4)
        return max(1e-6, float(beats_per_measure(signature)))

    def _metronome_effective_bpm_unlocked(self, timeline_seconds):
        mode = self._normalize_metronome_tempo_mode(self.settings.metronome_tempo_mode)
        manual_bpm = self._normalize_metronome_bpm(self.settings.metronome_bpm)
        if mode == "manual":
            return float(manual_bpm)
        synced_bpm = self._current_tempo_unlocked(timeline_seconds)
        if synced_bpm is None:
            return float(manual_bpm)
        return float(self._clamp_metronome_bpm(synced_bpm))

    def _metronome_note_for_time_unlocked(self, timeline_seconds, volume_scale):
        if timeline_seconds is None or timeline_seconds < 0:
            return None
        step_beats = 1.0
        tempo_mode = self._normalize_metronome_tempo_mode(
            self.settings.metronome_tempo_mode
        )
        if tempo_mode == "manual":
            tempo = self._metronome_effective_bpm_unlocked(timeline_seconds)
            beat_value = float(timeline_seconds) * (tempo / 60.0)
        else:
            beat_value, tempo = self._timeline_beat_and_tempo_unlocked(timeline_seconds)
            if beat_value is None or tempo is None:
                tempo = self._metronome_effective_bpm_unlocked(timeline_seconds)
                beat_value = float(timeline_seconds) * (tempo / 60.0)
        tempo = float(self._clamp_metronome_bpm(tempo))
        seconds_per_beat = 60.0 / max(20.0, tempo)
        tick_index = int(math.floor((beat_value + 1e-9) / step_beats))
        tick_beat = tick_index * step_beats
        beat_since_tick = max(0.0, beat_value - tick_beat)
        elapsed_seconds_since_tick = beat_since_tick * seconds_per_beat
        note_duration = min(
            self.METRONOME_NOTE_DURATION_SECONDS,
            max(0.01, seconds_per_beat * step_beats * 0.45)
        )
        if elapsed_seconds_since_tick >= note_duration:
            return None
        beats_in_measure = self._current_beats_per_measure_unlocked()
        beat_in_measure = tick_beat % beats_in_measure
        accent = (
            abs(beat_in_measure) <= 1e-4
            or abs(beat_in_measure - beats_in_measure) <= 1e-4
        )
        base_velocity = (
            self.METRONOME_ACCENT_VELOCITY
            if accent
            else self.METRONOME_NORMAL_VELOCITY
        )
        velocity = max(1, min(127, int(round(base_velocity * volume_scale))))
        pitch = self.METRONOME_ACCENT_PITCH if accent else self.METRONOME_NORMAL_PITCH
        return MidiNote(
            pitch=int(pitch),
            start=float(tick_beat),
            end=float(tick_beat + step_beats),
            velocity=velocity,
            track=-1000,
            channel=0
        )

    def _audio_snapshot(self):
        if not self._lock.acquire(blocking=False):
            return None
        try:
            self._resolve_delayed_start_unlocked()
            now = self.engine.current_time()
            delay_remaining = self._start_delay_remaining_unlocked()
            timeline_seconds = None
            if self.settings.metronome_enabled:
                if self.engine.playing:
                    timeline_seconds = now
                elif delay_remaining > 0.0 and self._start_delay_total_seconds > 0.0:
                    progressed = max(0.0, self._start_delay_total_seconds - delay_remaining)
                    timeline_seconds = now + progressed

            if not self.engine.playing and timeline_seconds is None:
                return ()
            if self.settings.audio_muted:
                return ()
            volume_scale = max(0.0, min(1.0, float(self.settings.audio_volume_percent) / 100.0))
            if volume_scale <= 0.0:
                return ()
            active_song_notes = ()
            if self.engine.playing and self.settings.sound_enabled:
                active = [
                    note for note in self._notes_for_time(now)
                    if note.start <= now < note.end
                ]
                if volume_scale >= 0.999:
                    active_song_notes = tuple(active)
                else:
                    active_song_notes = tuple(
                        note.__class__(
                            pitch=note.pitch,
                            start=note.start,
                            end=note.end,
                            velocity=max(1, min(127, int(round(note.velocity * volume_scale)))),
                            track=note.track,
                            channel=note.channel
                        )
                        for note in active
                    )

            metronome_note = None
            if self.settings.metronome_enabled:
                metronome_note = self._metronome_note_for_time_unlocked(
                    timeline_seconds,
                    volume_scale
                )
            if metronome_note is None:
                return active_song_notes
            return active_song_notes + (metronome_note,)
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

    @staticmethod
    def _merge_intervals_units(intervals):
        merged = []
        for start_unit, end_unit in sorted(intervals):
            start = int(start_unit)
            end = int(end_unit)
            if end <= start:
                continue
            if not merged or start > merged[-1][1]:
                merged.append([start, end])
            else:
                merged[-1][1] = max(merged[-1][1], end)
        return [(start, end) for start, end in merged]

    @staticmethod
    def _fill_staff_rest_events_units(
        staff,
        start_unit,
        end_unit,
        measure_units,
        rest_type_units_desc,
        target
    ):
        if end_unit <= start_unit:
            return
        smallest_units = rest_type_units_desc[-1][1]
        position_unit = int(start_unit)
        limit_unit = int(end_unit)

        while position_unit < limit_unit:
            boundary_unit = limit_unit
            if measure_units > 0:
                next_measure_boundary = ((position_unit // measure_units) + 1) * measure_units
                boundary_unit = min(boundary_unit, next_measure_boundary)
            remaining_unit = max(0, boundary_unit - position_unit)
            while remaining_unit > 0:
                note_type, type_units = next(
                    (
                        item for item in rest_type_units_desc
                        if item[1] <= remaining_unit
                    ),
                    rest_type_units_desc[-1]
                )
                if type_units <= 0:
                    break
                target.append({
                    "kind": "rest",
                    "staff": staff,
                    "note_type": note_type,
                    "start_unit": position_unit,
                    "duration_unit": type_units,
                    "pitch": None,
                    "velocity": 84
                })
                position_unit += type_units
                remaining_unit -= type_units

            if position_unit >= boundary_unit:
                continue
            fallback_unit = min(smallest_units, limit_unit - position_unit)
            if fallback_unit <= 0:
                break
            target.append({
                "kind": "rest",
                "staff": staff,
                "note_type": rest_type_units_desc[-1][0],
                "start_unit": position_unit,
                "duration_unit": fallback_unit,
                "pitch": None,
                "velocity": 84
            })
            position_unit += fallback_unit

    @staticmethod
    def _musicxml_strip_namespaces(root):
        for element in root.iter():
            if isinstance(element.tag, str) and "}" in element.tag:
                element.tag = element.tag.split("}", 1)[1]
        return root

    @staticmethod
    def _musicxml_open_root(source_path):
        extension = os.path.splitext(source_path)[1].lower()
        if extension == ".mxl":
            with zipfile.ZipFile(source_path, "r") as archive:
                xml_bytes = None
                if "META-INF/container.xml" in archive.namelist():
                    container_tree = ET.fromstring(archive.read("META-INF/container.xml"))
                    for root_file in container_tree.iter():
                        if (
                            isinstance(root_file.tag, str)
                            and root_file.tag.endswith("rootfile")
                            and root_file.attrib.get("full-path")
                        ):
                            candidate = root_file.attrib["full-path"]
                            if candidate in archive.namelist():
                                xml_bytes = archive.read(candidate)
                                break
                if xml_bytes is None:
                    for name in archive.namelist():
                        lowered = name.lower()
                        if lowered.endswith(".xml") and not lowered.startswith("meta-inf/"):
                            xml_bytes = archive.read(name)
                            break
                if xml_bytes is None:
                    raise ValueError("El archivo .mxl no contiene un MusicXML válido.")
                root = ET.fromstring(xml_bytes)
                return PianoSession._musicxml_strip_namespaces(root)

        tree = ET.parse(source_path)
        return PianoSession._musicxml_strip_namespaces(tree.getroot())

    @staticmethod
    def _musicxml_read_tie_flags(note_node):
        start = False
        stop = False
        for tie in note_node.findall("tie"):
            tie_type = str(tie.attrib.get("type", "")).strip().lower()
            if tie_type == "start":
                start = True
            elif tie_type == "stop":
                stop = True
        notations = note_node.find("notations")
        if notations is not None:
            for tied in notations.findall("tied"):
                tie_type = str(tied.attrib.get("type", "")).strip().lower()
                if tie_type == "start":
                    start = True
                elif tie_type == "stop":
                    stop = True
        return start, stop

    @staticmethod
    def _musicxml_pitch_from_note(note_node):
        pitch_node = note_node.find("pitch")
        if pitch_node is None:
            return None, None
        step = str(pitch_node.findtext("step", "")).strip().upper()
        if step not in ("C", "D", "E", "F", "G", "A", "B"):
            return None, None
        octave_text = pitch_node.findtext("octave", "")
        try:
            octave = int(str(octave_text).strip())
        except (TypeError, ValueError):
            return None, None
        alter_text = pitch_node.findtext("alter", "")
        try:
            alter = int(round(float(str(alter_text).strip()))) if str(alter_text).strip() else 0
        except (TypeError, ValueError):
            alter = 0
        semitone_map = {
            "C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11
        }
        pitch = (octave + 1) * 12 + semitone_map[step] + alter
        pitch = max(0, min(127, int(pitch)))
        if alter < 0:
            accidental = "flat"
        elif alter > 0:
            accidental = "sharp"
        elif pitch % 12 in (1, 3, 6, 8, 10):
            accidental = "flat"
        else:
            accidental = "natural"
        return pitch, accidental

    @staticmethod
    def _musicxml_measure_repeat_markers(measure_node):
        has_forward = False
        backward_times = None
        for barline in measure_node.findall("barline"):
            repeat_node = barline.find("repeat")
            if repeat_node is None:
                continue
            direction = str(repeat_node.attrib.get("direction", "")).strip().lower()
            if direction == "forward":
                has_forward = True
            elif direction == "backward":
                times_text = repeat_node.attrib.get("times", "")
                try:
                    candidate = int(str(times_text).strip())
                except (TypeError, ValueError):
                    candidate = None
                if candidate is not None and candidate >= 2:
                    backward_times = candidate
                elif backward_times is None:
                    backward_times = 2
        return has_forward, backward_times

    @staticmethod
    def _musicxml_build_repeat_sequence(measures):
        total = len(measures)
        if total <= 0:
            return []
        sequence = []
        repeat_start = 0
        repeat_counts = {}
        index = 0
        guard = 0
        max_iterations = max(64, total * 16)
        while 0 <= index < total and guard < max_iterations:
            guard += 1
            sequence.append(index)
            measure = measures[index]
            has_forward, backward_times = PianoSession._musicxml_measure_repeat_markers(measure)
            if has_forward:
                repeat_start = index
            if backward_times is not None:
                key = (repeat_start, index)
                repeats_done = repeat_counts.get(key, 0)
                repeats_expected = max(1, int(backward_times) - 1)
                if repeats_done < repeats_expected:
                    repeat_counts[key] = repeats_done + 1
                    index = repeat_start
                    continue
            index += 1
        if guard >= max_iterations:
            return list(range(total))
        return sequence

    def create_score_from_musicxml(self, source_path, score_name=None):
        with self._lock:
            if not isinstance(source_path, str) or not source_path.strip():
                raise ValueError("Seleccioná un archivo MusicXML válido.")
            absolute_source = os.path.abspath(source_path)
            if not os.path.isfile(absolute_source):
                raise FileNotFoundError("No se encontró el archivo MusicXML seleccionado.")
            extension = os.path.splitext(absolute_source)[1].lower()
            if extension not in (".musicxml", ".xml", ".mxl"):
                raise ValueError("Seleccioná un archivo .musicxml, .xml o .mxl.")

            try:
                root = self._musicxml_open_root(absolute_source)
            except ET.ParseError as error:
                raise ValueError(f"No se pudo leer el MusicXML: {error}") from error
            except zipfile.BadZipFile as error:
                raise ValueError(f"El archivo .mxl es inválido: {error}") from error

            if root.tag not in ("score-partwise",):
                raise ValueError("Solo se admite MusicXML de tipo score-partwise.")

            part_nodes = root.findall("part")
            if not part_nodes:
                raise ValueError("El MusicXML no contiene partes para convertir.")

            filename = os.path.splitext(os.path.basename(absolute_source))[0]
            name = filename
            if isinstance(score_name, str) and score_name.strip():
                name = score_name.strip()
            score = default_score(name)

            detected_tempo = None
            for sound_node in root.iter("sound"):
                tempo_text = sound_node.attrib.get("tempo")
                if tempo_text is None:
                    continue
                try:
                    candidate = float(str(tempo_text).strip())
                except (TypeError, ValueError):
                    continue
                if math.isfinite(candidate) and candidate > 0:
                    detected_tempo = candidate
                    break
            if detected_tempo is not None:
                score["tempo"] = max(20, min(280, int(round(detected_tempo))))

            default_signature = list(score["time_signature"])
            for part_node in part_nodes:
                for measure_node in part_node.findall("measure"):
                    attributes_node = measure_node.find("attributes")
                    if attributes_node is None:
                        continue
                    time_node = attributes_node.find("time")
                    if time_node is None:
                        continue
                    beats_text = time_node.findtext("beats", "")
                    beat_type_text = time_node.findtext("beat-type", "")
                    try:
                        beats_value = int(str(beats_text).strip())
                        beat_type_value = int(str(beat_type_text).strip())
                    except (TypeError, ValueError):
                        continue
                    if beats_value > 0 and beat_type_value in (1, 2, 4, 8, 16, 32, 64):
                        default_signature = [beats_value, beat_type_value]
                        break
                if default_signature != list(score["time_signature"]):
                    break
            score["time_signature"] = default_signature

            note_type_choices = [
                (key, beats)
                for key, _label, beats, is_rest in NOTE_TYPES
                if not is_rest
            ]
            quantization_step = 0.0625
            quantization_units_per_beat = max(1, int(round(1.0 / quantization_step)))
            rest_type_units_desc = sorted(
                [
                    (key, max(1, int(round(beats * quantization_units_per_beat))))
                    for key, _label, beats, is_rest in NOTE_TYPES
                    if is_rest
                ],
                key=lambda item: item[1],
                reverse=True
            )
            measure_units = max(
                1,
                int(round(beats_per_measure(score["time_signature"]) * quantization_units_per_beat))
            )
            page_span = beats_per_page(
                score["time_signature"],
                systems_per_page(score)
            )

            part_measures = [part_node.findall("measure") for part_node in part_nodes]
            lead_measures = part_measures[0]
            repeat_sequence = self._musicxml_build_repeat_sequence(lead_measures)
            if not repeat_sequence:
                raise ValueError("El MusicXML no contiene compases para convertir.")

            resolved_states = []
            default_beats = max(1, int(score["time_signature"][0]))
            default_beat_type = int(score["time_signature"][1])
            for measures in part_measures:
                part_states = []
                divisions = 1
                beats = default_beats
                beat_type = default_beat_type
                for measure in measures:
                    attributes_node = measure.find("attributes")
                    if attributes_node is not None:
                        divisions_text = attributes_node.findtext("divisions", "")
                        if str(divisions_text).strip():
                            try:
                                divisions = max(1, int(float(str(divisions_text).strip())))
                            except (TypeError, ValueError):
                                divisions = max(1, divisions)
                        time_node = attributes_node.find("time")
                        if time_node is not None:
                            beats_text = time_node.findtext("beats", "")
                            beat_type_text = time_node.findtext("beat-type", "")
                            try:
                                beats_candidate = int(str(beats_text).strip())
                                beat_type_candidate = int(str(beat_type_text).strip())
                            except (TypeError, ValueError):
                                beats_candidate = beats
                                beat_type_candidate = beat_type
                            if beats_candidate > 0:
                                beats = beats_candidate
                            if beat_type_candidate in (1, 2, 4, 8, 16, 32, 64):
                                beat_type = beat_type_candidate
                    part_states.append({
                        "divisions": max(1, divisions),
                        "beats": max(1, beats),
                        "beat_type": beat_type if beat_type in (1, 2, 4, 8, 16, 32, 64) else 4
                    })
                resolved_states.append(part_states)

            events_absolute = []
            occupied_units_by_staff = {"treble": [], "bass": []}
            global_end_unit = 0
            absolute_beat_cursor = 0.0
            active_ties = {}

            for measure_index in repeat_sequence:
                lead_state = (
                    resolved_states[0][measure_index]
                    if resolved_states and measure_index < len(resolved_states[0])
                    else {"beats": default_beats, "beat_type": default_beat_type}
                )
                base_measure_beats = (
                    float(lead_state["beats"]) * (4.0 / max(1.0, float(lead_state["beat_type"])))
                )
                measure_span = max(0.0, base_measure_beats)

                for part_index, measures in enumerate(part_measures):
                    if measure_index >= len(measures):
                        continue
                    measure = measures[measure_index]
                    state = resolved_states[part_index][measure_index]
                    divisions = max(1, int(state["divisions"]))
                    cursor_by_voice = {}
                    last_note_start_by_voice = {}
                    local_max_beat = 0.0

                    for item in list(measure):
                        tag = item.tag
                        if tag == "backup":
                            duration_text = item.findtext("duration", "")
                            try:
                                duration_div = max(0.0, float(str(duration_text).strip()))
                            except (TypeError, ValueError):
                                duration_div = 0.0
                            voice = 1
                            voice_text = item.findtext("voice", "")
                            if str(voice_text).strip():
                                try:
                                    voice = max(1, int(float(str(voice_text).strip())))
                                except (TypeError, ValueError):
                                    voice = 1
                            cursor_by_voice[voice] = max(
                                0.0,
                                float(cursor_by_voice.get(voice, 0.0)) - (duration_div / divisions)
                            )
                            continue
                        if tag == "forward":
                            duration_text = item.findtext("duration", "")
                            try:
                                duration_div = max(0.0, float(str(duration_text).strip()))
                            except (TypeError, ValueError):
                                duration_div = 0.0
                            voice = 1
                            voice_text = item.findtext("voice", "")
                            if str(voice_text).strip():
                                try:
                                    voice = max(1, int(float(str(voice_text).strip())))
                                except (TypeError, ValueError):
                                    voice = 1
                            cursor_by_voice[voice] = float(cursor_by_voice.get(voice, 0.0)) + (duration_div / divisions)
                            local_max_beat = max(local_max_beat, cursor_by_voice[voice])
                            continue
                        if tag != "note":
                            continue

                        if item.find("grace") is not None:
                            continue

                        voice_text = item.findtext("voice", "")
                        try:
                            voice = max(1, int(float(str(voice_text).strip())))
                        except (TypeError, ValueError):
                            voice = 1
                        is_chord = item.find("chord") is not None
                        start_in_measure = float(cursor_by_voice.get(voice, 0.0))
                        if is_chord:
                            start_in_measure = float(last_note_start_by_voice.get(voice, start_in_measure))

                        duration_text = item.findtext("duration", "")
                        duration_beats = 0.0
                        if str(duration_text).strip():
                            try:
                                duration_div = max(0.0, float(str(duration_text).strip()))
                                duration_beats = duration_div / divisions
                            except (TypeError, ValueError):
                                duration_beats = 0.0
                        if duration_beats <= 0.0:
                            type_value = str(item.findtext("type", "")).strip().lower()
                            mapped = NOTE_TYPE_MAP.get(type_value)
                            if mapped is not None:
                                duration_beats = float(mapped["beats"])
                        if duration_beats <= 0.0:
                            continue

                        if not is_chord:
                            cursor_by_voice[voice] = start_in_measure + duration_beats
                        last_note_start_by_voice[voice] = start_in_measure
                        local_max_beat = max(local_max_beat, start_in_measure + duration_beats)

                        is_rest = item.find("rest") is not None
                        if is_rest:
                            continue

                        pitch, accidental = self._musicxml_pitch_from_note(item)
                        if pitch is None:
                            continue

                        staff_node = item.find("staff")
                        if staff_node is not None and str(staff_node.text or "").strip():
                            try:
                                staff_number = max(1, int(float(str(staff_node.text).strip())))
                            except (TypeError, ValueError):
                                staff_number = 1
                        else:
                            hand = hand_for_pitch(self.settings, pitch)
                            staff_number = 2 if hand == "left" else 1
                        staff = "bass" if staff_number >= 2 else "treble"

                        tie_start, tie_stop = self._musicxml_read_tie_flags(item)
                        absolute_start = absolute_beat_cursor + start_in_measure
                        tie_key = (part_index, staff_number, voice, pitch)
                        payload = {
                            "start_beat": absolute_start,
                            "duration_beats": duration_beats,
                            "staff": staff,
                            "pitch": int(pitch),
                            "accidental": accidental,
                            "velocity": 84,
                            "tie_key": tie_key
                        }

                        if tie_stop:
                            pending = active_ties.get(tie_key)
                            if pending is not None:
                                pending["duration_beats"] += duration_beats
                                if tie_start:
                                    continue
                                events_absolute.append(pending)
                                del active_ties[tie_key]
                                continue

                        if tie_start:
                            pending = active_ties.get(tie_key)
                            if pending is None:
                                active_ties[tie_key] = payload
                            else:
                                pending["duration_beats"] += duration_beats
                            continue

                        events_absolute.append(payload)

                    if local_max_beat > measure_span:
                        measure_span = local_max_beat

                absolute_beat_cursor += max(0.0, measure_span)

            for pending in active_ties.values():
                events_absolute.append(pending)

            if not events_absolute:
                raise ValueError("El archivo MusicXML no contiene notas para convertir.")

            events_units = []
            for index, event in enumerate(
                sorted(events_absolute, key=lambda item: (item["start_beat"], item["staff"], item["pitch"]))
            ):
                start_beat = max(0.0, float(event["start_beat"]))
                duration_beats = max(quantization_step, float(event["duration_beats"]))
                start_unit = int(round(start_beat * quantization_units_per_beat))
                duration_unit = max(1, int(round(duration_beats * quantization_units_per_beat)))
                end_unit = start_unit + duration_unit
                global_end_unit = max(global_end_unit, end_unit)
                occupied_units_by_staff[event["staff"]].append((start_unit, end_unit))
                note_type = min(
                    note_type_choices,
                    key=lambda item: (abs(item[1] - duration_beats), item[1])
                )[0]
                events_units.append({
                    "kind": "note",
                    "id": f"{score['id']}-xml-{index + 1}",
                    "start_unit": start_unit,
                    "duration_unit": duration_unit,
                    "note_type": note_type,
                    "staff": event["staff"],
                    "pitch": int(event["pitch"]),
                    "accidental": event["accidental"],
                    "velocity": int(event.get("velocity", 84))
                })

            for staff in ("treble", "bass"):
                merged = self._merge_intervals_units(occupied_units_by_staff[staff])
                cursor_unit = 0
                for start_unit, end_unit in merged:
                    if start_unit > cursor_unit:
                        self._fill_staff_rest_events_units(
                            staff,
                            cursor_unit,
                            start_unit,
                            measure_units,
                            rest_type_units_desc,
                            events_units
                        )
                    cursor_unit = max(cursor_unit, end_unit)
                if global_end_unit > cursor_unit:
                    self._fill_staff_rest_events_units(
                        staff,
                        cursor_unit,
                        global_end_unit,
                        measure_units,
                        rest_type_units_desc,
                        events_units
                    )

            final_events = []
            rest_counter = 0
            for event in sorted(
                events_units,
                key=lambda item: (
                    int(item["start_unit"]),
                    0 if item["kind"] == "note" else 1,
                    0 if item["staff"] == "treble" else 1,
                    str(item.get("id", ""))
                )
            ):
                start_beat = event["start_unit"] / quantization_units_per_beat
                duration_beats = event["duration_unit"] / quantization_units_per_beat
                page = int(start_beat // page_span)
                start_in_page = start_beat - page * page_span
                event_id = event.get("id")
                if not event_id:
                    rest_counter += 1
                    event_id = f"{score['id']}-rest-{rest_counter}"
                final_events.append({
                    "id": event_id,
                    "page": page,
                    "start_beat": round(start_in_page, 4),
                    "duration_beats": round(duration_beats, 4),
                    "note_type": event["note_type"],
                    "staff": event["staff"],
                    "pitch": event["pitch"],
                    "accidental": event.get("accidental"),
                    "velocity": event["velocity"]
                })

            score["events"] = final_events
            sanitized = sanitize_score(score, index=len(self.scores))
            self.scores.append(sanitized)
            self.active_score_id = sanitized["id"]
            self._set_source_mode("score")
            self._apply_source()
            self.audio.request_reset()
            return copy_score(sanitized)

    def create_score_from_midi(self, midi_reference, score_name=None):
        with self._lock:
            relative, absolute = self._resolve_project_midi(midi_reference)
            midi_data = load_midi_file(absolute)
            valid_tracks = {track.index for track in midi_data.tracks}
            selected_tracks = [
                track for track in self.settings.selected_tracks
                if track in valid_tracks
            ]
            if not selected_tracks:
                raise ValueError(
                    "No hay pistas seleccionadas para convertir a partitura."
                )

            selected_set = set(selected_tracks)
            notes = [
                note for note in midi_data.notes
                if note.track in selected_set and note.end > note.start
            ]
            if not notes:
                raise ValueError(
                    "Las pistas seleccionadas no contienen notas para convertir."
                )

            filename = os.path.splitext(os.path.basename(relative))[0]
            name = filename
            if isinstance(score_name, str) and score_name.strip():
                name = score_name.strip()
            score = default_score(name)
            tempo = max(20, min(280, int(score.get("tempo", DEFAULT_TEMPO))))
            beats_per_second = tempo / 60.0
            page_span = beats_per_page(
                score["time_signature"],
                systems_per_page(score)
            )
            quantization_step = 0.0625
            quantization_units_per_beat = max(
                1,
                int(round(1.0 / quantization_step))
            )
            measure_units = max(
                1,
                int(round(beats_per_measure(score["time_signature"]) * quantization_units_per_beat))
            )
            note_types = [
                (key, beats)
                for key, _label, beats, is_rest in NOTE_TYPES
                if not is_rest
            ]
            rest_type_units_desc = sorted(
                [
                    (
                        key,
                        max(1, int(round(beats * quantization_units_per_beat)))
                    )
                    for key, _label, beats, is_rest in NOTE_TYPES
                    if is_rest
                ],
                key=lambda item: item[1],
                reverse=True
            )
            events_absolute = []
            occupied_units_by_staff = {
                "treble": [],
                "bass": []
            }
            global_end_unit = 0

            for index, note in enumerate(notes):
                start_beat = max(0.0, note.start * beats_per_second)
                duration = max(quantization_step, (note.end - note.start) * beats_per_second)
                start_beat = round(start_beat / quantization_step) * quantization_step
                duration = max(
                    quantization_step,
                    round(duration / quantization_step) * quantization_step
                )
                note_type = min(
                    note_types,
                    key=lambda item: (
                        abs(item[1] - duration),
                        item[1]
                    )
                )[0]
                hand = hand_for_pitch(self.settings, int(note.pitch))
                staff = "bass" if hand == "left" else "treble"
                start_unit = int(round(start_beat * quantization_units_per_beat))
                duration_unit = max(1, int(round(duration * quantization_units_per_beat)))
                end_unit = start_unit + duration_unit
                global_end_unit = max(global_end_unit, end_unit)
                occupied_units_by_staff[staff].append((start_unit, end_unit))
                events_absolute.append({
                    "kind": "note",
                    "id": f"{score['id']}-midi-{index + 1}",
                    "start_unit": start_unit,
                    "duration_unit": duration_unit,
                    "note_type": note_type,
                    "staff": staff,
                    "pitch": int(note.pitch),
                    "accidental": "flat" if int(note.pitch) % 12 in (1, 3, 6, 8, 10) else "natural",
                    "velocity": max(1, min(127, int(note.velocity)))
                })

            for staff in ("treble", "bass"):
                merged = self._merge_intervals_units(occupied_units_by_staff[staff])
                cursor_unit = 0
                for start_unit, end_unit in merged:
                    if start_unit > cursor_unit:
                        self._fill_staff_rest_events_units(
                            staff,
                            cursor_unit,
                            start_unit,
                            measure_units,
                            rest_type_units_desc,
                            events_absolute
                        )
                    cursor_unit = max(cursor_unit, end_unit)
                if global_end_unit > cursor_unit:
                    self._fill_staff_rest_events_units(
                        staff,
                        cursor_unit,
                        global_end_unit,
                        measure_units,
                        rest_type_units_desc,
                        events_absolute
                    )

            events = []
            rest_counter = 0
            for event in sorted(
                events_absolute,
                key=lambda item: (
                    int(item["start_unit"]),
                    0 if item["kind"] == "note" else 1,
                    0 if item["staff"] == "treble" else 1,
                    str(item.get("id", ""))
                )
            ):
                start_beat = event["start_unit"] / quantization_units_per_beat
                duration_beats = event["duration_unit"] / quantization_units_per_beat
                page = int(start_beat // page_span)
                start_in_page = start_beat - page * page_span
                event_id = event.get("id")
                if not event_id:
                    rest_counter += 1
                    event_id = f"{score['id']}-rest-{rest_counter}"
                events.append({
                    "id": event_id,
                    "page": page,
                    "start_beat": round(start_in_page, 4),
                    "duration_beats": round(duration_beats, 4),
                    "note_type": event["note_type"],
                    "staff": event["staff"],
                    "pitch": event["pitch"],
                    "accidental": event.get("accidental"),
                    "velocity": event["velocity"]
                })

            score["events"] = events
            sanitized = sanitize_score(score, index=len(self.scores))
            self.scores.append(sanitized)
            self.active_score_id = sanitized["id"]
            self._set_source_mode("score")
            self._apply_source()
            self.audio.request_reset()
            return copy_score(sanitized)

    def score_catalog(self):
        with self._lock:
            return {
                "scores": [copy_score(score) for score in self.scores],
                "active_score_id": self.active_score_id,
                "source_mode": self.source_mode,
                "clef_options": list(CLEF_OPTIONS),
                "note_types": [
                    {
                        "key": key,
                        "label": label,
                        "beats": beats,
                        "is_rest": is_rest
                    }
                    for key, label, beats, is_rest in NOTE_TYPES
                ],
                "accidental_options": [
                    {
                        "key": key,
                        "label": (
                            "Natural" if key == "natural"
                            else ("Bemol" if key == "flat" else "Sostenido")
                        )
                    }
                    for key in ACCIDENTAL_OPTIONS
                ],
                "defaults": {
                    "tempo": DEFAULT_TEMPO,
                    "systems_per_page": SYSTEMS_PER_PAGE,
                    "measures_per_system": MEASURES_PER_SYSTEM
                }
            }

    def _state_meta_unlocked(self):
        self._resolve_delayed_start_unlocked()
        timeline_seconds = self.engine.current_time()
        score = self._active_score()
        source_name = ""
        if self.source_mode == "score" and score is not None:
            source_name = score["name"]
        elif self.source_mode == "midi" and self.midi_file is not None:
            path = getattr(self.midi_file, "path", "")
            source_name = os.path.basename(path) if path else "MIDI"
        return {
            "loaded": self.loaded,
            "source_mode": self.source_mode,
            "source_name": source_name,
            "active_score_id": self.active_score_id,
            "scores_count": len(self.scores),
            "sound_requested": self.settings.sound_enabled,
            "metronome_enabled": self.settings.metronome_enabled,
            "metronome_tempo_mode": self._normalize_metronome_tempo_mode(
                self.settings.metronome_tempo_mode
            ),
            "metronome_bpm": self._normalize_metronome_bpm(
                self.settings.metronome_bpm
            ),
            "metronome_effective_bpm": self._metronome_effective_bpm_unlocked(
                timeline_seconds
            ),
            "metronome_subdivision": self.settings.metronome_subdivision,
            "start_delay_remaining": self._start_delay_remaining_unlocked(),
            "keyboard_entry_zone_eighths": self.settings.keyboard_entry_zone_eighths,
            "score_symbol_size_offset_percent": self.settings.score_symbol_size_offset_percent,
            "score_note_duration_line_enabled": self.settings.score_note_duration_line_enabled,
            "load_warning": self.load_warning,
            "score_highlight_colors": {
                "left_upcoming_color": self.settings.left_upcoming_color,
                "left_active_color": self.settings.left_active_color,
                "right_upcoming_color": self.settings.right_upcoming_color,
                "right_active_color": self.settings.right_active_color
            }
        }

    def get_state(self):
        position = 0.0
        duration = self.engine.duration
        playing = self.engine.playing
        speed = self.engine.speed
        metronome_effective_bpm = float(self._normalize_metronome_bpm(self.settings.metronome_bpm))
        meta = None

        if self._lock.acquire(blocking=False):
            try:
                meta = self._state_meta_unlocked()
                position = self.engine.current_time()
                duration = self.engine.duration
                playing = self.engine.playing
                speed = self.engine.speed
                metronome_effective_bpm = self._metronome_effective_bpm_unlocked(position)
                meta["metronome_effective_bpm"] = metronome_effective_bpm
                self._state_meta_cache = meta
            finally:
                self._lock.release()
        else:
            meta = dict(self._state_meta_cache)
            highlight = meta.get("score_highlight_colors", {})
            meta["score_highlight_colors"] = dict(highlight)
            metronome_effective_bpm = float(
                meta.get(
                    "metronome_effective_bpm",
                    self._normalize_metronome_bpm(
                        meta.get("metronome_bpm", self.settings.metronome_bpm)
                    )
                )
            )

        audio_error = self.audio.error
        return {
            "loaded": bool(meta.get("loaded")),
            "position": position,
            "duration": duration,
            "playing": playing,
            "speed": speed,
            "sound_enabled": bool(meta.get("sound_requested")) and not audio_error,
            "metronome_enabled": bool(meta.get("metronome_enabled")),
            "metronome_tempo_mode": self._normalize_metronome_tempo_mode(
                meta.get("metronome_tempo_mode", self.settings.metronome_tempo_mode)
            ),
            "metronome_bpm": self._normalize_metronome_bpm(
                meta.get("metronome_bpm", self.settings.metronome_bpm)
            ),
            "metronome_effective_bpm": float(
                self._normalize_metronome_bpm(metronome_effective_bpm)
            ),
            "metronome_bpm_min": self.METRONOME_BPM_MIN,
            "metronome_bpm_max": self.METRONOME_BPM_MAX,
            "metronome_subdivision": str(
                meta.get("metronome_subdivision", self.settings.metronome_subdivision)
            ),
            "metronome_subdivision_options": self.metronome_subdivision_options(),
            "error": audio_error or meta.get("load_warning", ""),
            "source_mode": meta.get("source_mode", "midi"),
            "source_name": meta.get("source_name", ""),
            "active_score_id": meta.get("active_score_id"),
            "scores_count": int(meta.get("scores_count", 0)),
            "start_delay_remaining": max(0.0, float(meta.get("start_delay_remaining", 0.0))),
            "keyboard_entry_zone_eighths": int(
                meta.get(
                    "keyboard_entry_zone_eighths",
                    self.settings.keyboard_entry_zone_eighths
                )
            ),
            "score_symbol_size_offset_percent": float(
                meta.get(
                    "score_symbol_size_offset_percent",
                    self.settings.score_symbol_size_offset_percent
                )
            ),
            "score_note_duration_line_enabled": bool(
                meta.get(
                    "score_note_duration_line_enabled",
                    self.settings.score_note_duration_line_enabled
                )
            ),
            "score_highlight_colors": meta.get("score_highlight_colors", {
                "left_upcoming_color": self.settings.left_upcoming_color,
                "left_active_color": self.settings.left_active_color,
                "right_upcoming_color": self.settings.right_upcoming_color,
                "right_active_color": self.settings.right_active_color
            })
        }
