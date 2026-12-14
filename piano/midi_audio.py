import ctypes
import sys
import threading


class WindowsMidiOutput:
    def __init__(self):
        if sys.platform != "win32":
            raise RuntimeError("El sonido MIDI nativo solo está disponible en Windows.")
        self.library = ctypes.WinDLL("winmm")
        self.handle = ctypes.c_void_p()
        self.library.midiOutOpen.argtypes = [
            ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint,
            ctypes.c_size_t, ctypes.c_size_t, ctypes.c_uint
        ]
        self.library.midiOutShortMsg.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        self.library.midiOutReset.argtypes = [ctypes.c_void_p]
        self.library.midiOutClose.argtypes = [ctypes.c_void_p]
        self.library.midiOutGetErrorTextW.argtypes = [
            ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint
        ]
        self._check(self.library.midiOutOpen(
            ctypes.byref(self.handle), 0xFFFFFFFF, 0, 0, 0
        ))
        try:
            for channel in range(16):
                if channel != 9:
                    self._check(self.library.midiOutShortMsg(self.handle, 0xC0 | channel))
        except RuntimeError:
            self.close()
            raise

    def _check(self, result):
        if result:
            message = ctypes.create_unicode_buffer(256)
            self.library.midiOutGetErrorTextW(result, message, len(message))
            raise RuntimeError(f"Salida MIDI: {message.value or result}")

    def send(self, channel, pitch, velocity):
        status = (0x90 if velocity else 0x80) | channel
        self._check(self.library.midiOutShortMsg(
            self.handle, status | (pitch << 8) | (velocity << 16)
        ))

    def reset(self):
        self._check(self.library.midiOutReset(self.handle))

    def close(self):
        if self.handle.value:
            try:
                self.reset()
            finally:
                self._check(self.library.midiOutClose(self.handle))
                self.handle = ctypes.c_void_p()


class MidiAudio:
    def __init__(self, snapshot, output_factory=WindowsMidiOutput):
        self.snapshot = snapshot
        self.output_factory = output_factory
        self.output = None
        self.thread = None
        self.error = ""
        self.stop_event = threading.Event()
        self.reset_event = threading.Event()

    def start(self):
        if self.thread is not None and self.thread.is_alive():
            return
        self.error = ""
        self.output = self.output_factory()
        self.stop_event.clear()
        self.reset_event.clear()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def request_reset(self):
        self.reset_event.set()

    def _run(self):
        sounding = {}
        try:
            while not self.stop_event.is_set():
                if self.reset_event.is_set():
                    self.reset_event.clear()
                    self.output.reset()
                    sounding.clear()
                notes = self.snapshot()
                if notes is not None:
                    desired = {}
                    for note in notes:
                        key = (note.channel, note.pitch)
                        velocity, identities = desired.get(key, (0, frozenset()))
                        desired[key] = (
                            max(velocity, note.velocity),
                            identities | {(note.start, note.end, note.track)}
                        )
                    for channel, pitch in sounding.keys() - desired.keys():
                        self.output.send(channel, pitch, 0)
                    for (channel, pitch), voice in desired.items():
                        previous = sounding.get((channel, pitch))
                        if previous != voice:
                            if previous is not None:
                                self.output.send(channel, pitch, 0)
                            velocity, _ = voice
                            self.output.send(channel, pitch, velocity)
                    sounding = desired
                self.stop_event.wait(0.01)
        except (OSError, RuntimeError) as error:
            self.error = str(error)
            print(f"Error sonido MIDI: {error}")
        finally:
            try:
                self.output.close()
            except (OSError, RuntimeError) as error:
                self.error = str(error)
                print(f"Error cerrando sonido MIDI: {error}")

    def stop(self):
        self.stop_event.set()
        if self.thread is not None:
            self.thread.join()
            self.thread = None
        self.output = None
