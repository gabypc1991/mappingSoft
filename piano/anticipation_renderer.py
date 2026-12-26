import cv2
import numpy as np

from piano.piano_renderer import (
    ANTICIPATION_LINE_RATIO,
    anticipation_window_seconds,
    hand_state_color,
    hex_to_bgr,
    note_name
)


def render_anticipation(width, height, notes, now, settings, hands, selected_tracks=None, show_guides=True):
    width = max(2, int(width))
    height = max(2, int(height))
    image = np.zeros((height, width, 3), dtype=np.uint8)
    vertical = settings.anticipation_orientation == "vertical"
    extent = height if vertical else width
    line_position = int(extent * ANTICIPATION_LINE_RATIO)
    if show_guides:
        if vertical:
            cv2.line(image, (0, line_position), (width - 1, line_position), (170, 170, 170), 2)
        else:
            cv2.line(image, (line_position, 0), (line_position, height - 1), (170, 170, 170), 2)

    window_seconds = anticipation_window_seconds(settings)
    min_pitch = settings.keyboard_min_pitch
    max_pitch = settings.keyboard_max_pitch
    visible = [
        note for note in notes
        if note.end > now and note.start <= now + window_seconds
        and (selected_tracks is None or note.track in selected_tracks)
        and min_pitch <= note.pitch <= max_pitch
    ]
    pitch_span = max(1, max_pitch - min_pitch + 1)
    pitch_extent = width if vertical else height
    pitch_cell = pitch_extent / pitch_span
    thickness = max(
        2,
        min(
            int(pitch_cell),
            int(pitch_cell * settings.indicator_size / settings.note_spacing)
        )
    )

    for note in visible:
        remaining = max(0.0, note.start - now)
        length = max(0.08, note.end - max(note.start, now))
        if vertical:
            if note.start <= now < note.end:
                lead = line_position - 4
                tail = line_position + 4
            else:
                lead = line_position - int(remaining / window_seconds * line_position)
                tail = min(line_position, lead + max(3, int(length / window_seconds * line_position)))
            x0 = int((note.pitch - min_pitch) * pitch_cell)
            x1 = max(x0 + 2, int((note.pitch - min_pitch + 1) * pitch_cell) - 1)
            p0, p1 = (x0 + x1) // 2 - thickness // 2, (x0 + x1) // 2 + thickness // 2
            start_point = (max(0, p0), max(0, lead))
            end_point = (min(width - 1, p1), min(height - 1, tail))
        else:
            if note.start <= now < note.end:
                lead = line_position - 4
                tail = line_position + 4
            else:
                lead = line_position - int(remaining / window_seconds * line_position)
                tail = min(line_position, lead + max(3, int(length / window_seconds * line_position)))
            y0 = int((note.pitch - min_pitch) * pitch_cell)
            y1 = max(y0 + 2, int((note.pitch - min_pitch + 1) * pitch_cell) - 1)
            p0, p1 = (y0 + y1) // 2 - thickness // 2, (y0 + y1) // 2 + thickness // 2
            start_point = (max(0, lead), max(0, p0))
            end_point = (min(width - 1, tail), min(height - 1, p1))

        hand = hands.get(note.pitch, "right")
        if note.start <= now < note.end:
            color = hand_state_color(
                settings,
                hand,
                "active",
                pitch=note.pitch,
                use_black_key_variant=True
            )
        elif remaining <= 0.5:
            color = hand_state_color(
                settings,
                hand,
                "upcoming",
                pitch=note.pitch,
                use_black_key_variant=True
            )
        else:
            color = hex_to_bgr(settings.left_color if hand == "left" else settings.right_color)
        cv2.rectangle(image, start_point, end_point, color, -1)

        remaining_label = f"{remaining:.1f}s"
        label = f"{note_name(note.pitch, settings.note_notation)} {remaining_label}"
        if settings.show_midi_numbers:
            label = f"{note.pitch} {label}"
        origin = (end_point[0] + 4, start_point[1] + 14)
        if show_guides and origin[0] < width - 35 and origin[1] < height:
            cv2.putText(
                image, label, origin, cv2.FONT_HERSHEY_SIMPLEX,
                0.38, (235, 235, 235), 1, cv2.LINE_AA
            )
    return image
