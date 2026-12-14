import threading
import time


class MidiEngine:
    def __init__(self, duration=0.0):
        self.duration = max(0.0, float(duration))
        self._lock = threading.RLock()
        self._playing = False
        self._started_at = None
        self._offset = 0.0
        self._speed = 1.0

    @property
    def playing(self):
        with self._lock:
            return self._playing

    @property
    def speed(self):
        with self._lock:
            return self._speed

    def current_time(self):
        with self._lock:
            if not self._playing or self._started_at is None:
                return self._offset
            elapsed = (time.perf_counter() - self._started_at) * self._speed
            position = min(self.duration, self._offset + elapsed)
            if position >= self.duration:
                self._offset = self.duration
                self._playing = False
                self._started_at = None
            return position

    def play(self):
        with self._lock:
            if self.duration <= 0:
                return
            if self._offset >= self.duration:
                self._offset = 0.0
            if not self._playing:
                self._started_at = time.perf_counter()
                self._playing = True

    def pause(self):
        with self._lock:
            if self._playing and self._started_at is not None:
                self._offset = min(
                    self.duration,
                    self._offset
                    + (time.perf_counter() - self._started_at) * self._speed
                )
            self._playing = False
            self._started_at = None

    def stop(self):
        with self._lock:
            self._playing = False
            self._started_at = None
            self._offset = 0.0

    def seek(self, position):
        with self._lock:
            was_playing = self._playing
            self._offset = max(0.0, min(self.duration, float(position)))
            self._started_at = time.perf_counter() if was_playing else None
            if self._offset >= self.duration:
                self._playing = False
                self._started_at = None

    def set_speed(self, speed):
        value = max(0.25, min(2.0, float(speed)))
        with self._lock:
            was_playing = self._playing
            if was_playing and self._started_at is not None:
                self._offset = min(
                    self.duration,
                    self._offset
                    + (time.perf_counter() - self._started_at) * self._speed
                )
                self._started_at = time.perf_counter()
            self._speed = value
            if self._offset >= self.duration:
                self._playing = False
                self._started_at = None
