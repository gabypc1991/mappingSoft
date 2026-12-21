import ctypes
import inspect
import sys
import threading


def is_probably_loopback_output(name):
    label = str(name or "").strip().lower()
    if not label:
        return False
    tokens = (
        "midi through",
        "through port",
        "loopback"
    )
    return any(token in label for token in tokens)


class WindowsMidiOutput:
    def __init__(self, output_name=""):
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


class LinuxMidiOutput:
    def __init__(self, output_name=""):
        if not sys.platform.startswith("linux"):
            raise RuntimeError("La salida MIDI Linux solo está disponible en Linux.")
        try:
            import mido
        except ImportError as error:
            raise RuntimeError(
                "Instalá mido y python-rtmidi para habilitar sonido MIDI en Linux."
            ) from error

        self.mido = mido
        self.port = None

        output_names = list(mido.get_output_names())
        if not output_names:
            raise RuntimeError("No hay salidas MIDI disponibles en Linux.")

        selected_name = str(output_name or "").strip()
        usable_names = [
            name for name in output_names
            if not is_probably_loopback_output(name)
        ]
        if selected_name:
            if selected_name not in output_names:
                available = ", ".join(output_names)
                raise RuntimeError(
                    "La salida MIDI seleccionada no está disponible en Linux: "
                    f"{selected_name}. Disponibles: {available}"
                )
            target_name = selected_name
        else:
            if not usable_names:
                available = ", ".join(output_names)
                raise RuntimeError(
                    "Solo se detectó una salida MIDI de reenvío (por ejemplo 'Midi Through'). "
                    "No hay sintetizador MIDI de audio disponible. "
                    "Configurá una salida real (Fluidsynth, TiMidity o puerto MIDI hardware). "
                    f"Salidas detectadas: {available}"
                )
            target_name = usable_names[0]

        try:
            self.port = mido.open_output(target_name, autoreset=False)
            self.output_name = target_name
        except (OSError, RuntimeError, ValueError) as error:
            raise RuntimeError(f"No se pudo abrir la salida MIDI Linux: {error}") from error

        try:
            for channel in range(16):
                if channel != 9:
                    self.port.send(
                        self.mido.Message("program_change", channel=channel, program=0)
                    )
        except (OSError, RuntimeError, ValueError) as error:
            self.close()
            raise RuntimeError(f"No se pudo inicializar la salida MIDI Linux: {error}") from error

    def send(self, channel, pitch, velocity):
        message_type = "note_on" if int(velocity) > 0 else "note_off"
        self.port.send(
            self.mido.Message(
                message_type,
                channel=int(channel),
                note=int(pitch),
                velocity=int(velocity)
            )
        )

    def reset(self):
        for channel in range(16):
            self.port.send(
                self.mido.Message(
                    "control_change",
                    channel=channel,
                    control=123,
                    value=0
                )
            )
            self.port.send(
                self.mido.Message(
                    "control_change",
                    channel=channel,
                    control=120,
                    value=0
                )
            )

    def close(self):
        if self.port is None:
            return
        try:
            self.reset()
        finally:
            self.port.close()
            self.port = None


class UnsupportedMidiOutput:
    def __init__(self, output_name=""):
        raise RuntimeError("El sonido MIDI no está disponible en este sistema operativo.")


def default_output_factory():
    if sys.platform == "win32":
        return WindowsMidiOutput
    if sys.platform.startswith("linux"):
        return LinuxMidiOutput
    return UnsupportedMidiOutput


def available_output_names():
    if sys.platform == "win32":
        return ["Predeterminada del sistema (WinMM)"]
    if sys.platform.startswith("linux"):
        try:
            import mido
        except ImportError:
            return []
        return list(mido.get_output_names())
    return []


class MidiAudio:
    def __init__(self, snapshot, output_factory=None):
        self.snapshot = snapshot
        self.output_factory = output_factory or default_output_factory()
        self.output = None
        self.thread = None
        self.error = ""
        self.stop_event = threading.Event()
        self.reset_event = threading.Event()
        self.current_output_name = ""

    def _output_factory_supports_name(self):
        try:
            signature = inspect.signature(self.output_factory)
        except (TypeError, ValueError):
            return False
        for parameter in signature.parameters.values():
            if parameter.kind == inspect.Parameter.VAR_KEYWORD:
                return True
        return "output_name" in signature.parameters

    def _create_output(self, output_name):
        if self._output_factory_supports_name():
            return self.output_factory(output_name=output_name)
        return self.output_factory()

    def start(self, output_name=""):
        selected_name = str(output_name or "").strip()
        if (
            self.thread is not None
            and self.thread.is_alive()
            and selected_name == self.current_output_name
        ):
            return
        if self.thread is not None and self.thread.is_alive():
            self.stop()
        self.error = ""
        self.current_output_name = selected_name
        self.output = self._create_output(selected_name)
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
        self.current_output_name = ""
