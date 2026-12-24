import copy
import uuid

from piano.midi_manager import MidiNote


SYSTEMS_PER_PAGE = 5
MEASURES_PER_SYSTEM = 4
DEFAULT_TIME_SIGNATURE = (4, 4)
DEFAULT_TEMPO = 120
CLEF_OPTIONS = ("sol", "fa", "do")

NOTE_TYPES = (
    ("whole", "Redonda", 4.0, False),
    ("half", "Blanca", 2.0, False),
    ("quarter", "Negra", 1.0, False),
    ("eighth", "Corchea", 0.5, False),
    ("sixteenth", "Semicorchea", 0.25, False),
    ("thirty_second", "Fusa", 0.125, False),
    ("sixty_fourth", "Semifusa", 0.0625, False),
    ("whole_rest", "Silencio de redonda", 4.0, True),
    ("half_rest", "Silencio de blanca", 2.0, True),
    ("quarter_rest", "Silencio de negra", 1.0, True),
    ("eighth_rest", "Silencio de corchea", 0.5, True),
    ("sixteenth_rest", "Silencio de semicorchea", 0.25, True),
    ("thirty_second_rest", "Silencio de fusa", 0.125, True),
    ("sixty_fourth_rest", "Silencio de semifusa", 0.0625, True),
)
ACCIDENTAL_OPTIONS = ("natural", "flat", "sharp")

NOTE_TYPE_MAP = {
    key: {
        "key": key,
        "label": label,
        "beats": beats,
        "is_rest": is_rest
    }
    for key, label, beats, is_rest in NOTE_TYPES
}

_CLEF_ANCHOR_PITCH = {
    "sol": 64,
    "fa": 43,
    "do": 60
}

_NATURAL_PITCHES = tuple(
    pitch for pitch in range(128)
    if pitch % 12 in (0, 2, 4, 5, 7, 9, 11)
)
_NATURAL_INDEX = {pitch: index for index, pitch in enumerate(_NATURAL_PITCHES)}


def _bounded_int(value, default, minimum, maximum):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, value))


def beats_per_measure(time_signature):
    numerator, denominator = time_signature
    return numerator * (4.0 / denominator)


def systems_per_page(score=None):
    source = score if isinstance(score, dict) else {}
    return _bounded_int(source.get("systems_per_page"), SYSTEMS_PER_PAGE, 1, 8)


def beats_per_page(time_signature, systems=None):
    systems_count = _bounded_int(
        systems,
        SYSTEMS_PER_PAGE,
        1,
        8
    )
    return beats_per_measure(time_signature) * MEASURES_PER_SYSTEM * systems_count


def _steps_from_pitch(base_pitch, pitch):
    base = _NATURAL_INDEX.get(base_pitch, _NATURAL_INDEX[60])
    closest = min(_NATURAL_PITCHES, key=lambda value: abs(value - pitch))
    return _NATURAL_INDEX[closest] - base


def _auto_stem_down(staff, pitch, upper_clef="sol", lower_clef="fa"):
    if pitch is None:
        return False
    if staff == "bass":
        anchor = _CLEF_ANCHOR_PITCH.get(lower_clef, _CLEF_ANCHOR_PITCH["fa"])
    else:
        anchor = _CLEF_ANCHOR_PITCH.get(upper_clef, _CLEF_ANCHOR_PITCH["sol"])
    steps = _steps_from_pitch(anchor, int(pitch))
    return steps >= 4


def _is_black_pitch(pitch):
    return int(pitch) % 12 in (1, 3, 6, 8, 10)


def _default_accidental_for_pitch(pitch):
    if _is_black_pitch(int(pitch)):
        return "flat"
    return "natural"


def _normalize_accidental_for_pitch(value, pitch):
    if not isinstance(pitch, int):
        return "natural"
    normalized = str(value or "").strip().lower()
    if normalized not in ACCIDENTAL_OPTIONS:
        normalized = _default_accidental_for_pitch(pitch)
    if _is_black_pitch(pitch):
        if normalized == "natural":
            return _default_accidental_for_pitch(pitch)
        return normalized
    return "natural"


def default_score(name=None):
    label = str(name).strip() if name else ""
    if not label:
        label = "Partitura"
    return {
        "id": uuid.uuid4().hex,
        "name": label,
        "tempo": DEFAULT_TEMPO,
        "time_signature": list(DEFAULT_TIME_SIGNATURE),
        "systems_per_page": SYSTEMS_PER_PAGE,
        "page_count": 1,
        "key_signature": "C",
        "upper_clef": "sol",
        "lower_clef": "fa",
        "staff_line_accidentals": [],
        "events": []
    }


def _sanitize_time_signature(raw):
    if (
        isinstance(raw, (list, tuple))
        and len(raw) >= 2
    ):
        numerator = _bounded_int(raw[0], DEFAULT_TIME_SIGNATURE[0], 1, 12)
        denominator = _bounded_int(raw[1], DEFAULT_TIME_SIGNATURE[1], 1, 64)
        valid_denominators = (1, 2, 4, 8, 16, 32, 64)
        if denominator not in valid_denominators:
            denominator = DEFAULT_TIME_SIGNATURE[1]
        return [numerator, denominator]
    return list(DEFAULT_TIME_SIGNATURE)


def sanitize_score(data, index=0):
    source = data if isinstance(data, dict) else {}
    score = default_score(source.get("name") or f"Partitura {index + 1}")
    raw_id = source.get("id")
    if isinstance(raw_id, str) and raw_id.strip():
        score["id"] = raw_id.strip()
    score["name"] = str(source.get("name", score["name"])).strip() or score["name"]
    score["tempo"] = _bounded_int(source.get("tempo"), DEFAULT_TEMPO, 20, 280)
    score["time_signature"] = _sanitize_time_signature(source.get("time_signature"))
    score["systems_per_page"] = systems_per_page(source)
    score["page_count"] = _bounded_int(source.get("page_count", source.get("pages", 1)), 1, 1, 1000)
    key_signature = source.get("key_signature", "C")
    score["key_signature"] = str(key_signature).strip().upper() or "C"
    upper_clef = str(source.get("upper_clef", score["upper_clef"])).strip().lower()
    lower_clef = str(source.get("lower_clef", score["lower_clef"])).strip().lower()
    if upper_clef not in CLEF_OPTIONS:
        upper_clef = "sol"
    if lower_clef not in CLEF_OPTIONS:
        lower_clef = "fa"
    score["upper_clef"] = upper_clef
    score["lower_clef"] = lower_clef
    staff_line_accidentals = []
    raw_staff_line_accidentals = source.get("staff_line_accidentals", [])
    if isinstance(raw_staff_line_accidentals, list):
        merged = {}
        for raw in raw_staff_line_accidentals:
            if not isinstance(raw, dict):
                continue
            staff = raw.get("staff")
            if staff not in ("treble", "bass"):
                continue
            accidental = str(raw.get("accidental", "")).strip().lower()
            if accidental not in ("flat", "sharp"):
                continue
            step = _bounded_int(raw.get("step"), 0, -64, 64)
            system_index = _bounded_int(raw.get("system_index"), 0, 0, 100000)
            merged[(system_index, staff, step)] = {
                "system_index": system_index,
                "staff": staff,
                "step": step,
                "accidental": accidental
            }
        staff_line_accidentals = sorted(
            merged.values(),
            key=lambda item: (item["system_index"], item["staff"], item["step"])
        )
    score["staff_line_accidentals"] = staff_line_accidentals

    events = []
    raw_events = source.get("events", [])
    if isinstance(raw_events, list):
        for event_index, raw in enumerate(raw_events):
            if not isinstance(raw, dict):
                continue
            note_type = raw.get("note_type")
            if note_type not in NOTE_TYPE_MAP:
                note_type = "quarter"
            note_info = NOTE_TYPE_MAP[note_type]
            try:
                start_beat = float(raw.get("start_beat", 0.0))
            except (TypeError, ValueError):
                start_beat = 0.0
            if start_beat < 0:
                start_beat = 0.0
            try:
                duration_beats = float(raw.get("duration_beats", note_info["beats"]))
            except (TypeError, ValueError):
                duration_beats = note_info["beats"]
            duration_beats = max(0.0625, min(16.0, duration_beats))
            staff = raw.get("staff")
            if staff not in ("treble", "bass"):
                staff = "treble"
            pitch = raw.get("pitch")
            stem_down = raw.get("stem_down")
            accidental = raw.get("accidental")
            accidental_override = raw.get("accidental_override")
            if note_info["is_rest"]:
                pitch = None
                stem_down = None
                accidental = None
                accidental_override = None
            else:
                pitch = _bounded_int(pitch, 60, 0, 127)
                accidental = _normalize_accidental_for_pitch(accidental, pitch)
                if isinstance(stem_down, bool):
                    stem_down = stem_down
                else:
                    stem_down = _auto_stem_down(
                        staff,
                        pitch,
                        upper_clef=score["upper_clef"],
                        lower_clef=score["lower_clef"]
                    )
            page = _bounded_int(raw.get("page", 0), 0, 0, 999)
            velocity = _bounded_int(raw.get("velocity", 84), 84, 1, 127)
            event_id = raw.get("id")
            if not isinstance(event_id, str) or not event_id.strip():
                event_id = f"{score['id']}-{event_index + 1}"
            event = {
                "id": event_id,
                "page": page,
                "start_beat": round(start_beat, 4),
                "duration_beats": round(duration_beats, 4),
                "note_type": note_type,
                "staff": staff,
                "pitch": pitch,
                "velocity": velocity,
                "accidental": accidental
            }
            if stem_down is not None:
                event["stem_down"] = bool(stem_down)
            if accidental_override is True:
                event["accidental_override"] = True
            events.append(event)
    events.sort(key=lambda item: (item["page"], item["start_beat"], item["id"]))
    score["events"] = events
    event_page_count = 1
    if events:
        event_page_count = max(1, max(event.get("page", 0) for event in events) + 1)
    score["page_count"] = max(score["page_count"], event_page_count)
    return score


def sanitize_scores(data):
    sanitized = []
    seen = set()
    if isinstance(data, list):
        for index, raw_score in enumerate(data):
            score = sanitize_score(raw_score, index=index)
            base_id = score["id"]
            suffix = 1
            while score["id"] in seen:
                score["id"] = f"{base_id}_{suffix}"
                suffix += 1
            seen.add(score["id"])
            sanitized.append(score)
    return sanitized


def score_summary(score):
    events = score.get("events", [])
    pages = _bounded_int(score.get("page_count"), 1, 1, 1000)
    if events:
        pages = max(pages, max(event.get("page", 0) for event in events) + 1)
    return {
        "id": score["id"],
        "name": score["name"],
        "tempo": score["tempo"],
        "time_signature": list(score["time_signature"]),
        "pages": pages,
        "events": len(events)
    }


def score_to_notes(score):
    tempo = max(20, min(280, int(score.get("tempo", DEFAULT_TEMPO))))
    seconds_per_beat = 60.0 / tempo
    signature = _sanitize_time_signature(score.get("time_signature"))
    page_span = beats_per_page(signature, systems_per_page(score))
    notes = []
    timeline_duration = 0.0
    for event in score.get("events", []):
        info = NOTE_TYPE_MAP.get(event.get("note_type"))
        if info is None:
            continue
        start = (event.get("page", 0) * page_span + event.get("start_beat", 0.0)) * seconds_per_beat
        duration = max(0.0625, float(event.get("duration_beats", info["beats"])))
        end = start + duration * seconds_per_beat
        timeline_duration = max(timeline_duration, end)
        if info["is_rest"]:
            continue
        notes.append(MidiNote(
            pitch=int(event.get("pitch", 60)),
            start=float(start),
            end=float(end),
            velocity=int(event.get("velocity", 84)),
            track=0,
            channel=0
        ))
    notes.sort(key=lambda item: (item.start, item.pitch))
    duration = timeline_duration
    return tuple(notes), duration


def copy_score(score):
    return copy.deepcopy(sanitize_score(score))
