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


def _global_width_multiplier(settings, pitch):
    offset_key = (
        "black_key_width_offset_percent"
        if pitch % 12 in BLACK_NOTES
        else "white_key_width_offset_percent"
    )
    try:
        offset = float(getattr(settings, offset_key, 0.0))
    except (TypeError, ValueError):
        offset = 0.0
    offset = max(-50.0, min(50.0, offset))
    return 1.0 + (offset / 100.0)


def _individual_width_ratio(settings, pitch):
    try:
        ratio = float(settings.key_widths.get(str(pitch), 1.0))
    except (TypeError, ValueError):
        ratio = 1.0
    return max(0.5, min(1.5, ratio))


def _width_ratio(settings, pitch):
    return _individual_width_ratio(settings, pitch) * _global_width_multiplier(settings, pitch)


def hand_for_pitch(settings, pitch):
    default = "left" if pitch <= settings.left_max_pitch else "right"
    return settings.manual_hands.get(str(pitch), default)


def hand_state_color(settings, hand, state, pitch=None, use_black_key_variant=False):
    side = "left" if hand == "left" else "right"
    if (
        use_black_key_variant
        and pitch is not None
        and int(pitch) % 12 in BLACK_NOTES
        and state in ("upcoming", "active")
    ):
        black_key = f"{side}_black_{state}_color"
        color = getattr(settings, black_key, None)
        if isinstance(color, str):
            return hex_to_bgr(color)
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


def _keyboard_layout(width, settings):
    low = settings.keyboard_min_pitch
    high = settings.keyboard_max_pitch
    pitches = list(range(low, high + 1))
    white_pitches = [pitch for pitch in pitches if pitch % 12 not in BLACK_NOTES]

    reference_black_weights = {
        pitch: 0.62
        for pitch in pitches
        if pitch % 12 in BLACK_NOTES
    }
    dynamic_black_weights = {
        pitch: 0.62 * _global_width_multiplier(settings, pitch)
        for pitch in pitches
        if pitch % 12 in BLACK_NOTES
    }

    reference_white_weights = []
    dynamic_white_widths = []
    for pitch in white_pitches:
        reference_weight = 1.0
        if pitch - 1 in reference_black_weights:
            reference_weight += reference_black_weights[pitch - 1] / 2
        if pitch + 1 in reference_black_weights:
            reference_weight += reference_black_weights[pitch + 1] / 2
        reference_white_weights.append(reference_weight)

        dynamic_weight = 1.0
        if pitch - 1 in dynamic_black_weights:
            dynamic_weight += dynamic_black_weights[pitch - 1] / 2
        if pitch + 1 in dynamic_black_weights:
            dynamic_weight += dynamic_black_weights[pitch + 1] / 2
        dynamic_weight *= _width_ratio(settings, pitch)
        dynamic_white_widths.append(dynamic_weight)

    reference_total_width = sum(reference_white_weights) or 1.0
    width_per_weight = width / reference_total_width
    white_pixel_widths = [
        max(1.0, width_per_weight * weight)
        for weight in dynamic_white_widths
    ]

    white_boundaries = [0]
    accumulated = 0.0
    for white_width in white_pixel_widths:
        accumulated += white_width
        white_boundaries.append(int(round(accumulated)))

    white_base_positions = {}
    white_width_by_pitch = dict(zip(white_pitches, white_pixel_widths))
    white_positions = {}
    for index, pitch in enumerate(white_pitches):
        x0 = white_boundaries[index]
        x1_exclusive = white_boundaries[index + 1]
        white_base_positions[pitch] = (x0, x1_exclusive)
        white_positions[pitch] = (x0, max(x0, x1_exclusive - 1))

    return {
        "pitches": pitches,
        "white_pitches": white_pitches,
        "white_base_positions": white_base_positions,
        "white_width_by_pitch": white_width_by_pitch,
        "white_positions": white_positions,
        "width_per_weight": width_per_weight
    }


def render_keyboard(
    width,
    height,
    notes,
    now,
    settings,
    selected_tracks=None,
    show_keys=True,
    highlight_pitches=None
):
    width = max(2, int(width))
    height = max(2, int(height))
    image = np.zeros((height, width, 3), dtype=np.uint8)
    layout = _keyboard_layout(width, settings)
    pitches = layout["pitches"]
    white_pitches = layout["white_pitches"]
    white_base_positions = layout["white_base_positions"]
    white_width_by_pitch = layout["white_width_by_pitch"]
    white_positions = layout["white_positions"]
    width_per_weight = layout["width_per_weight"]
    low = settings.keyboard_min_pitch
    high = settings.keyboard_max_pitch

    active = set()
    active_progress = {}
    active_remaining = {}
    upcoming_windows = {}
    upcoming_full = set()
    highlighted = {
        int(pitch)
        for pitch in (highlight_pitches or ())
        if isinstance(pitch, (int, float)) and int(pitch) == pitch
    }
    upcoming_seconds = keyboard_upcoming_seconds(settings)
    progressive_fill = bool(getattr(settings, "keyboard_progressive_upcoming_fill", True))
    try:
        minimum_gap_pixels = int(
            getattr(settings, "keyboard_upcoming_segment_gap_pixels", 1)
        )
    except (TypeError, ValueError):
        minimum_gap_pixels = 1
    minimum_gap_pixels = max(0, min(12, minimum_gap_pixels))
    filtered_notes = []
    for note in notes:
        if selected_tracks is not None and note.track not in selected_tracks:
            continue
        if note.pitch < low or note.pitch > high:
            continue
        filtered_notes.append(note)

    for note in filtered_notes:
        if note.start <= now < note.end:
            active.add(note.pitch)
            remaining = max(0.0, note.end - now)
            duration = max(0.0, note.end - note.start)
            release_window = min(upcoming_seconds, duration)
            if release_window > 0.0 and remaining < release_window:
                progress = remaining / release_window
                progress = max(0.0, min(1.0, progress))
            else:
                progress = 1.0
            previous = active_progress.get(note.pitch, 0.0)
            if progress > previous:
                active_progress[note.pitch] = progress
            previous_remaining = active_remaining.get(note.pitch, 0.0)
            if remaining > previous_remaining:
                active_remaining[note.pitch] = remaining

    for note in filtered_notes:
        if note.start <= now:
            continue
        horizon = max(upcoming_seconds, active_remaining.get(note.pitch, 0.0))
        if note.start > now + horizon:
            continue
        if progressive_fill:
            entry = upcoming_windows.setdefault(note.pitch, {"horizon": horizon, "notes": []})
            if horizon > entry["horizon"]:
                entry["horizon"] = horizon
            entry["notes"].append((note.start, note.end))
        else:
            upcoming_full.add(note.pitch)

    border = (85, 85, 85)
    highlight_fill_alpha = 0.45

    def note_active_fill(pitch):
        progress = active_progress.get(pitch)
        if progress is None:
            return None, 0.0
        return (
            hand_state_color(
                settings,
                hand_for_pitch(settings, pitch),
                "active",
                pitch=pitch,
                use_black_key_variant=True
            ),
            progress
        )

    def note_upcoming_segments(pitch, key_extent, clip_bottom):
        if key_extent <= 0 or clip_bottom < 0:
            return []
        max_row = min(key_extent - 1, clip_bottom)
        if max_row < 0:
            return []
        if not progressive_fill:
            if pitch in upcoming_full:
                return [(0, max_row)]
            return []

        window = upcoming_windows.get(pitch)
        if not window:
            return []

        horizon = max(1e-6, float(window.get("horizon", upcoming_seconds)))
        events = sorted(window.get("notes", ()), key=lambda item: item[0])
        if not events:
            return []

        segments = []
        next_bottom_limit = max_row
        row_scale = max(1, key_extent - 1)

        for start_time, end_time in events:
            if next_bottom_limit < 0:
                break
            clamped_start = min(float(start_time), now + horizon)
            clamped_end = min(max(float(end_time), clamped_start), now + horizon)
            start_progress = 1.0 - ((clamped_start - now) / horizon)
            end_progress = 1.0 - ((clamped_end - now) / horizon)
            start_progress = max(0.0, min(1.0, start_progress))
            end_progress = max(0.0, min(1.0, end_progress))
            raw_bottom = int(round(start_progress * row_scale))
            raw_top = int(round(end_progress * row_scale))
            if raw_bottom < raw_top:
                raw_top, raw_bottom = raw_bottom, raw_top
            raw_bottom = min(raw_bottom, next_bottom_limit)
            raw_top = min(raw_top, raw_bottom)
            segment_height = max(1, raw_bottom - raw_top + 1)
            top = max(0, raw_bottom - segment_height + 1)
            bottom = min(next_bottom_limit, top + segment_height - 1)
            if bottom < top:
                continue
            segments.append((top, bottom))
            next_bottom_limit = top - (minimum_gap_pixels + 1)

        return sorted(segments, key=lambda item: item[0])

    def draw_upcoming_segments(
        pitch,
        x0,
        x1,
        key_extent,
        clip_bottom,
        y_offset=0,
        invert_vertical=False
    ):
        segments = note_upcoming_segments(pitch, key_extent, clip_bottom)
        if not segments:
            return
        if invert_vertical:
            max_index = key_extent - 1
            segments = [
                (max_index - bottom, max_index - top)
                for top, bottom in segments
            ]
        color = hand_state_color(
            settings,
            hand_for_pitch(settings, pitch),
            "upcoming",
            pitch=pitch,
            use_black_key_variant=True
        )
        for top, bottom in segments:
            draw_top = max(0, top)
            draw_bottom = min(key_extent - 1, clip_bottom, bottom)
            if draw_bottom < draw_top:
                continue
            cv2.rectangle(
                image,
                (x0, y_offset + draw_top),
                (x1, y_offset + draw_bottom),
                color,
                -1
            )

    def draw_highlight(pitch, x0, y0, x1, y1):
        if x1 <= x0 or y1 <= y0:
            return
        highlight_color = hand_state_color(settings, hand_for_pitch(settings, pitch), "active")
        region = image[y0:y1 + 1, x0:x1 + 1]
        tint = np.full_like(region, highlight_color)
        cv2.addWeighted(
            tint,
            highlight_fill_alpha,
            region,
            1.0 - highlight_fill_alpha,
            0.0,
            dst=region
        )
        cv2.rectangle(image, (x0, y0), (x1, y1), highlight_color, 2)
        if x1 - x0 >= 4 and y1 - y0 >= 4:
            cv2.rectangle(image, (x0 + 1, y0 + 1), (x1 - 1, y1 - 1), highlight_color, 1)

    for pitch in white_pitches:
        x0, x1 = white_positions[pitch]
        if x1 < 0 or x0 > width - 1:
            continue
        draw_x0 = min(width - 1, max(0, x0))
        draw_x1 = max(draw_x0, min(width - 1, x1))
        cv2.rectangle(
            image,
            (draw_x0, 0),
            (draw_x1, height - 1),
            (240, 240, 240) if show_keys else (0, 0, 0),
            -1
        )
        key_extent = height
        active_fill, active_fill_progress = note_active_fill(pitch)
        active_top = key_extent
        upcoming_segments = note_upcoming_segments(pitch, key_extent, key_extent - 1)
        if active_fill is not None:
            fill_height = max(1, int(round(key_extent * active_fill_progress)))
            fill_height = min(key_extent, fill_height)
            active_top = max(0, key_extent - fill_height)
            if upcoming_segments:
                lowest_upcoming = max(bottom for _, bottom in upcoming_segments)
                active_top = max(active_top, lowest_upcoming + 1)
            active_top = min(active_top, key_extent - 1)
            cv2.rectangle(image, (draw_x0, active_top), (draw_x1, key_extent - 1), active_fill, -1)
        draw_upcoming_segments(pitch, draw_x0, draw_x1, key_extent, active_top - 1)
        if pitch in highlighted:
            draw_highlight(pitch, draw_x0, 0, draw_x1, height - 1)
        if show_keys:
            cv2.rectangle(image, (draw_x0, 0), (draw_x1, height - 1), border, 1)
        if show_keys and settings.show_note_names and draw_x1 - draw_x0 + 1 >= 18:
            label = note_name(pitch, settings.note_notation)
            cv2.putText(
                image, label, (draw_x0 + 2, height - 9),
                cv2.FONT_HERSHEY_SIMPLEX, max(0.25, min(0.45, height / 420)),
                (25, 25, 25), 1, cv2.LINE_AA
            )
        if show_keys and settings.show_midi_numbers and draw_x1 - draw_x0 + 1 >= 30:
            cv2.putText(
                image, str(pitch), (draw_x0 + 2, 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.32, (70, 70, 70), 1, cv2.LINE_AA
            )

    for pitch in pitches:
        if pitch % 12 not in BLACK_NOTES:
            continue
        previous_white = white_base_positions.get(pitch - 1)
        next_white = white_base_positions.get(pitch + 1)
        if previous_white and next_white:
            center = (previous_white[1] + next_white[0]) / 2.0
            average_white_width = (
                white_width_by_pitch[pitch - 1]
                + white_width_by_pitch[pitch + 1]
            ) / 2.0
        elif previous_white or next_white:
            neighbor = previous_white or next_white
            center = (neighbor[0] + neighbor[1]) / 2.0
            average_white_width = white_width_by_pitch[
                pitch - 1 if previous_white else pitch + 1
            ]
        else:
            center = width / 2.0
            average_white_width = width_per_weight

        base_key_width = max(2, int(round(0.62 * average_white_width)))
        key_width = max(2, int(round(base_key_width * _width_ratio(settings, pitch))))
        x0 = int(round(center - (base_key_width / 2.0)))
        x1 = x0 + key_width - 1
        if x1 < 0 or x0 > width - 1:
            continue
        draw_x0 = min(width - 1, max(0, x0))
        draw_x1 = max(draw_x0, min(width - 1, x1))
        key_height = int(height * 0.62)
        cv2.rectangle(
            image,
            (draw_x0, 0),
            (draw_x1, key_height),
            (20, 20, 20) if show_keys else (0, 0, 0),
            -1
        )
        key_extent = key_height + 1
        active_fill, active_fill_progress = note_active_fill(pitch)
        active_top = key_extent
        if active_fill is not None:
            fill_height = max(1, int(round(key_extent * active_fill_progress)))
            fill_height = min(key_extent, fill_height)
            active_top = max(0, key_extent - fill_height)
            active_top = min(active_top, key_extent - 1)
            cv2.rectangle(image, (draw_x0, active_top), (draw_x1, key_height), active_fill, -1)
        upcoming_y_offset = key_height + 1
        upcoming_key_extent = height - upcoming_y_offset
        if upcoming_key_extent > 0:
            draw_upcoming_segments(
                pitch,
                draw_x0,
                draw_x1,
                upcoming_key_extent,
                upcoming_key_extent - 1,
                y_offset=upcoming_y_offset,
                invert_vertical=False
            )
        if pitch in highlighted:
            draw_highlight(pitch, draw_x0, 0, draw_x1, key_height)
        if show_keys:
            cv2.rectangle(image, (draw_x0, 0), (draw_x1, key_height), border, 1)
        if show_keys and settings.show_note_names and draw_x1 - draw_x0 + 1 >= 24 and height >= 80:
            cv2.putText(
                image, note_name(pitch, settings.note_notation),
                (draw_x0 + 1, int(height * 0.58)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.25, (245, 245, 245), 1, cv2.LINE_AA
            )
    return image


def render_keyboard_start_delay(width, height, settings, lit_pitches):
    width = max(2, int(width))
    height = max(2, int(height))
    image = np.zeros((height, width, 3), dtype=np.uint8)
    layout = _keyboard_layout(width, settings)
    pitches = layout["pitches"]
    white_pitches = layout["white_pitches"]
    white_base_positions = layout["white_base_positions"]
    white_width_by_pitch = layout["white_width_by_pitch"]
    white_positions = layout["white_positions"]
    width_per_weight = layout["width_per_weight"]
    low = settings.keyboard_min_pitch
    high = settings.keyboard_max_pitch
    if isinstance(lit_pitches, dict):
        source_lit = lit_pitches.get("lit", ())
        source_initial = lit_pitches.get("initial", ())
    else:
        source_lit = lit_pitches or ()
        source_initial = ()
    lit = {
        int(pitch)
        for pitch in source_lit
        if isinstance(pitch, (int, float))
        and int(pitch) == pitch
        and low <= int(pitch) <= high
    }
    initial_start_pitches = {
        int(pitch)
        for pitch in source_initial
        if isinstance(pitch, (int, float))
        and int(pitch) == pitch
        and low <= int(pitch) <= high
    }

    def darken(color, factor=0.72):
        return tuple(max(0, min(255, int(round(channel * factor)))) for channel in color)

    def key_fill(pitch):
        if pitch in lit:
            hand = hand_for_pitch(settings, pitch)
            color = hand_state_color(settings, hand, "upcoming")
            if pitch in initial_start_pitches:
                return darken(color)
            return color
        return (0, 0, 0)

    for pitch in white_pitches:
        x0, x1 = white_positions[pitch]
        if x1 < 0 or x0 > width - 1:
            continue
        draw_x0 = min(width - 1, max(0, x0))
        draw_x1 = max(draw_x0, min(width - 1, x1))
        cv2.rectangle(image, (draw_x0, 0), (draw_x1, height - 1), key_fill(pitch), -1)

    for pitch in pitches:
        if pitch % 12 not in BLACK_NOTES:
            continue
        previous_white = white_base_positions.get(pitch - 1)
        next_white = white_base_positions.get(pitch + 1)
        if previous_white and next_white:
            center = (previous_white[1] + next_white[0]) / 2.0
            average_white_width = (
                white_width_by_pitch[pitch - 1]
                + white_width_by_pitch[pitch + 1]
            ) / 2.0
        elif previous_white or next_white:
            neighbor = previous_white or next_white
            center = (neighbor[0] + neighbor[1]) / 2.0
            average_white_width = white_width_by_pitch[
                pitch - 1 if previous_white else pitch + 1
            ]
        else:
            center = width / 2.0
            average_white_width = width_per_weight

        base_key_width = max(2, int(round(0.62 * average_white_width)))
        key_width = max(2, int(round(base_key_width * _width_ratio(settings, pitch))))
        x0 = int(round(center - (base_key_width / 2.0)))
        x1 = x0 + key_width - 1
        if x1 < 0 or x0 > width - 1:
            continue
        draw_x0 = min(width - 1, max(0, x0))
        draw_x1 = max(draw_x0, min(width - 1, x1))
        key_height = int(height * 0.62)
        cv2.rectangle(image, (draw_x0, 0), (draw_x1, key_height), key_fill(pitch), -1)

    return image
