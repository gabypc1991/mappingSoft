import copy
import threading


DEFAULT_SETTINGS = {
    "midi_file": "",
    "sound_enabled": False,
    "metronome_enabled": False,
    "metronome_tempo_mode": "sync",
    "metronome_bpm": 120,
    "metronome_subdivision": "quarter",
    "audio_output_name": "",
    "audio_muted": False,
    "audio_volume_percent": 100.0,
    "selected_tracks": [],
    "left_max_pitch": 59,
    "manual_hands": {},
    "show_note_names": True,
    "note_notation": "C",
    "show_midi_numbers": False,
    "keyboard_min_pitch": 21,
    "keyboard_max_pitch": 108,
    "keyboard_semitone_offset": 0,
    "left_color": "#ff9f43",
    "right_color": "#3da5ff",
    "left_upcoming_color": "#ffd28a",
    "right_upcoming_color": "#a8dcff",
    "left_active_color": "#ff6b00",
    "right_active_color": "#0066ff",
    "left_black_upcoming_color": "#ffd28a",
    "right_black_upcoming_color": "#a8dcff",
    "left_black_active_color": "#ff6b00",
    "right_black_active_color": "#0066ff",
    "incorrect_color": "#ff5555",
    "anticipation_seconds": 5.0,
    "anticipation_scale": 1.0,
    "keyboard_entry_zone_eighths": 4,
    "keyboard_upcoming_segment_gap_pixels": 1,
    "white_key_width_offset_percent": 0.0,
    "black_key_width_offset_percent": 0.0,
    "keyboard_progressive_upcoming_fill": True,
    "note_spacing": 1.0,
    "indicator_size": 0.8,
    "score_symbol_size_offset_percent": 0.0,
    "score_note_duration_line_enabled": False,
    "anticipation_orientation": "vertical",
    "key_widths": {}
}


class PianoSettings:
    def __init__(self, data=None):
        self._lock = threading.RLock()
        source = data if isinstance(data, dict) else {}
        self.data = copy.deepcopy(DEFAULT_SETTINGS)
        self.data.update(source)
        # Proyectos anteriores usaban un único color activo/próximo para ambas manos.
        for legacy, state in (("active_color", "active"), ("upcoming_color", "upcoming")):
            if legacy in source:
                for hand in ("left", "right"):
                    key = f"{hand}_{state}_color"
                    if key not in source:
                        self.data[key] = source[legacy]
        for hand, state in (
            ("left", "upcoming"),
            ("right", "upcoming"),
            ("left", "active"),
            ("right", "active")
        ):
            black_key = f"{hand}_black_{state}_color"
            fallback_key = f"{hand}_{state}_color"
            if black_key not in source:
                self.data[black_key] = self.data[fallback_key]
        self.sanitize()

    def sanitize(self):
        with self._lock:
            self._sanitize()

    def _sanitize(self):
        data = self.data

        def bounded_float(key, default, minimum, maximum):
            try:
                value = float(data.get(key, default))
            except (TypeError, ValueError):
                value = default
            data[key] = max(minimum, min(maximum, value))

        def bounded_int(key, default, minimum, maximum):
            try:
                value = int(data.get(key, default))
            except (TypeError, ValueError):
                value = default
            data[key] = max(minimum, min(maximum, value))

        bounded_int("keyboard_min_pitch", 21, 0, 127)
        bounded_int("keyboard_max_pitch", 108, data["keyboard_min_pitch"], 127)
        bounded_int("left_max_pitch", 59, data["keyboard_min_pitch"], data["keyboard_max_pitch"])
        bounded_int("keyboard_semitone_offset", 0, -4, 4)
        bounded_float("anticipation_seconds", 5.0, 0.25, 30.0)
        bounded_float("anticipation_scale", 1.0, 0.1, 5.0)
        bounded_int("keyboard_entry_zone_eighths", 4, 1, 7)
        bounded_int("keyboard_upcoming_segment_gap_pixels", 1, 0, 12)
        bounded_float("white_key_width_offset_percent", 0.0, -50.0, 50.0)
        bounded_float("black_key_width_offset_percent", 0.0, -50.0, 50.0)
        bounded_float("note_spacing", 1.0, 0.1, 4.0)
        bounded_float("indicator_size", 0.8, 0.1, 1.0)
        bounded_float("score_symbol_size_offset_percent", 0.0, -50.0, 50.0)
        bounded_float("audio_volume_percent", 100.0, 0.0, 100.0)
        bounded_int("metronome_bpm", 120, 20, 280)

        if data.get("note_notation") not in ("C", "DO"):
            data["note_notation"] = "C"
        if data.get("anticipation_orientation") not in ("vertical", "horizontal"):
            data["anticipation_orientation"] = "vertical"
        if data.get("metronome_tempo_mode") not in ("sync", "manual"):
            data["metronome_tempo_mode"] = "sync"
        for key, default in (
            ("show_note_names", True),
            ("show_midi_numbers", False),
            ("sound_enabled", False),
            ("metronome_enabled", False),
            ("audio_muted", False),
            ("keyboard_progressive_upcoming_fill", True),
            ("score_note_duration_line_enabled", False)
        ):
            if not isinstance(data.get(key), bool):
                data[key] = default
        if data.get("metronome_subdivision") not in (
            "whole",
            "half",
            "quarter",
            "eighth",
            "eighth_triplet",
            "sixteenth",
            "thirty_second"
        ):
            data["metronome_subdivision"] = "quarter"
        output_name = data.get("audio_output_name")
        if not isinstance(output_name, str):
            output_name = ""
        data["audio_output_name"] = output_name.strip()
        if not isinstance(data.get("manual_hands"), dict):
            data["manual_hands"] = {}
        data["manual_hands"] = {
            str(int(pitch)): hand
            for pitch, hand in data["manual_hands"].items()
            if str(pitch).isdigit()
            and 0 <= int(pitch) <= 127
            and hand in ("left", "right")
        }
        if not isinstance(data.get("key_widths"), dict):
            data["key_widths"] = {}
        normalized_widths = {}
        for pitch, value in data["key_widths"].items():
            try:
                pitch_number = int(pitch)
                ratio = float(value)
            except (TypeError, ValueError):
                continue
            if 0 <= pitch_number <= 127 and 0.25 <= ratio <= 4.0:
                normalized_widths[str(pitch_number)] = ratio
        data["key_widths"] = normalized_widths
        tracks = data.get("selected_tracks", [])
        if not isinstance(tracks, list):
            tracks = []
        data["selected_tracks"] = sorted({
            int(track) for track in tracks
            if isinstance(track, (int, float, str)) and str(track).isdigit()
        })

        data.pop("active_color", None)
        data.pop("upcoming_color", None)
        for key in (
            "left_color", "right_color",
            "left_upcoming_color", "right_upcoming_color",
            "left_active_color", "right_active_color",
            "left_black_upcoming_color", "right_black_upcoming_color",
            "left_black_active_color", "right_black_active_color",
            "incorrect_color"
        ):
            default = DEFAULT_SETTINGS[key]
            value = data.get(key)
            if not isinstance(value, str) or len(value) != 7 or not value.startswith("#"):
                data[key] = default
            else:
                try:
                    int(value[1:], 16)
                except ValueError:
                    data[key] = default

    def to_dict(self):
        with self._lock:
            return copy.deepcopy(self.data)

    def __getattr__(self, name):
        try:
            with self._lock:
                return self.data[name]
        except KeyError as error:
            raise AttributeError(name) from error

    def update(self, **values):
        with self._lock:
            self.data.update(values)
            self._sanitize()
