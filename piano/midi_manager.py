import bisect
import os
import struct
from collections import defaultdict, deque
from dataclasses import dataclass


class MidiFormatError(ValueError):
    pass


@dataclass(frozen=True)
class MidiNote:
    pitch: int
    start: float
    end: float
    velocity: int
    track: int
    channel: int


@dataclass(frozen=True)
class MidiChord:
    start: float
    pitches: tuple
    tracks: tuple


@dataclass(frozen=True)
class MidiTrack:
    index: int
    name: str
    channels: tuple
    note_count: int


@dataclass(frozen=True)
class MidiFile:
    path: str
    format: int
    division: int
    duration: float
    notes: tuple
    chords: tuple
    tracks: tuple
    tempo_map: tuple


def _read_vlq(data, offset, limit):
    value = 0
    for _ in range(4):
        if offset >= limit:
            raise MidiFormatError("Archivo MIDI truncado.")
        byte = data[offset]
        offset += 1
        value = (value << 7) | (byte & 0x7F)
        if not byte & 0x80:
            return value, offset
    raise MidiFormatError("Valor MIDI de longitud variable no válido.")


def _parse_track(data, start, end, track_index):
    offset = start
    tick = 0
    running_status = None
    events = []
    name = f"Pista {track_index + 1}"
    channels = set()

    while offset < end:
        delta, offset = _read_vlq(data, offset, end)
        tick += delta
        if offset >= end:
            raise MidiFormatError("Evento MIDI truncado.")

        first = data[offset]
        if first & 0x80:
            status = first
            offset += 1
            if status < 0xF0:
                running_status = status
        else:
            if running_status is None:
                raise MidiFormatError("Evento MIDI sin estado de canal.")
            status = running_status

        if status == 0xFF:
            if offset >= end:
                raise MidiFormatError("Evento MIDI meta truncado.")
            meta_type = data[offset]
            offset += 1
            size, offset = _read_vlq(data, offset, end)
            payload_end = offset + size
            if payload_end > end:
                raise MidiFormatError("Evento MIDI meta truncado.")
            payload = data[offset:payload_end]
            offset = payload_end
            if meta_type == 0x03:
                decoded_name = payload.decode("utf-8", errors="replace").strip()
                if decoded_name:
                    name = decoded_name
            events.append((tick, track_index, "meta", meta_type, payload))
            running_status = None
            continue

        if status in (0xF0, 0xF7):
            size, offset = _read_vlq(data, offset, end)
            offset += size
            if offset > end:
                raise MidiFormatError("Evento SysEx MIDI truncado.")
            running_status = None
            continue

        if status >= 0xF0:
            raise MidiFormatError("Evento MIDI de sistema no compatible.")

        event_type = status & 0xF0
        channel = status & 0x0F
        channels.add(channel)
        data_size = 1 if event_type in (0xC0, 0xD0) else 2
        if offset + data_size > end:
            raise MidiFormatError("Evento MIDI de canal truncado.")
        first_data = data[offset]
        if first_data & 0x80:
            raise MidiFormatError("Dato de evento MIDI no válido.")
        offset += 1
        second_data = 0
        if data_size == 2:
            second_data = data[offset]
            if second_data & 0x80:
                raise MidiFormatError("Dato de evento MIDI no válido.")
            offset += 1

        if event_type in (0x80, 0x90):
            is_note_on = event_type == 0x90 and second_data > 0
            events.append((
                tick,
                track_index,
                "note_on" if is_note_on else "note_off",
                first_data,
                second_data,
                channel
            ))

    return {
        "index": track_index,
        "name": name,
        "channels": tuple(sorted(channels)),
        "events": events,
        "end_tick": tick
    }


def load_midi_file(path):
    if not os.path.isfile(path):
        raise FileNotFoundError(path)

    with open(path, "rb") as source:
        data = source.read()

    if len(data) < 14 or data[:4] != b"MThd":
        raise MidiFormatError("El archivo no contiene una cabecera MIDI válida.")

    header_length = struct.unpack_from(">I", data, 4)[0]
    if header_length < 6 or 8 + header_length > len(data):
        raise MidiFormatError("La cabecera MIDI está truncada.")

    file_format, track_count, division = struct.unpack_from(">HHH", data, 8)
    if file_format not in (0, 1):
        raise MidiFormatError("Solo se admiten archivos MIDI de formato 0 o 1.")
    if track_count < 1:
        raise MidiFormatError("El archivo MIDI no contiene pistas.")
    if file_format == 0 and track_count != 1:
        raise MidiFormatError("Un MIDI de formato 0 debe tener una sola pista.")
    if division == 0:
        raise MidiFormatError("La división temporal MIDI no puede ser cero.")

    offset = 8 + header_length
    parsed_tracks = []
    for track_index in range(track_count):
        if offset + 8 > len(data) or data[offset:offset + 4] != b"MTrk":
            raise MidiFormatError(f"No se encontró la pista MIDI {track_index + 1}.")
        chunk_length = struct.unpack_from(">I", data, offset + 4)[0]
        track_start = offset + 8
        track_end = track_start + chunk_length
        if track_end > len(data):
            raise MidiFormatError(f"La pista MIDI {track_index + 1} está truncada.")
        parsed_tracks.append(
            _parse_track(data, track_start, track_end, track_index)
        )
        offset = track_end

    all_events = sorted(
        (event for track in parsed_tracks for event in track["events"]),
        key=lambda event: (event[0], event[1])
    )
    end_tick = max(track["end_tick"] for track in parsed_tracks)
    tempo_changes = [(0, 500000)]
    if not division & 0x8000:
        for event in all_events:
            if event[2] == "meta" and event[3] == 0x51 and len(event[4]) == 3:
                tempo = int.from_bytes(event[4], "big")
                if tempo:
                    tempo_changes.append((event[0], tempo))
        tempo_changes.sort(key=lambda item: item[0])

    if division & 0x8000:
        frame_code = struct.unpack(">b", bytes([(division >> 8) & 0xFF]))[0]
        ticks_per_frame = division & 0xFF
        fps = { -24: 24.0, -25: 25.0, -29: 30000.0 / 1001.0, -30: 30.0 }.get(frame_code)
        if fps is None or ticks_per_frame == 0:
            raise MidiFormatError("La división SMPTE de este MIDI no es válida.")
        seconds_per_tick = 1.0 / (fps * ticks_per_frame)
        tick_positions = [tick for tick, _ in tempo_changes]
        tick_seconds = [tick * seconds_per_tick for tick in tick_positions]

        def seconds_at(tick):
            return tick * seconds_per_tick
        tempo_map = ((0.0, 0.0, 120.0),)
    else:
        tempo_changes = sorted(
            enumerate(tempo_changes),
            key=lambda item: (item[1][0], item[0])
        )
        normalized_tempos = []
        for _, change in tempo_changes:
            if normalized_tempos and normalized_tempos[-1][0] == change[0]:
                normalized_tempos[-1] = change
            else:
                normalized_tempos.append(change)
        tick_positions = [0]
        tick_seconds = [0.0]
        active_tempo = normalized_tempos[0][1]
        last_tick = 0
        for change_tick, tempo in normalized_tempos[1:]:
            elapsed = (change_tick - last_tick) * active_tempo / (division * 1_000_000)
            tick_seconds.append(tick_seconds[-1] + elapsed)
            tick_positions.append(change_tick)
            last_tick = change_tick
            active_tempo = tempo

        def seconds_at(tick):
            index = bisect.bisect_right(tick_positions, tick) - 1
            base_tick = tick_positions[index]
            base_seconds = tick_seconds[index]
            tempo_index = min(index, len(normalized_tempos) - 1)
            active = normalized_tempos[tempo_index][1]
            return base_seconds + (tick - base_tick) * active / (division * 1_000_000)
        tempo_map = tuple(
            (
                float(tick_seconds[index]),
                float(change_tick) / float(division),
                60_000_000.0 / float(max(1, tempo_microseconds))
            )
            for index, (change_tick, tempo_microseconds) in enumerate(normalized_tempos)
        )

    active_notes = defaultdict(deque)
    raw_notes = []
    for event in all_events:
        if event[2] not in ("note_on", "note_off"):
            continue
        tick, track_index, event_type, pitch, velocity, channel = event
        key = (track_index, channel, pitch)
        if event_type == "note_on":
            active_notes[key].append((tick, velocity))
        elif active_notes[key]:
            start_tick, start_velocity = active_notes[key].popleft()
            raw_notes.append((
                pitch,
                start_tick,
                max(tick, start_tick),
                start_velocity,
                track_index,
                channel
            ))

    for key, pending in active_notes.items():
        track_index, channel, pitch = key
        while pending:
            start_tick, velocity = pending.popleft()
            raw_notes.append((
                pitch,
                start_tick,
                max(end_tick, start_tick),
                velocity,
                track_index,
                channel
            ))

    notes = tuple(sorted(
        (
            MidiNote(
                pitch=pitch,
                start=seconds_at(start_tick),
                end=seconds_at(end_tick_note),
                velocity=velocity,
                track=track_index,
                channel=channel
            )
            for pitch, start_tick, end_tick_note, velocity, track_index, channel in raw_notes
        ),
        key=lambda note: (note.start, note.pitch, note.track, note.channel)
    ))
    tracks = tuple(
        MidiTrack(
            index=track["index"],
            name=track["name"],
            channels=track["channels"],
            note_count=sum(note.track == track["index"] for note in notes)
        )
        for track in parsed_tracks
    )
    chord_notes = defaultdict(lambda: {"pitches": set(), "tracks": set()})
    for note in notes:
        chord = chord_notes[round(note.start, 3)]
        chord["pitches"].add(note.pitch)
        chord["tracks"].add(note.track)
    chords = tuple(
        MidiChord(
            start=start,
            pitches=tuple(sorted(chord["pitches"])),
            tracks=tuple(sorted(chord["tracks"]))
        )
        for start, chord in sorted(chord_notes.items())
        if len(chord["pitches"]) > 1
    )
    return MidiFile(
        path=os.path.abspath(path),
        format=file_format,
        division=division,
        duration=max((seconds_at(end_tick), max((note.end for note in notes), default=0.0))),
        notes=notes,
        chords=chords,
        tracks=tracks,
        tempo_map=tempo_map
    )
