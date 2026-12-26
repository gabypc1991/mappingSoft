import json
import io
import os
import struct
import sys
import tempfile
import time
import unittest
import threading
import urllib.parse
import zipfile
from unittest.mock import patch
from types import SimpleNamespace

import numpy as np
import main

from piano.midi_engine import MidiEngine
from piano.midi_manager import MidiFormatError, load_midi_file
from piano.midi_manager import MidiNote
from piano.midi_audio import MidiAudio, LinuxMidiOutput, default_output_factory
from piano.piano_module import PianoSession
from piano.piano_renderer import render_keyboard, render_keyboard_start_delay
from piano.piano_settings import PianoSettings
from piano.score_model import default_score
from main import Face, Scene, VideoMapper


def _vlq(value):
    encoded = [value & 0x7F]
    value >>= 7
    while value:
        encoded.insert(0, (value & 0x7F) | 0x80)
        value >>= 7
    return bytes(encoded)


def _track(events):
    payload = b"".join(events)
    return b"MTrk" + struct.pack(">I", len(payload)) + payload


def _midi_fixture():
    tempo_track = _track([
        b"\x00\xff\x51\x03\x07\xa1\x20",
        _vlq(960) + b"\xff\x51\x03\x0f\x42\x40",
        _vlq(960) + b"\xff\x2f\x00"
    ])
    notes_track = _track([
        b"\x00\xff\x03\x05Piano",
        b"\x00\x90\x3c\x5a",
        b"\x00\x90\x40\x50",
        _vlq(480) + b"\x80\x3c\x00",
        b"\x00\x80\x40\x00",
        _vlq(480) + b"\x90\x40\x50",
        _vlq(480) + b"\x80\x40\x00",
        b"\x00\xff\x2f\x00"
    ])
    header = b"MThd" + struct.pack(">IHHH", 6, 1, 2, 480)
    return header + tempo_track + notes_track


def _musicxml_fixture_with_repeat_and_ties():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1">
  <part-list>
    <score-part id="P1"><part-name>Test</part-name></score-part>
  </part-list>
  <part id="P1">
    <measure number="1">
      <attributes>
        <divisions>1</divisions>
        <time><beats>4</beats><beat-type>4</beat-type></time>
        <clef><sign>G</sign><line>2</line></clef>
      </attributes>
      <direction placement="above">
        <sound tempo="96"/>
      </direction>
      <note>
        <pitch><step>C</step><octave>4</octave></pitch>
        <duration>2</duration>
        <type>half</type>
        <tie type="start"/>
      </note>
      <note>
        <chord/>
        <pitch><step>E</step><octave>4</octave></pitch>
        <duration>2</duration>
        <type>half</type>
      </note>
      <note>
        <rest/>
        <duration>2</duration>
        <type>half</type>
      </note>
      <barline location="left"><repeat direction="forward"/></barline>
    </measure>
    <measure number="2">
      <note>
        <pitch><step>C</step><octave>4</octave></pitch>
        <duration>2</duration>
        <type>half</type>
        <tie type="stop"/>
      </note>
      <note>
        <pitch><step>G</step><octave>4</octave></pitch>
        <duration>2</duration>
        <type>half</type>
      </note>
      <barline location="right"><repeat direction="backward" times="2"/></barline>
    </measure>
  </part>
</score-partwise>
"""
    return xml.encode("utf-8")


def _mxl_fixture_from_xml(xml_bytes, inner_name="score.xml"):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        container = """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="%s" media-type="application/vnd.recordare.musicxml+xml"/>
  </rootfiles>
</container>
""" % inner_name
        archive.writestr("META-INF/container.xml", container.encode("utf-8"))
        archive.writestr(inner_name, xml_bytes)
    return stream.getvalue()


class FakeMidiOutput:
    def __init__(self):
        self.events = []
        self.changed = threading.Condition()

    def record(self, event):
        with self.changed:
            self.events.append(event)
            self.changed.notify_all()

    def send(self, channel, pitch, velocity):
        self.record(("note", channel, pitch, velocity))

    def reset(self):
        self.record(("reset",))

    def close(self):
        self.record(("close",))

    def wait_for(self, event, count=1):
        with self.changed:
            return self.changed.wait_for(lambda: self.events.count(event) >= count, timeout=2)


class MidiAudioTests(unittest.TestCase):
    def test_audio_retriggers_repeated_pitch_resets_on_seek_and_closes(self):
        notes = [(MidiNote(60, 0, 1, 80, 0, 0),)]
        output = FakeMidiOutput()
        audio = MidiAudio(lambda: notes[0], output_factory=lambda: output)
        audio.start()
        try:
            self.assertTrue(output.wait_for(("note", 0, 60, 80)))
            notes[0] = (MidiNote(60, 1, 2, 80, 0, 0),)
            self.assertTrue(output.wait_for(("note", 0, 60, 80), count=2))
            self.assertTrue(output.wait_for(("note", 0, 60, 0)))
            audio.request_reset()
            self.assertTrue(output.wait_for(("reset",)))
            self.assertTrue(output.wait_for(("note", 0, 60, 80), count=3))
            notes[0] = ()
            self.assertTrue(output.wait_for(("note", 0, 60, 0), count=2))
        finally:
            audio.stop()
        self.assertTrue(output.wait_for(("close",)))
        self.assertIsNone(audio.thread)

    def test_output_failure_is_reported_and_device_is_closed(self):
        output = FakeMidiOutput()
        with patch.object(output, "send", side_effect=RuntimeError("Error de salida")):
            audio = MidiAudio(
                lambda: (MidiNote(60, 0, 1, 80, 0, 0),),
                output_factory=lambda: output
            )
            audio.start()
            try:
                self.assertTrue(output.wait_for(("close",)))
                self.assertEqual(audio.error, "Error de salida")
            finally:
                audio.stop()

    def test_session_audio_follows_play_pause_seek_and_track_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "source.mid")
            with open(source, "wb") as target:
                target.write(_midi_fixture())
            session = PianoSession(directory)
            session.import_midi(source)
            output = FakeMidiOutput()
            session.audio.output_factory = lambda: output
            session.set_sound(True)
            try:
                session.start()
                self.assertTrue(output.wait_for(("note", 0, 60, 90)))
                session.pause()
                self.assertTrue(output.wait_for(("note", 0, 60, 0)))
                session.seek(1.25)
                session.start()
                self.assertTrue(output.wait_for(("note", 0, 64, 80), count=2))
                session.set_tracks([])
                self.assertTrue(output.wait_for(("reset",), count=2))
                self.assertEqual(session._audio_snapshot(), ())
            finally:
                session.stop()
            self.assertTrue(output.wait_for(("close",)))

    def test_default_output_factory_uses_linux_backend_on_linux(self):
        with patch("piano.midi_audio.sys.platform", "linux"):
            self.assertIs(default_output_factory(), LinuxMidiOutput)

    def test_linux_output_can_send_and_reset_notes(self):
        sent = []
        closed = []

        class FakePort:
            def send(self, message):
                sent.append(message)

            def close(self):
                closed.append(True)

        fake_mido = SimpleNamespace(
            get_output_names=lambda: ["Salida Virtual"],
            open_output=lambda name, autoreset=False: FakePort(),
            Message=lambda kind, **kwargs: {"type": kind, **kwargs}
        )

        with patch("piano.midi_audio.sys.platform", "linux"), patch.dict(sys.modules, {"mido": fake_mido}):
            output = LinuxMidiOutput()
            output.send(0, 60, 90)
            output.reset()
            output.close()

        self.assertIn({"type": "note_on", "channel": 0, "note": 60, "velocity": 90}, sent)
        self.assertTrue(any(event.get("type") == "control_change" for event in sent))
        self.assertEqual(len(closed), 1)

    def test_linux_output_auto_skips_midi_through_when_possible(self):
        opened_names = []

        class FakePort:
            def send(self, _message):
                return None

            def close(self):
                return None

        fake_mido = SimpleNamespace(
            get_output_names=lambda: ["Midi Through:Midi Through Port-0 14:0", "Fluidsynth virtual"],
            open_output=lambda name, autoreset=False: (opened_names.append(name) or FakePort()),
            Message=lambda kind, **kwargs: {"type": kind, **kwargs}
        )

        with patch("piano.midi_audio.sys.platform", "linux"), patch.dict(sys.modules, {"mido": fake_mido}):
            output = LinuxMidiOutput()
            output.close()

        self.assertEqual(opened_names[0], "Fluidsynth virtual")

    def test_linux_output_reports_error_when_only_midi_through_exists(self):
        fake_mido = SimpleNamespace(
            get_output_names=lambda: ["Midi Through:Midi Through Port-0 14:0"],
            open_output=lambda name, autoreset=False: None,
            Message=lambda kind, **kwargs: {"type": kind, **kwargs}
        )

        with patch("piano.midi_audio.sys.platform", "linux"), patch.dict(sys.modules, {"mido": fake_mido}):
            with self.assertRaisesRegex(RuntimeError, "Solo se detectó una salida MIDI de reenvío"):
                LinuxMidiOutput()


class MidiManagerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.directory.name, "sample.mid")
        with open(self.path, "wb") as target:
            target.write(_midi_fixture())

    def tearDown(self):
        self.directory.cleanup()

    def test_reads_tracks_notes_and_tempo_changes(self):
        midi = load_midi_file(self.path)
        self.assertEqual(midi.format, 1)
        self.assertEqual([track.name for track in midi.tracks], ["Pista 1", "Piano"])
        self.assertEqual(len(midi.notes), 3)
        self.assertAlmostEqual(midi.notes[0].start, 0)
        self.assertAlmostEqual(midi.notes[0].end, 0.5)
        self.assertEqual(midi.chords[0].pitches, (60, 64))
        self.assertAlmostEqual(midi.notes[2].start, 1)
        self.assertAlmostEqual(midi.notes[2].end, 2)
        self.assertAlmostEqual(midi.duration, 3)
        self.assertGreaterEqual(len(midi.tempo_map), 2)
        self.assertAlmostEqual(midi.tempo_map[0][0], 0.0, places=6)
        self.assertAlmostEqual(midi.tempo_map[0][1], 0.0, places=6)
        self.assertAlmostEqual(midi.tempo_map[0][2], 120.0, places=6)
        self.assertAlmostEqual(midi.tempo_map[1][0], 1.0, places=6)
        self.assertAlmostEqual(midi.tempo_map[1][1], 2.0, places=6)
        self.assertAlmostEqual(midi.tempo_map[1][2], 60.0, places=6)

    def test_rejects_truncated_file(self):
        broken = os.path.join(self.directory.name, "broken.mid")
        with open(broken, "wb") as target:
            target.write(b"MThd\x00")
        with self.assertRaises(MidiFormatError):
            load_midi_file(broken)

    def test_detects_chord_notes_played_across_separate_tracks(self):
        track_a = _track([
            b"\x00\x90\x3c\x50",
            _vlq(240) + b"\x80\x3c\x00",
            _vlq(240) + b"\xff\x2f\x00"
        ])
        track_b = _track([
            b"\x00\x91\x40\x50",
            _vlq(240) + b"\x81\x40\x00",
            _vlq(240) + b"\xff\x2f\x00"
        ])
        data = b"MThd" + struct.pack(">IHHH", 6, 1, 2, 480) + track_a + track_b
        path = os.path.join(self.directory.name, "chord.mid")
        with open(path, "wb") as target:
            target.write(data)
        midi = load_midi_file(path)
        self.assertEqual(len(midi.chords), 1)
        self.assertEqual(midi.chords[0].pitches, (60, 64))
        self.assertEqual(midi.chords[0].tracks, (0, 1))


class MidiEngineTests(unittest.TestCase):
    def test_pause_resume_seek_and_speed_use_monotonic_clock(self):
        engine = MidiEngine(2.0)
        engine.set_speed(2.0)
        engine.play()
        time.sleep(0.03)
        engine.pause()
        paused_at = engine.current_time()
        self.assertGreaterEqual(paused_at, 0.03)
        self.assertLess(paused_at, 0.5)
        time.sleep(0.01)
        self.assertAlmostEqual(engine.current_time(), paused_at, delta=0.01)
        engine.seek(1.0)
        self.assertAlmostEqual(engine.current_time(), 1.0)
        engine.stop()
        self.assertEqual(engine.current_time(), 0.0)

    def test_speed_is_clamped_to_supported_range(self):
        engine = MidiEngine(2.0)
        engine.set_speed(4.0)
        self.assertAlmostEqual(engine.speed, 2.5)
        engine.set_speed(0.1)
        self.assertAlmostEqual(engine.speed, 0.25)


class PianoSettingsAndSessionTests(unittest.TestCase):
    def test_settings_clamp_invalid_values_and_normalize_manual_hands(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 120,
            "keyboard_max_pitch": 12,
            "left_max_pitch": 127,
            "keyboard_semitone_offset": 99,
            "anticipation_seconds": 100,
            "keyboard_entry_zone_eighths": 99,
            "keyboard_upcoming_segment_gap_pixels": 99,
            "white_key_width_offset_percent": -999,
            "black_key_width_offset_percent": 999,
            "keyboard_progressive_upcoming_fill": "si",
            "audio_muted": "si",
            "audio_volume_percent": 999,
            "audio_output_name": 123,
            "metronome_enabled": "si",
            "metronome_tempo_mode": "otro",
            "metronome_bpm": 999,
            "metronome_subdivision": "invalid",
            "score_note_duration_line_enabled": "si",
            "manual_hands": {"60": "left", "128": "right", "bad": "left"},
            "key_widths": {"60": 5, "61": 0.5, "bad": 1},
            "left_color": "invalid",
            "left_black_upcoming_color": "invalid",
            "right_black_active_color": "invalid"
        })
        self.assertEqual(settings.keyboard_max_pitch, 120)
        self.assertEqual(settings.left_max_pitch, 120)
        self.assertEqual(settings.keyboard_semitone_offset, 4)
        self.assertEqual(settings.anticipation_seconds, 30)
        self.assertEqual(settings.keyboard_entry_zone_eighths, 7)
        self.assertEqual(settings.keyboard_upcoming_segment_gap_pixels, 12)
        self.assertEqual(settings.white_key_width_offset_percent, -50.0)
        self.assertEqual(settings.black_key_width_offset_percent, 50.0)
        self.assertTrue(settings.keyboard_progressive_upcoming_fill)
        self.assertFalse(settings.audio_muted)
        self.assertEqual(settings.audio_volume_percent, 100.0)
        self.assertEqual(settings.audio_output_name, "")
        self.assertFalse(settings.metronome_enabled)
        self.assertEqual(settings.metronome_tempo_mode, "sync")
        self.assertEqual(settings.metronome_bpm, 280)
        self.assertEqual(settings.metronome_subdivision, "quarter")
        self.assertFalse(settings.score_note_duration_line_enabled)
        self.assertEqual(settings.manual_hands, {"60": "left"})
        self.assertEqual(settings.key_widths, {"61": 0.5})
        self.assertEqual(settings.left_color, "#ff9f43")
        self.assertEqual(settings.left_black_upcoming_color, "#ffd28a")
        self.assertEqual(settings.right_black_active_color, "#0066ff")

    def test_settings_default_black_key_colors_follow_hand_colors_for_legacy_projects(self):
        settings = PianoSettings({
            "left_upcoming_color": "#112233",
            "right_upcoming_color": "#223344",
            "left_active_color": "#334455",
            "right_active_color": "#445566"
        })
        self.assertEqual(settings.left_black_upcoming_color, "#112233")
        self.assertEqual(settings.right_black_upcoming_color, "#223344")
        self.assertEqual(settings.left_black_active_color, "#334455")
        self.assertEqual(settings.right_black_active_color, "#445566")

    def test_import_saves_midi_sidecar_and_rendered_frame(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "source.mid")
            with open(source, "wb") as target:
                target.write(_midi_fixture())
            session = PianoSession(directory)
            midi = session.import_midi(source)
            session.settings.update(keyboard_min_pitch=60, keyboard_max_pitch=60)
            session.save_project()
            self.assertEqual(midi.tracks[1].name, "Piano")
            self.assertTrue(os.path.isfile(os.path.join(directory, "piano.json")))
            self.assertTrue(os.path.isfile(os.path.join(directory, "assets", "midi", "source.mid")))
            restored = PianoSession(directory)
            self.assertTrue(restored.loaded)
            self.assertEqual(restored.settings.midi_file, "assets/midi/source.mid")
            frame = restored.get_frame("piano_keyboard", 240, 80)
            self.assertEqual(frame.shape, (80, 240, 3))

    def test_project_midi_library_can_select_and_delete_files(self):
        with tempfile.TemporaryDirectory() as directory:
            source_a = os.path.join(directory, "source_a.mid")
            source_b = os.path.join(directory, "source_b.mid")
            with open(source_a, "wb") as target:
                target.write(_midi_fixture())
            with open(source_b, "wb") as target:
                target.write(_midi_fixture())
            session = PianoSession(directory)
            session.import_midi(source_a)
            session.import_midi(source_b)
            midi_files = session.list_project_midis()
            self.assertEqual(len(midi_files), 2)
            session.use_project_midi(midi_files[0])
            self.assertEqual(session.settings.midi_file, midi_files[0])
            renamed = session.rename_project_midi(midi_files[0], "renombrado.mid")
            self.assertEqual(renamed, "assets/midi/renombrado.mid")
            self.assertEqual(session.settings.midi_file, renamed)
            self.assertIn(renamed, session.list_project_midis())
            session.delete_project_midi(renamed)
            remaining = session.list_project_midis()
            self.assertNotIn(renamed, remaining)
            self.assertEqual(len(remaining), 1)
            session.use_project_midi(remaining[0])
            self.assertTrue(session.loaded)

    def test_selected_score_is_playable_and_persisted_without_midi(self):
        with tempfile.TemporaryDirectory() as directory:
            session = PianoSession(directory)
            created = session.create_score("Ejercicio 1")
            self.assertEqual(created.get("systems_per_page"), 5)
            self.assertEqual(created.get("page_count"), 1)
            created["page_count"] = 2
            created["tempo"] = 120
            created["time_signature"] = [4, 4]
            created["events"] = [{
                "id": created["id"] + "-1",
                "page": 0,
                "start_beat": 0.0,
                "duration_beats": 1.0,
                "note_type": "quarter",
                "staff": "treble",
                "pitch": 60,
                "velocity": 84
            }]
            session.update_score(created)
            session.use_score(created["id"])
            self.assertTrue(session.loaded)
            self.assertEqual(session.get_state()["source_mode"], "score")
            self.assertGreater(session.get_state()["duration"], 0.45)
            session.seek(0.1)
            frame = session.get_frame("piano_keyboard", 220, 80, playback=True)
            self.assertTrue(np.any(frame))
            session.save_project()
            restored = PianoSession(directory)
            self.assertTrue(restored.loaded)
            restored_score = restored.get_score(created["id"])
            self.assertEqual(restored_score.get("page_count"), 2)
            self.assertEqual(restored.get_state()["source_mode"], "score")
            self.assertEqual(restored.get_state()["source_name"], "Ejercicio 1")

    def test_score_duration_keeps_trailing_rests(self):
        session = PianoSession()
        score = default_score("Con silencios")
        score["tempo"] = 120
        score["events"] = [
            {
                "id": score["id"] + "-n1",
                "page": 0,
                "start_beat": 0.0,
                "duration_beats": 1.0,
                "note_type": "quarter",
                "staff": "treble",
                "pitch": 60,
                "velocity": 84
            },
            {
                "id": score["id"] + "-r1",
                "page": 0,
                "start_beat": 4.0,
                "duration_beats": 4.0,
                "note_type": "whole_rest",
                "staff": "treble",
                "pitch": None,
                "velocity": 84
            }
        ]
        created = session.create_score("Con silencios")
        score["id"] = created["id"]
        session.update_score(score)
        session.use_score(created["id"])
        self.assertAlmostEqual(session.get_state()["duration"], 4.0, delta=0.001)

    def test_score_catalog_exposes_five_systems_default(self):
        session = PianoSession()
        catalog = session.score_catalog()
        self.assertEqual(catalog["defaults"]["systems_per_page"], 5)

    def test_create_score_from_midi_uses_only_selected_tracks(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "source.mid")
            with open(source, "wb") as target:
                target.write(_midi_fixture())
            session = PianoSession(directory)
            session.import_midi(source)
            midi_reference = session.settings.midi_file

            session.set_tracks([0])
            with self.assertRaisesRegex(ValueError, "no contienen notas"):
                session.create_score_from_midi(midi_reference)

            session.set_tracks([1])
            score = session.create_score_from_midi(midi_reference)
            self.assertGreater(len(score["events"]), 0)
            self.assertEqual(score["name"], "source")
            self.assertEqual(session.get_state()["source_mode"], "score")
            self.assertEqual(session.get_state()["active_score_id"], score["id"])
            note_events = [event for event in score["events"] if event.get("pitch") is not None]
            rest_events = [event for event in score["events"] if event.get("pitch") is None]
            self.assertTrue(all(event["pitch"] in (60, 64) for event in note_events))
            self.assertTrue(all(event.get("accidental") == "natural" for event in note_events))
            self.assertGreater(len(rest_events), 0)
            self.assertTrue(all(isinstance(event.get("stem_down"), bool) for event in note_events))

    def test_create_score_from_midi_prefers_flats_for_black_keys(self):
        tempo_track = _track([
            b"\x00\xff\x51\x03\x07\xa1\x20",
            _vlq(960) + b"\xff\x2f\x00"
        ])
        notes_track = _track([
            b"\x00\x90\x3d\x5a",
            _vlq(480) + b"\x80\x3d\x00",
            b"\x00\xff\x2f\x00"
        ])
        midi_data = b"MThd" + struct.pack(">IHHH", 6, 1, 2, 480) + tempo_track + notes_track
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "black.mid")
            with open(source, "wb") as target:
                target.write(midi_data)
            session = PianoSession(directory)
            session.import_midi(source)
            midi_reference = session.settings.midi_file
            session.set_tracks([1])
            score = session.create_score_from_midi(midi_reference)
            note_events = [event for event in score["events"] if event.get("pitch") is not None]
            self.assertEqual(len(note_events), 1)
            self.assertEqual(note_events[0]["pitch"], 61)
            self.assertEqual(note_events[0].get("accidental"), "flat")

    def test_create_score_from_musicxml_supports_ties_chords_and_repeat(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "fixture.musicxml")
            with open(source, "wb") as target:
                target.write(_musicxml_fixture_with_repeat_and_ties())
            session = PianoSession(directory)
            score = session.create_score_from_musicxml(source, "XML test")
            self.assertEqual(score["name"], "XML test")
            self.assertEqual(score["tempo"], 96)
            note_events = [event for event in score["events"] if event.get("pitch") is not None]
            self.assertGreaterEqual(len(note_events), 6)
            c_events = [event for event in note_events if event["pitch"] == 60]
            self.assertEqual(len(c_events), 2)
            self.assertTrue(all(abs(event["duration_beats"] - 4.0) < 0.0001 for event in c_events))
            starts = sorted(round(event["start_beat"], 4) + event["page"] * 80 for event in c_events)
            self.assertEqual(starts[0], 0.0)
            self.assertGreater(starts[1], 4.0)
            chord_events = [event for event in note_events if event["pitch"] == 64]
            self.assertEqual(len(chord_events), 2)
            self.assertGreater(len([event for event in score["events"] if event.get("pitch") is None]), 0)

    def test_create_score_from_musicxml_supports_mxl_container(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "fixture.mxl")
            with open(source, "wb") as target:
                target.write(_mxl_fixture_from_xml(_musicxml_fixture_with_repeat_and_ties()))
            session = PianoSession(directory)
            score = session.create_score_from_musicxml(source)
            self.assertGreater(len(score["events"]), 0)

    def test_score_sanitize_preserves_and_defaults_accidentals(self):
        session = PianoSession()
        created = session.create_score("Alteraciones")
        created["staff_line_accidentals"] = [
            {"system_index": 0, "staff": "treble", "step": 3, "accidental": "sharp"},
            {"system_index": 0, "staff": "treble", "step": 2, "accidental": "flat"},
            {"system_index": 1, "staff": "bass", "step": -2, "accidental": "flat"},
            {"system_index": 1, "staff": "bass", "step": 0, "accidental": "natural"},
            {"system_index": 0, "staff": "alto", "step": 2, "accidental": "sharp"}
        ]
        created["events"] = [
            {
                "id": created["id"] + "-black-default",
                "page": 0,
                "start_beat": 0,
                "duration_beats": 1,
                "note_type": "quarter",
                "staff": "treble",
                "pitch": 61,
                "velocity": 84
            },
            {
                "id": created["id"] + "-black-sharp",
                "page": 0,
                "start_beat": 1,
                "duration_beats": 1,
                "note_type": "quarter",
                "staff": "treble",
                "pitch": 61,
                "accidental": "sharp",
                "accidental_override": True,
                "velocity": 84
            },
            {
                "id": created["id"] + "-natural-invalid",
                "page": 0,
                "start_beat": 2,
                "duration_beats": 1,
                "note_type": "quarter",
                "staff": "treble",
                "pitch": 60,
                "accidental": "flat",
                "velocity": 84
            }
        ]
        updated = session.update_score(created)
        event_map = {event["id"]: event for event in updated["events"]}
        self.assertEqual(event_map[created["id"] + "-black-default"]["accidental"], "flat")
        self.assertEqual(event_map[created["id"] + "-black-sharp"]["accidental"], "sharp")
        self.assertEqual(event_map[created["id"] + "-natural-invalid"]["accidental"], "natural")
        self.assertNotIn("accidental_override", event_map[created["id"] + "-black-default"])
        self.assertTrue(event_map[created["id"] + "-black-sharp"]["accidental_override"])
        self.assertEqual(
            updated["staff_line_accidentals"],
            [
                {"system_index": 0, "staff": "treble", "step": 2, "accidental": "flat"},
                {"system_index": 0, "staff": "treble", "step": 3, "accidental": "sharp"},
                {"system_index": 1, "staff": "bass", "step": -2, "accidental": "flat"}
            ]
        )

    def test_score_clef_fields_are_persisted_and_sanitized(self):
        with tempfile.TemporaryDirectory() as directory:
            session = PianoSession(directory)
            created = session.create_score("Claves")
            created["upper_clef"] = "do"
            created["lower_clef"] = "sol"
            updated = session.update_score(created)
            self.assertEqual(updated["upper_clef"], "do")
            self.assertEqual(updated["lower_clef"], "sol")
            session.save_project()

            restored = PianoSession(directory)
            score = restored.get_score(created["id"])
            self.assertEqual(score["upper_clef"], "do")
            self.assertEqual(score["lower_clef"], "sol")
            self.assertEqual(
                sorted(restored.score_catalog()["clef_options"]),
                ["do", "fa", "sol"]
            )

            score["upper_clef"] = "INVALIDA"
            score["lower_clef"] = ""
            sanitized = restored.update_score(score)
            self.assertEqual(sanitized["upper_clef"], "sol")
            self.assertEqual(sanitized["lower_clef"], "fa")

    def test_state_exposes_score_highlight_colors(self):
        session = PianoSession()
        session.settings.update(
            left_upcoming_color="#112233",
            left_active_color="#223344",
            right_upcoming_color="#334455",
            right_active_color="#445566",
            keyboard_entry_zone_eighths=6,
            score_symbol_size_offset_percent=12.3,
            score_note_duration_line_enabled=True
        )
        state = session.get_state()
        self.assertEqual(
            state["score_highlight_colors"],
            {
                "left_upcoming_color": "#112233",
                "left_active_color": "#223344",
                "right_upcoming_color": "#334455",
                "right_active_color": "#445566"
            }
        )
        self.assertEqual(state["keyboard_entry_zone_eighths"], 6)
        self.assertAlmostEqual(state["score_symbol_size_offset_percent"], 12.3, places=6)
        self.assertTrue(state["score_note_duration_line_enabled"])
        self.assertEqual(state["metronome_tempo_mode"], "sync")
        self.assertEqual(state["metronome_bpm"], 120)
        self.assertEqual(state["metronome_bpm_min"], 20)
        self.assertEqual(state["metronome_bpm_max"], 280)
        self.assertEqual(state["metronome_effective_bpm"], 120.0)
        self.assertIn("start_delay_remaining", state)
        self.assertGreaterEqual(state["start_delay_remaining"], 0.0)

    def test_metronome_audio_is_independent_from_sound_toggle(self):
        session = PianoSession()
        session._rebuild_schedule((MidiNote(60, 0.0, 1.0, 80, 0, 0),))
        session.engine = SimpleNamespace(
            current_time=lambda: 0.01,
            playing=True,
            speed=1.0,
            duration=1.0
        )
        session.settings.update(
            sound_enabled=False,
            metronome_enabled=True,
            metronome_tempo_mode="manual",
            metronome_bpm=240,
            audio_muted=False,
            audio_volume_percent=100.0
        )
        snapshot_without_sound = session._audio_snapshot()
        self.assertTrue(any(note.track == -1000 for note in snapshot_without_sound))
        self.assertFalse(any(note.track == 0 for note in snapshot_without_sound))

        session.settings.update(sound_enabled=True)
        snapshot_with_sound = session._audio_snapshot()
        self.assertTrue(any(note.track == -1000 for note in snapshot_with_sound))
        self.assertTrue(any(note.track == 0 for note in snapshot_with_sound))

    def test_metronome_uses_midi_tempo_map_when_source_is_midi(self):
        session = PianoSession()
        session.source_mode = "midi"
        session.midi_file = SimpleNamespace(
            tempo_map=((0.0, 0.0, 100.0),),
            tracks=(),
            notes=(),
            duration=10.0,
            path=""
        )
        session.engine = SimpleNamespace(
            current_time=lambda: 0.6,
            playing=True,
            speed=1.0,
            duration=10.0
        )
        session.settings.update(
            sound_enabled=False,
            metronome_enabled=True,
            metronome_tempo_mode="sync",
            metronome_bpm=120,
            audio_muted=False,
            audio_volume_percent=100.0
        )
        snapshot = session._audio_snapshot()
        self.assertTrue(any(note.track == -1000 for note in snapshot))

    def test_metronome_manual_bpm_ignores_song_tempo_until_sync(self):
        session = PianoSession()
        session.source_mode = "score"
        session.scores = [default_score("Manual")]
        session.active_score_id = session.scores[0]["id"]
        session.scores[0]["tempo"] = 60
        session.engine = SimpleNamespace(
            current_time=lambda: 0.26,
            playing=True,
            speed=1.0,
            duration=10.0
        )
        session.settings.update(
            sound_enabled=False,
            metronome_enabled=True,
            metronome_tempo_mode="sync",
            metronome_bpm=120,
            audio_muted=False,
            audio_volume_percent=100.0
        )
        sync_snapshot = session._audio_snapshot()
        self.assertFalse(any(note.track == -1000 for note in sync_snapshot))

        session.set_metronome_bpm(240)
        manual_snapshot = session._audio_snapshot()
        self.assertTrue(any(note.track == -1000 for note in manual_snapshot))
        self.assertEqual(session.settings.metronome_tempo_mode, "manual")

        session.sync_metronome_tempo()
        self.assertEqual(session.settings.metronome_tempo_mode, "sync")
        self.assertEqual(session.settings.metronome_bpm, 60)

    def test_countdown_keeps_initial_start_pitches_lit(self):
        session = PianoSession()
        session.settings.update(keyboard_min_pitch=21, keyboard_max_pitch=108)
        with session._lock:
            session._start_note_pitches = (21, 24)
            session._start_delay_total_seconds = 5.0
            lit = session._countdown_lit_keyboard_pitches_unlocked(0.01)
        self.assertIn(21, lit["lit"])
        self.assertIn(24, lit["lit"])
        self.assertIn(21, lit["initial"])
        self.assertIn(24, lit["initial"])

    def test_state_returns_quickly_even_when_schedule_lock_is_busy(self):
        session = PianoSession()
        session._state_meta_cache = {
            "loaded": False,
            "source_mode": "score",
            "source_name": "Ensayo",
            "active_score_id": "abc",
            "scores_count": 1,
            "sound_requested": True,
            "load_warning": "",
            "score_highlight_colors": {
                "left_upcoming_color": "#112233",
                "left_active_color": "#223344",
                "right_upcoming_color": "#334455",
                "right_active_color": "#445566"
            }
        }
        session.engine = MidiEngine(5.0)
        session.engine.set_speed(1.5)
        session.engine.play()
        lock_ready = threading.Event()
        release_lock = threading.Event()

        def hold_schedule_lock():
            with session._lock:
                lock_ready.set()
                release_lock.wait(timeout=1.0)

        worker = threading.Thread(target=hold_schedule_lock)
        worker.start()
        self.assertTrue(lock_ready.wait(timeout=1.0))
        try:
            started = time.perf_counter()
            state = session.get_state()
            elapsed = time.perf_counter() - started
            self.assertLess(elapsed, 0.05)
            self.assertTrue(state["playing"])
            self.assertEqual(state["source_mode"], "score")
            self.assertEqual(state["source_name"], "Ensayo")
            self.assertEqual(state["speed"], 1.5)
        finally:
            release_lock.set()
            worker.join(timeout=1.0)
            session.stop()

    def test_schedule_tracks_active_and_upcoming_notes_after_seek(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "source.mid")
            with open(source, "wb") as target:
                target.write(_midi_fixture())
            session = PianoSession(directory)
            session.import_midi(source)
            session.set_tracks([1])
            self.assertEqual(
                [note.pitch for note in session._notes_for_time(0.25)],
                [60, 64, 64]
            )
            self.assertEqual(
                [note.pitch for note in session._notes_for_time(1.25)],
                [64]
            )
            self.assertEqual(
                [note.pitch for note in session._notes_for_time(0.25)],
                [60, 64, 64]
            )

    def test_keyboard_semitone_offset_compensates_mapping_and_audio(self):
        session = PianoSession()
        score = default_score("Offset test")
        score["events"] = [{
            "id": "evt-offset",
            "page": 0,
            "start_beat": 0.0,
            "duration_beats": 1.0,
            "note_type": "quarter",
            "staff": "treble",
            "pitch": 60,
            "velocity": 90
        }]
        session.settings.update(
            keyboard_semitone_offset=2,
            sound_enabled=True,
            metronome_enabled=False,
            audio_muted=False,
            audio_volume_percent=100.0
        )
        session.set_transient_score(score, keep_position=False, keep_playback=False)
        notes = session._notes_for_time(0.1)
        self.assertEqual([note.pitch for note in notes], [58])
        session.engine = SimpleNamespace(
            current_time=lambda: 0.1,
            playing=True,
            speed=1.0,
            duration=1.0
        )
        snapshot = session._audio_snapshot()
        self.assertEqual([note.pitch for note in snapshot if note.track != -1000], [58])

    def test_missing_associated_midi_is_reported_without_discarding_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            with open(os.path.join(directory, "piano.json"), "w", encoding="utf-8") as target:
                json.dump({
                    "midi_file": "assets/midi/missing.mid",
                    "left_color": "#123456"
                }, target)
            session = PianoSession(directory)
            self.assertFalse(session.loaded)
            self.assertIn("No se encontró", session.load_warning)
            self.assertEqual(session.settings.left_color, "#123456")

    def test_dynamic_face_uses_in_memory_frame_provider(self):
        frame = np.full((20, 40, 3), 123, dtype=np.uint8)
        mapper = SimpleNamespace(
            piano_session=SimpleNamespace(
                get_frame=lambda role, width, height, playback=False: frame
            )
        )
        face = Face(content_source="piano_keyboard")
        rendered = VideoMapper.get_face_frame(
            mapper,
            face,
            target_width=40,
            target_height=20
        )
        self.assertEqual(rendered.shape, (20, 40, 3))
        self.assertEqual(int(rendered[0, 0, 0]), 123)

    def test_scene_render_uses_live_dynamic_surface_without_media(self):
        colors = iter((30, 180))
        modes = []

        def provide_frame(_role, width, height, playback=False):
            modes.append(playback)
            return np.full((height, width, 3), next(colors), dtype=np.uint8)

        face = Face(
            points=[[0, 0], [99, 0], [99, 99], [0, 99]],
            content_source="piano_keyboard"
        )
        scene = Scene()
        scene.faces.append(face)
        mapper = SimpleNamespace(
            current_scene=scene,
            piano_session=SimpleNamespace(
                get_frame=provide_frame
            ),
            get_scene_space=lambda _scene: (100, 100),
            get_scene_orientation=lambda _scene: "horizontal",
            apply_face_depth=lambda frame, _face: frame
        )
        mapper.get_face_frame = lambda current_face, **kwargs: VideoMapper.get_face_frame(
            mapper, current_face, **kwargs
        )
        mapper.render_game_layer = lambda *args, **kwargs: VideoMapper.render_game_layer(
            mapper, *args, **kwargs
        )
        first = VideoMapper.render_scene(mapper, 100, 100, scene)
        second = VideoMapper.render_scene(mapper, 100, 100, scene, playback=True)
        self.assertEqual(int(first[50, 50, 0]), 30)
        self.assertEqual(int(second[50, 50, 0]), 180)
        self.assertEqual(modes, [False, True])

    def test_mapping_project_persists_piano_surface_tag(self):
        with tempfile.TemporaryDirectory() as directory:
            session = PianoSession(directory)
            mapper = VideoMapper.__new__(VideoMapper)
            mapper.current_project_dir = directory
            mapper.project_file = os.path.join(directory, "project.json")
            mapper.project_name = "Test"
            mapper.canvas_width = 1280
            mapper.canvas_height = 720
            mapper.scenes = [Scene()]
            mapper.scenes[0].faces.append(Face(content_source="piano_keyboard"))
            mapper.piano_session = session
            mapper.piano_config_available = True
            VideoMapper.save_project(mapper, notify=False)
            with open(mapper.project_file, encoding="utf-8") as source:
                project_data = json.load(source)
            self.assertEqual(
                project_data["scenes"][0]["faces"][0]["content_source"],
                "piano_keyboard"
            )
            self.assertTrue(os.path.isfile(os.path.join(directory, "piano.json")))

    def test_mapping_helpers_create_and_reassign_two_existing_surfaces(self):
        mapper = VideoMapper.__new__(VideoMapper)
        scene = Scene()
        mapper.scenes = [scene]
        mapper.current_scene = scene
        mapper.selected_face = None
        mapper.player_windows = {}
        mapper.get_scene_space = lambda _scene: (1280, 720)
        mapper.save_project = lambda notify=False: True
        mapper.redraw = lambda: None
        VideoMapper.create_piano_surface(mapper, "piano_keyboard", scene)
        VideoMapper.create_piano_surface(mapper, "piano_anticipation", scene)
        self.assertEqual(len(scene.faces), 2)
        VideoMapper.assign_piano_surface(mapper, scene, 0, "piano_anticipation")
        self.assertEqual(scene.faces[0].content_source, "piano_anticipation")
        self.assertIsNone(scene.faces[1].content_source)

    def test_selected_face_move_is_clamped_inside_scene(self):
        mapper = VideoMapper.__new__(VideoMapper)
        scene = Scene()
        face = Face(points=[[10, 10], [20, 10], [20, 20], [10, 20]])
        scene.faces.append(face)
        mapper.current_scene = scene
        mapper.selected_face = face
        mapper.get_scene_space = lambda _scene: (40, 30)

        VideoMapper.move_selected_face_within_scene(mapper, 5, 6)
        self.assertEqual(face.points, [[15, 16], [25, 16], [25, 26], [15, 26]])

        VideoMapper.move_selected_face_within_scene(mapper, 100, 100)
        self.assertEqual(max(point[0] for point in face.points), 39)
        self.assertEqual(max(point[1] for point in face.points), 29)

        VideoMapper.move_selected_face_within_scene(mapper, -100, -100)
        self.assertEqual(min(point[0] for point in face.points), 0)
        self.assertEqual(min(point[1] for point in face.points), 0)

    def test_web_control_cursor_is_hidden_only_while_active(self):
        mapper = VideoMapper.__new__(VideoMapper)

        class FakeWidget:
            def __init__(self):
                self.cursor = "arrow"

            def configure(self, **kwargs):
                self.cursor = kwargs.get("cursor", self.cursor)

        window = FakeWidget()
        canvas = FakeWidget()

        mapper.web_control_active = True
        VideoMapper.apply_web_control_cursor(mapper, window, canvas)
        self.assertEqual(window.cursor, "none")
        self.assertEqual(canvas.cursor, "none")

        mapper.web_control_active = False
        VideoMapper.apply_web_control_cursor(mapper, window, canvas)
        self.assertEqual(window.cursor, "")
        self.assertEqual(canvas.cursor, "")

    def test_startup_web_server_starts_silently_on_single_screen(self):
        mapper = VideoMapper.__new__(VideoMapper)
        mapper.available_screens = [{"name": "Pantalla 1"}]
        server_calls = []
        after_calls = []
        mapper.start_web_server = lambda notify=True: server_calls.append(notify)
        mapper.enter_web_control = lambda: None
        mapper.root = SimpleNamespace(
            after=lambda delay, callback: after_calls.append((delay, callback))
        )
        with patch.object(main, "AUTO_START_WEB_SERVER_ON_STARTUP", True), patch.object(
            main, "AUTO_TAKE_WEB_CONTROL_ON_STARTUP", False
        ), patch.object(main.sys, "platform", "win32"):
            VideoMapper.bootstrap_startup_web_server(mapper)
        self.assertEqual(server_calls, [False])
        self.assertEqual(after_calls, [])

    def test_startup_web_control_can_be_scheduled_with_flag(self):
        mapper = VideoMapper.__new__(VideoMapper)
        mapper.available_screens = [{"name": "Pantalla 1"}]
        server_calls = []
        after_calls = []
        mapper.start_web_server = lambda notify=True: server_calls.append(notify)
        mapper.enter_web_control = lambda: None
        mapper.root = SimpleNamespace(
            after=lambda delay, callback: after_calls.append((delay, callback))
        )
        with patch.object(main, "AUTO_START_WEB_SERVER_ON_STARTUP", True), patch.object(
            main, "AUTO_TAKE_WEB_CONTROL_ON_STARTUP", True
        ), patch.object(main.sys, "platform", "win32"):
            VideoMapper.bootstrap_startup_web_server(mapper)
        self.assertEqual(server_calls, [False])
        self.assertEqual(after_calls, [(0, mapper.enter_web_control)])

    def test_startup_web_control_is_scheduled_on_linux_single_screen(self):
        mapper = VideoMapper.__new__(VideoMapper)
        mapper.available_screens = [{"name": "Pantalla 1"}]
        server_calls = []
        after_calls = []
        mapper.start_web_server = lambda notify=True: server_calls.append(notify)
        mapper.enter_web_control = lambda: None
        mapper.root = SimpleNamespace(
            after=lambda delay, callback: after_calls.append((delay, callback))
        )
        with patch.object(main, "AUTO_START_WEB_SERVER_ON_STARTUP", True), patch.object(
            main, "AUTO_TAKE_WEB_CONTROL_ON_STARTUP", False
        ), patch.object(main.sys, "platform", "linux"):
            VideoMapper.bootstrap_startup_web_server(mapper)
        self.assertEqual(server_calls, [False])
        self.assertEqual(after_calls, [(0, mapper.enter_web_control)])

    def test_startup_project_manager_is_not_scheduled_on_linux_single_screen(self):
        mapper = VideoMapper.__new__(VideoMapper)
        mapper.available_screens = [{"name": "Pantalla 1"}]
        after_calls = []
        loaded_projects = []
        refreshed = []
        mapper.root = SimpleNamespace(
            after=lambda delay, callback: after_calls.append((delay, callback))
        )
        mapper.get_last_opened_project_dir = lambda: ""
        mapper.load_project_by_dir = lambda path: loaded_projects.append(path)
        mapper.refresh_desktop_ui = lambda: refreshed.append(True)
        with patch.object(main.sys, "platform", "linux"):
            VideoMapper.bootstrap_startup_project_selection(mapper)
        self.assertEqual(after_calls, [])
        self.assertEqual(loaded_projects, [])
        self.assertEqual(refreshed, [])

    def test_startup_autoloads_last_project_on_linux_single_screen(self):
        mapper = VideoMapper.__new__(VideoMapper)
        mapper.available_screens = [{"name": "Pantalla 1"}]
        after_calls = []
        loaded_projects = []
        refreshed = []
        expected_project = r"C:\projects\mappingSoft\proyectos\Demo"
        mapper.root = SimpleNamespace(
            after=lambda delay, callback: after_calls.append((delay, callback))
        )
        mapper.get_last_opened_project_dir = lambda: expected_project
        mapper.load_project_by_dir = lambda path: loaded_projects.append(path)
        mapper.refresh_desktop_ui = lambda: refreshed.append(True)
        with patch.object(main.sys, "platform", "linux"):
            VideoMapper.bootstrap_startup_project_selection(mapper)
        self.assertEqual(after_calls, [])
        self.assertEqual(loaded_projects, [expected_project])
        self.assertEqual(refreshed, [True])

    def test_startup_project_manager_is_scheduled_on_non_linux(self):
        mapper = VideoMapper.__new__(VideoMapper)
        mapper.available_screens = [{"name": "Pantalla 1"}]
        after_calls = []
        mapper.root = SimpleNamespace(
            after=lambda delay, callback: after_calls.append((delay, callback))
        )
        mapper.show_desktop_project_manager = lambda startup=False: True
        with patch.object(main.sys, "platform", "win32"):
            VideoMapper.bootstrap_startup_project_selection(mapper)
        self.assertEqual(len(after_calls), 1)
        self.assertEqual(after_calls[0][0], 150)

    def test_last_opened_project_persistence_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            mapper = VideoMapper.__new__(VideoMapper)
            mapper.get_user_documents_dir = lambda: directory
            mapper.projects_root_dir = os.path.join(directory, "mappingSoft", "proyectos")
            os.makedirs(mapper.projects_root_dir, exist_ok=True)
            project_dir = os.path.join(mapper.projects_root_dir, "Demo")
            os.makedirs(project_dir, exist_ok=True)
            VideoMapper.set_last_opened_project_dir(mapper, project_dir)
            loaded = VideoMapper.get_last_opened_project_dir(mapper)
            self.assertEqual(os.path.normcase(loaded), os.path.normcase(os.path.abspath(project_dir)))

    def test_existing_mapping_project_without_piano_fields_still_loads(self):
        with tempfile.TemporaryDirectory() as directory:
            project_file = os.path.join(directory, "project.json")
            with open(project_file, "w", encoding="utf-8") as target:
                json.dump({
                    "name": "Legacy",
                    "width": 1280,
                    "height": 720,
                    "scenes": [{
                        "name": "Escena 1",
                        "faces": [{
                            "points": [[0, 0], [100, 0], [100, 100], [0, 100]],
                            "file": ""
                        }]
                    }]
                }, target)
            mapper = VideoMapper.__new__(VideoMapper)
            mapper.player_windows = {}
            mapper.player_running = False
            mapper.scenes = []
            mapper.game_engines = {}
            mapper.piano_session = PianoSession()
            mapper.canvas_width = 1280
            mapper.canvas_height = 720
            mapper.available_screens = []
            mapper.update_scene_combo = lambda: None
            mapper.update_scene_label = lambda: None
            mapper.redraw = lambda: None
            mapper.adapt_scene_to_assigned_screen = lambda _scene: None
            VideoMapper.load_project_from_file(mapper, project_file)
            self.assertEqual(len(mapper.scenes), 1)
            self.assertEqual(mapper.scenes[0].faces[0].content_source, None)

    def test_keyboard_renders_active_note_with_configured_color(self):
        from piano.midi_manager import MidiNote

        settings = PianoSettings({
            "keyboard_min_pitch": 60,
            "keyboard_max_pitch": 60,
            "active_color": "#00ff00",
            "show_note_names": False
        })
        frame = render_keyboard(
            100, 40, [MidiNote(60, 0.0, 6.0, 80, 0, 0)], 0.5, settings
        )
        self.assertEqual(tuple(frame[10, 50]), (0, 255, 0))

    def test_execution_keyboard_contains_only_note_colors_without_guides(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 60, "keyboard_max_pitch": 64,
            "show_note_names": True, "show_midi_numbers": True,
            "active_color": "#00ff00", "upcoming_color": "#ffff00"
        })
        silent = render_keyboard(400, 100, [], 0, settings, show_keys=False)
        self.assertFalse(np.any(silent))
        self.assertTrue(np.any(render_keyboard(400, 100, [], 0, settings)))
        notes = [MidiNote(60, 0, 1, 80, 0, 0), MidiNote(63, 1, 2, 80, 0, 0)]
        frame = render_keyboard(400, 100, notes, 0.5, settings, show_keys=False)
        colors = {tuple(pixel) for pixel in frame.reshape(-1, 3)}
        self.assertEqual(colors, {(0, 0, 0), (0, 255, 0), (0, 255, 255)})

    def test_keyboard_upcoming_zone_is_configurable_by_eighths(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 60, "keyboard_max_pitch": 60,
            "left_max_pitch": 60,
            "left_upcoming_color": "#00ff00",
            "anticipation_seconds": 4.0,
            "anticipation_scale": 1.0,
            "show_note_names": False
        })
        settings.update(keyboard_entry_zone_eighths=2)
        hidden = render_keyboard(
            120, 40, [MidiNote(60, 3.1, 3.3, 80, 0, 0)], 0.0, settings, show_keys=False
        )
        self.assertFalse(np.any(hidden))
        highlighted = render_keyboard(
            120, 40, [MidiNote(60, 2.9, 3.3, 80, 0, 0)], 0.0, settings, show_keys=False
        )
        self.assertEqual(tuple(highlighted[0, 60]), (0, 255, 0))
        self.assertEqual(tuple(highlighted[20, 60]), (0, 0, 0))
        settings.update(keyboard_entry_zone_eighths=6)
        hidden = render_keyboard(
            120, 40, [MidiNote(60, 1.1, 1.3, 80, 0, 0)], 0.0, settings, show_keys=False
        )
        self.assertFalse(np.any(hidden))
        highlighted = render_keyboard(
            120, 40, [MidiNote(60, 0.9, 1.3, 80, 0, 0)], 0.0, settings, show_keys=False
        )
        self.assertEqual(tuple(highlighted[0, 60]), (0, 255, 0))
        self.assertEqual(tuple(highlighted[20, 60]), (0, 0, 0))

    def test_keyboard_upcoming_fill_can_be_progressive_or_full(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 60,
            "keyboard_max_pitch": 60,
            "left_max_pitch": 60,
            "left_upcoming_color": "#00ff00",
            "anticipation_seconds": 4.0,
            "anticipation_scale": 1.0,
            "keyboard_entry_zone_eighths": 2
        })
        note = MidiNote(60, 2.9, 3.4, 80, 0, 0)
        progressive = render_keyboard(120, 40, [note], 0.0, settings, show_keys=False)
        self.assertEqual(tuple(progressive[0, 60]), (0, 255, 0))
        self.assertEqual(tuple(progressive[20, 60]), (0, 0, 0))
        settings.update(keyboard_progressive_upcoming_fill=False)
        full = render_keyboard(120, 40, [note], 0.0, settings, show_keys=False)
        self.assertEqual(tuple(full[20, 60]), (0, 255, 0))

    def test_keyboard_black_key_upcoming_progressive_flows_from_black_base_to_white_base(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 61,
            "keyboard_max_pitch": 61,
            "left_max_pitch": 61,
            "left_upcoming_color": "#ff0000",
            "anticipation_seconds": 4.0,
            "anticipation_scale": 1.0,
            "keyboard_entry_zone_eighths": 2,
            "show_note_names": False,
            "show_midi_numbers": False
        })
        note = MidiNote(61, 2.9, 3.4, 80, 0, 0)
        frame = render_keyboard(120, 40, [note], 0.0, settings, show_keys=False)
        upcoming_color = (0, 0, 255)
        key_bottom = int(40 * 0.62)
        self.assertFalse(np.any(np.all(frame[:key_bottom + 1, 60] == upcoming_color, axis=1)))
        self.assertEqual(tuple(frame[key_bottom + 1, 60]), upcoming_color)
        self.assertEqual(tuple(frame[39, 60]), (0, 0, 0))

    def test_keyboard_black_key_upcoming_full_fill_covers_entire_lower_zone(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 61,
            "keyboard_max_pitch": 61,
            "left_max_pitch": 61,
            "left_upcoming_color": "#ff0000",
            "anticipation_seconds": 4.0,
            "anticipation_scale": 1.0,
            "keyboard_entry_zone_eighths": 2,
            "keyboard_progressive_upcoming_fill": False,
            "show_note_names": False,
            "show_midi_numbers": False
        })
        note = MidiNote(61, 2.9, 3.4, 80, 0, 0)
        frame = render_keyboard(120, 40, [note], 0.0, settings, show_keys=False)
        upcoming_color = (0, 0, 255)
        key_bottom = int(40 * 0.62)
        lower_rows = frame[key_bottom + 1:, 60]
        self.assertGreater(len(lower_rows), 0)
        self.assertTrue(np.all(np.all(lower_rows == upcoming_color, axis=1)))
        self.assertEqual(tuple(frame[key_bottom, 60]), (0, 0, 0))

    def test_keyboard_active_fill_is_consumed_from_top_with_note_release(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 60,
            "keyboard_max_pitch": 60,
            "left_max_pitch": 60,
            "left_active_color": "#00ff00",
            "anticipation_seconds": 4.0,
            "anticipation_scale": 1.0,
            "keyboard_entry_zone_eighths": 2
        })
        long_note = MidiNote(60, 0.0, 6.0, 80, 0, 0)
        far_from_end = render_keyboard(120, 40, [long_note], 2.0, settings, show_keys=False)
        self.assertEqual(tuple(far_from_end[5, 60]), (0, 255, 0))
        self.assertEqual(tuple(far_from_end[30, 60]), (0, 255, 0))
        near_end = render_keyboard(120, 40, [long_note], 4.5, settings, show_keys=False)
        self.assertEqual(tuple(near_end[5, 60]), (0, 0, 0))
        self.assertEqual(tuple(near_end[30, 60]), (0, 255, 0))

        short_note = MidiNote(60, 0.0, 1.5, 80, 0, 0)
        short_note_mid = render_keyboard(120, 40, [short_note], 0.75, settings, show_keys=False)
        self.assertEqual(tuple(short_note_mid[5, 60]), (0, 0, 0))
        self.assertEqual(tuple(short_note_mid[30, 60]), (0, 255, 0))

    def test_keyboard_upcoming_window_extends_with_active_note_remaining_time(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 60,
            "keyboard_max_pitch": 60,
            "left_max_pitch": 60,
            "left_active_color": "#00ff00",
            "left_upcoming_color": "#ff0000",
            "anticipation_seconds": 1.0,
            "anticipation_scale": 1.0,
            "keyboard_entry_zone_eighths": 7,
            "show_note_names": False,
            "show_midi_numbers": False
        })
        upcoming = MidiNote(60, 0.8, 0.86, 80, 0, 0)
        outside_default_window = render_keyboard(120, 60, [upcoming], 0.4, settings, show_keys=False)
        self.assertFalse(np.any(np.all(outside_default_window == (0, 0, 255), axis=2)))

        active = MidiNote(60, 0.0, 1.0, 80, 0, 0)
        extended = render_keyboard(120, 60, [active, upcoming], 0.4, settings, show_keys=False)
        colors = {tuple(int(value) for value in pixel) for pixel in extended.reshape(-1, 3)}
        self.assertIn((0, 255, 0), colors)
        self.assertIn((0, 0, 255), colors)

    def test_keyboard_upcoming_segments_keep_minimum_visual_gap(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 60,
            "keyboard_max_pitch": 60,
            "left_max_pitch": 60,
            "left_active_color": "#00ff00",
            "left_upcoming_color": "#ff0000",
            "anticipation_seconds": 1.0,
            "anticipation_scale": 1.0,
            "keyboard_entry_zone_eighths": 2,
            "show_note_names": False,
            "show_midi_numbers": False
        })
        notes = [
            MidiNote(60, 0.0, 0.9, 80, 0, 0),
            MidiNote(60, 0.92, 0.96, 80, 0, 0),
            MidiNote(60, 0.97, 1.01, 80, 0, 0)
        ]
        frame = render_keyboard(120, 80, notes, 0.75, settings, show_keys=False)
        self.assertEqual(tuple(frame[-1, 60]), (0, 255, 0))

        upcoming_rows = np.where(np.all(frame[:, 60] == (0, 0, 255), axis=1))[0]
        self.assertGreater(len(upcoming_rows), 0)
        groups = 1
        for index in range(1, len(upcoming_rows)):
            if upcoming_rows[index] != upcoming_rows[index - 1] + 1:
                groups += 1
        self.assertGreaterEqual(groups, 2)

    def test_keyboard_width_ratio_applies_global_white_and_black_offsets(self):
        from piano import piano_renderer

        settings = PianoSettings({
            "white_key_width_offset_percent": 10.0,
            "black_key_width_offset_percent": -20.0,
            "key_widths": {"60": 1.1, "61": 0.9}
        })
        self.assertAlmostEqual(piano_renderer._width_ratio(settings, 60), 1.21, places=6)
        self.assertAlmostEqual(piano_renderer._width_ratio(settings, 61), 0.72, places=6)

    def test_keyboard_selected_key_highlight_is_editor_only(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 60,
            "keyboard_max_pitch": 60,
            "show_note_names": False,
            "show_midi_numbers": False
        })
        editor_frame = render_keyboard(
            120, 40, [], 0.0, settings, show_keys=True, highlight_pitches=[60]
        )
        editor_colors = {tuple(int(value) for value in pixel) for pixel in editor_frame.reshape(-1, 3)}
        self.assertIn((255, 255, 0), editor_colors)
        playback_frame = render_keyboard(
            120, 40, [], 0.0, settings, show_keys=False, highlight_pitches=[60]
        )
        self.assertFalse(np.any(playback_frame))

    def test_keyboard_selected_key_highlight_adds_fill_in_editor(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 60,
            "keyboard_max_pitch": 60,
            "show_note_names": False,
            "show_midi_numbers": False
        })
        plain = render_keyboard(120, 40, [], 0.0, settings, show_keys=True)
        highlighted = render_keyboard(
            120, 40, [], 0.0, settings, show_keys=True, highlight_pitches=[60]
        )
        self.assertNotEqual(tuple(plain[20, 60]), tuple(highlighted[20, 60]))

    def test_white_key_width_grows_from_fixed_left_edge(self):
        baseline = PianoSettings({
            "keyboard_min_pitch": 60,
            "keyboard_max_pitch": 64,
            "left_max_pitch": 127,
            "left_active_color": "#00ff00",
            "show_note_names": False,
            "show_midi_numbers": False
        })
        widened = PianoSettings({
            "keyboard_min_pitch": 60,
            "keyboard_max_pitch": 64,
            "left_max_pitch": 127,
            "left_active_color": "#00ff00",
            "show_note_names": False,
            "show_midi_numbers": False,
            "key_widths": {"62": 1.5}
        })
        note = MidiNote(62, 0.0, 4.0, 80, 0, 0)
        baseline_frame = render_keyboard(500, 100, [note], 0.5, baseline, show_keys=False)
        widened_frame = render_keyboard(500, 100, [note], 0.5, widened, show_keys=False)
        baseline_columns = np.where(np.all(baseline_frame[40] == (0, 255, 0), axis=1))[0]
        widened_columns = np.where(np.all(widened_frame[40] == (0, 255, 0), axis=1))[0]
        self.assertEqual(int(baseline_columns[0]), int(widened_columns[0]))
        self.assertGreater(int(widened_columns[-1]), int(baseline_columns[-1]))

    def test_black_key_width_grows_from_fixed_left_edge(self):
        baseline = PianoSettings({
            "keyboard_min_pitch": 60,
            "keyboard_max_pitch": 64,
            "left_max_pitch": 127,
            "left_active_color": "#00ff00",
            "show_note_names": False,
            "show_midi_numbers": False
        })
        widened = PianoSettings({
            "keyboard_min_pitch": 60,
            "keyboard_max_pitch": 64,
            "left_max_pitch": 127,
            "left_active_color": "#00ff00",
            "show_note_names": False,
            "show_midi_numbers": False,
            "key_widths": {"61": 1.5}
        })
        note = MidiNote(61, 0.0, 4.0, 80, 0, 0)
        baseline_frame = render_keyboard(500, 100, [note], 0.5, baseline, show_keys=False)
        widened_frame = render_keyboard(500, 100, [note], 0.5, widened, show_keys=False)
        baseline_columns = np.where(np.all(baseline_frame[30] == (0, 255, 0), axis=1))[0]
        widened_columns = np.where(np.all(widened_frame[30] == (0, 255, 0), axis=1))[0]
        self.assertEqual(int(baseline_columns[0]), int(widened_columns[0]))
        self.assertGreater(int(widened_columns[-1]), int(baseline_columns[-1]))

    def test_keyboard_uses_per_hand_active_and_upcoming_colors(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 60, "keyboard_max_pitch": 64,
            "left_max_pitch": 62, "manual_hands": {"64": "left"},
            "left_active_color": "#ff0000", "left_upcoming_color": "#00ff00",
            "right_active_color": "#0000ff", "right_upcoming_color": "#ffffff"
        })
        notes = [
            MidiNote(60, 0, 1, 80, 0, 0), MidiNote(62, 1, 2, 80, 0, 0),
            MidiNote(64, 0, 1, 80, 0, 0)
        ]
        frame = render_keyboard(300, 100, notes, 0.5, settings, show_keys=False)
        colors = {tuple(int(value) for value in pixel) for pixel in frame.reshape(-1, 3)}
        self.assertEqual(colors, {(0, 0, 0), (0, 0, 255), (0, 255, 0)})
        settings.update(manual_hands={})
        frame = render_keyboard(300, 100, notes, 0.5, settings, show_keys=False)
        colors = {tuple(int(value) for value in pixel) for pixel in frame.reshape(-1, 3)}
        self.assertEqual(colors, {(0, 0, 0), (0, 0, 255), (0, 255, 0), (255, 0, 0)})

        legacy = PianoSettings({"active_color": "#123456", "upcoming_color": "#abcdef"})
        self.assertEqual(legacy.right_active_color, "#123456")
        self.assertEqual(legacy.left_upcoming_color, "#abcdef")
        self.assertEqual(legacy.right_black_active_color, "#123456")
        self.assertEqual(legacy.left_black_upcoming_color, "#abcdef")
        self.assertNotIn("active_color", legacy.to_dict())

    def test_keyboard_and_anticipation_use_black_key_specific_active_and_upcoming_colors(self):
        from piano.anticipation_renderer import render_anticipation

        settings = PianoSettings({
            "keyboard_min_pitch": 61,
            "keyboard_max_pitch": 61,
            "left_max_pitch": 61,
            "anticipation_seconds": 1.0,
            "left_upcoming_color": "#00ff00",
            "left_black_upcoming_color": "#ff0000",
            "left_active_color": "#0000ff",
            "left_black_active_color": "#ffff00",
            "show_note_names": False,
            "show_midi_numbers": False
        })
        active_keyboard = render_keyboard(
            120, 40, [MidiNote(61, 0.0, 1.0, 80, 0, 0)], 0.5, settings, show_keys=False
        )
        self.assertEqual(tuple(active_keyboard[10, 60]), (0, 255, 255))

        upcoming_keyboard = render_keyboard(
            120, 40, [MidiNote(61, 0.4, 0.8, 80, 0, 0)], 0.0, settings, show_keys=False
        )
        self.assertIn(
            (0, 0, 255),
            {tuple(int(value) for value in pixel) for pixel in upcoming_keyboard.reshape(-1, 3)}
        )

        active_anticipation = render_anticipation(
            160,
            100,
            [MidiNote(61, 0.0, 1.0, 80, 0, 0)],
            0.5,
            settings,
            {61: "left"},
            show_guides=False
        )
        self.assertEqual(tuple(active_anticipation[82, 80]), (0, 255, 255))

        upcoming_anticipation = render_anticipation(
            160,
            100,
            [MidiNote(61, 0.4, 0.9, 80, 0, 0)],
            0.0,
            settings,
            {61: "left"},
            show_guides=False
        )
        self.assertIn(
            (0, 0, 255),
            {tuple(int(value) for value in pixel) for pixel in upcoming_anticipation.reshape(-1, 3)}
        )

    def test_start_delay_keeps_white_upcoming_colors_for_black_keys(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 61,
            "keyboard_max_pitch": 61,
            "left_max_pitch": 61,
            "left_upcoming_color": "#00ff00",
            "left_black_upcoming_color": "#ff0000"
        })
        frame = render_keyboard_start_delay(
            120,
            40,
            settings,
            {"lit": (61,), "initial": ()}
        )
        self.assertEqual(tuple(frame[10, 60]), (0, 255, 0))

    def test_seek_updates_paused_and_playing_preview_without_restoring_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "source.mid")
            with open(source, "wb") as target:
                target.write(_midi_fixture())
            session = PianoSession(directory)
            session.import_midi(source)
            mapper = VideoMapper.__new__(VideoMapper)
            mapper.piano_session = session
            mapper.execution_mode = True
            mapper.piano_dialog = None
            mapper.redraw = lambda: None
            mapper.piano_start_delay_seconds = lambda: 0.12
            mapper.piano_command("seek", 3)
            self.assertFalse(session.get_state()["playing"])
            for role in ("piano_keyboard", "piano_anticipation"):
                self.assertFalse(np.any(session.get_frame(role, 300, 100, playback=True)))
                self.assertTrue(np.any(session.get_frame(role, 300, 100)))
            mapper.piano_command("seek", 0.25)
            self.assertTrue(np.any(session.get_frame("piano_keyboard", 300, 100, playback=True)))
            mapper.piano_command("play")
            mapper.piano_command("seek", 1.25)
            self.assertTrue(session.get_state()["playing"])
            self.assertAlmostEqual(session.get_state()["position"], 1.25, delta=0.05)
            mapper.piano_command("pause")
            mapper.piano_command("speed", 1.5)
            self.assertFalse(session.get_state()["playing"])
            self.assertEqual(session.get_state()["speed"], 1.5)
            mapper.piano_command("stop")
            self.assertFalse(session.get_state()["playing"])
            mapper.piano_command("play")
            delayed_state = session.get_state()
            self.assertFalse(delayed_state["playing"])
            self.assertGreater(delayed_state["start_delay_remaining"], 0.0)
            time.sleep(0.14)
            self.assertTrue(session.get_state()["playing"])
            mapper.piano_command("pause")
            mapper.piano_command("play")
            self.assertTrue(session.get_state()["playing"])
            mapper.piano_command("pause")
            mapper.piano_command("seek", 0)
            baseline_keyboard = session.get_frame("piano_keyboard", 300, 100, playback=True)
            baseline_anticipation = session.get_frame("piano_anticipation", 300, 100, playback=True)
            mapper.piano_command("restart")
            restart_state = session.get_state()
            self.assertFalse(restart_state["playing"])
            self.assertGreater(restart_state["start_delay_remaining"], 0.0)
            delayed_keyboard = session.get_frame("piano_keyboard", 300, 100, playback=True)
            early_lit_pixels = int(np.count_nonzero(np.any(delayed_keyboard != 0, axis=2)))
            time.sleep(0.06)
            late_keyboard = session.get_frame("piano_keyboard", 300, 100, playback=True)
            late_lit_pixels = int(np.count_nonzero(np.any(late_keyboard != 0, axis=2)))
            delayed_anticipation = session.get_frame("piano_anticipation", 300, 100, playback=True)
            self.assertTrue(np.any(delayed_keyboard != baseline_keyboard))
            self.assertLess(late_lit_pixels, early_lit_pixels)
            self.assertTrue(np.any(delayed_anticipation != baseline_anticipation))
            time.sleep(0.08)
            resumed_state = session.get_state()
            self.assertTrue(resumed_state["playing"])
            self.assertLess(resumed_state["position"], 0.1)
            session.stop()

    def test_piano_repeat_play_restarts_with_delay_and_stops_on_pause_stop_or_exit(self):
        session = PianoSession()
        session.midi_file = SimpleNamespace()
        session.engine = MidiEngine(1.0)
        mapper = VideoMapper.__new__(VideoMapper)
        mapper.piano_session = session
        mapper.execution_mode = True
        mapper.web_control_active = False
        mapper.piano_dialog = None
        mapper.redraw = lambda: None
        mapper.piano_delay_after_stop = False
        mapper.piano_start_delay_seconds = lambda: 0.06
        mapper.root = SimpleNamespace(after=lambda _delay, _callback: "repeat-loop")

        repeated = mapper.piano_command("play_repeat")
        self.assertTrue(repeated["repeat_enabled"])
        self.assertTrue(repeated["playing"])

        session.pause()
        session.seek(session.engine.duration)
        mapper.refresh_piano_preview()
        delayed_state = session.get_state()
        self.assertFalse(delayed_state["playing"])
        self.assertGreater(delayed_state["start_delay_remaining"], 0.0)
        time.sleep(0.08)
        self.assertTrue(session.get_state()["playing"])

        paused = mapper.piano_command("pause")
        self.assertFalse(paused["repeat_enabled"])

        mapper.piano_command("play_repeat")
        stopped = mapper.piano_command("stop")
        self.assertFalse(stopped["repeat_enabled"])

        mapper.piano_repeat_enabled = True
        mapper.close_piano_controls = lambda: None
        mapper._cancel_score_editor_step_pause = lambda: None
        mapper.score_editor_session = SimpleNamespace(stop=lambda: None)
        mapper.score_editor_visual_until = 0.0
        mapper.score_editor_force_visual = False
        mapper.scenes = []
        mapper.player_windows = {}
        mapper.stop_execution_workers()
        self.assertFalse(getattr(mapper, "piano_repeat_enabled", False))
        session.stop()

    def test_web_piano_repeat_command_toggles_repeat_flag(self):
        from flask import Flask

        mapper = VideoMapper.__new__(VideoMapper)
        session = PianoSession()
        session.midi_file = SimpleNamespace()
        session.engine = MidiEngine(2)
        mapper.piano_session = session
        mapper.execution_mode = True
        mapper.piano_dialog = None
        mapper.redraw = lambda: None
        mapper.run_on_ui_thread = lambda callback: callback()
        app = Flask(__name__)
        mapper.configure_web_routes(app)
        client = app.test_client()

        play_repeat = client.post("/api/piano", json={"action": "play_repeat"})
        self.assertEqual(play_repeat.status_code, 200)
        self.assertTrue(play_repeat.get_json()["repeat_enabled"])

        pause = client.post("/api/piano", json={"action": "pause"})
        self.assertEqual(pause.status_code, 200)
        self.assertFalse(pause.get_json()["repeat_enabled"])

        play_repeat_again = client.post("/api/piano", json={"action": "play_repeat"})
        self.assertEqual(play_repeat_again.status_code, 200)
        self.assertTrue(play_repeat_again.get_json()["repeat_enabled"])

        stop = client.post("/api/piano", json={"action": "stop"})
        self.assertEqual(stop.status_code, 200)
        self.assertFalse(stop.get_json()["repeat_enabled"])

    def test_web_transport_validates_inputs_and_returns_playback_state(self):
        from flask import Flask

        mapper = VideoMapper.__new__(VideoMapper)
        session = PianoSession()
        session.midi_file = SimpleNamespace()
        session.engine = MidiEngine(3)
        mapper.piano_session = session
        mapper.execution_mode = True
        mapper.piano_dialog = None
        mapper.redraw = lambda: None
        mapper.run_on_ui_thread = lambda callback: callback()
        app = Flask(__name__)
        mapper.configure_web_routes(app)
        client = app.test_client()
        for payload in (
            None, [], {"action": "invalid"}, {"action": "seek", "value": -1},
            {"action": "seek", "value": 4}, {"action": "seek", "value": True},
            {"action": "speed", "value": 3}, {"action": "sound", "value": "yes"},
            {"action": "speed", "value": float("nan")},
            {"action": "metronome_bpm", "value": 10},
            {"action": "metronome_bpm", "value": "120"}
        ):
            response = client.post("/api/piano", json=payload)
            self.assertEqual(response.status_code, 400, payload)
            self.assertIn("error", response.json)
        response = client.post("/api/piano", json={"action": "metronome_bpm", "value": 144})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["metronome_tempo_mode"], "manual")
        self.assertEqual(response.json["metronome_bpm"], 144)
        response = client.post("/api/piano", json={"action": "metronome_sync"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["metronome_tempo_mode"], "sync")
        response = client.post("/api/piano", json={"action": "seek", "value": 1.5})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["position"], 1.5)
        self.assertFalse(response.json["playing"])
        response = client.post("/api/piano", json={"action": "play"})
        self.assertTrue(response.json["playing"])
        self.assertEqual(client.get("/api/piano").status_code, 200)
        session.stop()
        session.midi_file = None
        self.assertEqual(client.post("/api/piano", json={"action": "play"}).status_code, 409)
        mapper.ensure_current_project = lambda: True
        with patch.object(mapper, "execute_scenes", return_value=False):
            self.assertEqual(client.post("/api/control/execute").status_code, 409)
        with patch.object(mapper, "execute_scenes", side_effect=RuntimeError("Sin salida MIDI")):
            response = client.post("/api/control/execute")
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json["error"], "Sin salida MIDI")

    def test_web_execute_paused_uses_paused_start(self):
        from flask import Flask

        mapper = VideoMapper.__new__(VideoMapper)
        mapper.run_on_ui_thread = lambda callback: callback()
        mapper.ensure_current_project = lambda: True
        app = Flask(__name__)
        mapper.configure_web_routes(app)
        client = app.test_client()

        with patch.object(mapper, "execute_scenes", return_value=True) as execute_mock:
            response = client.post("/api/control/execute-paused")
            self.assertEqual(response.status_code, 200)
            execute_mock.assert_called_once_with(
                notify=False,
                start_playback=False
            )
        with patch.object(mapper, "execute_scenes", return_value=False):
            self.assertEqual(client.post("/api/control/execute-paused").status_code, 409)
        with patch.object(mapper, "execute_scenes", side_effect=RuntimeError("Sin salida MIDI")):
            response = client.post("/api/control/execute-paused")
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json["error"], "Sin salida MIDI")

    def test_piano_command_speed_accepts_up_to_two_point_fivex(self):
        session = PianoSession()
        session.midi_file = SimpleNamespace()
        session.engine = MidiEngine(3)
        mapper = VideoMapper.__new__(VideoMapper)
        mapper.piano_session = session
        mapper.execution_mode = True
        mapper.piano_dialog = None
        mapper.redraw = lambda: None
        mapper.piano_start_delay_seconds = lambda: 5.0
        mapper.piano_command("speed", 2.5)
        self.assertEqual(session.get_state()["speed"], 2.5)
        with self.assertRaisesRegex(ValueError, "La velocidad debe estar entre 0.25 y 2.5."):
            mapper.piano_command("speed", 3)

    def test_web_face_points_endpoint_commits_only_on_final_request(self):
        from flask import Flask

        mapper = VideoMapper.__new__(VideoMapper)
        mapper.web_lock = threading.RLock()
        face = Face(points=[[10, 10], [20, 10], [20, 20], [10, 20]])
        scene = Scene("Escena")
        scene.faces.append(face)
        mapper.scenes = [scene]
        mapper.current_scene = scene
        save_calls = []
        refresh_calls = []
        mapper.save_project = lambda notify=False: save_calls.append(notify) or True
        mapper.schedule_ui_refresh = lambda: refresh_calls.append(True)
        app = Flask(__name__)
        mapper.configure_web_routes(app)
        client = app.test_client()

        moving = client.post(
            "/api/scenes/0/faces/0/points",
            json={
                "points": [[11, 12], [21, 12], [21, 22], [11, 22]],
                "commit": False
            }
        )
        self.assertEqual(moving.status_code, 200)
        self.assertEqual(moving.get_json()["committed"], False)
        self.assertEqual(scene.faces[0].points[0], [11, 12])
        self.assertEqual(save_calls, [])
        self.assertEqual(refresh_calls, [])

        commit = client.post(
            "/api/scenes/0/faces/0/points",
            json={
                "points": [[13, 14], [23, 14], [23, 24], [13, 24]],
                "commit": True
            }
        )
        self.assertEqual(commit.status_code, 200)
        self.assertEqual(commit.get_json()["committed"], True)
        self.assertEqual(scene.faces[0].points[0], [13, 14])
        self.assertEqual(save_calls, [False])
        self.assertEqual(len(refresh_calls), 1)

        invalid_commit = client.post(
            "/api/scenes/0/faces/0/points",
            json={
                "points": [[13, 14], [23, 14], [23, 24], [13, 24]],
                "commit": "si"
            }
        )
        self.assertEqual(invalid_commit.status_code, 400)
        self.assertIn("error", invalid_commit.get_json())

    def test_web_scores_crud_and_use_flow(self):
        from flask import Flask

        with tempfile.TemporaryDirectory() as directory:
            mapper = VideoMapper.__new__(VideoMapper)
            mapper.piano_session = PianoSession(directory)
            mapper.execution_mode = True
            mapper.piano_dialog = None
            mapper.redraw = lambda: None
            mapper.run_on_ui_thread = lambda callback: callback()
            mapper.schedule_ui_refresh = lambda: None
            app = Flask(__name__)
            mapper.configure_web_routes(app)
            client = app.test_client()

            create = client.post("/api/scores", json={"name": "Web score"})
            self.assertEqual(create.status_code, 200)
            score = create.get_json()
            score["events"] = [{
                "id": score["id"] + "-1",
                "page": 0,
                "start_beat": 0.0,
                "duration_beats": 1.0,
                "note_type": "quarter",
                "staff": "treble",
                "pitch": 60,
                "velocity": 84
            }]
            update = client.put(f"/api/scores/{score['id']}", json=score)
            self.assertEqual(update.status_code, 200)
            use = client.post("/api/scores/use", json={"id": score["id"]})
            self.assertEqual(use.status_code, 200)
            self.assertEqual(use.get_json()["source_mode"], "score")
            play = client.post("/api/piano", json={"action": "play"})
            self.assertEqual(play.status_code, 200)
            self.assertTrue(play.get_json()["playing"])
            mapper.piano_session.stop()

    def test_web_score_editor_playback_steps_by_smallest_subdivision(self):
        from flask import Flask

        mapper = VideoMapper.__new__(VideoMapper)
        mapper.piano_session = PianoSession()
        mapper.execution_mode = False
        mapper.piano_dialog = None
        mapper.redraw = lambda: None
        mapper.run_on_ui_thread = lambda callback: callback()
        app = Flask(__name__)
        mapper.configure_web_routes(app)
        client = app.test_client()

        score = default_score("Editor Web")
        score["tempo"] = 120
        score["events"] = [
            {
                "id": score["id"] + "-rest",
                "page": 0,
                "start_beat": 0.0,
                "duration_beats": 0.25,
                "note_type": "sixteenth_rest",
                "staff": "treble",
                "pitch": None,
                "velocity": 84
            },
            {
                "id": score["id"] + "-note",
                "page": 0,
                "start_beat": 1.0,
                "duration_beats": 1.0,
                "note_type": "quarter",
                "staff": "treble",
                "pitch": 64,
                "velocity": 84
            }
        ]

        sync = client.post("/api/score-editor/playback", json={
            "action": "sync",
            "mode": "playback",
            "score": score
        })
        self.assertEqual(sync.status_code, 200)
        synced = sync.get_json()
        self.assertEqual(synced["mode"], "playback")
        self.assertAlmostEqual(synced["step_seconds"], 0.125, delta=0.001)

        step_forward = client.post("/api/score-editor/playback", json={
            "action": "step_forward"
        })
        self.assertEqual(step_forward.status_code, 200)
        self.assertAlmostEqual(step_forward.get_json()["position"], 0.125, delta=0.01)
        self.assertFalse(step_forward.get_json()["playing"])

        step_back = client.post("/api/score-editor/playback", json={
            "action": "step_back"
        })
        self.assertEqual(step_back.status_code, 200)
        self.assertAlmostEqual(step_back.get_json()["position"], 0.0, delta=0.001)

        closed = client.post("/api/score-editor/playback", json={"action": "close"})
        self.assertEqual(closed.status_code, 200)
        self.assertEqual(closed.get_json()["mode"], "edit")

    def test_web_piano_state_returns_json_when_internal_error_occurs(self):
        from flask import Flask

        mapper = VideoMapper.__new__(VideoMapper)
        mapper.piano_session = SimpleNamespace(
            get_state=lambda: (_ for _ in ()).throw(RuntimeError("Estado corrupto")),
            loaded=False
        )
        mapper.run_on_ui_thread = lambda callback: callback()
        app = Flask(__name__)
        mapper.configure_web_routes(app)
        client = app.test_client()

        response = client.get("/api/piano")
        self.assertEqual(response.status_code, 500)
        payload = response.get_json()
        self.assertIn("error", payload)
        self.assertIn("Estado corrupto", payload["error"])

    def test_web_midi_library_import_use_delete_flow(self):
        from flask import Flask

        with tempfile.TemporaryDirectory() as directory:
            mapper = VideoMapper.__new__(VideoMapper)
            mapper.web_lock = threading.RLock()
            mapper.current_project_dir = directory
            mapper.projects_root_dir = directory
            mapper.project_name = "ProyectoWeb"
            mapper.piano_session = PianoSession(directory)
            mapper.run_on_ui_thread = lambda callback: callback()
            mapper.schedule_ui_refresh = lambda: None
            mapper.get_web_state = lambda: {"piano": mapper.piano_session.get_state()}
            app = Flask(__name__)
            mapper.configure_web_routes(app)
            client = app.test_client()

            upload = client.post(
                "/api/midi",
                data={
                    "file": (io.BytesIO(_midi_fixture()), "web_song.mid"),
                    "name": "mi_cancion_principal.mid"
                },
                content_type="multipart/form-data"
            )
            self.assertEqual(upload.status_code, 200)
            self.assertEqual(upload.get_json()["piano"]["source_mode"], "midi")

            library = client.get("/api/midi")
            self.assertEqual(library.status_code, 200)
            items = library.get_json()["items"]
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["name"], "mi_cancion_principal.mid")
            path = items[0]["path"]

            renamed = client.post("/api/midi/rename", json={
                "path": path,
                "name": "mi_cancion_renombrada.mid"
            })
            self.assertEqual(renamed.status_code, 200)
            updated_library = client.get("/api/midi")
            self.assertEqual(updated_library.status_code, 200)
            updated_items = updated_library.get_json()["items"]
            self.assertEqual(len(updated_items), 1)
            self.assertEqual(updated_items[0]["name"], "mi_cancion_renombrada.mid")
            path = updated_items[0]["path"]

            use = client.post("/api/midi/use", json={"path": path})
            self.assertEqual(use.status_code, 200)
            self.assertEqual(use.get_json()["piano"]["source_mode"], "midi")

            delete = client.delete("/api/midi/" + urllib.parse.quote(path, safe=""))
            self.assertEqual(delete.status_code, 200)
            self.assertEqual(client.get("/api/midi").get_json()["items"], [])

    def test_web_can_create_score_from_midi_and_activate_it(self):
        from flask import Flask

        with tempfile.TemporaryDirectory() as directory:
            mapper = VideoMapper.__new__(VideoMapper)
            mapper.web_lock = threading.RLock()
            mapper.current_project_dir = directory
            mapper.projects_root_dir = directory
            mapper.project_name = "ProyectoWeb"
            mapper.piano_session = PianoSession(directory)
            mapper.run_on_ui_thread = lambda callback: callback()
            mapper.schedule_ui_refresh = lambda: None
            mapper.get_web_state = lambda: {"piano": mapper.piano_session.get_state()}
            app = Flask(__name__)
            mapper.configure_web_routes(app)
            client = app.test_client()

            upload = client.post(
                "/api/midi",
                data={"file": (io.BytesIO(_midi_fixture()), "web_song.mid")},
                content_type="multipart/form-data"
            )
            self.assertEqual(upload.status_code, 200)
            midi_path = client.get("/api/midi").get_json()["items"][0]["path"]
            mapper.piano_session.set_tracks([1])

            create = client.post(
                "/api/scores/import-midi",
                json={"path": midi_path, "name": "Mi partitura web"}
            )
            self.assertEqual(create.status_code, 200)
            payload = create.get_json()
            self.assertIn("score", payload)
            self.assertEqual(payload["score"]["name"], "Mi partitura web")
            self.assertGreater(len(payload["score"]["events"]), 0)
            self.assertEqual(payload["piano"]["source_mode"], "score")
            self.assertEqual(payload["piano"]["active_score_id"], payload["score"]["id"])

    def test_web_can_create_score_from_musicxml_and_activate_it(self):
        from flask import Flask

        with tempfile.TemporaryDirectory() as directory:
            mapper = VideoMapper.__new__(VideoMapper)
            mapper.web_lock = threading.RLock()
            mapper.current_project_dir = directory
            mapper.projects_root_dir = directory
            mapper.project_name = "ProyectoWeb"
            mapper.piano_session = PianoSession(directory)
            mapper.run_on_ui_thread = lambda callback: callback()
            mapper.schedule_ui_refresh = lambda: None
            mapper.get_web_state = lambda: {"piano": mapper.piano_session.get_state()}
            app = Flask(__name__)
            mapper.configure_web_routes(app)
            client = app.test_client()

            create = client.post(
                "/api/scores/import-musicxml",
                data={
                    "file": (io.BytesIO(_musicxml_fixture_with_repeat_and_ties()), "web_fixture.musicxml"),
                    "name": "Partitura XML Web"
                },
                content_type="multipart/form-data"
            )
            self.assertEqual(create.status_code, 200)
            payload = create.get_json()
            self.assertIn("score", payload)
            self.assertEqual(payload["score"]["name"], "Partitura XML Web")
            self.assertGreater(len(payload["score"]["events"]), 0)
            self.assertEqual(payload["piano"]["source_mode"], "score")
            self.assertEqual(payload["piano"]["active_score_id"], payload["score"]["id"])

    def test_web_piano_settings_and_surface_routes(self):
        from flask import Flask

        with tempfile.TemporaryDirectory() as directory:
            mapper = VideoMapper.__new__(VideoMapper)
            mapper.web_lock = threading.RLock()
            mapper.current_project_dir = directory
            mapper.projects_root_dir = directory
            mapper.project_name = "ProyectoWeb"
            mapper.piano_session = PianoSession(directory)
            mapper.run_on_ui_thread = lambda callback: callback()
            mapper.schedule_ui_refresh = lambda: None
            mapper.redraw = lambda: None
            mapper.player_windows = {}
            mapper.execution_mode = False
            mapper.show_edit_outputs = lambda: None
            mapper.save_project = lambda notify=False: True
            mapper.selected_face = None
            mapper.available_screens = []
            mapper.canvas_width = 1280
            mapper.canvas_height = 720
            mapper.get_web_state = lambda: {"piano": mapper.piano_session.get_state()}

            scene_a = Scene("Escena A")
            scene_b = Scene("Escena B")
            scene_a.faces.extend([Face(), Face()])
            scene_b.faces.append(Face())
            mapper.scenes = [scene_a, scene_b]
            mapper.current_scene = scene_a

            app = Flask(__name__)
            mapper.configure_web_routes(app)
            client = app.test_client()

            settings_response = client.get("/api/piano/settings")
            self.assertEqual(settings_response.status_code, 200)
            settings_payload = settings_response.get_json()
            self.assertIn("settings", settings_payload)
            self.assertEqual(len(settings_payload["scenes"]), 2)
            self.assertIn("audio_selected_probably_silent", settings_payload)

            update = client.put("/api/piano/settings", json={
                "settings": {
                    "sound_enabled": False,
                    "metronome_enabled": True,
                    "metronome_tempo_mode": "manual",
                    "metronome_bpm": 138,
                    "audio_muted": True,
                    "audio_volume_percent": 45,
                    "audio_output_name": "Mi salida",
                    "left_color": "#123456",
                    "right_color": "#654321",
                    "left_black_upcoming_color": "#112233",
                    "left_black_active_color": "#223344",
                    "right_black_upcoming_color": "#334455",
                    "right_black_active_color": "#445566",
                    "show_note_names": False,
                    "show_midi_numbers": True,
                    "keyboard_progressive_upcoming_fill": False,
                    "white_key_width_offset_percent": 12.5,
                    "black_key_width_offset_percent": -10.0,
                    "key_widths": {"60": 1.25, "61": 0.75},
                    "note_notation": "DO",
                    "keyboard_min_pitch": 48,
                    "keyboard_max_pitch": 84,
                    "left_max_pitch": 60,
                    "keyboard_semitone_offset": 2,
                    "anticipation_seconds": 4.5,
                    "anticipation_scale": 1.2,
                    "keyboard_entry_zone_eighths": 5,
                    "keyboard_upcoming_segment_gap_pixels": 3,
                    "note_spacing": 1.3,
                    "indicator_size": 0.7,
                    "score_note_duration_line_enabled": True,
                    "anticipation_orientation": "horizontal"
                }
            })
            self.assertEqual(update.status_code, 200)
            self.assertEqual(mapper.piano_session.settings.left_color, "#123456")
            self.assertEqual(mapper.piano_session.settings.right_color, "#654321")
            self.assertEqual(mapper.piano_session.settings.left_black_upcoming_color, "#112233")
            self.assertEqual(mapper.piano_session.settings.left_black_active_color, "#223344")
            self.assertEqual(mapper.piano_session.settings.right_black_upcoming_color, "#334455")
            self.assertEqual(mapper.piano_session.settings.right_black_active_color, "#445566")
            self.assertFalse(mapper.piano_session.settings.sound_enabled)
            self.assertTrue(mapper.piano_session.settings.metronome_enabled)
            self.assertEqual(mapper.piano_session.settings.metronome_tempo_mode, "manual")
            self.assertEqual(mapper.piano_session.settings.metronome_bpm, 138)
            self.assertTrue(mapper.piano_session.settings.audio_muted)
            self.assertEqual(mapper.piano_session.settings.audio_volume_percent, 45.0)
            self.assertEqual(mapper.piano_session.settings.audio_output_name, "Mi salida")
            self.assertFalse(mapper.piano_session.settings.show_note_names)
            self.assertTrue(mapper.piano_session.settings.show_midi_numbers)
            self.assertFalse(mapper.piano_session.settings.keyboard_progressive_upcoming_fill)
            self.assertEqual(mapper.piano_session.settings.white_key_width_offset_percent, 12.5)
            self.assertEqual(mapper.piano_session.settings.black_key_width_offset_percent, -10.0)
            self.assertEqual(mapper.piano_session.settings.key_widths.get("60"), 1.25)
            self.assertEqual(mapper.piano_session.settings.key_widths.get("61"), 0.75)
            self.assertEqual(mapper.piano_session.settings.note_notation, "DO")
            self.assertEqual(mapper.piano_session.settings.keyboard_min_pitch, 48)
            self.assertEqual(mapper.piano_session.settings.keyboard_max_pitch, 84)
            self.assertEqual(mapper.piano_session.settings.left_max_pitch, 60)
            self.assertEqual(mapper.piano_session.settings.keyboard_semitone_offset, 2)
            self.assertEqual(mapper.piano_session.settings.keyboard_upcoming_segment_gap_pixels, 3)
            self.assertTrue(mapper.piano_session.settings.score_note_duration_line_enabled)
            self.assertEqual(mapper.piano_session.settings.anticipation_orientation, "horizontal")

            bad_update = client.put("/api/piano/settings", json={
                "settings": {
                    "left_color": "invalid"
                }
            })
            self.assertEqual(bad_update.status_code, 400)
            self.assertIn("audio_outputs", settings_payload)
            self.assertIn("audio_selected_available", settings_payload)

            assign = client.post("/api/piano/surfaces/assign", json={
                "role": "piano_keyboard",
                "scene_index": 0,
                "face_index": 1
            })
            self.assertEqual(assign.status_code, 200)
            self.assertEqual(scene_a.faces[1].content_source, "piano_keyboard")

            create = client.post("/api/piano/surfaces/create", json={
                "role": "piano_anticipation",
                "scene_index": 1
            })
            self.assertEqual(create.status_code, 200)
            self.assertTrue(any(
                face.content_source == "piano_anticipation"
                for face in scene_b.faces
            ))

            clear = client.post("/api/piano/surfaces/assign", json={
                "role": "piano_keyboard",
                "scene_index": 0,
                "face_index": None
            })
            self.assertEqual(clear.status_code, 200)
            self.assertFalse(any(
                face.content_source == "piano_keyboard"
                for scene in mapper.scenes
                for face in scene.faces
            ))

    def test_web_project_delete_blocks_active_and_removes_non_active(self):
        from flask import Flask

        with tempfile.TemporaryDirectory() as directory:
            active = os.path.join(directory, "Activo")
            other = os.path.join(directory, "Borrar")
            os.makedirs(active, exist_ok=True)
            os.makedirs(other, exist_ok=True)

            mapper = VideoMapper.__new__(VideoMapper)
            mapper.web_lock = threading.RLock()
            mapper.projects_root_dir = directory
            mapper.current_project_dir = active
            mapper.project_name = "Activo"
            mapper.run_on_ui_thread = lambda callback: callback()
            mapper.get_web_state = lambda: {"ok": True}

            app = Flask(__name__)
            mapper.configure_web_routes(app)
            client = app.test_client()

            blocked = client.delete("/api/projects/Activo")
            self.assertEqual(blocked.status_code, 409)

            removed = client.delete("/api/projects/Borrar")
            self.assertEqual(removed.status_code, 200)
            self.assertFalse(os.path.isdir(other))

    def test_web_ping_and_discovery_endpoints_return_expected_shape(self):
        from flask import Flask

        mapper = VideoMapper.__new__(VideoMapper)
        mapper.web_host_ip = "192.168.1.40"
        mapper.web_port = 5000
        mapper.discover_web_devices = lambda timeout_seconds=0.15: [{
            "ip": "192.168.1.40",
            "host": "mi-host",
            "port": 5000
        }]

        app = Flask(__name__)
        mapper.configure_web_routes(app)
        client = app.test_client()

        ping = client.get("/api/ping")
        self.assertEqual(ping.status_code, 200)
        ping_data = ping.get_json()
        self.assertEqual(ping_data["service"], "piano_mapping_game")
        self.assertEqual(ping_data["ip"], "192.168.1.40")
        self.assertEqual(ping_data["port"], 5000)

        discovery = client.get("/api/devices/discover?timeout=0.2")
        self.assertEqual(discovery.status_code, 200)
        discovery_data = discovery.get_json()
        self.assertEqual(discovery_data["service"], "piano_mapping_game")
        self.assertEqual(len(discovery_data["devices"]), 1)
        self.assertEqual(discovery_data["devices"][0]["host"], "mi-host")

        invalid_timeout = client.get("/api/devices/discover?timeout=5")
        self.assertEqual(invalid_timeout.status_code, 400)

    def test_web_execution_stream_keeps_rendering_midi_frames(self):
        mapper = VideoMapper.__new__(VideoMapper)
        mapper.execution_mode = True
        mapper.piano_session = SimpleNamespace(loaded=True)
        mapper.web_lock = threading.RLock()
        mapper.current_scene = Scene()
        mapper.get_scene_space = lambda _scene: (40, 20)
        frames = iter((20, 180))
        modes = []

        def render(width, height, scene, playback):
            modes.append(playback)
            return np.full((height, width, 3), next(frames), dtype=np.uint8)

        mapper.render_scene = render
        stream = mapper.web_stream_frames()

        def sleep(seconds):
            self.assertNotEqual(seconds, 0.1, "El stream quedó detenido durante ejecución.")

        with patch("main.time.sleep", side_effect=sleep):
            first, second = next(stream), next(stream)
        stream.close()
        self.assertNotEqual(first, second)
        self.assertEqual(modes, [True, True])

    def test_sound_enable_is_persisted_and_device_failures_are_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            session = PianoSession(directory)
            session.midi_file = SimpleNamespace()
            mapper = VideoMapper.__new__(VideoMapper)
            mapper.piano_session = session
            mapper.redraw = lambda: None
            with patch.object(session.audio, "start"), patch.object(session.audio, "stop"):
                mapper.piano_command("sound", True)
                self.assertTrue(PianoSession(directory).settings.sound_enabled)
                mapper.piano_command("metronome_enabled", True)
                self.assertTrue(PianoSession(directory).settings.metronome_enabled)
                mapper.piano_command("metronome_bpm", 176)
                self.assertEqual(
                    PianoSession(directory).settings.metronome_bpm,
                    176
                )
                mapper.piano_command("metronome_sync")
                self.assertEqual(
                    PianoSession(directory).settings.metronome_tempo_mode,
                    "sync"
                )
                self.assertEqual(PianoSession(directory).settings.metronome_bpm, 120)
                mapper.piano_command("sound", False)
                self.assertFalse(PianoSession(directory).settings.sound_enabled)
            with patch.object(session.audio, "start", side_effect=RuntimeError("Sin dispositivo")):
                with self.assertRaisesRegex(RuntimeError, "Sin dispositivo"):
                    session.set_sound(True)
            self.assertFalse(session.settings.sound_enabled)

    def test_keyboard_renders_a_black_key_when_range_contains_only_that_key(self):
        from piano.midi_manager import MidiNote

        settings = PianoSettings({
            "keyboard_min_pitch": 61,
            "keyboard_max_pitch": 61,
            "active_color": "#00ff00",
            "show_note_names": False
        })
        frame = render_keyboard(
            100, 40, [MidiNote(61, 0.0, 6.0, 80, 0, 0)], 0.5, settings
        )
        self.assertEqual(tuple(frame[10, 50]), (0, 255, 0))
        self.assertEqual(tuple(frame[35, 50]), (0, 0, 0))

    def test_anticipation_frame_places_active_note_at_execution_line(self):
        from piano.anticipation_renderer import render_anticipation
        from piano.midi_manager import MidiNote

        settings = PianoSettings({
            "keyboard_min_pitch": 60,
            "keyboard_max_pitch": 60,
            "active_color": "#00ff00",
            "show_midi_numbers": False
        })
        frame = render_anticipation(
            160,
            100,
            [MidiNote(60, 0.0, 1.0, 80, 0, 0)],
            0.5,
            settings,
            {60: "left"}
        )
        self.assertEqual(frame.shape, (100, 160, 3))
        self.assertEqual(tuple(frame[82, 80]), (0, 255, 0))

    def test_individual_key_ratio_changes_keyboard_layout(self):
        baseline = PianoSettings({"show_note_names": False})
        widened_white = PianoSettings({
            "show_note_names": False,
            "key_widths": {"60": 2.0}
        })
        widened_black = PianoSettings({
            "show_note_names": False,
            "key_widths": {"61": 2.0}
        })
        default_frame = render_keyboard(880, 120, (), 0, baseline)
        white_frame = render_keyboard(880, 120, (), 0, widened_white)
        black_frame = render_keyboard(880, 120, (), 0, widened_black)
        self.assertFalse(np.array_equal(default_frame, white_frame))
        self.assertFalse(np.array_equal(default_frame, black_frame))


if __name__ == "__main__":
    unittest.main()
