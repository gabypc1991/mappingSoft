import json
import os
import struct
import tempfile
import time
import unittest
import threading
from unittest.mock import patch
from types import SimpleNamespace

import numpy as np
import main

from piano.midi_engine import MidiEngine
from piano.midi_manager import MidiFormatError, load_midi_file
from piano.midi_manager import MidiNote
from piano.midi_audio import MidiAudio
from piano.piano_module import PianoSession
from piano.piano_renderer import render_keyboard
from piano.piano_settings import PianoSettings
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


class PianoSettingsAndSessionTests(unittest.TestCase):
    def test_settings_clamp_invalid_values_and_normalize_manual_hands(self):
        settings = PianoSettings({
            "keyboard_min_pitch": 120,
            "keyboard_max_pitch": 12,
            "left_max_pitch": 127,
            "anticipation_seconds": 100,
            "keyboard_entry_zone_eighths": 99,
            "manual_hands": {"60": "left", "128": "right", "bad": "left"},
            "key_widths": {"60": 5, "61": 0.5, "bad": 1},
            "left_color": "invalid"
        })
        self.assertEqual(settings.keyboard_max_pitch, 120)
        self.assertEqual(settings.left_max_pitch, 120)
        self.assertEqual(settings.anticipation_seconds, 30)
        self.assertEqual(settings.keyboard_entry_zone_eighths, 7)
        self.assertEqual(settings.manual_hands, {"60": "left"})
        self.assertEqual(settings.key_widths, {"61": 0.5})
        self.assertEqual(settings.left_color, "#ff9f43")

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
            session.delete_project_midi(midi_files[0])
            remaining = session.list_project_midis()
            self.assertNotIn(midi_files[0], remaining)
            self.assertEqual(len(remaining), 1)
            session.use_project_midi(remaining[0])
            self.assertTrue(session.loaded)

    def test_selected_score_is_playable_and_persisted_without_midi(self):
        with tempfile.TemporaryDirectory() as directory:
            session = PianoSession(directory)
            created = session.create_score("Ejercicio 1")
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
            self.assertEqual(restored.get_state()["source_mode"], "score")
            self.assertEqual(restored.get_state()["source_name"], "Ejercicio 1")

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
        ):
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
        ):
            VideoMapper.bootstrap_startup_web_server(mapper)
        self.assertEqual(server_calls, [False])
        self.assertEqual(after_calls, [(0, mapper.enter_web_control)])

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
            100, 40, [MidiNote(60, 0.0, 1.0, 80, 0, 0)], 0.5, settings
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
        self.assertEqual(tuple(highlighted[20, 60]), (0, 255, 0))
        settings.update(keyboard_entry_zone_eighths=6)
        hidden = render_keyboard(
            120, 40, [MidiNote(60, 1.1, 1.3, 80, 0, 0)], 0.0, settings, show_keys=False
        )
        self.assertFalse(np.any(hidden))
        highlighted = render_keyboard(
            120, 40, [MidiNote(60, 0.9, 1.3, 80, 0, 0)], 0.0, settings, show_keys=False
        )
        self.assertEqual(tuple(highlighted[20, 60]), (0, 255, 0))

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
        self.assertNotIn("active_color", legacy.to_dict())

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
            mapper.piano_command("restart")
            self.assertTrue(session.get_state()["playing"])
            self.assertLess(session.get_state()["position"], 0.1)
            session.stop()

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
            {"action": "speed", "value": float("nan")}
        ):
            response = client.post("/api/piano", json=payload)
            self.assertEqual(response.status_code, 400, payload)
            self.assertIn("error", response.json)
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
            100, 40, [MidiNote(61, 0.0, 1.0, 80, 0, 0)], 0.5, settings
        )
        self.assertEqual(tuple(frame[10, 50]), (0, 255, 0))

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
