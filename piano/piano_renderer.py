import cv2
import numpy as np


NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
NOTE_NAMES_DO = ("DO", "DO#", "RE", "RE#", "MI", "FA", "FA#", "SOL", "SOL#", "LA", "LA#", "SI")
BLACK_NOTES = {1, 3, 6, 8, 10}
ANTICIPATION_LINE_RATIO = 0.82


def hex_to_bgr(value):
    value = value.lstrip("#")
    red, green, blue = (int(value[index:index + 2], 16) for index in (0, 2, 4))
    return blue, green, red


def note_name(pitch, notation="C"):
    names = NOTE_NAMES_DO if notation == "DO" else NOTE_NAMES
    return f"{names[pitch % 12]}{pitch // 12 - 1}"


def _width_ratio(settings, pitch):
    return float(settings.key_widths.get(str(pitch), 1.0))


def hand_for_pitch(settings, pitch):
    default = "left" if pitch <= settings.left_max_pitch else "right"
    return settings.manual_hands.get(str(pitch), default)


def hand_state_color(settings, hand, state):
    side = "left" if hand == "left" else "right"
    return hex_to_bgr(getattr(settings, f"{side}_{state}_color"))


def anticipation_window_seconds(settings):
    return max(0.25, settings.anticipation_seconds / settings.anticipation_scale)


def keyboard_upcoming_seconds(settings):
    try:
        zone_eighths = int(getattr(settings, "keyboard_entry_zone_eighths", 4))
    except (TypeError, ValueError):
        zone_eighths = 4
    zone_eighths = max(1, min(7, zone_eighths))
    trigger_ratio = zone_eighths / 8.0
    return anticipation_window_seconds(settings) * (1.0 - trigger_ratio)


def render_keyboard(width, height, notes, now, settings, selected_tracks=None, show_keys=True):
    width = max(2, int(width))
    height = max(2, int(height))
    image = np.zeros((height, width, 3), dtype=np.uint8)
    low = settings.keyboard_min_pitch
    high = settings.keyboard_max_pitch
    pitches = list(range(low, high + 1))
    white_pitches = [pitch for pitch in pitches if pitch % 12 not in BLACK_NOTES]
    black_weights = {
        pitch: 0.62 * _width_ratio(settings, pitch)
        for pitch in pitches
        if pitch % 12 in BLACK_NOTES
    }
    white_weights = []
    for pitch in white_pitches:
        weight = _width_ratio(settings, pitch)
        if pitch - 1 in black_weights:
            weight += black_weights[pitch - 1] / 2
        if pitch + 1 in black_weights:
            weight += black_weights[pitch + 1] / 2
        white_weights.append(weight)
    total_width = sum(white_weights) or 1.0
    white_boundaries = [0]
    accumulated = 0.0
    for white_weight in white_weights:
        accumulated += white_weight
        white_boundaries.append(int(round(width * accumulated / total_width)))

    white_positions = {}
    white_weight_by_pitch = dict(zip(white_pitches, white_weights))
    for index, pitch in enumerate(white_pitches):
        white_positions[pitch] = (white_boundaries[index], white_boundaries[index + 1])

    active = set()
    upcoming = set()
    upcoming_seconds = keyboard_upcoming_seconds(settings)
    for note in notes:
        if selected_tracks is not None and note.track not in selected_tracks:
            continue
        if note.pitch < low or note.pitch > high:
            continue
        if note.start <= now < note.end:
            active.add(note.pitch)
        elif now < note.start <= now + upcoming_seconds:
            upcoming.add(note.pitch)

    border = (85, 85, 85)

    def note_fill(pitch, default):
        if pitch in active:
            return hand_state_color(settings, hand_for_pitch(settings, pitch), "active")
        if pitch in upcoming:
            return hand_state_color(settings, hand_for_pitch(settings, pitch), "upcoming")
        return default

    for pitch in white_pitches:
        x0, x1 = white_positions[pitch]
        fill = note_fill(pitch, (240, 240, 240) if show_keys else (0, 0, 0))
        cv2.rectangle(image, (x0, 0), (max(x0, x1 - 1), height - 1), fill, -1)
        if show_keys:
            cv2.rectangle(image, (x0, 0), (max(x0, x1 - 1), height - 1), border, 1)
        if show_keys and settings.show_note_names and x1 - x0 >= 18:
            label = note_name(pitch, settings.note_notation)
            cv2.putText(
                image, label, (x0 + 2, height - 9),
                cv2.FONT_HERSHEY_SIMPLEX, max(0.25, min(0.45, height / 420)),
                (25, 25, 25), 1, cv2.LINE_AA
            )
        if show_keys and settings.show_midi_numbers and x1 - x0 >= 30:
            cv2.putText(
                image, str(pitch), (x0 + 2, 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.32, (70, 70, 70), 1, cv2.LINE_AA
            )

    for pitch in pitches:
        if pitch % 12 not in BLACK_NOTES:
            continue
        previous_white = white_positions.get(pitch - 1)
        next_white = white_positions.get(pitch + 1)
        if previous_white and next_white:
            center = (previous_white[1] + next_white[0]) // 2
            average_white_width = (
                white_weight_by_pitch[pitch - 1]
                + white_weight_by_pitch[pitch + 1]
            ) / 2
        elif previous_white or next_white:
            neighbor = previous_white or next_white
            center = (neighbor[0] + neighbor[1]) // 2
            average_white_width = white_weight_by_pitch[
                pitch - 1 if previous_white else pitch + 1
            ]
        else:
            center = width // 2
            average_white_width = total_width
        key_width = max(
            2,
            int(
                width
                * 0.62
                * _width_ratio(settings, pitch)
                * average_white_width
                / total_width
            )
        )
        x0 = max(0, center - key_width // 2)
        x1 = min(width - 1, x0 + key_width - 1)
        fill = note_fill(pitch, (20, 20, 20) if show_keys else (0, 0, 0))
        cv2.rectangle(image, (x0, 0), (x1, int(height * 0.62)), fill, -1)
        if show_keys:
            cv2.rectangle(image, (x0, 0), (x1, int(height * 0.62)), border, 1)
        if show_keys and settings.show_note_names and key_width >= 24 and height >= 80:
            cv2.putText(
                image, note_name(pitch, settings.note_notation),
                (x0 + 1, int(height * 0.58)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.25, (245, 245, 245), 1, cv2.LINE_AA
            )
    return image
