import copy
import uuid

from piano.midi_manager import MidiNote


SYSTEMS_PER_PAGE = 6
MEASURES_PER_SYSTEM = 4
DEFAULT_TIME_SIGNATURE = (4, 4)
DEFAULT_TEMPO = 120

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

NOTE_TYPE_MAP = {
    key: {
        "key": key,
        "label": label,
        "beats": beats,
        "is_rest": is_rest
    }
    for key, label, beats, is_rest in NOTE_TYPES
}


def _bounded_int(value, default, minimum, maximum):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, value))


def beats_per_measure(time_signature):
    numerator, denominator = time_signature
    return numerator * (4.0 / denominator)


def beats_per_page(time_signature):
    return beats_per_measure(time_signature) * MEASURES_PER_SYSTEM * SYSTEMS_PER_PAGE


def default_score(name=None):
    label = str(name).strip() if name else ""
    if not label:
        label = "Partitura"
    return {
        "id": uuid.uuid4().hex,
        "name": label,
        "tempo": DEFAULT_TEMPO,
        "time_signature": list(DEFAULT_TIME_SIGNATURE),
        "key_signature": "C",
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
    key_signature = source.get("key_signature", "C")
    score["key_signature"] = str(key_signature).strip().upper() or "C"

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
            if note_info["is_rest"]:
                pitch = None
            else:
                pitch = _bounded_int(pitch, 60, 0, 127)
            page = _bounded_int(raw.get("page", 0), 0, 0, 999)
            velocity = _bounded_int(raw.get("velocity", 84), 84, 1, 127)
            event_id = raw.get("id")
            if not isinstance(event_id, str) or not event_id.strip():
                event_id = f"{score['id']}-{event_index + 1}"
            events.append({
                "id": event_id,
                "page": page,
                "start_beat": round(start_beat, 4),
                "duration_beats": round(duration_beats, 4),
                "note_type": note_type,
                "staff": staff,
                "pitch": pitch,
                "velocity": velocity
            })
    events.sort(key=lambda item: (item["page"], item["start_beat"], item["id"]))
    score["events"] = events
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
    pages = 1
    if events:
        pages = max(1, max(event.get("page", 0) for event in events) + 1)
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
    page_span = beats_per_page(signature)
    notes = []
    for event in score.get("events", []):
        info = NOTE_TYPE_MAP.get(event.get("note_type"))
        if info is None or info["is_rest"]:
            continue
        start = (event.get("page", 0) * page_span + event.get("start_beat", 0.0)) * seconds_per_beat
        duration = max(0.0625, float(event.get("duration_beats", info["beats"])))
        end = start + duration * seconds_per_beat
        notes.append(MidiNote(
            pitch=int(event.get("pitch", 60)),
            start=float(start),
            end=float(end),
            velocity=int(event.get("velocity", 84)),
            track=0,
            channel=0
        ))
    notes.sort(key=lambda item: (item.start, item.pitch))
    duration = 0.0
    if notes:
        duration = max(note.end for note in notes)
    return tuple(notes), duration


def copy_score(score):
    return copy.deepcopy(sanitize_score(score))
