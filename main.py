import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.request
import ipaddress
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
from PIL import Image, ImageSequence, ImageTk

from interactive_game import GameConfig, GameEngine, VisionBackend
from piano import PianoSession

IMAGE_EXTENSIONS = (
    ".png",
    ".jpg",
    ".jpeg",
    ".bmp",
    ".webp"
)

ANIMATED_IMAGE_EXTENSIONS = (
    ".gif",
)

AUTO_START_WEB_SERVER_ON_STARTUP = True
AUTO_TAKE_WEB_CONTROL_ON_STARTUP = False
FACE_EDGE_HIT_TOLERANCE_PX = 14
FACE_RESIZE_MIN_SIZE = 24


def configure_windows_dpi_awareness():

    if not sys.platform.startswith("win"):
        return

    try:

        import ctypes

        try:

            # Per-monitor DPI aware for accurate geometry on multi-screen setups.
            ctypes.windll.shcore.SetProcessDpiAwareness(2)

        except Exception:

            ctypes.windll.user32.SetProcessDPIAware()

    except Exception:

        pass


class Face:

    def __init__(
        self,
        points=None,
        filename="",
        flip_x=False,
        flip_y=False,
        rotation_degrees=0,
        shape="rectangle",
        depth_point=None,
        content_source=None
    ):

        self.points = points or [
            [300, 200],
            [600, 200],
            [600, 500],
            [300, 500]
        ]

        self.filename = filename

        self.flip_x = flip_x
        self.flip_y = flip_y
        self.rotation_degrees = rotation_degrees % 360
        self.shape = "circle" if shape == "circle" else "rectangle"
        self.depth_point = depth_point
        self.content_source = (
            content_source
            if content_source in ("piano_keyboard", "piano_anticipation")
            else None
        )

        self.image = None

        self.gif_frames = []
        self.gif_durations = []
        self.gif_duration_ms = 0
        self.is_animated = False

        self.playback_started_at = None

        self.photo = None

        self.cached_warp_key = None
        self.cached_warped = None
        self.cached_mask = None
        self.cached_roi = None

        self.load_file()

    # ---------------------------------------------------------
    # ARCHIVO
    # ---------------------------------------------------------

    def load_file(self):

        self.close_media()

        self.image = None
        self.gif_frames = []
        self.gif_durations = []
        self.gif_duration_ms = 0
        self.is_animated = False

        self.cached_warp_key = None
        self.cached_warped = None
        self.cached_mask = None
        self.cached_roi = None

        if not self.filename:
            return

        extension = os.path.splitext(
            self.filename
        )[1].lower()

        if extension in ANIMATED_IMAGE_EXTENSIONS:

            self.is_animated = True

            try:

                with Image.open(self.filename) as image:

                    for gif_frame in ImageSequence.Iterator(image):

                        rgba_frame = gif_frame.convert("RGBA")
                        background = Image.new(
                            "RGBA",
                            rgba_frame.size,
                            (0, 0, 0, 255)
                        )
                        background.alpha_composite(rgba_frame)
                        frame = cv2.cvtColor(
                            np.array(background),
                            cv2.COLOR_RGBA2BGR
                        )
                        duration = max(
                            int(gif_frame.info.get("duration", 100)),
                            20
                        )
                        self.gif_frames.append(frame)
                        self.gif_durations.append(duration)

                if self.gif_frames:

                    self.image = self.gif_frames[0]
                    self.gif_duration_ms = sum(self.gif_durations)

            except Exception as e:

                print(
                    "Error cargando GIF:",
                    e
                )

        elif extension in IMAGE_EXTENSIONS:

            try:

                image = cv2.imread(
                    self.filename
                )

                if image is not None:
                    self.image = image

            except Exception as e:

                print(
                    "Error cargando imagen:",
                    e
                )

    # ---------------------------------------------------------
    # GIF ANIMADO
    # ---------------------------------------------------------

    def start_animation(self):

        if self.is_animated:

            self.playback_started_at = time.perf_counter()

    def stop_animation(self):

        self.playback_started_at = None

    def get_current_frame(
        self,
        playback=False
    ):

        if self.is_animated:

            if not playback or not self.gif_frames:
                return self.image

            if self.playback_started_at is None:
                self.playback_started_at = time.perf_counter()

            elapsed_ms = int(
                (time.perf_counter() - self.playback_started_at) * 1000
            ) % self.gif_duration_ms
            current_ms = 0

            for frame, duration in zip(
                self.gif_frames,
                self.gif_durations
            ):

                current_ms += duration

                if elapsed_ms < current_ms:
                    return frame

            return self.gif_frames[-1]

        return self.image

    def close_media(self):

        self.playback_started_at = None
        self.gif_frames = []
        self.gif_durations = []
        self.gif_duration_ms = 0
        self.is_animated = False

        self.cached_warp_key = None
        self.cached_warped = None
        self.cached_mask = None
        self.cached_roi = None


class Scene:

    def __init__(
        self,
        name="Escena 1",
        screen_index=0,
        space_width=None,
        space_height=None,
        orientation="horizontal"
    ):

        self.name = name
        self.screen_index = screen_index
        self.space_width = space_width
        self.space_height = space_height
        self.orientation = orientation
        self.faces = []
        self.game_config = None
        self.game_calibration = {}


class VideoMapper:

    def __init__(self, root):

        self.root = root

        self.root.title(
            "GIF Mapper"
        )

        self.root.geometry(
            "1280x720"
        )

        self.root.configure(
            bg="black"
        )

        self.maximize_main_window()

        self.project_file = None
        self.current_project_dir = None
        self.current_assets_dir = None

        self.project_name = "Proyecto"

        self.scenes = []

        self.current_scene = None

        self.selected_face = None
        self.selected_game_scene = None

        self.selected_corner = None
        self.selected_edge = None
        self.selected_game_corner = None

        self.dragging = False
        self.dragging_depth = False
        self.dragging_face_move = False
        self.dragging_face_resize = False
        self.face_last_drag_scene_point = None
        self.face_resize_start_points = None
        self.dragging_game = False
        self.dragging_game_move = False
        self.game_last_drag_scene_point = None

        self.canvas_width = 1280
        self.canvas_height = 720

        self.editor_running = True

        self.available_screens = (
            self.get_available_screens()
        )

        self.player_windows = {}

        self.player_running = False
        self.piano_session = PianoSession()
        self.piano_dialog = None
        self.piano_config_available = True
        self.piano_transport_window = None
        self.piano_preview_after = None
        self.piano_delay_after_stop = False
        self.piano_repeat_enabled = False
        self.score_editor_session = PianoSession()
        self.score_editor_playback_mode = "edit"
        self.score_editor_visual_until = 0.0
        self.score_editor_force_visual = False
        self.score_editor_step_pause_after = None

        self.execution_mode = False

        self.web_lock = threading.RLock()

        self.web_server = None

        self.web_thread = None

        self.web_port = 8082
        self.web_host_ip = "127.0.0.1"

        self.web_control_active = False

        self.app_root_dir = os.path.dirname(os.path.abspath(__file__))
        self.aruco_assets_dir = os.path.join(
            self.app_root_dir,
            "vision",
            "aruco"
        )
        self.aruco_marker_cache = {}

        self.game_engines = {}
        self.vision_backend = VisionBackend(
            project_root=self.app_root_dir
        )
        self.camera_debug_window = None
        self.camera_debug_label = None
        self.camera_debug_photo = None

        self.projects_root_dir = self.get_projects_root_dir()

        os.makedirs(
            self.projects_root_dir,
            exist_ok=True
        )

        self.build_ui()

        self.bootstrap_startup_project_selection()
        self.bootstrap_startup_web_server()

    def should_autoload_last_project_on_startup(self):

        return (
            sys.platform.startswith("linux")
            and len(self.available_screens) <= 1
        )

    def bootstrap_startup_project_selection(self):

        if self.should_autoload_last_project_on_startup():

            last_project_dir = self.get_last_opened_project_dir()

            if not last_project_dir:
                return

            try:

                self.load_project_by_dir(
                    last_project_dir
                )
                self.refresh_desktop_ui()

            except (OSError, ValueError, TypeError) as error:

                print(
                    "No se pudo abrir el último proyecto:",
                    error
                )

            return

        self.root.after(
            150,
            lambda: self.show_desktop_project_manager(
                startup=True
            )
        )

    def bootstrap_startup_web_server(self):

        if not AUTO_START_WEB_SERVER_ON_STARTUP:
            return

        self.start_web_server(
            notify=False
        )

        auto_take_web_control = (
            AUTO_TAKE_WEB_CONTROL_ON_STARTUP
            or (
                sys.platform.startswith("linux")
                and len(self.available_screens) <= 1
            )
        )

        if (
            auto_take_web_control
            and len(self.available_screens) <= 1
        ):
            self.root.after(
                0,
                self.enter_web_control
            )

    # =========================================================
    # PANTALLAS
    # =========================================================

    def get_available_screens(self):

        detectors = [
            self.get_screens_from_screeninfo
        ]

        if sys.platform.startswith("win"):

            detectors.append(
                self.get_screens_from_windows
            )

        if sys.platform.startswith("linux"):

            detectors.append(
                self.get_screens_from_xrandr
            )

        for detector in detectors:

            try:

                screens = detector()

                if screens:

                    return self.normalize_screens(
                        screens
                    )

            except Exception as e:

                print(
                    "No se pudieron detectar pantallas:",
                    e
                )

        return self.get_fallback_screen()

    def get_screens_from_screeninfo(self):

        try:

            get_monitors = __import__("screeninfo").get_monitors

        except (ImportError, AttributeError):

            return []

        screens = []

        for monitor in get_monitors():

            screens.append({
                "name": getattr(
                    monitor,
                    "name",
                    ""
                ),
                "x": monitor.x,
                "y": monitor.y,
                "width": monitor.width,
                "height": monitor.height
            })

        return screens

    def get_screens_from_windows(self):

        import ctypes
        from ctypes import wintypes

        monitors = []

        monitor_enum_proc = ctypes.WINFUNCTYPE(
            wintypes.BOOL,
            wintypes.HMONITOR,
            wintypes.HDC,
            ctypes.POINTER(wintypes.RECT),
            wintypes.LPARAM
        )

        def callback(
            monitor,
            device_context,
            rectangle,
            data
        ):

            rect = rectangle.contents

            monitors.append({
                "x": rect.left,
                "y": rect.top,
                "width": rect.right - rect.left,
                "height": rect.bottom - rect.top
            })

            return 1

        ctypes.windll.user32.EnumDisplayMonitors(
            0,
            0,
            monitor_enum_proc(callback),
            0
        )

        return monitors

    def get_screens_from_xrandr(self):

        result = subprocess.run(
            [
                "xrandr",
                "--query"
            ],
            capture_output=True,
            text=True,
            timeout=2,
            check=False
        )

        if result.returncode != 0:
            return []

        screens = []

        pattern = re.compile(
            r"^(?P<name>\S+) connected"
            r"(?: primary)? "
            r"(?P<width>\d+)x(?P<height>\d+)"
            r"(?P<x>[+-]\d+)(?P<y>[+-]\d+)"
        )

        for line in result.stdout.splitlines():

            match = pattern.search(
                line
            )

            if not match:
                continue

            screens.append({
                "name": match.group(
                    "name"
                ),
                "x": int(
                    match.group("x")
                ),
                "y": int(
                    match.group("y")
                ),
                "width": int(
                    match.group("width")
                ),
                "height": int(
                    match.group("height")
                )
            })

        return screens

    def normalize_screens(
        self,
        screens
    ):

        normalized = []

        for index, screen in enumerate(screens):

            width = int(
                screen.get(
                    "width",
                    0
                )
            )

            height = int(
                screen.get(
                    "height",
                    0
                )
            )

            if width <= 0 or height <= 0:
                continue

            name = screen.get(
                "name",
                ""
            )

            if not name:

                name = (
                    f"Pantalla {index + 1}"
                )

            normalized.append({
                "name": (
                    f"{name} ({width}x{height})"
                ),
                "x": int(
                    screen.get(
                        "x",
                        0
                    )
                ),
                "y": int(
                    screen.get(
                        "y",
                        0
                    )
                ),
                "width": width,
                "height": height
            })

        return normalized

    def get_fallback_screen(self):

        width = self.root.winfo_screenwidth()
        height = self.root.winfo_screenheight()

        return [{
            "name": (
                f"Pantalla 1 ({width}x{height})"
            ),
            "x": 0,
            "y": 0,
            "width": width,
            "height": height
        }]

    def get_screen(
        self,
        screen_index
    ):

        if not self.available_screens:
            self.available_screens = (
                self.get_available_screens()
            )

        if screen_index < 0:
            screen_index = 0

        if screen_index >= len(
            self.available_screens
        ):
            screen_index = 0

        return self.available_screens[
            screen_index
        ]

    def get_scene_orientation(self, scene):

        orientation = getattr(scene, "orientation", "horizontal")

        if orientation not in (
            "horizontal",
            "vertical",
            "horizontal_inverted",
            "vertical_inverted"
        ):

            return "horizontal"

        return orientation

    def get_target_scene_space(
        self,
        scene=None
    ):

        if scene is None:
            scene = self.current_scene

        if scene is not None and self.available_screens:

            screen = self.get_screen(
                scene.screen_index
            )

            width = int(
                screen.get(
                    "width",
                    0
                )
            )

            height = int(
                screen.get(
                    "height",
                    0
                )
            )

            if width > 1 and height > 1:

                if self.get_scene_orientation(scene).startswith("vertical"):

                    width, height = height, width

                return width, height

        width = int(self.canvas_width)
        height = int(self.canvas_height)

        if width <= 1:
            width = 1280

        if height <= 1:
            height = 720

        return width, height

    def rescale_scene_faces(
        self,
        scene,
        source_width,
        source_height,
        target_width,
        target_height
    ):

        if scene is None:
            return False

        if (
            source_width <= 1
            or source_height <= 1
            or target_width <= 1
            or target_height <= 1
        ):
            return False

        sx = target_width / source_width
        sy = target_height / source_height

        if abs(sx - 1.0) < 1e-9 and abs(sy - 1.0) < 1e-9:
            scene.space_width = target_width
            scene.space_height = target_height
            return False

        for face in scene.faces:

            scaled_points = []

            for x, y in face.points:

                scaled_points.append([
                    int(round(x * sx)),
                    int(round(y * sy))
                ])

            face.points = scaled_points

        game = getattr(scene, "game_config", None)

        if game is not None:
            scaled_game_points = []
            for x, y in game.points:
                scaled_game_points.append([
                    int(round(x * sx)),
                    int(round(y * sy))
                ])
            game.points = scaled_game_points

        scene.space_width = target_width
        scene.space_height = target_height

        return True

    def adapt_scene_to_assigned_screen(
        self,
        scene,
        source_width=None,
        source_height=None,
        force=False
    ):

        if scene is None:
            return False

        target_width, target_height = self.get_target_scene_space(
            scene
        )

        if source_width is None or source_height is None:

            source_width = int(
                scene.space_width
                if scene.space_width is not None
                else 0
            )

            source_height = int(
                scene.space_height
                if scene.space_height is not None
                else 0
            )

        source_width = int(source_width)
        source_height = int(source_height)

        if source_width <= 1 or source_height <= 1:

            source_width = int(self.canvas_width)
            source_height = int(self.canvas_height)

        if source_width <= 1 or source_height <= 1:

            source_width, source_height = (
                target_width,
                target_height
            )

        if (
            not force
            and source_width == target_width
            and source_height == target_height
        ):

            scene.space_width = target_width
            scene.space_height = target_height
            return False

        return self.rescale_scene_faces(
            scene,
            source_width,
            source_height,
            target_width,
            target_height
        )

    def build_screen_geometry(
        self,
        screen
    ):

        def absolute_offset(value):

            # Tk interpreta "-N" como distancia desde el borde derecho/inferior.
            # Para usar coordenadas absolutas negativas en multimonitor hay que
            # forzar el prefijo "+" y conservar el signo del número.
            return f"+{int(value)}"

        return (
            f"{screen['width']}x{screen['height']}"
            f"{absolute_offset(screen['x'])}"
            f"{absolute_offset(screen['y'])}"
        )

    def refresh_screens(self):

        self.available_screens = (
            self.get_available_screens()
        )

        self.update_screen_combo()

    def get_editor_screen_index(self):

        try:

            self.root.update_idletasks()

            editor_x = self.root.winfo_rootx()
            editor_y = self.root.winfo_rooty()
            editor_width = self.root.winfo_width()
            editor_height = self.root.winfo_height()

            center_x = editor_x + editor_width // 2
            center_y = editor_y + editor_height // 2

            for index, screen in enumerate(
                self.available_screens
            ):

                if (
                    center_x >= screen["x"]
                    and center_x < screen["x"] + screen["width"]
                    and center_y >= screen["y"]
                    and center_y < screen["y"] + screen["height"]
                ):

                    return index

        except Exception:

            pass

        return 0

    def validate_scene_outputs(self):

        if self.web_control_active:

            return True

        if len(self.available_screens) <= 1:

            messagebox.showinfo(
                "Pantallas",
                (
                    "No hay una pantalla disponible para reproducir "
                    "sin compartir la pantalla del editor. Usá el "
                    "servidor web para controlar desde otro dispositivo."
                )
            )

            return False

        editor_screen_index = self.get_editor_screen_index()

        for scene in self.scenes:

            if scene.screen_index == editor_screen_index:

                messagebox.showinfo(
                    "Pantallas",
                    (
                        f"'{scene.name}' está asociado a la pantalla "
                        "del editor. Asociá ese escenario a otra "
                        "pantalla antes de ejecutar."
                    )
                )

                return False

        return True

    # =========================================================
    # UI
    # =========================================================

    def build_ui(self):

        self.top = tk.Frame(
            self.root,
            bg="#202020",
            height=50
        )

        self.top.pack(
            side="top",
            fill="x"
        )

        tk.Button(
            self.top,
            text="Nuevo",
            command=self.new_project
        ).pack(
            side="left",
            padx=4,
            pady=5
        )

        tk.Button(
            self.top,
            text="Abrir",
            command=self.open_project
        ).pack(
            side="left",
            padx=4,
            pady=5
        )

        tk.Button(
            self.top,
            text="Guardar",
            command=self.save_project
        ).pack(
            side="left",
            padx=4,
            pady=5
        )

        tk.Button(
            self.top,
            text="+ Escena",
            command=self.add_scene
        ).pack(
            side="left",
            padx=(15, 4),
            pady=5
        )

        self.scene_var = tk.StringVar()

        self.scene_combo = ttk.Combobox(
            self.top,
            textvariable=self.scene_var,
            state="readonly",
            width=18
        )

        self.scene_combo.pack(
            side="left",
            padx=4,
            pady=5
        )

        self.scene_combo.bind(
            "<<ComboboxSelected>>",
            self.scene_selected
        )

        tk.Button(
            self.top,
            text="Editar",
            command=self.edit_selected_scene
        ).pack(
            side="left",
            padx=4,
            pady=5
        )

        tk.Button(
            self.top,
            text="Eliminar",
            command=self.delete_selected_scene
        ).pack(
            side="left",
            padx=4,
            pady=5
        )

        self.screen_var = tk.StringVar()

        self.screen_combo = ttk.Combobox(
            self.top,
            textvariable=self.screen_var,
            state="readonly",
            width=24
        )

        self.screen_combo.pack(
            side="left",
            padx=(15, 4),
            pady=5
        )

        tk.Button(
            self.top,
            text="Asociar",
            command=self.assign_selected_screen
        ).pack(
            side="left",
            padx=4,
            pady=5
        )

        self.orientation_labels = {
            "horizontal": "Horizontal",
            "vertical": "Vertical",
            "horizontal_inverted": "Horizontal invertida",
            "vertical_inverted": "Vertical invertida"
        }
        self.orientation_values = {
            label: value
            for value, label in self.orientation_labels.items()
        }
        self.orientation_combo = ttk.Combobox(
            self.top,
            state="readonly",
            width=20,
            values=list(self.orientation_values.keys())
        )
        self.orientation_combo.pack(
            side="left",
            padx=4,
            pady=5
        )
        self.orientation_combo.bind(
            "<<ComboboxSelected>>",
            self.assign_selected_orientation
        )

        tk.Button(
            self.top,
            text="Reescalar",
            command=self.rescale_current_scene
        ).pack(
            side="left",
            padx=4,
            pady=5
        )

        tk.Button(
            self.top,
            text="Ejecutar",
            command=self.execute_scenes
        ).pack(
            side="left",
            padx=(15, 4),
            pady=5
        )

        tk.Button(
            self.top,
            text="Modo edición",
            command=self.enter_edit_mode
        ).pack(
            side="left",
            padx=4,
            pady=5
        )

        tk.Button(
            self.top,
            text="Piano",
            command=self.open_piano_settings
        ).pack(
            side="left",
            padx=4,
            pady=5
        )

        self.scene_label = tk.Label(
            self.top,
            text="",
            bg="#202020",
            fg="white"
        )

        self.scene_label.pack(
            side="left",
            padx=20
        )

        self.canvas = tk.Canvas(
            self.root,
            bg="black",
            highlightthickness=0
        )

        self.canvas.pack(
            fill="both",
            expand=True
        )

        self.canvas.bind(
            "<ButtonPress-1>",
            self.mouse_down
        )

        self.canvas.bind(
            "<B1-Motion>",
            self.mouse_move
        )

        self.canvas.bind(
            "<ButtonRelease-1>",
            self.mouse_up
        )

        self.canvas.bind(
            "<ButtonPress-3>",
            self.show_face_context_menu
        )

        self.canvas.bind(
            "<ButtonPress-2>",
            self.show_face_context_menu
        )

        self.canvas.bind(
            "<Configure>",
            self.canvas_resize
        )

        self.add_face_button = tk.Button(
            self.canvas,
            text="+",
            font=("Arial", 22, "bold"),
            command=self.add_face,
            width=3,
            height=1
        )

        self.canvas.create_window(
            60,
            60,
            window=self.add_face_button
        )

        self.add_tools_button = tk.Button(
            self.canvas,
            text="⋮",
            font=("Arial", 16, "bold"),
            command=self.show_canvas_tools_menu,
            width=3,
            height=1
        )

        self.canvas.create_window(
            60,
            124,
            window=self.add_tools_button
        )

        self.root.bind(
            "<Escape>",
            self.escape
        )

        self.update_screen_combo()

    # =========================================================
    # PROYECTO
    # =========================================================

    def is_execution_mode(self):

        return self.execution_mode

    def warn_execution_mode(self):

        messagebox.showinfo(
            "Modo ejecución",
            "Salí del modo ejecución para editar."
        )

    def get_user_documents_dir(self):

        home_dir = os.path.expanduser(
            "~"
        )

        candidates = [
            os.path.join(home_dir, "Documentos"),
            os.path.join(home_dir, "Documents")
        ]

        for candidate in candidates:

            if os.path.isdir(candidate):

                return candidate

        return candidates[0]

    def maximize_main_window(self):

        try:

            if sys.platform.startswith("win"):

                self.root.state("zoomed")

                return

            if sys.platform.startswith("linux"):

                try:

                    self.root.attributes(
                        "-zoomed",
                        True
                    )

                    return

                except tk.TclError:

                    pass

            width = self.root.winfo_screenwidth()
            height = self.root.winfo_screenheight()

            self.root.geometry(
                f"{width}x{height}+0+0"
            )

        except Exception:

            pass

    def center_window(
        self,
        window,
        width,
        height
    ):

        window.update_idletasks()

        screen_width = window.winfo_screenwidth()
        screen_height = window.winfo_screenheight()

        x = max(
            (screen_width - width) // 2,
            0
        )

        y = max(
            (screen_height - height) // 2,
            0
        )

        window.geometry(
            f"{width}x{height}+{x}+{y}"
        )

    def get_projects_root_dir(self):

        return os.path.join(
            self.get_user_documents_dir(),
            "mappingSoft",
            "proyectos"
        )

    def get_startup_state_file(self):

        state_dir = os.path.join(
            self.get_user_documents_dir(),
            "mappingSoft"
        )

        os.makedirs(
            state_dir,
            exist_ok=True
        )

        return os.path.join(
            state_dir,
            "startup.json"
        )

    def set_last_opened_project_dir(
        self,
        project_dir
    ):

        if not project_dir:
            return

        state_file = self.get_startup_state_file()
        temporary_file = f"{state_file}.tmp"
        payload = {
            "version": 1,
            "last_project_dir": os.path.abspath(project_dir)
        }

        try:

            with open(
                temporary_file,
                "w",
                encoding="utf-8"
            ) as target:

                json.dump(
                    payload,
                    target,
                    ensure_ascii=False,
                    indent=2
                )

            os.replace(
                temporary_file,
                state_file
            )

        except OSError as error:

            print(
                "No se pudo guardar el último proyecto abierto:",
                error
            )

            if os.path.exists(temporary_file):
                try:
                    os.remove(temporary_file)
                except OSError:
                    pass

    def get_last_opened_project_dir(self):

        state_file = self.get_startup_state_file()

        if not os.path.isfile(state_file):
            return ""

        try:

            with open(
                state_file,
                "r",
                encoding="utf-8"
            ) as source:

                payload = json.load(source)

        except (OSError, ValueError, TypeError):
            return ""

        if (
            not isinstance(payload, dict)
            or payload.get("version") != 1
        ):
            return ""

        last_project_dir = payload.get(
            "last_project_dir",
            ""
        )

        if not isinstance(last_project_dir, str) or not last_project_dir.strip():
            return ""

        absolute_path = os.path.abspath(last_project_dir)

        if not os.path.isdir(absolute_path):
            return ""

        projects_root = os.path.abspath(self.projects_root_dir)

        if (
            absolute_path != projects_root
            and not absolute_path.startswith(projects_root + os.sep)
        ):
            return ""

        return absolute_path

    def get_gallery_dir(self):

        gallery_dir = os.path.join(
            self.get_user_documents_dir(),
            "mappingSoft",
            "galeria"
        )
        os.makedirs(
            gallery_dir,
            exist_ok=True
        )
        return gallery_dir

    def get_gallery_items(self):

        images = []
        animations = []

        for filename in sorted(os.listdir(self.get_gallery_dir())):

            path = os.path.join(self.get_gallery_dir(), filename)

            if not os.path.isfile(path) or not self.is_allowed_media_file(path):
                continue

            item = {
                "name": filename,
                "path": path
            }

            if os.path.splitext(filename)[1].lower() in ANIMATED_IMAGE_EXTENSIONS:
                animations.append(item)
            else:
                images.append(item)

        return {
            "images": images,
            "animations": animations
        }

    def add_file_to_gallery(self, source_path):

        if not self.is_allowed_media_file(source_path):
            raise ValueError("Formato no permitido.")

        filename = self.safe_upload_filename(os.path.basename(source_path))
        target_path = os.path.join(self.get_gallery_dir(), filename)
        base_name, extension = os.path.splitext(filename)
        suffix = 1

        while os.path.exists(target_path):
            target_path = os.path.join(
                self.get_gallery_dir(),
                f"{base_name}_{suffix:02d}{extension}"
            )
            suffix += 1

        shutil.copy2(source_path, target_path)
        return target_path

    def delete_gallery_item(self, filename):

        path = os.path.join(self.get_gallery_dir(), os.path.basename(filename))

        if os.path.isfile(path):
            os.remove(path)

    def open_gallery(self, mode, face=None, shape="rectangle"):

        if self.is_execution_mode():
            self.warn_execution_mode()
            return

        if not self.require_project_for_desktop_action():
            return

        gallery = tk.Toplevel(self.root)
        gallery.title("Galería")
        gallery.transient(self.root)
        gallery.grab_set()

        screen_height = self.root.winfo_screenheight()
        height = max(screen_height // 2, 360)
        width = min(max(self.root.winfo_screenwidth() * 3 // 4, 720), 1100)
        self.center_window(gallery, width, height)

        selected = {"path": None, "button": None}
        thumbnails = []
        animated_labels = []

        def select_item(path, button):
            if selected["button"] is not None:
                selected["button"].configure(relief="raised", bg="#2b2b2b")
            selected["path"] = path
            selected["button"] = button
            button.configure(relief="sunken", bg="#2d7d8c")

        def add_to_gallery():
            source_path = filedialog.askopenfilename(
                title="Agregar imagen o GIF",
                filetypes=[("Imágenes y GIF", "*.png *.jpg *.jpeg *.bmp *.webp *.gif")]
            )
            if not source_path:
                return
            try:
                self.add_file_to_gallery(source_path)
            except Exception as error:
                messagebox.showerror("Galería", str(error))
                return
            gallery.destroy()
            self.open_gallery(mode, face, shape)

        def delete_selected():
            if not selected["path"]:
                return
            self.delete_gallery_item(os.path.basename(selected["path"]))
            gallery.destroy()
            self.open_gallery(mode, face, shape)

        def use_selected():
            if not selected["path"]:
                return
            try:
                stored_path = self.save_source_file_to_assets(
                    selected["path"], self.current_scene
                )
            except Exception as error:
                messagebox.showerror("Galería", str(error))
                return

            if mode == "add":
                new_face = Face(shape=shape)
                offset = len(self.current_scene.faces) * 30
                new_face.points = [
                    [300 + offset, 200 + offset],
                    [600 + offset, 200 + offset],
                    [600 + offset, 500 + offset],
                    [300 + offset, 500 + offset]
                ]
                self.current_scene.faces.append(new_face)
                face_to_update = new_face
            else:
                face_to_update = face

            face_to_update.filename = stored_path
            face_to_update.content_source = None
            face_to_update.load_file()
            self.selected_face = face_to_update
            self.save_project(notify=False)
            self.redraw()
            gallery.destroy()

        notebook = ttk.Notebook(gallery)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)

        def build_tab(parent, items, animated=False):
            canvas = tk.Canvas(parent, bg="#1c1c1c", highlightthickness=0)
            scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
            horizontal_scrollbar = ttk.Scrollbar(parent, orient="horizontal", command=canvas.xview)
            content = tk.Frame(canvas, bg="#1c1c1c")
            content.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas.create_window((0, 0), window=content, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set, xscrollcommand=horizontal_scrollbar.set)
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            horizontal_scrollbar.pack(side="bottom", fill="x")

            for index, item in enumerate(items):
                row, column = divmod(index, 6)
                try:
                    with Image.open(item["path"]) as source:
                        preview = source.convert("RGB")
                        preview.thumbnail((220, 180))
                        photo = ImageTk.PhotoImage(preview)
                except Exception:
                    continue
                button = tk.Button(content, image=photo, text=item["name"], compound="top", wraplength=520, bg="#2b2b2b", fg="white", command=lambda path=item["path"], button=None: None)
                button.configure(command=lambda path=item["path"], button=button: select_item(path, button))
                button.grid(row=row, column=column, padx=6, pady=6, sticky="n")
                thumbnails.append(photo)

                if animated:
                    try:
                        with Image.open(item["path"]) as source:
                            frames = []
                            durations = []
                            for frame in ImageSequence.Iterator(source):
                                preview = frame.convert("RGB")
                                preview.thumbnail((220, 180))
                                frames.append(ImageTk.PhotoImage(preview))
                                durations.append(max(int(frame.info.get("duration", 100)), 40))
                            if frames:
                                animated_labels.append([button, frames, durations, 0])
                                thumbnails.extend(frames)
                    except Exception:
                        pass

            return canvas

        items = self.get_gallery_items()
        image_tab = tk.Frame(notebook, bg="#1c1c1c")
        animation_tab = tk.Frame(notebook, bg="#1c1c1c")
        notebook.add(image_tab, text="Imágenes")
        notebook.add(animation_tab, text="Animaciones")
        build_tab(image_tab, items["images"])
        build_tab(animation_tab, items["animations"], animated=True)

        def animate_previews():
            if not gallery.winfo_exists():
                return
            for entry in animated_labels:
                button, frames, durations, index = entry
                button.configure(image=frames[index])
                entry[3] = (index + 1) % len(frames)
            gallery.after(100, animate_previews)

        animate_previews()
        commands = tk.Frame(gallery)
        commands.pack(fill="x", padx=8, pady=(0, 8))
        if mode == "add":
            tk.Button(commands, text="+ Cara", command=use_selected).pack(side="left", padx=4)
        else:
            tk.Button(commands, text="Usar", command=use_selected).pack(side="left", padx=4)
        tk.Button(commands, text="Agregar imagen o animación", command=add_to_gallery).pack(side="left", padx=4)
        tk.Button(commands, text="Eliminar", command=delete_selected).pack(side="left", padx=4)
        tk.Button(commands, text="Volver", command=gallery.destroy).pack(side="right", padx=4)
        gallery._thumbnails = thumbnails

    def normalize_project_name(
        self,
        name
    ):

        value = re.sub(
            r"\s+",
            "_",
            (name or "Proyecto").strip()
        )

        value = re.sub(
            r"[^A-Za-z0-9_-]",
            "",
            value
        )

        return value or "Proyecto"

    def get_project_file_path(
        self,
        project_dir
    ):

        return os.path.join(
            project_dir,
            "project.json"
        )

    def get_project_assets_dir(
        self,
        project_dir
    ):

        return os.path.join(
            project_dir,
            "assets"
        )

    def ensure_project_structure(
        self,
        project_dir
    ):

        os.makedirs(
            project_dir,
            exist_ok=True
        )

        os.makedirs(
            self.get_project_assets_dir(project_dir),
            exist_ok=True
        )

    def get_project_list(self):

        if not os.path.isdir(self.projects_root_dir):
            return []

        projects = []

        for entry in sorted(
            os.listdir(self.projects_root_dir)
        ):

            path = os.path.join(
                self.projects_root_dir,
                entry
            )

            if os.path.isdir(path):

                projects.append({
                    "name": entry,
                    "path": path
                })

        return projects

    def create_project_folder(
        self,
        name
    ):

        base_name = self.normalize_project_name(
            name
        )

        candidate = base_name
        suffix = 1

        while os.path.exists(
            os.path.join(
                self.projects_root_dir,
                candidate
            )
        ):

            candidate = f"{base_name}_{suffix:02d}"
            suffix += 1

        project_dir = os.path.join(
            self.projects_root_dir,
            candidate
        )

        self.ensure_project_structure(
            project_dir
        )

        return project_dir

    def get_project_dir_by_name(
        self,
        project_name
    ):

        if not isinstance(project_name, str):
            raise ValueError("Proyecto inválido.")

        raw_name = project_name.strip()
        safe_name = os.path.basename(raw_name)

        if (
            not safe_name
            or safe_name in (".", "..")
            or safe_name != raw_name
        ):
            raise ValueError("Proyecto inválido.")

        root_dir = os.path.abspath(
            self.projects_root_dir
        )

        project_dir = os.path.abspath(
            os.path.join(root_dir, safe_name)
        )

        if (
            project_dir != root_dir
            and not project_dir.startswith(root_dir + os.sep)
        ):
            raise ValueError("Proyecto inválido.")

        return project_dir

    def delete_project_folder(
        self,
        project_name
    ):

        project_dir = self.get_project_dir_by_name(
            project_name
        )

        if not os.path.isdir(project_dir):
            raise FileNotFoundError("Proyecto no encontrado.")

        if (
            self.current_project_dir
            and os.path.normcase(os.path.abspath(self.current_project_dir))
            == os.path.normcase(project_dir)
        ):
            raise RuntimeError("No puedes eliminar el proyecto activo.")

        shutil.rmtree(project_dir)

    def set_current_project_dir(
        self,
        project_dir
    ):

        self.current_project_dir = project_dir

        self.current_assets_dir = self.get_project_assets_dir(
            project_dir
        )

        self.project_file = self.get_project_file_path(
            project_dir
        )

        self.project_name = os.path.basename(
            project_dir
        )

        self.ensure_project_structure(
            project_dir
        )

        self.set_last_opened_project_dir(
            project_dir
        )

    def resolve_media_path(
        self,
        media_path
    ):

        if not media_path:
            return ""

        if os.path.isabs(media_path):
            return media_path

        if self.current_project_dir:

            absolute = os.path.join(
                self.current_project_dir,
                media_path
            )

            if os.path.exists(absolute):
                return absolute

            asset_fallback = os.path.join(
                self.current_assets_dir,
                os.path.basename(media_path)
            )

            if os.path.exists(asset_fallback):
                return asset_fallback

        return media_path

    def media_to_stored_path(
        self,
        media_path
    ):

        if not media_path:
            return ""

        if (
            self.current_project_dir
            and os.path.isabs(media_path)
        ):

            try:

                relative = os.path.relpath(
                    media_path,
                    self.current_project_dir
                )

                if not relative.startswith(".."):

                    return relative.replace("\\", "/")

            except Exception:

                pass

        return media_path

    def is_allowed_media_file(
        self,
        filename
    ):

        extension = os.path.splitext(
            filename or ""
        )[1].lower()

        return (
            extension in IMAGE_EXTENSIONS
            or extension in ANIMATED_IMAGE_EXTENSIONS
        )

    def ensure_current_project(self):

        return bool(
            self.current_project_dir
        )

    def require_project_for_desktop_action(self):

        if self.ensure_current_project():
            return True

        self.show_desktop_project_manager(
            startup=False
        )

        if self.ensure_current_project():
            return True

        return False

    def initialize_project(
        self,
        project_dir,
        create_default_scene=True
    ):

        self.close_all_players()
        self.close_all_media()

        self.set_current_project_dir(
            project_dir
        )
        try:
            self.piano_session.load_project(project_dir)
            self.piano_config_available = True
        except (OSError, ValueError, TypeError) as error:
            self.piano_session = PianoSession()
            self.piano_session.project_dir = os.path.abspath(project_dir)
            self.piano_config_available = False
            messagebox.showerror(
                "Piano MIDI",
                f"No se pudo cargar piano.json:\n{error}"
            )

        self.scenes = []
        self.current_scene = None
        self.selected_face = None
        self.selected_corner = None

        if create_default_scene:

            self.add_scene(
                name="Escena 1",
                ask_name=False
            )

        else:

            self.update_scene_combo()
            self.update_scene_label()
            self.redraw()

    def load_project_by_dir(
        self,
        project_dir
    ):

        self.ensure_project_structure(
            project_dir
        )

        self.set_current_project_dir(
            project_dir
        )

        if not os.path.exists(self.project_file):

            self.initialize_project(
                project_dir,
                create_default_scene=True
            )

            self.save_project(
                notify=False
            )

            return

        self.load_project_from_file(
            self.project_file
        )

    def show_desktop_project_manager(
        self,
        startup=False
    ):

        result = {
            "opened": False
        }

        dialog = tk.Toplevel(
            self.root
        )

        dialog.withdraw()

        dialog.title(
            "Proyectos"
        )

        dialog.configure(
            bg="#202020"
        )

        tk.Label(
            dialog,
            text=(
                "Selecciona un proyecto para abrir"
            ),
            bg="#202020",
            fg="white"
        ).pack(
            pady=(12, 8)
        )

        listbox = tk.Listbox(
            dialog,
            bg="#111111",
            fg="white",
            selectbackground="#2d6cdf",
            activestyle="none"
        )

        listbox.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=8
        )

        def refresh_projects():

            listbox.delete(
                0,
                tk.END
            )

            for project in self.get_project_list():

                listbox.insert(
                    tk.END,
                    project["name"]
                )

        def open_selected_project():

            selection = listbox.curselection()

            if not selection:

                messagebox.showinfo(
                    "Proyectos",
                    "Selecciona un proyecto."
                )

                return

            selected_name = listbox.get(
                selection[0]
            )

            selected_path = os.path.join(
                self.projects_root_dir,
                selected_name
            )

            self.load_project_by_dir(
                selected_path
            )

            result["opened"] = True

            dialog.destroy()

        def create_project():

            name = simpledialog.askstring(
                "Nuevo proyecto",
                "Nombre del proyecto:",
                parent=dialog
            )

            if not name:
                return

            project_dir = self.create_project_folder(
                name
            )

            self.initialize_project(
                project_dir,
                create_default_scene=True
            )

            self.save_project(
                notify=False
            )

            result["opened"] = True

            dialog.destroy()

        def open_piano_mode():
            selection = listbox.curselection()
            if selection:
                selected_name = listbox.get(selection[0])
                selected_path = os.path.join(
                    self.projects_root_dir,
                    selected_name
                )
                self.load_project_by_dir(selected_path)
                result["opened"] = True
                result["open_piano"] = True
                dialog.destroy()
                return

            if self.current_project_dir:
                result["opened"] = True
                result["open_piano"] = True
                dialog.destroy()
                return

            messagebox.showinfo(
                "Piano MIDI",
                "Seleccioná o creá un proyecto antes de abrir el modo MIDI.",
                parent=dialog
            )

        def close_dialog():

            result["opened"] = False

            dialog.destroy()

        controls = tk.Frame(
            dialog,
            bg="#202020"
        )

        controls.pack(
            fill="x",
            padx=12,
            pady=(6, 12)
        )

        tk.Button(
            controls,
            text="Abrir",
            command=open_selected_project
        ).pack(
            side="left",
            padx=4
        )

        tk.Button(
            controls,
            text="Crear nuevo",
            command=create_project
        ).pack(
            side="left",
            padx=4
        )

        tk.Button(
            controls,
            text="Piano MIDI",
            command=open_piano_mode
        ).pack(
            side="left",
            padx=4
        )

        tk.Button(
            controls,
            text="Cerrar",
            command=close_dialog
        ).pack(
            side="right",
            padx=4
        )

        dialog.protocol(
            "WM_DELETE_WINDOW",
            close_dialog
        )

        refresh_projects()

        self.root.update_idletasks()

        dialog_width = 520
        dialog_height = 380
        dialog_x = self.root.winfo_rootx() + max(
            (self.root.winfo_width() - dialog_width) // 2,
            0
        )
        dialog_y = self.root.winfo_rooty() + max(
            (self.root.winfo_height() - dialog_height) // 2,
            0
        )

        dialog.geometry(
            f"{dialog_width}x{dialog_height}+{dialog_x}+{dialog_y}"
        )
        dialog.transient(
            self.root
        )
        dialog.deiconify()
        dialog.lift()
        dialog.focus_force()
        dialog.grab_set()

        self.root.wait_window(
            dialog
        )

        if result["opened"]:

            self.refresh_desktop_ui()

        if result.get("open_piano"):
            self.open_piano_settings()

        return result["opened"]

    def new_project(self):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        name = simpledialog.askstring(
            "Nuevo proyecto",
            "Nombre del proyecto:",
            initialvalue="Proyecto",
            parent=self.root
        )

        if not name:
            return

        project_dir = self.create_project_folder(
            name
        )

        self.initialize_project(
            project_dir,
            create_default_scene=True
        )

        self.save_project(
            notify=False
        )

    # =========================================================
    # ESCENAS
    # =========================================================

    def add_scene(
        self,
        name=None,
        ask_name=True
    ):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        if not self.require_project_for_desktop_action():
            return

        scene_number = len(
            self.scenes
        ) + 1

        default_name = f"Escena {scene_number}"

        if ask_name:

            name = simpledialog.askstring(
                "Nueva escena",
                "Nombre de la escena:",
                initialvalue=name or default_name,
                parent=self.root
            )

        if not name:

            name = default_name

        scene = Scene(name)

        scene.space_width, scene.space_height = self.get_target_scene_space(
            scene
        )

        self.scenes.append(
            scene
        )

        self.current_scene = scene

        self.selected_face = None
        self.selected_game_scene = None
        self.selected_game_corner = None
        self.dragging_game = False
        self.dragging_game_move = False
        self.game_last_drag_scene_point = None
        self.dragging_face_move = False
        self.face_last_drag_scene_point = None

        self.update_scene_combo()

        self.update_scene_label()

        self.redraw()

        if self.player_windows:

            self.show_edit_outputs()

        self.save_project(
            notify=False
        )

    def delete_selected_scene(self):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        scene = self.get_selected_scene()

        if scene is None:
            return

        if len(self.scenes) <= 1:

            messagebox.showinfo(
                "Escena",
                "El proyecto debe conservar al menos una escena."
            )

            return

        if not messagebox.askyesno(
            "Eliminar escena",
            f"¿Eliminar '{scene.name}'?"
        ):
            return

        self.close_scene_player(
            scene
        )

        for face in scene.faces:

            face.close_media()

        self.game_engines.pop(scene, None)

        self.scenes.remove(
            scene
        )

        if self.current_scene == scene:

            self.current_scene = self.scenes[0]

        self.selected_face = None
        self.selected_game_scene = None
        self.selected_corner = None
        self.selected_game_corner = None

        self.update_scene_combo()

        self.update_scene_label()

        self.redraw()

        if self.player_windows:

            self.show_edit_outputs()

    def get_scene_combo_values(self):

        values = []

        for index, scene in enumerate(
            self.scenes
        ):

            values.append(
                f"{index + 1} - {scene.name}"
            )

        return values

    def update_scene_combo(self):

        if not hasattr(
            self,
            "scene_combo"
        ):
            return

        values = self.get_scene_combo_values()

        self.scene_combo[
            "values"
        ] = values

        if self.current_scene in self.scenes:

            index = self.scenes.index(
                self.current_scene
            )

            if index < len(values):

                self.scene_combo.current(
                    index
                )

        elif values:

            self.scene_combo.current(
                0
            )

        self.update_screen_combo_selection()

    def update_screen_combo(self):

        if not hasattr(
            self,
            "screen_combo"
        ):
            return

        self.screen_combo[
            "values"
        ] = [
            screen["name"]
            for screen in self.available_screens
        ]

        self.update_screen_combo_selection()

    def update_screen_combo_selection(
        self,
        scene=None
    ):

        if not hasattr(
            self,
            "screen_combo"
        ):
            return

        if not self.available_screens:
            return

        screen_index = 0

        if scene is not None:

            screen_index = scene.screen_index

        elif self.current_scene is not None:

            screen_index = self.current_scene.screen_index

        if screen_index >= len(
            self.available_screens
        ):
            screen_index = 0

        self.screen_combo.current(
            screen_index
        )

        if hasattr(self, "orientation_combo"):

            selected_scene = scene or self.current_scene

            if selected_scene is not None:

                self.orientation_combo.set(
                    self.orientation_labels[
                        self.get_scene_orientation(selected_scene)
                    ]
                )

    def get_selected_scene_index(self):

        if not hasattr(
            self,
            "scene_combo"
        ):
            return -1

        return self.scene_combo.current()

    def get_selected_scene(self):

        index = self.get_selected_scene_index()

        if index < 0:
            return self.current_scene

        if index >= len(
            self.scenes
        ):
            return self.current_scene

        return self.scenes[
            index
        ]

    def scene_selected(
        self,
        event=None
    ):

        scene = self.get_selected_scene()

        if scene is None:
            return

        self.update_screen_combo_selection(
            scene
        )

        self.current_scene = scene

        changed = self.adapt_scene_to_assigned_screen(
            scene
        )

        if changed:

            self.save_project(
                notify=False
            )

        self.update_scene_label()
        self.redraw()

    def edit_selected_scene(self):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        scene = self.get_selected_scene()

        if scene is None:
            return

        self.current_scene = scene

        changed = self.adapt_scene_to_assigned_screen(
            scene
        )

        if changed:

            self.save_project(
                notify=False
            )

        self.selected_face = None
        self.selected_corner = None

        self.update_scene_label()

        self.update_screen_combo_selection(
            scene
        )

        self.redraw()

        if self.player_windows:

            self.show_edit_outputs()

    def assign_selected_screen(self):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        scene = self.get_selected_scene()

        if scene is None:
            return

        screen_index = self.screen_combo.current()

        if screen_index < 0:
            screen_index = 0

        previous_width, previous_height = self.get_scene_space(
            scene
        )

        scene.screen_index = screen_index

        self.adapt_scene_to_assigned_screen(
            scene,
            source_width=previous_width,
            source_height=previous_height,
            force=True
        )

        self.update_screen_combo_selection(
            scene
        )

        if scene == self.current_scene:

            self.update_scene_label()

        self.redraw()

        self.save_project(
            notify=False
        )

        if scene in self.player_windows:

            self.close_scene_player(
                scene
            )

            self.play_scene(
                scene
            )

    def assign_selected_orientation(self, event=None):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        scene = self.get_selected_scene()

        if scene is None:
            return

        previous_width = int(scene.space_width or 0)
        previous_height = int(scene.space_height or 0)

        if previous_width <= 1 or previous_height <= 1:

            previous_width, previous_height = self.get_scene_space(scene)

        scene.orientation = self.orientation_values.get(
            self.orientation_combo.get(),
            "horizontal"
        )

        self.adapt_scene_to_assigned_screen(
            scene,
            source_width=previous_width,
            source_height=previous_height,
            force=True
        )

        self.current_scene = scene
        self.update_screen_combo_selection(scene)
        self.update_scene_label()
        self.redraw()
        self.save_project(notify=False)

    def update_scene_label(self):

        if self.current_scene:

            screen = self.get_screen(
                self.current_scene.screen_index
            )

            self.scene_label.config(
                text=(
                    f"[{self.project_name}] "
                    f"{self.current_scene.name} -> "
                    f"{screen['name']}"
                )
            )

    # =========================================================
    # CARAS
    # =========================================================

    def save_source_file_to_assets(
        self,
        source_path,
        scene=None
    ):

        if not source_path:
            return ""

        if not self.is_allowed_media_file(
            source_path
        ):

            raise ValueError(
                "Formato no permitido."
            )

        if not self.ensure_current_project():

            raise ValueError(
                "Debes abrir o crear un proyecto."
            )

        filename = self.safe_upload_filename(
            os.path.basename(source_path)
        )

        target_path = os.path.join(
            self.current_assets_dir,
            filename
        )

        shutil.copy2(
            source_path,
            target_path
        )

        return target_path

    def save_uploaded_file_to_assets(
        self,
        uploaded,
        scene=None
    ):

        if uploaded is None:
            raise ValueError("Archivo inválido.")

        if not self.is_allowed_media_file(
            uploaded.filename
        ):

            raise ValueError(
                "Formato no permitido."
            )

        if not self.ensure_current_project():

            raise ValueError(
                "Debes abrir o crear un proyecto."
            )

        filename = self.safe_upload_filename(
            uploaded.filename
        )

        path = os.path.join(
            self.current_assets_dir,
            filename
        )

        uploaded.save(
            path
        )

        return path

    def add_face(self):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        if not self.require_project_for_desktop_action():
            return

        if self.current_scene is None:
            return

        self.open_gallery("add", shape="rectangle")

    def add_circular_face(self):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        if not self.require_project_for_desktop_action():
            return

        if self.current_scene is None:
            return

        self.open_gallery("add", shape="circle")

    def change_face_file(self):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        face = self.selected_face

        if face is None:

            messagebox.showinfo(
                "Cara",
                "Primero selecciona una cara."
            )

            return

        self.open_gallery("replace", face)
        return True

    def delete_selected_face(self):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        face = self.selected_face

        if face is None:

            messagebox.showinfo(
                "Cara",
                "Primero selecciona una cara."
            )

            return

        if self.current_scene is None:
            return

        if face not in self.current_scene.faces:
            return

        if not messagebox.askyesno(
            "Eliminar cara",
            "¿Eliminar la cara seleccionada?"
        ):
            return

        face.close_media()

        self.current_scene.faces.remove(
            face
        )

        self.selected_face = None
        self.selected_corner = None
        self.selected_edge = None
        self.dragging = False
        self.dragging_face_move = False
        self.dragging_face_resize = False
        self.face_last_drag_scene_point = None
        self.face_resize_start_points = None

        self.redraw()

    def toggle_selected_face_flip_x(self):

        self.toggle_selected_face_flip(
            "x"
        )

    def toggle_selected_face_flip_y(self):

        self.toggle_selected_face_flip(
            "y"
        )

    def rotate_selected_face(
        self,
        degrees
    ):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        face = self.selected_face

        if face is None:

            messagebox.showinfo(
                "Cara",
                "Primero selecciona una cara."
            )

            return

        face.rotation_degrees = (
            face.rotation_degrees + degrees
        ) % 360

        self.redraw()

    def toggle_selected_face_depth(self):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        face = self.selected_face

        if face is None:
            return

        if face.depth_point is None:
            face.depth_point = [0.5, 0.25]
        else:
            face.depth_point = None

        self.save_project(notify=False)
        self.redraw()

    def toggle_selected_face_flip(
        self,
        axis
    ):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        face = self.selected_face

        if face is None:

            messagebox.showinfo(
                "Cara",
                "Primero selecciona una cara."
            )

            return

        if axis == "x":

            face.flip_x = not face.flip_x

        elif axis == "y":

            face.flip_y = not face.flip_y

        self.redraw()

    # =========================================================
    # JUEGO INTERACTIVO
    # =========================================================

    def has_game_in_project(self):

        for scene in self.scenes:

            if getattr(scene, "game_config", None) is not None:
                return True

        return False

    def get_selected_game_config(self):

        if (
            self.selected_game_scene is not None
            and getattr(self.selected_game_scene, "game_config", None) is not None
        ):
            return self.selected_game_scene.game_config

        scene = self.current_scene

        if scene is None:
            return None

        return getattr(scene, "game_config", None)

    def add_game_area(self):

        if self.is_execution_mode():
            self.warn_execution_mode()
            return

        if not self.require_project_for_desktop_action():
            return

        if self.current_scene is None:
            return

        if self.has_game_in_project():
            messagebox.showinfo(
                "Juego",
                "Este proyecto ya tiene un juego insertado."
            )
            return

        scene_width, scene_height = self.get_scene_space(self.current_scene)
        center_x = scene_width * 0.5
        center_y = scene_height * 0.5
        half_width = scene_width * 0.26
        half_height = scene_height * 0.25
        points = [
            [int(round(center_x - half_width)), int(round(center_y - half_height))],
            [int(round(center_x + half_width)), int(round(center_y - half_height))],
            [int(round(center_x + half_width)), int(round(center_y + half_height))],
            [int(round(center_x - half_width)), int(round(center_y + half_height))]
        ]

        self.current_scene.game_config = GameConfig(points=points)
        self.current_scene.game_calibration = {}
        self.selected_face = None
        self.selected_corner = None
        self.dragging = False
        self.dragging_face_move = False
        self.face_last_drag_scene_point = None
        self.selected_game_scene = self.current_scene
        self.selected_game_corner = None
        self.dragging_game = False
        self.save_project(notify=False)
        self.redraw()

    def delete_selected_game(self):

        scene = self.selected_game_scene

        if scene is None:
            scene = self.current_scene

        if scene is None:
            return

        if getattr(scene, "game_config", None) is None:
            return

        if not messagebox.askyesno(
            "Juego",
            "¿Eliminar el juego de este proyecto?"
        ):
            return

        scene.game_config = None
        scene.game_calibration = {}
        self.selected_game_scene = None
        self.selected_game_corner = None
        self.dragging_game = False
        self.dragging_game_move = False
        self.game_last_drag_scene_point = None
        self.game_engines.pop(scene, None)
        self.save_project(notify=False)
        self.redraw()

    def configure_selected_game(self):

        if self.is_execution_mode():
            self.warn_execution_mode()
            return

        scene = self.current_scene

        if scene is None:
            return

        game = getattr(scene, "game_config", None)

        if game is None:
            messagebox.showinfo(
                "Juego",
                "Primero insertá un juego."
            )
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("Configuración del juego")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.configure(bg="#202020")

        main = tk.Frame(dialog, bg="#202020")
        main.pack(fill="both", expand=True, padx=12, pady=12)

        for column_index in range(2):
            main.grid_columnconfigure(column_index, weight=1)

        def add_label_row(row, title):
            tk.Label(
                main,
                text=title,
                fg="white",
                bg="#202020",
                anchor="w"
            ).grid(row=row, column=0, sticky="w", padx=4, pady=4)

        def build_entry(row, value):
            entry = tk.Entry(main, width=18)
            entry.insert(0, str(value))
            entry.grid(row=row, column=1, sticky="ew", padx=4, pady=4)
            return entry

        current_row = 0

        add_label_row(current_row, "Fondo (PNG/GIF)")
        background_label = tk.Label(
            main,
            text=os.path.basename(game.background_file) if game.background_file else "Sin archivo",
            fg="#9fd7ff",
            bg="#202020",
            anchor="w"
        )
        background_label.grid(row=current_row, column=1, sticky="w", padx=4, pady=4)
        current_row += 1

        add_label_row(current_row, "Mariposa (PNG/GIF)")
        butterfly_label = tk.Label(
            main,
            text=os.path.basename(game.butterfly_file) if game.butterfly_file else "Sin archivo",
            fg="#9fd7ff",
            bg="#202020",
            anchor="w"
        )
        butterfly_label.grid(row=current_row, column=1, sticky="w", padx=4, pady=4)
        current_row += 1

        add_label_row(current_row, "Tamaño mínimo (px)")
        min_size_entry = build_entry(current_row, game.min_butterfly_size)
        current_row += 1

        add_label_row(current_row, "Tamaño máximo (px)")
        max_size_entry = build_entry(current_row, game.max_butterfly_size)
        current_row += 1

        add_label_row(current_row, "Orientación mariposa (°)")
        orientation_entry = build_entry(current_row, game.butterfly_orientation_degrees)
        current_row += 1

        add_label_row(current_row, "Cantidad mínima")
        min_count_entry = build_entry(current_row, game.min_butterfly_count)
        current_row += 1

        add_label_row(current_row, "Cantidad máxima")
        max_count_entry = build_entry(current_row, game.max_butterfly_count)
        current_row += 1

        add_label_row(current_row, "Velocidad mínima")
        min_speed_entry = build_entry(current_row, game.min_flee_speed)
        current_row += 1

        add_label_row(current_row, "Velocidad máxima")
        max_speed_entry = build_entry(current_row, game.max_flee_speed)
        current_row += 1

        def normalize_camera_devices(camera_devices):
            has_cameras = bool(camera_devices)

            if not camera_devices:
                camera_devices = [{
                    "index": -1,
                    "label": "Sin cámaras detectadas",
                    "width": 0,
                    "height": 0,
                    "fps": 0.0
                }]

            camera_labels = [device["label"] for device in camera_devices]
            camera_label_to_index = {
                device["label"]: int(device["index"])
                for device in camera_devices
            }

            return {
                "has_cameras": has_cameras,
                "devices": camera_devices,
                "labels": camera_labels,
                "label_to_index": camera_label_to_index
            }

        camera_state = normalize_camera_devices(
            VisionBackend.list_cameras(include_details=True)
        )

        selected_camera_label = camera_state["labels"][0]
        for device in camera_state["devices"]:
            if int(device["index"]) == int(game.camera_index):
                selected_camera_label = device["label"]
                break

        add_label_row(current_row, "Cámara")
        camera_var = tk.StringVar(value=selected_camera_label)
        camera_combo = ttk.Combobox(
            main,
            state="readonly",
            values=camera_state["labels"],
            textvariable=camera_var
        )
        camera_combo.set(selected_camera_label)
        camera_combo.grid(row=current_row, column=1, sticky="ew", padx=4, pady=4)
        current_row += 1

        detection_mode_values = {
            "YOLO / Persona": "yolo",
            "OpenCV ArUco (ID 3)": "opencv_aruco"
        }
        detection_mode_reverse_values = {
            value: key
            for key, value in detection_mode_values.items()
        }
        game_detection_mode = str(
            getattr(game, "detection_mode", "yolo")
        ).strip().lower()
        if game_detection_mode not in detection_mode_reverse_values:
            game_detection_mode = "yolo"

        add_label_row(current_row, "Modo detección")
        detection_mode_var = tk.StringVar(
            value=detection_mode_reverse_values[game_detection_mode]
        )
        detection_mode_combo = ttk.Combobox(
            main,
            state="readonly",
            values=list(detection_mode_values.keys()),
            textvariable=detection_mode_var
        )
        detection_mode_combo.grid(
            row=current_row,
            column=1,
            sticky="ew",
            padx=4,
            pady=4
        )
        current_row += 1

        add_label_row(current_row, "Estado visión")
        vision_status_label = tk.Label(
            main,
            text="Backend detenido",
            fg="#ffd166",
            bg="#202020",
            justify="left",
            anchor="w"
        )
        vision_status_label.grid(row=current_row, column=1, sticky="w", padx=4, pady=4)
        current_row += 1

        actions = tk.Frame(main, bg="#202020")
        actions.grid(row=current_row, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        current_row += 1

        def choose_background():
            source_path = filedialog.askopenfilename(
                title="Seleccionar fondo",
                filetypes=[("Imágenes y GIF", "*.png *.jpg *.jpeg *.bmp *.webp *.gif")]
            )
            if not source_path:
                return
            try:
                stored_path = self.save_source_file_to_assets(source_path, scene)
            except Exception as error:
                messagebox.showerror("Juego", str(error))
                return
            game.background_file = stored_path
            background_label.configure(text=os.path.basename(stored_path))

        def choose_butterfly():
            source_path = filedialog.askopenfilename(
                title="Seleccionar mariposa",
                filetypes=[("Imágenes y GIF", "*.png *.jpg *.jpeg *.bmp *.webp *.gif")]
            )
            if not source_path:
                return
            try:
                stored_path = self.save_source_file_to_assets(source_path, scene)
            except Exception as error:
                messagebox.showerror("Juego", str(error))
                return
            game.butterfly_file = stored_path
            butterfly_label.configure(text=os.path.basename(stored_path))

        def get_selected_camera_index():
            label = camera_var.get()
            label_to_index = camera_state.get("label_to_index", {})
            if label in label_to_index:
                return int(label_to_index[label])
            return -1

        def get_selected_detection_mode():
            label = detection_mode_var.get()
            return detection_mode_values.get(label, "yolo")

        connect_camera_button_ref = {"widget": None}

        def rescan_cameras():
            preferred_index = get_selected_camera_index()
            if preferred_index < 0:
                preferred_index = int(game.camera_index)

            updated_state = normalize_camera_devices(
                VisionBackend.list_cameras(include_details=True)
            )
            camera_state.update(updated_state)

            camera_combo["values"] = camera_state["labels"]
            selected_label = camera_state["labels"][0]
            for device in camera_state["devices"]:
                if int(device["index"]) == int(preferred_index):
                    selected_label = device["label"]
                    break

            camera_var.set(selected_label)
            camera_combo.set(selected_label)

            connect_button = connect_camera_button_ref.get("widget")
            if connect_button is not None:
                if camera_state["has_cameras"]:
                    connect_button.configure(state="normal")
                else:
                    connect_button.configure(state="disabled")

        def regenerate_aruco_files():
            try:
                saved_paths = self.regenerate_aruco_marker_files(
                    marker_ids=(0, 1, 2, 3),
                    size_px=1024,
                    white_border_px=164
                )
            except Exception as error:
                messagebox.showerror(
                    "ArUco",
                    str(error)
                )
                return

            self.redraw()

            if self.player_windows and not self.execution_mode:
                self.show_edit_outputs()

            messagebox.showinfo(
                "ArUco",
                (
                    "Marcadores regenerados:\n"
                    + "\n".join(saved_paths)
                )
            )

        def connect_camera():
            try:
                camera_index = get_selected_camera_index()
            except Exception:
                camera_index = -1
            if camera_index < 0:
                messagebox.showinfo(
                    "Cámara",
                    "No hay cámaras conectadas en este momento."
                )
                return
            game.camera_index = camera_index
            game.detection_mode = get_selected_detection_mode()
            game.tracking_marker_id = 3
            connected = self.vision_backend.start(
                camera_index=game.camera_index,
                aruco_layout=game.aruco_layout,
                detection_mode=get_selected_detection_mode(),
                tracking_marker_id=getattr(game, "tracking_marker_id", 3)
            )
            if connected:
                messagebox.showinfo("Cámara", "Cámara conectada.")
            else:
                messagebox.showerror("Cámara", "No se pudo abrir la cámara seleccionada.")

        def disconnect_camera():
            self.vision_backend.stop()
            messagebox.showinfo("Cámara", "Cámara desconectada.")

        def refresh_vision_status():
            if not dialog.winfo_exists():
                return

            state = self.vision_backend.get_state()
            running = bool(state.get("running", False))
            calibration_valid = bool(state.get("calibration_valid", False))
            model_name = str(state.get("model_name", "N/A"))
            detector_status = str(state.get("detector_status", "N/A"))
            camera_error = str(state.get("camera_error", ""))
            confidence = float(state.get("confidence", 0.0))
            camera_index = int(state.get("camera_index", 0))
            fps = float(state.get("fps", 0.0))
            detection_mode = str(state.get("detection_mode", "yolo"))
            tracking_marker_id = int(state.get("tracking_marker_id", 3))

            if not running:
                text = "Backend detenido"
                if not camera_state["has_cameras"]:
                    text = "Backend detenido\nSin cámaras conectadas"
                elif camera_error:
                    text = f"Backend detenido\n{camera_error}"
                color = "#ffd166"
            elif calibration_valid:
                text = (
                    f"Conectada: cámara {camera_index} | Calibración OK\n"
                    f"Modo: {detection_mode}\n"
                    f"Modelo: {model_name} | {detector_status}\n"
                    f"Conf: {confidence:.2f} | FPS: {fps:.1f}"
                )
                color = "#8ce99a"
            else:
                text = (
                    f"Conectada: cámara {camera_index} | Calibración inválida\n"
                    f"Modo: {detection_mode}"
                    f" | ARUCO bebé: {tracking_marker_id}\n"
                    f"{detector_status}\n"
                    f"Mostrá ARUCO 0/1/2 para habilitar la interacción"
                )
                color = "#ff8fab"

            vision_status_label.configure(text=text, fg=color)
            dialog.after(250, refresh_vision_status)

        tk.Button(
            actions,
            text="Fondo",
            command=choose_background
        ).pack(side="left", padx=4)

        tk.Button(
            actions,
            text="Mariposa",
            command=choose_butterfly
        ).pack(side="left", padx=4)

        tk.Button(
            actions,
            text="Regenerar ArUco",
            command=regenerate_aruco_files
        ).pack(side="left", padx=4)

        connect_camera_button = tk.Button(
            actions,
            text="Conectar cámara",
            command=connect_camera
        )
        connect_camera_button.pack(side="left", padx=4)
        connect_camera_button_ref["widget"] = connect_camera_button

        if not camera_state["has_cameras"]:
            connect_camera_button.configure(state="disabled")

        tk.Button(
            actions,
            text="Desconectar cámara",
            command=disconnect_camera
        ).pack(side="left", padx=4)

        tk.Button(
            actions,
            text="Reescanear cámaras",
            command=rescan_cameras
        ).pack(side="left", padx=4)

        tk.Button(
            actions,
            text="Vista en vivo",
            command=self.open_camera_debug_window
        ).pack(side="left", padx=4)

        refresh_vision_status()

        confirm = tk.Frame(main, bg="#202020")
        confirm.grid(row=current_row, column=0, columnspan=2, sticky="e", pady=(12, 0))

        def save_changes():
            try:
                game.min_butterfly_size = int(min_size_entry.get())
                game.max_butterfly_size = int(max_size_entry.get())
                game.butterfly_orientation_degrees = float(orientation_entry.get())
                game.min_butterfly_count = int(min_count_entry.get())
                game.max_butterfly_count = int(max_count_entry.get())
                game.min_flee_speed = float(min_speed_entry.get())
                game.max_flee_speed = float(max_speed_entry.get())
                selected_camera_index = int(get_selected_camera_index())
                if selected_camera_index >= 0:
                    game.camera_index = selected_camera_index
                game.detection_mode = get_selected_detection_mode()
                game.tracking_marker_id = 3
                game.sanitize()
            except ValueError:
                messagebox.showerror(
                    "Juego",
                    "Verificá los valores numéricos."
                )
                return

            self.save_project(notify=False)
            self.redraw()
            dialog.destroy()

        tk.Button(
            confirm,
            text="Eliminar juego",
            command=lambda: [self.delete_selected_game(), dialog.destroy()]
        ).pack(side="left", padx=4)

        tk.Button(
            confirm,
            text="Cancelar",
            command=dialog.destroy
        ).pack(side="left", padx=4)

        tk.Button(
            confirm,
            text="Guardar",
            command=save_changes
        ).pack(side="left", padx=4)

    def get_or_create_scene_engine(self, scene):

        engine = self.game_engines.get(scene)

        if engine is None:
            engine = GameEngine()
            self.game_engines[scene] = engine

        return engine

    def get_scene_game_baby_position(self, scene):

        game = getattr(scene, "game_config", None)
        if game is None:
            return None

        state = self.vision_backend.get_state()

        if not state.get("calibration_valid"):
            return None

        normalized = state.get("baby_position")
        if normalized is None:
            return None

        x = float(normalized[0])
        y = float(normalized[1])
        game_width, game_height = self.get_game_rect_size(game)

        return (
            x * game_width,
            y * game_height
        )

    def get_game_rect_size(self, game):

        matrix = cv2.getPerspectiveTransform(
            np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]),
            np.float32(game.points)
        )

        top_right = cv2.perspectiveTransform(
            np.float32([[[1, 0]]]),
            matrix
        )[0][0]

        bottom_left = cv2.perspectiveTransform(
            np.float32([[[0, 1]]]),
            matrix
        )[0][0]

        top_left = cv2.perspectiveTransform(
            np.float32([[[0, 0]]]),
            matrix
        )[0][0]

        width = np.linalg.norm(top_right - top_left)
        height = np.linalg.norm(bottom_left - top_left)

        width = max(float(width), 10.0)
        height = max(float(height), 10.0)

        return width, height

    def render_game_layer(
        self,
        output,
        scene,
        width,
        height,
        playback=False
    ):

        game = getattr(scene, "game_config", None)

        if game is None:
            return

        game_width, game_height = self.get_game_rect_size(game)
        engine = self.get_or_create_scene_engine(scene)
        engine.configure(game, game_width, game_height)
        baby = self.get_scene_game_baby_position(scene)
        engine.update(baby)
        game_frame = engine.render(playback=playback)

        if game_frame is None:
            return

        editor_width, editor_height = self.get_scene_space(scene)
        scale = min(width / editor_width, height / editor_height)
        offset_x = (width - editor_width * scale) / 2
        offset_y = (height - editor_height * scale) / 2
        orientation = self.get_scene_orientation(scene)

        def to_output(point):
            x, y = point
            if orientation in ("horizontal_inverted", "vertical_inverted"):
                x = editor_width - x
                y = editor_height - y
            return [offset_x + x * scale, offset_y + y * scale]

        destination_points = np.float32([to_output(point) for point in game.points])
        polygon = np.int32(np.round(destination_points))
        x, y, roi_width, roi_height = cv2.boundingRect(polygon)
        x0 = max(x, 0)
        y0 = max(y, 0)
        x1 = min(x + roi_width, width)
        y1 = min(y + roi_height, height)

        if x1 <= x0 or y1 <= y0:
            return

        source_points = np.float32([
            [0, 0],
            [game_frame.shape[1] - 1, 0],
            [game_frame.shape[1] - 1, game_frame.shape[0] - 1],
            [0, game_frame.shape[0] - 1]
        ])

        local_destination = destination_points - np.float32([x0, y0])
        matrix = cv2.getPerspectiveTransform(source_points, local_destination)

        warped = cv2.warpPerspective(
            game_frame,
            matrix,
            (x1 - x0, y1 - y0)
        )

        mask = np.zeros((y1 - y0, x1 - x0), dtype=np.uint8)
        cv2.fillConvexPoly(mask, np.int32(np.round(local_destination)), 255)
        valid = mask == 255

        output_roi = output[y0:y1, x0:x1]
        output_roi[valid] = warped[valid]

    def find_game_at(self, x, y):

        if self.current_scene is None:
            return None

        game = getattr(self.current_scene, "game_config", None)

        if game is None:
            return None

        scene_x, scene_y = self.canvas_to_scene_point(
            x,
            y,
            self.current_scene
        )

        if self.point_in_polygon(scene_x, scene_y, game.points):
            return game

        return None

    def open_camera_debug_window(self):

        if self.camera_debug_window is not None:
            try:
                if self.camera_debug_window.winfo_exists():
                    self.camera_debug_window.lift()
                    return
            except Exception:
                pass

        self.camera_debug_window = tk.Toplevel(self.root)
        self.camera_debug_window.title("Vista en vivo - cámara")
        self.camera_debug_window.geometry("960x640")
        self.camera_debug_window.configure(bg="black")

        self.camera_debug_label = tk.Label(
            self.camera_debug_window,
            bg="black"
        )
        self.camera_debug_label.pack(fill="both", expand=True)

        def on_close():
            if self.camera_debug_window is not None:
                self.camera_debug_window.destroy()
            self.camera_debug_window = None
            self.camera_debug_label = None
            self.camera_debug_photo = None

        self.camera_debug_window.protocol("WM_DELETE_WINDOW", on_close)
        self.update_camera_debug_window()

    def open_piano_settings(self, initial_tab=None):
        if self.is_execution_mode():
            self.show_piano_transport()
            return

        if self.piano_dialog is not None:
            try:
                if self.piano_dialog.window.winfo_exists():
                    self.piano_dialog.window.lift()
                    self.piano_dialog.select_tab(initial_tab)
                    return
            except tk.TclError:
                self.piano_dialog = None

        if not self.require_project_for_desktop_action():
            return

        if self.piano_dialog is not None:
            try:
                if self.piano_dialog.window.winfo_exists():
                    self.piano_dialog.window.lift()
                    self.piano_dialog.select_tab(initial_tab)
                    return
            except tk.TclError:
                self.piano_dialog = None

        try:
            self.piano_session.load_project(self.current_project_dir)
            self.piano_config_available = True
        except (OSError, ValueError, TypeError) as error:
            messagebox.showerror(
                "Piano MIDI",
                f"No se pudo cargar piano.json:\n{error}"
            )
            self.piano_config_available = False
            return

        from piano.piano_dialog import PianoSettingsDialog

        self.piano_dialog = PianoSettingsDialog(
            self.root,
            self,
            self.piano_session,
            initial_tab=initial_tab
        )

    def show_piano_transport(self):
        if not self.piano_session.loaded or self.web_control_active:
            return
        if self.piano_transport_window is not None:
            self.piano_transport_window.lift()
            return
        from piano.piano_transport import PianoTransport

        window = tk.Toplevel(self.root)
        window.title("Comandos MIDI")
        window.configure(bg="#202020")
        window.transient(self.root)
        x = self.root.winfo_rootx() + 30
        y = self.root.winfo_rooty() + 80
        window.geometry(
            f"560x220{x:+d}{y:+d}"
        )
        PianoTransport(window, self).pack(fill="both", expand=True, padx=10, pady=10)
        self.piano_transport_window = window

        def close():
            self.piano_transport_window = None
            window.destroy()

        window.protocol("WM_DELETE_WINDOW", close)

    def refresh_piano_preview(self):
        self.piano_preview_after = None
        if not self.execution_mode or not self.piano_session.loaded:
            return
        self._refresh_piano_repeat_cycle()
        if not self.web_control_active:
            self.redraw()
        self.piano_preview_after = self.root.after(100, self.refresh_piano_preview)

    def piano_start_delay_seconds(self):
        return 5.0

    def _piano_repeat_active(self):
        return bool(getattr(self, "piano_repeat_enabled", False))

    def _set_piano_repeat_active(self, enabled):
        self.piano_repeat_enabled = bool(enabled)

    def _piano_state_payload(self):
        payload = self.piano_session.get_state()
        payload["repeat_enabled"] = self._piano_repeat_active()
        return payload

    def _refresh_piano_repeat_cycle(self):
        if not self._piano_repeat_active():
            return
        if not self.execution_mode or not self.piano_session.loaded:
            return
        state = self.piano_session.get_state()
        if bool(state.get("playing")):
            return
        delay_remaining = max(0.0, float(state.get("start_delay_remaining", 0.0) or 0.0))
        if delay_remaining > 0.0:
            return
        duration = max(0.0, float(state.get("duration", 0.0) or 0.0))
        position = max(0.0, float(state.get("position", 0.0) or 0.0))
        if duration <= 0.0 or position < duration - 0.001:
            return
        try:
            self.piano_session.seek(0.0)
            self.piano_session.start(
                delayed=True,
                delay_seconds=self.piano_start_delay_seconds()
            )
        except (OSError, ValueError, RuntimeError) as error:
            self._set_piano_repeat_active(False)
            print("Error reiniciando repetición MIDI:", error)
            traceback.print_exc()

    def piano_command(self, action, value=None):
        session = self.piano_session
        if not session.loaded:
            raise ValueError("Importá un MIDI o seleccioná una partitura antes de usar los comandos.")
        if action in ("seek", "speed"):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("El comando necesita un valor numérico.")
            if not math.isfinite(value):
                raise ValueError("El valor numérico no es válido.")
            if action == "seek" and not 0 <= value <= session.engine.duration:
                raise ValueError("La posición está fuera de la duración del MIDI.")
            if action == "speed" and not 0.25 <= value <= 2.5:
                raise ValueError("La velocidad debe estar entre 0.25 y 2.5.")
        if action in ("play", "restart", "play_repeat"):
            target_repeat = action == "play_repeat"
            delay_after_stop = bool(getattr(self, "piano_delay_after_stop", False))
            force_delay = action == "restart" or delay_after_stop
            if action == "restart":
                session.seek(0)
            if self.execution_mode:
                session.start(
                    delayed=force_delay,
                    delay_seconds=self.piano_start_delay_seconds()
                )
            elif not self.execute_scenes(notify=False):
                raise ValueError("No se pudo iniciar la salida de escenas.")
            self._set_piano_repeat_active(target_repeat)
            self.piano_delay_after_stop = False
            if self.piano_dialog is not None:
                self.piano_dialog.window.grab_release()
        elif action == "pause":
            session.pause()
            self._set_piano_repeat_active(False)
        elif action == "stop":
            session.stop()
            self.piano_delay_after_stop = True
            self._set_piano_repeat_active(False)
        elif action == "seek":
            session.seek(value)
        elif action == "speed":
            session.set_speed(value)
        elif action == "sound":
            if not isinstance(value, bool):
                raise ValueError("El sonido necesita un valor booleano.")
            session.set_sound(value)
            session.save_project()
        elif action == "metronome_enabled":
            if not isinstance(value, bool):
                raise ValueError("El metrónomo necesita un valor booleano.")
            session.set_metronome_enabled(value)
            session.save_project()
        elif action == "metronome_subdivision":
            if not isinstance(value, str):
                raise ValueError("La subdivisión del metrónomo debe ser texto.")
            session.set_metronome_subdivision(value)
            session.save_project()
        elif action == "metronome_bpm":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("El BPM del metrónomo necesita un valor numérico.")
            if not math.isfinite(value):
                raise ValueError("El BPM del metrónomo no es válido.")
            rounded_bpm = int(round(float(value)))
            if not session.METRONOME_BPM_MIN <= rounded_bpm <= session.METRONOME_BPM_MAX:
                raise ValueError(
                    "El BPM del metrónomo debe estar entre "
                    f"{session.METRONOME_BPM_MIN} y {session.METRONOME_BPM_MAX}."
                )
            session.set_metronome_bpm(rounded_bpm)
            session.save_project()
        elif action == "metronome_sync":
            session.sync_metronome_tempo()
            session.save_project()
        else:
            raise ValueError("Comando MIDI no válido.")
        self.redraw()
        return self._piano_state_payload()

    def _ensure_score_editor_runtime(self):
        if not hasattr(self, "score_editor_session") or self.score_editor_session is None:
            self.score_editor_session = PianoSession()
        if not hasattr(self, "score_editor_playback_mode"):
            self.score_editor_playback_mode = "edit"
        if not hasattr(self, "score_editor_visual_until"):
            self.score_editor_visual_until = 0.0
        if not hasattr(self, "score_editor_force_visual"):
            self.score_editor_force_visual = False
        if not hasattr(self, "score_editor_step_pause_after"):
            self.score_editor_step_pause_after = None

    def _cancel_score_editor_step_pause(self):
        self._ensure_score_editor_runtime()
        if self.score_editor_step_pause_after is None:
            return
        if hasattr(self, "root") and self.root is not None:
            try:
                self.root.after_cancel(self.score_editor_step_pause_after)
            except Exception:
                pass
        self.score_editor_step_pause_after = None

    def _schedule_score_editor_step_pause(self, delay_ms=140):
        self._cancel_score_editor_step_pause()
        if not hasattr(self, "root") or self.root is None:
            self.score_editor_session.pause()
            return

        def finish():
            self.score_editor_step_pause_after = None
            self.score_editor_session.pause()
            if hasattr(self, "redraw"):
                self.redraw()

        self.score_editor_step_pause_after = self.root.after(
            max(1, int(delay_ms)),
            finish
        )

    def _sync_score_editor_settings(self):
        self._ensure_score_editor_runtime()
        snapshot = self.piano_session.settings.to_dict()
        self.score_editor_session.settings.update(**snapshot)

    def _score_editor_mode_active(self):
        self._ensure_score_editor_runtime()
        return self.score_editor_playback_mode == "playback"

    def _score_editor_visual_active(self):
        self._ensure_score_editor_runtime()
        if bool(getattr(self, "execution_mode", False)):
            return False
        if bool(self.score_editor_force_visual):
            return True
        if self._score_editor_mode_active() and self.score_editor_session.loaded:
            return True
        return (
            self.score_editor_session.loaded
            and time.perf_counter() < float(self.score_editor_visual_until or 0.0)
        )

    def get_score_editor_playback_state(self):
        self._ensure_score_editor_runtime()
        session_state = self.score_editor_session.get_state()
        return {
            "mode": self.score_editor_playback_mode,
            "loaded": bool(session_state.get("loaded")),
            "position": float(session_state.get("position", 0.0)),
            "duration": float(session_state.get("duration", 0.0)),
            "playing": bool(session_state.get("playing")),
            "speed": float(session_state.get("speed", 1.0)),
            "sound_enabled": bool(session_state.get("sound_enabled")),
            "error": session_state.get("error", ""),
            "step_seconds": float(self.score_editor_session.minimum_step_seconds())
        }

    def score_editor_playback_command(self, action, score_data=None, value=None, mode=None):
        self._ensure_score_editor_runtime()
        if mode not in (None, "edit", "playback"):
            raise ValueError("Modo de reproducción de partitura no válido.")

        if mode is not None and mode != self.score_editor_playback_mode:
            self.score_editor_playback_mode = mode
            if mode != "playback":
                self._cancel_score_editor_step_pause()
                self.score_editor_session.pause()
                self.score_editor_visual_until = 0.0

        if score_data is not None:
            if not isinstance(score_data, dict):
                raise ValueError("Los datos de partitura del editor no son válidos.")
            self._sync_score_editor_settings()
            self.score_editor_session.set_transient_score(
                score_data,
                keep_position=True,
                keep_playback=True
            )

        session = self.score_editor_session
        normalized_action = str(action or "state").strip().lower()
        if normalized_action not in (
            "state",
            "sync",
            "play",
            "pause",
            "stop",
            "seek",
            "step_forward",
            "step_back",
            "pulse_at",
            "set_visual",
            "close"
        ):
            raise ValueError("Comando de reproducción de partitura no válido.")

        if normalized_action == "close":
            self._cancel_score_editor_step_pause()
            session.stop()
            self.score_editor_playback_mode = "edit"
            self.score_editor_visual_until = 0.0
            self.score_editor_force_visual = False
            if hasattr(self, "redraw"):
                self.redraw()
            return self.get_score_editor_playback_state()

        if not session.loaded and normalized_action not in ("state", "sync"):
            raise ValueError("No hay notas en el editor para reproducir.")

        if normalized_action == "play":
            self._cancel_score_editor_step_pause()
            self._sync_score_editor_settings()
            session.start(delayed=False)
            self.score_editor_visual_until = 0.0
        elif normalized_action == "pause":
            self._cancel_score_editor_step_pause()
            session.pause()
            self.score_editor_visual_until = 0.0
        elif normalized_action == "stop":
            self._cancel_score_editor_step_pause()
            session.stop()
            self.score_editor_visual_until = 0.0
        elif normalized_action == "seek":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("La posición del editor debe ser numérica.")
            if not math.isfinite(value):
                raise ValueError("La posición del editor no es válida.")
            duration = float(session.engine.duration)
            if not 0.0 <= float(value) <= duration:
                raise ValueError("La posición del editor está fuera de rango.")
            self._cancel_score_editor_step_pause()
            session.seek(float(value))
            self.score_editor_visual_until = 0.0
        elif normalized_action == "step_forward":
            self._cancel_score_editor_step_pause()
            step_seconds = max(0.01, float(session.minimum_step_seconds()))
            current = float(session.get_state().get("position", 0.0))
            target = min(float(session.engine.duration), current + step_seconds)
            session.pause()
            session.seek(target)
            active_pitches = session.active_pitches_at(target)
            if active_pitches:
                self._sync_score_editor_settings()
                session.start(delayed=False)
                self._schedule_score_editor_step_pause(150)
            self.score_editor_visual_until = 0.0
        elif normalized_action == "step_back":
            self._cancel_score_editor_step_pause()
            step_seconds = max(0.01, float(session.minimum_step_seconds()))
            current = float(session.get_state().get("position", 0.0))
            target = max(0.0, current - step_seconds)
            session.pause()
            session.seek(target)
            self.score_editor_visual_until = 0.0
        elif normalized_action == "pulse_at":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("La posición del pulso debe ser numérica.")
            if not math.isfinite(value):
                raise ValueError("La posición del pulso no es válida.")
            duration = float(session.engine.duration)
            target = max(0.0, min(duration, float(value)))
            self._cancel_score_editor_step_pause()
            session.pause()
            session.seek(target)
            active_pitches = session.active_pitches_at(target)
            if active_pitches:
                self._sync_score_editor_settings()
                session.start(delayed=False)
                self._schedule_score_editor_step_pause(180)
            self.score_editor_visual_until = time.perf_counter() + 0.7
        elif normalized_action == "set_visual":
            if not isinstance(value, bool):
                raise ValueError("El modo visual del editor debe ser booleano.")
            self.score_editor_force_visual = bool(value)
            if not self.score_editor_force_visual and not self._score_editor_mode_active():
                self.score_editor_visual_until = 0.0
        if hasattr(self, "redraw"):
            self.redraw()
        return self.get_score_editor_playback_state()

    def assign_piano_surface(self, scene, face_index, role):
        if role not in ("piano_keyboard", "piano_anticipation"):
            raise ValueError("Tipo de superficie MIDI no válido.")
        if scene not in self.scenes:
            raise ValueError("La escena seleccionada ya no existe.")
        if face_index is not None and not 0 <= face_index < len(scene.faces):
            raise ValueError("La cara seleccionada ya no existe.")

        for current_scene in self.scenes:
            for face in current_scene.faces:
                if face.content_source == role:
                    face.content_source = None

        if face_index is not None:
            face = scene.faces[face_index]
            face.filename = ""
            face.load_file()
            face.content_source = role
            face.cached_warp_key = None
            self.selected_face = face

        self.save_project(notify=False)
        self.redraw()
        if self.player_windows and not self.execution_mode:
            self.show_edit_outputs()

    def create_piano_surface(self, role, scene):
        if role not in ("piano_keyboard", "piano_anticipation"):
            raise ValueError("Tipo de superficie MIDI no válido.")
        if scene not in self.scenes:
            raise ValueError("La escena seleccionada ya no existe.")

        existing = next(
            (
                face for current_scene in self.scenes
                for face in current_scene.faces
                if face.content_source == role
            ),
            None
        )
        if existing is not None:
            for current_scene in self.scenes:
                if existing in current_scene.faces and current_scene is not scene:
                    current_scene.faces.remove(existing)
                    scene.faces.append(existing)
                    break
            for current_scene in self.scenes:
                for face in current_scene.faces:
                    if face is not existing and face.content_source == role:
                        face.content_source = None
            existing.content_source = role
            self.selected_face = existing
            existing.cached_warp_key = None
            self.save_project(notify=False)
            self.redraw()
            if self.player_windows and not self.execution_mode:
                self.show_edit_outputs()
            return

        width, height = self.get_scene_space(scene)
        if role == "piano_keyboard":
            left, top, right, bottom = (
                width * 0.05, height * 0.60, width * 0.95, height * 0.96
            )
        else:
            left, top, right, bottom = (
                width * 0.15, height * 0.08, width * 0.85, height * 0.45
            )
        face = Face(
            points=[
                [int(left), int(top)],
                [int(right), int(top)],
                [int(right), int(bottom)],
                [int(left), int(bottom)]
            ],
            content_source=role
        )
        scene.faces.append(face)
        if scene is self.current_scene:
            self.selected_face = face
        self.save_project(notify=False)
        self.redraw()
        if self.player_windows and not self.execution_mode:
            self.show_edit_outputs()

    def update_camera_debug_window(self):

        if self.camera_debug_window is None:
            return

        try:
            if not self.camera_debug_window.winfo_exists():
                self.camera_debug_window = None
                self.camera_debug_label = None
                self.camera_debug_photo = None
                return
        except Exception:
            self.camera_debug_window = None
            self.camera_debug_label = None
            self.camera_debug_photo = None
            return

        frame = self.vision_backend.get_debug_frame()

        if frame is None:
            placeholder = np.zeros((540, 900, 3), dtype=np.uint8)
            cv2.putText(
                placeholder,
                "Sin señal de cámara. Conectá la cámara desde Config juego.",
                (28, 52),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (220, 220, 220),
                2,
                cv2.LINE_AA
            )
            frame = placeholder

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(rgb)
        image.thumbnail((1280, 840))
        photo = ImageTk.PhotoImage(image=image)
        self.camera_debug_photo = photo

        if self.camera_debug_label is not None:
            self.camera_debug_label.configure(image=photo)

        if self.camera_debug_window is not None:
            self.camera_debug_window.after(80, self.update_camera_debug_window)

    # =========================================================
    # OBTENER FRAME
    # =========================================================

    def get_face_frame(
        self,
        face,
        playback=False,
        target_width=None,
        target_height=None
    ):

        if face.content_source:

            frame_width = max(2, int(target_width or 640))
            frame_height = max(2, int(target_height or 360))
            piano_playback = bool(playback)
            session = self.piano_session
            if (
                face.content_source in ("piano_keyboard", "piano_anticipation")
                and self._score_editor_visual_active()
            ):
                session = self.score_editor_session
                piano_playback = True
            frame = session.get_frame(
                face.content_source,
                frame_width,
                frame_height,
                playback=piano_playback
            )

        elif face.is_animated:

            frame = face.get_current_frame(
                playback=playback
            )

        else:

            frame = face.image

        if frame is None:
            return None

        if target_width and target_height:

            source_height, source_width = frame.shape[:2]

            if face.rotation_degrees in (90, 270):
                useful_width = target_height
                useful_height = target_width
            else:
                useful_width = target_width
                useful_height = target_height

            scale = min(
                max(
                    useful_width / source_width,
                    useful_height / source_height
                ) * 1.1,
                1.0
            )

            if scale < 1.0:

                frame = cv2.resize(
                    frame,
                    (
                        max(int(source_width * scale), 2),
                        max(int(source_height * scale), 2)
                    ),
                    interpolation=cv2.INTER_AREA
                )

        if face.flip_x and face.flip_y:
            frame = cv2.flip(
                frame,
                -1
            )

        elif face.flip_x:

            frame = cv2.flip(
                frame,
                1
            )

        elif face.flip_y:

            frame = cv2.flip(
                frame,
                0
            )

        if face.rotation_degrees:

            height, width = frame.shape[:2]
            matrix = cv2.getRotationMatrix2D(
                (width / 2, height / 2),
                face.rotation_degrees,
                1
            )
            cosine = abs(matrix[0, 0])
            sine = abs(matrix[0, 1])
            rotated_width = int(height * sine + width * cosine)
            rotated_height = int(height * cosine + width * sine)
            matrix[0, 2] += rotated_width / 2 - width / 2
            matrix[1, 2] += rotated_height / 2 - height / 2
            frame = cv2.warpAffine(
                frame,
                matrix,
                (rotated_width, rotated_height)
            )

        return frame

    def apply_face_depth(self, frame, face):

        if face.depth_point is None:
            return frame

        depth_x, depth_y = face.depth_point
        direction_x = depth_x - 0.5
        direction_y = depth_y - 0.5
        distance = (direction_x ** 2 + direction_y ** 2) ** 0.5

        if distance < 0.001:
            return frame

        direction_x /= distance
        direction_y /= distance
        strength = min(distance / 0.5, 0.9)
        frame_height, frame_width = frame.shape[:2]
        grid_x, grid_y = np.meshgrid(
            np.linspace(0, 1, frame_width, dtype=np.float32),
            np.linspace(0, 1, frame_height, dtype=np.float32)
        )
        centered_x = grid_x - 0.5
        centered_y = grid_y - 0.5

        if face.shape == "circle":
            radius = np.sqrt(centered_x ** 2 + centered_y ** 2) * 2
            falloff = np.clip(1 - radius ** 2, 0, 1)
        else:
            falloff = np.clip(
                1 - np.maximum(np.abs(centered_x), np.abs(centered_y)) * 2,
                0,
                1
            )

        displacement = strength * falloff * 0.18
        map_x = (grid_x - direction_x * displacement) * (frame_width - 1)
        map_y = (grid_y - direction_y * displacement) * (frame_height - 1)

        return cv2.remap(
            frame,
            map_x.astype(np.float32),
            map_y.astype(np.float32),
            cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REPLICATE
        )

    # =========================================================
    # CREAR IMAGEN DE LA ESCENA
    # =========================================================

    def render_scene(
        self,
        width,
        height,
        scene=None,
        playback=False,
        show_screen_border=False,
        show_game_guides=False
    ):

        output = np.zeros(
            (
                height,
                width,
                3
            ),
            dtype=np.uint8
        )

        if scene is None:

            scene = self.current_scene

        if scene is None:
            return output

        editor_width, editor_height = self.get_scene_space(
            scene
        )

        scale = min(
            width / editor_width,
            height / editor_height
        )
        offset_x = (width - editor_width * scale) / 2
        offset_y = (height - editor_height * scale) / 2
        orientation = self.get_scene_orientation(scene)

        def to_output(point):

            x, y = point

            if orientation in (
                "horizontal_inverted",
                "vertical_inverted"
            ):

                x = editor_width - x
                y = editor_height - y

            return [
                offset_x + x * scale,
                offset_y + y * scale
            ]

        if playback:
            self.render_game_layer(
                output,
                scene,
                width,
                height,
                playback=playback
            )

        guide_faces = []

        for face in scene.faces:

            destination_points = np.float32([
                to_output(point)
                for point in face.points
            ])

            polygon = np.int32(
                np.round(destination_points)
            )

            x, y, roi_width, roi_height = cv2.boundingRect(
                polygon
            )

            x0 = max(x, 0)
            y0 = max(y, 0)
            x1 = min(x + roi_width, width)
            y1 = min(y + roi_height, height)

            if x1 <= x0 or y1 <= y0:
                continue

            if show_screen_border:
                guide_faces.append((face, destination_points))

            # Cachea caras estáticas para evitar recalcular perspectiva cada frame.
            can_cache = (
                (not face.is_animated and not face.content_source)
                or
                (face.is_animated and not playback and not face.content_source)
            )

            destination_key = tuple(
                tuple(
                    round(float(value), 3)
                    for value in point
                )
                for point in destination_points
            )

            cache_key = (
                width,
                height,
                face.filename,
                face.flip_x,
                face.flip_y,
                face.rotation_degrees,
                face.shape,
                tuple(face.depth_point) if face.depth_point else None,
                face.content_source,
                face.is_animated,
                playback,
                destination_key
            )

            if (
                can_cache
                and face.cached_warp_key == cache_key
                and face.cached_warped is not None
                and face.cached_mask is not None
                and face.cached_roi is not None
            ):

                warped = face.cached_warped
                mask = face.cached_mask
                x0, y0, x1, y1 = face.cached_roi

            else:

                frame = self.get_face_frame(
                    face,
                    playback=playback,
                    target_width=x1 - x0,
                    target_height=y1 - y0
                )

                if frame is None:
                    continue

                frame = self.apply_face_depth(frame, face)

                frame_height, frame_width = frame.shape[:2]

                if frame_width <= 0 or frame_height <= 0:
                    continue

                source_points = np.float32([
                    [0, 0],
                    [frame_width - 1, 0],
                    [frame_width - 1, frame_height - 1],
                    [0, frame_height - 1]
                ])

                local_destination_points = destination_points - np.float32([
                    x0,
                    y0
                ])

                matrix = cv2.getPerspectiveTransform(
                    source_points,
                    local_destination_points
                )

                warped = cv2.warpPerspective(
                    frame,
                    matrix,
                    (
                        x1 - x0,
                        y1 - y0
                    )
                )

                mask = np.zeros(
                    (
                        y1 - y0,
                        x1 - x0
                    ),
                    dtype=np.uint8
                )

                local_polygon = np.int32(
                    np.round(local_destination_points)
                )

                cv2.fillConvexPoly(
                    mask,
                    local_polygon,
                    255
                )

                if face.shape == "circle":

                    source_mask = np.zeros(
                        (
                            frame_height,
                            frame_width
                        ),
                        dtype=np.uint8
                    )

                    cv2.ellipse(
                        source_mask,
                        (
                            frame_width // 2,
                            frame_height // 2
                        ),
                        (
                            frame_width // 2,
                            frame_height // 2
                        ),
                        0,
                        0,
                        360,
                        255,
                        -1
                    )

                    circular_mask = cv2.warpPerspective(
                        source_mask,
                        matrix,
                        (
                            x1 - x0,
                            y1 - y0
                        )
                    )

                    mask = cv2.bitwise_and(
                        mask,
                        circular_mask
                    )

                mask = mask == 255

                if can_cache:

                    face.cached_warp_key = cache_key
                    face.cached_warped = warped
                    face.cached_mask = mask
                    face.cached_roi = (
                        x0,
                        y0,
                        x1,
                        y1
                    )

            output_roi = output[
                y0:y1,
                x0:x1
            ]

            output_roi[
                mask
            ] = warped[
                mask
            ]

        if show_screen_border:

            guide_color = (255, 255, 255)

            for face, guide_points in guide_faces:

                polygon = np.int32(
                    np.round(guide_points)
                )
                cv2.polylines(
                    output,
                    [polygon],
                    True,
                    guide_color,
                    2,
                    cv2.LINE_AA
                )

                for point in polygon:
                    cv2.circle(
                        output,
                        tuple(point),
                        8,
                        (0, 0, 255),
                        -1,
                        cv2.LINE_AA
                    )
                    cv2.circle(
                        output,
                        tuple(point),
                        8,
                        guide_color,
                        2,
                        cv2.LINE_AA
                    )

                if face.shape == "circle":

                    guide_matrix = cv2.getPerspectiveTransform(
                        np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]),
                        guide_points
                    )

                    for radius in (0.25, 0.5, 0.75, 1.0):
                        source_circle = np.float32([[
                            [
                                0.5 + math.cos(math.tau * step / 32) * radius * 0.5,
                                0.5 + math.sin(math.tau * step / 32) * radius * 0.5
                            ]
                            for step in range(33)
                        ]])
                        projected_circle = cv2.perspectiveTransform(
                            source_circle,
                            guide_matrix
                        ).astype(np.int32)
                        cv2.polylines(
                            output,
                            [projected_circle],
                            False,
                            guide_color,
                            1,
                            cv2.LINE_AA
                        )

                    center = cv2.perspectiveTransform(
                        np.float32([[[0.5, 0.5]]]),
                        guide_matrix
                    )[0][0].astype(np.int32)

                    for step in range(8):
                        angle = math.tau * step / 8
                        edge = cv2.perspectiveTransform(
                            np.float32([[[
                                0.5 + math.cos(angle) * 0.5,
                                0.5 + math.sin(angle) * 0.5
                            ]]]),
                            guide_matrix
                        )[0][0].astype(np.int32)
                        cv2.line(output, center, edge, guide_color, 1, cv2.LINE_AA)

                else:

                    for fraction in (0.25, 0.5, 0.75):
                        top = guide_points[0] + (guide_points[1] - guide_points[0]) * fraction
                        bottom = guide_points[3] + (guide_points[2] - guide_points[3]) * fraction
                        left = guide_points[0] + (guide_points[3] - guide_points[0]) * fraction
                        right = guide_points[1] + (guide_points[2] - guide_points[1]) * fraction
                        cv2.line(output, top.astype(np.int32), bottom.astype(np.int32), guide_color, 1, cv2.LINE_AA)
                        cv2.line(output, left.astype(np.int32), right.astype(np.int32), guide_color, 1, cv2.LINE_AA)

            self.draw_game_guides_on_output(
                output,
                scene,
                to_output
            )

            cv2.rectangle(
                output,
                (
                    int(round(offset_x)),
                    int(round(offset_y))
                ),
                (
                    int(round(offset_x + editor_width * scale)) - 1,
                    int(round(offset_y + editor_height * scale)) - 1
                ),
                (255, 255, 255),
                2
            )

        elif show_game_guides:

            self.draw_game_guides_on_output(
                output,
                scene,
                to_output
            )

        return output

    def get_scene_space(
        self,
        scene=None
    ):

        if scene is None:

            scene = self.current_scene

        if scene is not None:

            return self.get_target_scene_space(
                scene
            )

        width = int(self.canvas_width)
        height = int(self.canvas_height)

        if width <= 1:
            width = 1280

        if height <= 1:
            height = 720

        return width, height

    def get_editor_transform(
        self,
        scene=None
    ):

        scene_width, scene_height = self.get_scene_space(
            scene
        )

        canvas_width = max(
            int(self.canvas_width),
            1
        )

        canvas_height = max(
            int(self.canvas_height),
            1
        )

        scale = min(
            canvas_width / scene_width,
            canvas_height / scene_height
        )

        return scale, scale, scene_width, scene_height

    def scene_to_canvas_point(
        self,
        x,
        y,
        scene=None
    ):

        scale_x, scale_y, _, _ = self.get_editor_transform(
            scene
        )

        scene_width, scene_height = self.get_scene_space(scene)
        offset_x = (self.canvas_width - scene_width * scale_x) / 2
        offset_y = (self.canvas_height - scene_height * scale_y) / 2

        if self.get_scene_orientation(scene) in (
            "horizontal_inverted",
            "vertical_inverted"
        ):

            x = scene_width - x
            y = scene_height - y

        return offset_x + x * scale_x, offset_y + y * scale_y

    def canvas_to_scene_point(
        self,
        x,
        y,
        scene=None
    ):

        scale_x, scale_y, scene_width, scene_height = self.get_editor_transform(
            scene
        )

        offset_x = (self.canvas_width - scene_width * scale_x) / 2
        offset_y = (self.canvas_height - scene_height * scale_y) / 2
        scene_x = int(round((x - offset_x) / scale_x))
        scene_y = int(round((y - offset_y) / scale_y))

        if self.get_scene_orientation(scene) in (
            "horizontal_inverted",
            "vertical_inverted"
        ):

            scene_x = scene_width - scene_x
            scene_y = scene_height - scene_y

        scene_x = min(
            max(scene_x, 0),
            scene_width - 1
        )

        scene_y = min(
            max(scene_y, 0),
            scene_height - 1
        )

        return scene_x, scene_y

    # =========================================================
    # EDITOR
    # =========================================================

    def redraw(self):

        if not hasattr(
            self,
            "canvas"
        ):
            return

        self.canvas.delete(
            "face_image"
        )

        self.canvas.delete(
            "face_border"
        )

        self.canvas.delete(
            "corner"
        )

        self.canvas.delete(
            "face_grid"
        )

        self.canvas.delete(
            "screen_border"
        )

        self.canvas_width = (
            self.canvas.winfo_width()
        )

        self.canvas_height = (
            self.canvas.winfo_height()
        )

        if self.canvas_width <= 1:
            return

        if self.canvas_height <= 1:
            return

        with self.web_lock:

            output = self.render_scene(
                self.canvas_width,
                self.canvas_height,
                self.current_scene,
                playback=self.execution_mode and self.piano_session.loaded,
                show_game_guides=True
            )

        output = cv2.cvtColor(
            output,
            cv2.COLOR_BGR2RGB
        )

        image = Image.fromarray(
            output
        )

        photo = ImageTk.PhotoImage(
            image
        )

        self.canvas.create_image(
            0,
            0,
            image=photo,
            anchor="nw",
            tags="face_image"
        )

        # Importante: conservar referencia
        self.canvas.photo = photo

        # Bordes y esquinas
        if self.current_scene:

            scale_x, scale_y, scene_width, scene_height = self.get_editor_transform(
                self.current_scene
            )
            offset_x = (self.canvas_width - scene_width * scale_x) / 2
            offset_y = (self.canvas_height - scene_height * scale_y) / 2

            self.canvas.create_rectangle(
                offset_x,
                offset_y,
                offset_x + scene_width * scale_x,
                offset_y + scene_height * scale_y,
                outline="white",
                width=2,
                tags="screen_border"
            )

            game = getattr(self.current_scene, "game_config", None)

            if game is not None:
                pass

            for face in self.current_scene.faces:

                points = []

                for x, y in face.points:

                    cx, cy = self.scene_to_canvas_point(
                        x,
                        y,
                        self.current_scene
                    )

                    points.extend([
                        cx,
                        cy
                    ])

                is_selected_face = (
                    face == self.selected_face
                    and not self.execution_mode
                )
                color = "#ffd43b" if is_selected_face else "white"
                guide_color = "#ffd43b" if is_selected_face else "white"
                border_width = 3 if is_selected_face else 2

                self.canvas.create_polygon(
                    points,
                    outline=color,
                    width=border_width,
                    fill="",
                    tags="face_border"
                )

                canvas_points = [
                    (points[index], points[index + 1])
                    for index in range(0, len(points), 2)
                ]

                if is_selected_face and not self.execution_mode:
                    edge_pairs = (
                        (0, 1),
                        (1, 2),
                        (3, 2),
                        (0, 3)
                    )
                    for edge_index, (start_index, end_index) in enumerate(edge_pairs):
                        start_point = canvas_points[start_index]
                        end_point = canvas_points[end_index]
                        mid_x = (start_point[0] + end_point[0]) / 2
                        mid_y = (start_point[1] + end_point[1]) / 2
                        handle_half = 6
                        handle_fill = (
                            "#74c0fc"
                            if (
                                self.dragging_face_resize
                                and self.selected_edge == edge_index
                            )
                            else "#4dabf7"
                        )
                        self.canvas.create_rectangle(
                            mid_x - handle_half,
                            mid_y - handle_half,
                            mid_x + handle_half,
                            mid_y + handle_half,
                            fill=handle_fill,
                            outline="white",
                            width=1,
                            tags="face_edge_handle"
                        )

                if face.shape == "circle":

                    guide_matrix = cv2.getPerspectiveTransform(
                        np.float32([
                            [0, 0],
                            [1, 0],
                            [1, 1],
                            [0, 1]
                        ]),
                        np.float32(face.points)
                    )

                    def guide_point(u, v):
                        projected = cv2.perspectiveTransform(
                            np.float32([[[u, v]]]),
                            guide_matrix
                        )[0][0]
                        return self.scene_to_canvas_point(
                            projected[0],
                            projected[1],
                            self.current_scene
                        )

                    for radius in (0.25, 0.5, 0.75, 1.0):
                        circle_points = []

                        for step in range(33):
                            angle = math.tau * step / 32
                            circle_points.extend(guide_point(
                                0.5 + math.cos(angle) * radius * 0.5,
                                0.5 + math.sin(angle) * radius * 0.5
                            ))

                        self.canvas.create_line(
                            circle_points,
                            fill=guide_color,
                            width=1,
                            tags="face_grid"
                        )

                    for step in range(8):
                        angle = math.tau * step / 8
                        self.canvas.create_line(
                            guide_point(0.5, 0.5),
                            guide_point(
                                0.5 + math.cos(angle) * 0.5,
                                0.5 + math.sin(angle) * 0.5
                            ),
                            fill=guide_color,
                            width=1,
                            tags="face_grid"
                        )

                else:

                    for fraction in (0.25, 0.5, 0.75):

                        top = (
                            canvas_points[0][0] + (canvas_points[1][0] - canvas_points[0][0]) * fraction,
                            canvas_points[0][1] + (canvas_points[1][1] - canvas_points[0][1]) * fraction
                        )
                        bottom = (
                            canvas_points[3][0] + (canvas_points[2][0] - canvas_points[3][0]) * fraction,
                            canvas_points[3][1] + (canvas_points[2][1] - canvas_points[3][1]) * fraction
                        )
                        left = (
                            canvas_points[0][0] + (canvas_points[3][0] - canvas_points[0][0]) * fraction,
                            canvas_points[0][1] + (canvas_points[3][1] - canvas_points[0][1]) * fraction
                        )
                        right = (
                            canvas_points[1][0] + (canvas_points[2][0] - canvas_points[1][0]) * fraction,
                            canvas_points[1][1] + (canvas_points[2][1] - canvas_points[1][1]) * fraction
                        )

                        self.canvas.create_line(
                            top,
                            bottom,
                            fill=guide_color,
                            width=1,
                            tags="face_grid"
                        )
                        self.canvas.create_line(
                            left,
                            right,
                            fill=guide_color,
                            width=1,
                            tags="face_grid"
                        )

                if face.content_source:
                    label = (
                        "Teclado MIDI"
                        if face.content_source == "piano_keyboard"
                        else "Anticipación MIDI"
                    )
                    self.canvas.create_text(
                        min(point[0] for point in canvas_points) + 8,
                        min(point[1] for point in canvas_points) + 8,
                        text=label,
                        fill="#f1fa8c",
                        anchor="nw",
                        font=("Arial", 10, "bold"),
                        tags="piano_surface_label"
                    )

                if is_selected_face:

                    if face.depth_point is not None:

                        left_scene = self.get_face_normalized_scene_point(
                            face,
                            0,
                            0.5
                        )
                        right_scene = self.get_face_normalized_scene_point(
                            face,
                            1,
                            0.5
                        )
                        left_canvas = self.scene_to_canvas_point(
                            left_scene[0],
                            left_scene[1],
                            self.current_scene
                        )
                        right_canvas = self.scene_to_canvas_point(
                            right_scene[0],
                            right_scene[1],
                            self.current_scene
                        )
                        depth_canvas = self.get_face_depth_canvas_point(face)
                        depth_color = (
                            "#ff9f1c"
                            if face.depth_point[1] < 0.5
                            else "#8e7dff"
                        )

                        self.canvas.create_line(
                            left_canvas,
                            right_canvas,
                            fill="#ffffff",
                            width=1,
                            dash=(4, 4),
                            tags="depth_guide"
                        )
                        self.canvas.create_oval(
                            depth_canvas[0] - 9,
                            depth_canvas[1] - 9,
                            depth_canvas[0] + 9,
                            depth_canvas[1] + 9,
                            fill=depth_color,
                            outline="white",
                            width=2,
                            tags="depth_guide"
                        )

                if not self.execution_mode:
                    for x, y in face.points:

                        cx, cy = self.scene_to_canvas_point(
                            x,
                            y,
                            self.current_scene
                        )

                        radius = 9 if is_selected_face else 7
                        corner_fill = "#ffd43b" if is_selected_face else "red"

                        self.canvas.create_oval(
                            cx - radius,
                            cy - radius,
                            cx + radius,
                            cy + radius,
                            fill=corner_fill,
                            outline="white",
                            width=2,
                            tags="corner"
                        )

                self.canvas.tag_raise("screen_border")

    # =========================================================
    # MOUSE
    # =========================================================

    def find_face_at(
        self,
        x,
        y
    ):

        if self.current_scene is None:
            return None

        scene_x, scene_y = self.canvas_to_scene_point(
            x,
            y,
            self.current_scene
        )

        for face in reversed(
            self.current_scene.faces
        ):

            if self.point_in_polygon(
                scene_x,
                scene_y,
                face.points
            ):

                return face

        return None

    def add_edit_tools_to_menu(
        self,
        menu,
        include_game_config=True,
        include_camera=True
    ):

        menu.add_command(
            label="Web",
            command=self.start_web_server
        )
        menu.add_command(
            label="+ Cara",
            command=self.add_face
        )
        menu.add_command(
            label="+ Círculo",
            command=self.add_circular_face
        )
        menu.add_command(
            label="+ Juego",
            command=self.add_game_area
        )
        if include_game_config:
            menu.add_command(
                label="Config juego",
                command=self.configure_selected_game
            )
        if include_camera:
            menu.add_command(
                label="Cámara",
                command=self.open_camera_debug_window
            )
        menu.add_command(
            label="Galería",
            command=lambda: self.open_gallery("add")
        )
        menu.add_command(
            label="Archivo",
            command=self.change_face_file
        )

    def show_canvas_tools_menu(
        self,
        event=None
    ):

        if self.is_execution_mode():
            self.warn_execution_mode()
            return

        menu = tk.Menu(self.root, tearoff=0)
        self.add_edit_tools_to_menu(menu)

        if event is not None:
            x_root = event.x_root
            y_root = event.y_root
        else:
            self.root.update_idletasks()
            x_root = self.add_tools_button.winfo_rootx()
            y_root = (
                self.add_tools_button.winfo_rooty()
                + self.add_tools_button.winfo_height()
            )

        try:
            menu.tk_popup(x_root, y_root)
        finally:
            menu.grab_release()

    def show_face_context_menu(
        self,
        event
    ):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        face = self.find_face_at(
            event.x,
            event.y
        )

        game = self.find_game_at(
            event.x,
            event.y
        )

        if game is not None:
            self.selected_game_scene = self.current_scene
            self.selected_game_corner = None
            self.selected_face = None
            self.selected_corner = None
            self.selected_edge = None
            self.dragging = False
            self.dragging_face_move = False
            self.dragging_face_resize = False
            self.face_last_drag_scene_point = None
            self.face_resize_start_points = None
            self.dragging_game = False
            self.redraw()

            menu = tk.Menu(self.root, tearoff=0)
            menu.add_command(
                label="Configurar juego",
                command=self.configure_selected_game
            )
            menu.add_command(
                label="Abrir vista de cámara",
                command=self.open_camera_debug_window
            )
            menu.add_separator()
            menu.add_command(
                label="Eliminar juego",
                command=self.delete_selected_game
            )
            menu.add_separator()
            self.add_edit_tools_to_menu(
                menu,
                include_game_config=False,
                include_camera=False
            )
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()
            return

        if face is None:
            self.show_canvas_tools_menu(event)
            return

        self.selected_face = face
        self.selected_corner = None
        self.selected_edge = None
        self.dragging = False
        self.dragging_face_move = False
        self.dragging_face_resize = False
        self.face_last_drag_scene_point = None
        self.face_resize_start_points = None

        self.redraw()

        menu = tk.Menu(
            self.root,
            tearoff=0
        )

        menu.add_command(
            label="Cambiar imagen o GIF",
            command=self.change_face_file
        )

        menu.add_command(
            label=(
                "Desactivar profundidad"
                if face.depth_point is not None
                else "Activar profundidad"
            ),
            command=self.toggle_selected_face_depth
        )

        menu.add_separator()

        menu.add_command(
            label=(
                "✓ Invertir en X"
                if face.flip_x
                else "Invertir en X"
            ),
            command=self.toggle_selected_face_flip_x
        )

        menu.add_command(
            label=(
                "✓ Invertir en Y"
                if face.flip_y
                else "Invertir en Y"
            ),
            command=self.toggle_selected_face_flip_y
        )

        menu.add_separator()

        menu.add_command(
            label="Rotar 5° a la izquierda",
            command=lambda: self.rotate_selected_face(5)
        )

        menu.add_command(
            label="Rotar 5° a la derecha",
            command=lambda: self.rotate_selected_face(-5)
        )

        menu.add_command(
            label="Rotar 90° a la izquierda",
            command=lambda: self.rotate_selected_face(90)
        )

        menu.add_command(
            label="Rotar 90° a la derecha",
            command=lambda: self.rotate_selected_face(-90)
        )

        menu.add_separator()

        menu.add_command(
            label="Eliminar cara",
            command=self.delete_selected_face
        )
        menu.add_separator()
        self.add_edit_tools_to_menu(menu)

        try:

            menu.tk_popup(
                event.x_root,
                event.y_root
            )

        finally:

            menu.grab_release()

    def mouse_down(
        self,
        event
    ):

        if self.is_execution_mode():
            return

        if self.current_scene is None:
            return

        game = getattr(self.current_scene, "game_config", None)

        if (
            game is not None
            and self.selected_game_scene == self.current_scene
        ):
            for index, (x, y) in enumerate(game.points):
                cx, cy = self.scene_to_canvas_point(
                    x,
                    y,
                    self.current_scene
                )
                distance = ((event.x - cx) ** 2 + (event.y - cy) ** 2) ** 0.5
                if distance < 20:
                    self.selected_game_corner = index
                    self.dragging_game = True
                    self.dragging = False
                    self.dragging_face_move = False
                    self.dragging_face_resize = False
                    self.face_last_drag_scene_point = None
                    self.face_resize_start_points = None
                    self.dragging_game_move = False
                    self.game_last_drag_scene_point = None
                    return

            hit_game = self.find_game_at(event.x, event.y)
            if hit_game is not None:
                self.selected_game_scene = self.current_scene
                self.selected_game_corner = None
                self.dragging_game = True
                self.dragging_game_move = True
                self.dragging = False
                self.dragging_depth = False
                self.dragging_face_move = False
                self.dragging_face_resize = False
                self.face_last_drag_scene_point = None
                self.face_resize_start_points = None
                self.selected_corner = None
                self.selected_edge = None
                self.selected_face = None
                self.game_last_drag_scene_point = self.canvas_to_scene_point(
                    event.x,
                    event.y,
                    self.current_scene
                )
                self.redraw()
                return

        # Buscar esquina
        if self.selected_face:

            if self.selected_face.depth_point is not None:

                depth_x, depth_y = self.get_face_depth_canvas_point(
                    self.selected_face
                )

                if ((event.x - depth_x) ** 2 + (event.y - depth_y) ** 2) ** 0.5 < 20:

                    self.dragging_depth = True
                    self.dragging = True
                    self.dragging_face_move = False
                    self.dragging_face_resize = False
                    self.face_last_drag_scene_point = None
                    self.face_resize_start_points = None
                    self.selected_edge = None

                    return

            for index, (
                x,
                y
            ) in enumerate(
                self.selected_face.points
            ):

                cx, cy = self.scene_to_canvas_point(
                    x,
                    y,
                    self.current_scene
                )

                distance = (
                    (event.x - cx) ** 2 +
                    (event.y - cy) ** 2
                ) ** 0.5

                if distance < 20:

                    self.selected_corner = index

                    self.dragging = True
                    self.dragging_face_move = False
                    self.dragging_face_resize = False
                    self.face_last_drag_scene_point = None
                    self.face_resize_start_points = None
                    self.selected_edge = None

                    return

            edge_index = self.find_selected_face_edge_at_canvas(
                event.x,
                event.y
            )
            if edge_index is not None:
                self.selected_corner = None
                self.selected_edge = edge_index
                self.dragging = True
                self.dragging_depth = False
                self.dragging_face_move = False
                self.dragging_face_resize = True
                self.face_last_drag_scene_point = None
                self.face_resize_start_points = [
                    [float(point[0]), float(point[1])]
                    for point in self.selected_face.points
                ]
                return

            scene_x, scene_y = self.canvas_to_scene_point(
                event.x,
                event.y,
                self.current_scene
            )
            if self.point_in_polygon(
                scene_x,
                scene_y,
                self.selected_face.points
            ):
                self.dragging = True
                self.dragging_depth = False
                self.selected_corner = None
                self.selected_edge = None
                self.dragging_face_move = True
                self.dragging_face_resize = False
                self.face_last_drag_scene_point = (
                    scene_x,
                    scene_y
                )
                self.face_resize_start_points = None
                return

        face = self.find_face_at(
            event.x,
            event.y
        )

        if face is not None:

            self.selected_face = face
            self.selected_game_scene = None
            self.selected_game_corner = None
            self.dragging_game = False

            self.selected_corner = None
            self.selected_edge = None
            self.dragging_face_move = False
            self.dragging_face_resize = False
            self.face_last_drag_scene_point = None
            self.face_resize_start_points = None

            self.redraw()

            return

        game = self.find_game_at(event.x, event.y)
        if game is not None:
            self.selected_game_scene = self.current_scene
            self.selected_game_corner = None
            self.selected_face = None
            self.selected_corner = None
            self.selected_edge = None
            self.dragging_game = False
            self.dragging_face_move = False
            self.dragging_face_resize = False
            self.face_last_drag_scene_point = None
            self.face_resize_start_points = None
            self.redraw()
            return

        self.selected_face = None
        self.selected_game_scene = None

        self.selected_corner = None
        self.selected_edge = None
        self.selected_game_corner = None
        self.dragging_face_move = False
        self.dragging_face_resize = False
        self.face_last_drag_scene_point = None
        self.face_resize_start_points = None

        self.redraw()

    def move_selected_face_within_scene(self, dx, dy):

        if self.selected_face is None or self.current_scene is None:
            return

        scene_width, scene_height = self.get_scene_space(
            self.current_scene
        )

        if scene_width <= 1 or scene_height <= 1:
            return

        min_x = min(point[0] for point in self.selected_face.points)
        max_x = max(point[0] for point in self.selected_face.points)
        min_y = min(point[1] for point in self.selected_face.points)
        max_y = max(point[1] for point in self.selected_face.points)

        limited_dx = min(
            max(dx, -min_x),
            (scene_width - 1) - max_x
        )
        limited_dy = min(
            max(dy, -min_y),
            (scene_height - 1) - max_y
        )

        if limited_dx == 0 and limited_dy == 0:
            return

        self.selected_face.points = [
            [
                int(round(x + limited_dx)),
                int(round(y + limited_dy))
            ]
            for x, y in self.selected_face.points
        ]

    @staticmethod
    def point_to_segment_distance(px, py, ax, ay, bx, by):

        segment_x = bx - ax
        segment_y = by - ay
        segment_length_squared = segment_x ** 2 + segment_y ** 2

        if segment_length_squared <= 1e-9:
            return ((px - ax) ** 2 + (py - ay) ** 2) ** 0.5

        projection = (
            ((px - ax) * segment_x + (py - ay) * segment_y)
            / segment_length_squared
        )
        projection = min(max(projection, 0.0), 1.0)
        closest_x = ax + segment_x * projection
        closest_y = ay + segment_y * projection
        return ((px - closest_x) ** 2 + (py - closest_y) ** 2) ** 0.5

    def find_selected_face_edge_at_canvas(self, canvas_x, canvas_y):

        if self.selected_face is None or self.current_scene is None:
            return None

        canvas_points = [
            self.scene_to_canvas_point(
                point[0],
                point[1],
                self.current_scene
            )
            for point in self.selected_face.points
        ]
        edge_pairs = (
            (0, 1),
            (1, 2),
            (3, 2),
            (0, 3)
        )
        hit_edge = None
        hit_distance = float("inf")

        for edge_index, (start_index, end_index) in enumerate(edge_pairs):
            start_point = canvas_points[start_index]
            end_point = canvas_points[end_index]
            distance = self.point_to_segment_distance(
                canvas_x,
                canvas_y,
                start_point[0],
                start_point[1],
                end_point[0],
                end_point[1]
            )
            if (
                distance <= FACE_EDGE_HIT_TOLERANCE_PX
                and distance < hit_distance
            ):
                hit_distance = distance
                hit_edge = edge_index

        return hit_edge

    @staticmethod
    def get_face_resize_definition(edge_index):

        definitions = {
            0: {
                "active": (0, 1),
                "opposite": (3, 2),
                "moved": ((0, 3), (1, 2))
            },
            1: {
                "active": (1, 2),
                "opposite": (0, 3),
                "moved": ((1, 0), (2, 3))
            },
            2: {
                "active": (3, 2),
                "opposite": (0, 1),
                "moved": ((3, 0), (2, 1))
            },
            3: {
                "active": (0, 3),
                "opposite": (1, 2),
                "moved": ((0, 1), (3, 2))
            }
        }
        return definitions.get(edge_index)

    @staticmethod
    def get_linear_t_bounds(anchor_value, delta_value, minimum, maximum):

        if abs(delta_value) <= 1e-9:
            if anchor_value < minimum or anchor_value > maximum:
                return None
            return -float("inf"), float("inf")

        first = (minimum - anchor_value) / delta_value
        second = (maximum - anchor_value) / delta_value
        return min(first, second), max(first, second)

    def resize_selected_face_from_edge(self, scene_x, scene_y):

        if (
            self.selected_face is None
            or self.current_scene is None
            or self.face_resize_start_points is None
            or self.selected_edge is None
        ):
            return

        definition = self.get_face_resize_definition(self.selected_edge)
        if definition is None:
            return

        start_points = np.float32(self.face_resize_start_points)

        active_start = start_points[definition["active"][0]]
        active_end = start_points[definition["active"][1]]
        opposite_start = start_points[definition["opposite"][0]]
        opposite_end = start_points[definition["opposite"][1]]

        active_mid = (active_start + active_end) * 0.5
        opposite_mid = (opposite_start + opposite_end) * 0.5
        axis = active_mid - opposite_mid
        axis_length_squared = float(np.dot(axis, axis))
        if axis_length_squared <= 1e-6:
            return

        pointer = np.float32([scene_x, scene_y])
        requested_t = float(
            np.dot(pointer - opposite_mid, axis)
            / axis_length_squared
        )
        base_size = axis_length_squared ** 0.5
        minimum_t = FACE_RESIZE_MIN_SIZE / max(base_size, 1e-6)
        minimum_t = max(minimum_t, 0.0)
        lower_t = minimum_t
        upper_t = float("inf")

        scene_width, scene_height = self.get_scene_space(self.current_scene)
        max_x = float(max(scene_width - 1, 0))
        max_y = float(max(scene_height - 1, 0))

        for moving_index, anchor_index in definition["moved"]:
            anchor_point = start_points[anchor_index]
            delta_point = start_points[moving_index] - anchor_point

            bounds_x = self.get_linear_t_bounds(
                float(anchor_point[0]),
                float(delta_point[0]),
                0.0,
                max_x
            )
            if bounds_x is None:
                return

            bounds_y = self.get_linear_t_bounds(
                float(anchor_point[1]),
                float(delta_point[1]),
                0.0,
                max_y
            )
            if bounds_y is None:
                return

            lower_t = max(lower_t, bounds_x[0], bounds_y[0])
            upper_t = min(upper_t, bounds_x[1], bounds_y[1])

        if lower_t > upper_t:
            return

        t = min(max(requested_t, lower_t), upper_t)
        updated_points = [
            [int(round(point[0])), int(round(point[1]))]
            for point in start_points
        ]

        for moving_index, anchor_index in definition["moved"]:
            anchor_point = start_points[anchor_index]
            delta_point = start_points[moving_index] - anchor_point
            moved_x = anchor_point[0] + delta_point[0] * t
            moved_y = anchor_point[1] + delta_point[1] * t
            updated_points[moving_index] = [
                min(max(int(round(moved_x)), 0), int(max_x)),
                min(max(int(round(moved_y)), 0), int(max_y))
            ]

        self.selected_face.points = updated_points

    def mouse_move(
        self,
        event
    ):

        if self.is_execution_mode():
            return

        if self.dragging_game and self.selected_game_scene == self.current_scene:

            game = getattr(self.current_scene, "game_config", None)
            if game is None:
                return

            scene_width, scene_height = self.get_scene_space(self.current_scene)
            scene_x, scene_y = self.canvas_to_scene_point(
                event.x,
                event.y,
                self.current_scene
            )

            if self.dragging_game_move:
                if self.game_last_drag_scene_point is None:
                    self.game_last_drag_scene_point = (scene_x, scene_y)
                    return
                dx = scene_x - self.game_last_drag_scene_point[0]
                dy = scene_y - self.game_last_drag_scene_point[1]
                moved = []
                for x, y in game.points:
                    moved.append([
                        min(max(x + dx, 0), scene_width - 1),
                        min(max(y + dy, 0), scene_height - 1)
                    ])
                game.points = moved
                self.game_last_drag_scene_point = (scene_x, scene_y)
                self.redraw()
                return

            if self.selected_game_corner is not None:
                game.points[self.selected_game_corner] = [
                    scene_x,
                    scene_y
                ]
                self.redraw()
                return

        if not self.dragging:
            return

        if self.selected_face is None:
            return

        if self.dragging_face_resize:
            scene_x, scene_y = self.canvas_to_scene_point(
                event.x,
                event.y,
                self.current_scene
            )
            self.resize_selected_face_from_edge(scene_x, scene_y)
            self.redraw()
            return

        if self.dragging_face_move:

            scene_x, scene_y = self.canvas_to_scene_point(
                event.x,
                event.y,
                self.current_scene
            )

            if self.face_last_drag_scene_point is None:
                self.face_last_drag_scene_point = (scene_x, scene_y)
                return

            dx = scene_x - self.face_last_drag_scene_point[0]
            dy = scene_y - self.face_last_drag_scene_point[1]
            self.move_selected_face_within_scene(dx, dy)
            self.face_last_drag_scene_point = (scene_x, scene_y)
            self.redraw()
            return

        if self.dragging_depth:

            scene_x, scene_y = self.canvas_to_scene_point(
                event.x,
                event.y,
                self.current_scene
            )

            self.selected_face.depth_point = self.get_face_depth_from_scene_point(
                self.selected_face,
                scene_x,
                scene_y
            )

            self.redraw()

            return

        if self.selected_corner is None:
            return

        scene_x, scene_y = self.canvas_to_scene_point(
            event.x,
            event.y,
            self.current_scene
        )

        self.selected_face.points[
            self.selected_corner
        ] = [
            scene_x,
            scene_y
        ]

        self.redraw()

    def mouse_up(
        self,
        event
    ):

        if self.is_execution_mode():
            return

        if self.dragging_game:
            self.dragging_game = False
            self.dragging_game_move = False
            self.game_last_drag_scene_point = None
            self.save_project(notify=False)

        self.dragging_face_move = False
        self.dragging_face_resize = False
        self.face_last_drag_scene_point = None
        self.face_resize_start_points = None
        self.selected_edge = None
        self.dragging = False
        self.dragging_depth = False
        self.save_project(notify=False)

    # =========================================================
    # GEOMETRÍA
    # =========================================================

    def get_face_depth_scene_point(self, face):

        if face.depth_point is None:
            return None

        return self.get_face_normalized_scene_point(
            face,
            face.depth_point[0],
            face.depth_point[1]
        )

    def get_game_normalized_scene_point(self, game, normalized_x, normalized_y):

        matrix = cv2.getPerspectiveTransform(
            np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]),
            np.float32(game.points)
        )
        point = cv2.perspectiveTransform(
            np.float32([[[normalized_x, normalized_y]]]),
            matrix
        )[0][0]

        return point[0], point[1]

    def get_game_aruco_markers(self, game):

        default_layout = {
            0: [0.08, 0.08],
            1: [0.92, 0.08],
            2: [0.08, 0.92]
        }
        markers = []
        layout = getattr(game, "aruco_layout", {}) or {}

        for marker_id in (0, 1, 2):
            marker_point = layout.get(
                str(marker_id),
                layout.get(marker_id, default_layout[marker_id])
            )

            if (
                not isinstance(marker_point, (list, tuple))
                or len(marker_point) != 2
            ):
                marker_point = default_layout[marker_id]

            marker_x = min(max(float(marker_point[0]), 0.0), 1.0)
            marker_y = min(max(float(marker_point[1]), 0.0), 1.0)
            markers.append((marker_id, [marker_x, marker_y]))

        return markers

    def get_game_aruco_scene_quad(self, game, marker_point, half_size=0.055):

        x, y = marker_point
        corners = [
            [x - half_size, y - half_size],
            [x + half_size, y - half_size],
            [x + half_size, y + half_size],
            [x - half_size, y + half_size]
        ]
        scene_quad = []

        for corner_x, corner_y in corners:
            corner_x = min(max(float(corner_x), 0.0), 1.0)
            corner_y = min(max(float(corner_y), 0.0), 1.0)
            scene_quad.append(
                self.get_game_normalized_scene_point(
                    game,
                    corner_x,
                    corner_y
                )
            )

        return scene_quad

    def get_game_aruco_marker_path(self, marker_id):

        return os.path.join(
            self.aruco_assets_dir,
            f"aruco_{marker_id}.png"
        )

    def regenerate_aruco_marker_files(
        self,
        marker_ids=(0, 1, 2, 3),
        size_px=1024,
        white_border_px=None
    ):

        if not hasattr(cv2, "aruco"):
            raise RuntimeError(
                "OpenCV no incluye módulo aruco en este entorno."
            )

        os.makedirs(
            self.aruco_assets_dir,
            exist_ok=True
        )

        dictionary = cv2.aruco.getPredefinedDictionary(
            cv2.aruco.DICT_4X4_50
        )
        if white_border_px is None:
            # Borde blanco grueso (quiet zone) integrado en la imagen.
            white_border_px = max(int(size_px * 0.16), 48)
        else:
            white_border_px = max(int(white_border_px), 0)

        saved_paths = []

        for marker_id in marker_ids:
            marker_id = int(marker_id)
            if marker_id < 0:
                continue

            if hasattr(cv2.aruco, "generateImageMarker"):
                marker_core = cv2.aruco.generateImageMarker(
                    dictionary,
                    marker_id,
                    int(size_px)
                )
            elif hasattr(cv2.aruco, "drawMarker"):
                marker_core = np.zeros(
                    (
                        int(size_px),
                        int(size_px)
                    ),
                    dtype=np.uint8
                )
                cv2.aruco.drawMarker(
                    dictionary,
                    marker_id,
                    int(size_px),
                    marker_core,
                    1
                )
            else:
                raise RuntimeError(
                    "Este OpenCV no soporta generación de marcadores ArUco."
                )

            marker_image = np.full(
                (
                    int(size_px) + white_border_px * 2,
                    int(size_px) + white_border_px * 2
                ),
                255,
                dtype=np.uint8
            )
            marker_image[
                white_border_px:white_border_px + int(size_px),
                white_border_px:white_border_px + int(size_px)
            ] = marker_core

            marker_path = self.get_game_aruco_marker_path(marker_id)
            written = cv2.imwrite(
                marker_path,
                marker_image
            )

            if not written:
                raise RuntimeError(
                    f"No se pudo guardar {os.path.basename(marker_path)}"
                )

            self.aruco_marker_cache.pop(
                marker_id,
                None
            )
            saved_paths.append(marker_path)

        return saved_paths

    def get_game_aruco_marker_image(self, marker_id):

        marker_path = self.get_game_aruco_marker_path(marker_id)

        if not os.path.isfile(marker_path):
            return None

        marker_mtime = os.path.getmtime(marker_path)
        cached = self.aruco_marker_cache.get(marker_id)

        if (
            cached is not None
            and cached.get("path") == marker_path
            and cached.get("mtime") == marker_mtime
            and cached.get("image") is not None
        ):

            return cached["image"]

        marker_image = cv2.imread(
            marker_path,
            cv2.IMREAD_UNCHANGED
        )

        if marker_image is None:
            return None

        if len(marker_image.shape) == 2:
            marker_image = cv2.cvtColor(
                marker_image,
                cv2.COLOR_GRAY2BGR
            )

        self.aruco_marker_cache[marker_id] = {
            "path": marker_path,
            "mtime": marker_mtime,
            "image": marker_image
        }

        return marker_image

    def warp_image_to_quad(self, output, source_image, destination_points):

        if source_image is None:
            return False

        destination_points = np.float32(destination_points)
        polygon = np.int32(np.round(destination_points))

        if polygon.shape[0] != 4:
            return False

        output_height, output_width = output.shape[:2]
        x, y, roi_width, roi_height = cv2.boundingRect(polygon)
        x0 = max(x, 0)
        y0 = max(y, 0)
        x1 = min(x + roi_width, output_width)
        y1 = min(y + roi_height, output_height)

        if x1 <= x0 or y1 <= y0:
            return False

        source_height, source_width = source_image.shape[:2]

        if source_width <= 1 or source_height <= 1:
            return False

        source_points = np.float32([
            [0, 0],
            [source_width - 1, 0],
            [source_width - 1, source_height - 1],
            [0, source_height - 1]
        ])

        local_destination = destination_points - np.float32([x0, y0])
        matrix = cv2.getPerspectiveTransform(
            source_points,
            local_destination
        )

        source_channels = (
            source_image.shape[2]
            if len(source_image.shape) > 2
            else 1
        )

        if source_channels >= 4:
            border_value = (0, 0, 0, 0)
        elif source_channels == 3:
            border_value = (0, 0, 0)
        else:
            border_value = 0

        warped = cv2.warpPerspective(
            source_image,
            matrix,
            (
                x1 - x0,
                y1 - y0
            ),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=border_value
        )

        polygon_mask = np.zeros(
            (
                y1 - y0,
                x1 - x0
            ),
            dtype=np.uint8
        )
        cv2.fillConvexPoly(
            polygon_mask,
            np.int32(np.round(local_destination)),
            255
        )

        output_roi = output[
            y0:y1,
            x0:x1
        ]

        if len(warped.shape) == 2:
            warped = cv2.cvtColor(
                warped,
                cv2.COLOR_GRAY2BGR
            )

        if warped.shape[2] >= 4:
            warped_rgb = warped[:, :, :3]
            alpha_channel = warped[:, :, 3]
            alpha_mask = alpha_channel > 0
            final_mask = np.logical_and(alpha_mask, polygon_mask == 255)
        else:
            warped_rgb = warped[:, :, :3]
            final_mask = polygon_mask == 255

        output_roi[final_mask] = warped_rgb[final_mask]
        return True

    def draw_game_guides_on_output(self, output, scene, to_output):

        game = getattr(scene, "game_config", None)

        if game is None:
            return

        game_points = np.float32([
            to_output(point)
            for point in game.points
        ])
        game_polygon = np.int32(
            np.round(game_points)
        )
        game_guide_color = (255, 255, 0)

        cv2.polylines(
            output,
            [game_polygon],
            True,
            game_guide_color,
            2,
            cv2.LINE_AA
        )

        marker_layout = self.get_game_aruco_markers(game)

        for marker_id, marker_point in marker_layout:
            marker_scene_quad = self.get_game_aruco_scene_quad(
                game,
                marker_point
            )
            marker_output_quad = np.float32([
                to_output(marker_scene_point)
                for marker_scene_point in marker_scene_quad
            ])

            marker_image = self.get_game_aruco_marker_image(marker_id)
            marker_rendered = self.warp_image_to_quad(
                output,
                marker_image,
                marker_output_quad
            )

            if not marker_rendered:
                marker_output_polygon = np.int32(np.round(marker_output_quad))
                cv2.fillConvexPoly(
                    output,
                    marker_output_polygon,
                    (20, 20, 20)
                )

    def get_face_normalized_scene_point(self, face, normalized_x, normalized_y):

        matrix = cv2.getPerspectiveTransform(
            np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]),
            np.float32(face.points)
        )
        point = cv2.perspectiveTransform(
            np.float32([[[normalized_x, normalized_y]]]),
            matrix
        )[0][0]

        return point[0], point[1]

    def get_face_depth_canvas_point(self, face):

        scene_point = self.get_face_depth_scene_point(face)

        return self.scene_to_canvas_point(
            scene_point[0],
            scene_point[1],
            self.current_scene
        )

    def get_face_depth_from_scene_point(self, face, scene_x, scene_y):

        matrix = cv2.getPerspectiveTransform(
            np.float32(face.points),
            np.float32([[0, 0], [1, 0], [1, 1], [0, 1]])
        )
        point = cv2.perspectiveTransform(
            np.float32([[[scene_x, scene_y]]]),
            matrix
        )[0][0]
        depth_x = min(max(float(point[0]), 0), 1)
        depth_y = min(max(float(point[1]), 0), 1)

        if face.shape == "circle":
            offset_x = depth_x - 0.5
            offset_y = depth_y - 0.5
            distance = (offset_x ** 2 + offset_y ** 2) ** 0.5

            if distance > 0.5:
                depth_x = 0.5 + offset_x * 0.5 / distance
                depth_y = 0.5 + offset_y * 0.5 / distance

        return [depth_x, depth_y]

    def normalize_face_depth_point(self, face, depth_point):

        if not isinstance(depth_point, (list, tuple)) or len(depth_point) != 2:
            return None

        try:
            depth_x = min(max(float(depth_point[0]), 0), 1)
            depth_y = min(max(float(depth_point[1]), 0), 1)
        except (TypeError, ValueError):
            return None

        if face.shape == "circle":
            offset_x = depth_x - 0.5
            offset_y = depth_y - 0.5
            distance = (offset_x ** 2 + offset_y ** 2) ** 0.5

            if distance > 0.5:
                depth_x = 0.5 + offset_x * 0.5 / distance
                depth_y = 0.5 + offset_y * 0.5 / distance

        return [depth_x, depth_y]

    def point_in_polygon(
        self,
        x,
        y,
        polygon
    ):

        inside = False

        j = len(
            polygon
        ) - 1

        for i in range(
            len(polygon)
        ):

            xi, yi = polygon[i]

            xj, yj = polygon[j]

            intersect = (
                ((yi > y) != (yj > y))
                and
                (
                    x <
                    (
                        (xj - xi)
                        *
                        (y - yi)
                        /
                        (yj - yi + 0.00001)
                    )
                    + xi
                )
            )

            if intersect:

                inside = not inside

            j = i

        return inside

    # =========================================================
    # RESIZE
    # =========================================================

    def canvas_resize(
        self,
        event
    ):

        self.canvas_width = (
            event.width
        )

        self.canvas_height = (
            event.height
        )

        self.redraw()

    def rescale_current_scene(self):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        scene = self.current_scene

        if scene is None:
            return

        changed = self.adapt_scene_to_assigned_screen(
            scene,
            force=True
        )

        if changed:

            self.save_project(
                notify=False
            )

        self.redraw()

    # =========================================================
    # GUARDAR
    # =========================================================

    def save_project(
        self,
        notify=True
    ):

        if not self.ensure_current_project():
            return False

        if not self.project_file:

            self.project_file = self.get_project_file_path(
                self.current_project_dir
            )

        data = {
            "name": self.project_name,
            "width": self.canvas_width,
            "height": self.canvas_height,
            "scenes": []
        }

        for scene in self.scenes:

            scene_data = {
                "name": scene.name,
                "screen_index": scene.screen_index,
                "space_width": scene.space_width,
                "space_height": scene.space_height,
                "orientation": self.get_scene_orientation(scene),
                "faces": [],
                "game": (
                    scene.game_config.to_dict()
                    if getattr(scene, "game_config", None) is not None
                    else None
                ),
                "game_calibration": getattr(scene, "game_calibration", {})
            }

            if scene_data["game"] is not None:
                scene_data["game"]["background_file"] = self.media_to_stored_path(
                    scene_data["game"].get("background_file", "")
                )
                scene_data["game"]["butterfly_file"] = self.media_to_stored_path(
                    scene_data["game"].get("butterfly_file", "")
                )

            for face in scene.faces:

                scene_data[
                    "faces"
                ].append({

                    "points": face.points,

                    "file": self.media_to_stored_path(
                        face.filename
                    ),

                    "flip_x": face.flip_x,

                    "flip_y": face.flip_y,

                    "rotation_degrees": face.rotation_degrees,

                    "shape": face.shape,

                    "depth_point": face.depth_point,

                    "content_source": face.content_source
                })

            data[
                "scenes"
            ].append(
                scene_data
            )

        try:

            with open(
                self.project_file,
                "w",
                encoding="utf-8"
            ) as f:

                json.dump(
                    data,
                    f,
                    indent=4,
                    ensure_ascii=False
                )

            piano_file = os.path.join(
                self.current_project_dir,
                "piano.json"
            )
            has_piano_faces = any(
                face.content_source
                for scene in self.scenes
                for face in scene.faces
            )
            if (
                self.piano_session.loaded
                or bool(getattr(self.piano_session, "scores", []))
                or has_piano_faces
                or os.path.isfile(piano_file)
            ):
                if self.piano_config_available:
                    self.piano_session.save_project()

            if notify:

                messagebox.showinfo(
                    "Proyecto",
                    "Proyecto guardado."
                )

            return True

        except Exception as e:

            messagebox.showerror(
                "Error",
                str(e)
            )
            return False

    # =========================================================
    # ABRIR
    # =========================================================

    def load_project_from_file(
        self,
        filename
    ):

        self.close_all_players()

        self.close_all_media()

        with open(
            filename,
            "r",
            encoding="utf-8"
        ) as f:

            data = json.load(f)

        project_dir = os.path.dirname(
            filename
        )

        self.set_current_project_dir(
            project_dir
        )
        try:
            self.piano_session.load_project(project_dir)
            self.piano_config_available = True
        except (OSError, ValueError, TypeError) as error:
            messagebox.showerror(
                "Piano MIDI",
                f"No se pudo cargar piano.json:\n{error}"
            )
            self.piano_session = PianoSession()
            self.piano_session.project_dir = os.path.abspath(project_dir)
            self.piano_config_available = False

        self.project_name = data.get(
            "name",
            os.path.basename(project_dir)
        )

        default_scene_width = int(
            data.get(
                "width",
                self.canvas_width
            )
        )

        default_scene_height = int(
            data.get(
                "height",
                self.canvas_height
            )
        )

        self.scenes = []

        for scene_data in data.get(
            "scenes",
            []
        ):

            scene = Scene(
                scene_data.get(
                    "name",
                    "Escena"
                ),
                scene_data.get(
                    "screen_index",
                    0
                ),
                scene_data.get(
                    "space_width",
                    default_scene_width
                ),
                scene_data.get(
                    "space_height",
                    default_scene_height
                ),
                scene_data.get(
                    "orientation",
                    "horizontal"
                )
            )

            for face_data in scene_data.get(
                "faces",
                []
            ):

                raw_file = face_data.get(
                    "file",
                    ""
                )

                media_path = self.resolve_media_path(
                    raw_file
                )

                face = Face(
                    points=face_data.get(
                        "points"
                    ),
                    filename=media_path,
                    flip_x=face_data.get(
                        "flip_x",
                        False
                    ),
                    flip_y=face_data.get(
                        "flip_y",
                        False
                    ),
                    rotation_degrees=face_data.get(
                        "rotation_degrees",
                        0
                    ),
                    shape=face_data.get(
                        "shape",
                        "rectangle"
                    ),
                    depth_point=face_data.get(
                        "depth_point"
                    ),
                    content_source=face_data.get(
                        "content_source"
                    )
                )

                scene.faces.append(
                    face
                )

            game_data = scene_data.get("game")
            if isinstance(game_data, dict):
                game = GameConfig.from_dict(game_data)
                game.background_file = self.resolve_media_path(
                    game_data.get("background_file", "")
                )
                game.butterfly_file = self.resolve_media_path(
                    game_data.get("butterfly_file", "")
                )
                scene.game_config = game
            else:
                scene.game_config = None

            calibration_data = scene_data.get("game_calibration", {})
            if isinstance(calibration_data, dict):
                scene.game_calibration = calibration_data
            else:
                scene.game_calibration = {}

            self.scenes.append(
                scene
            )

        for scene in self.scenes:

            self.adapt_scene_to_assigned_screen(
                scene
            )

        if self.scenes:

            self.current_scene = (
                self.scenes[0]
            )

        else:

            self.add_scene(
                name="Escena 1",
                ask_name=False
            )

        self.selected_face = None

        self.update_scene_combo()

        self.update_scene_label()

        self.redraw()

        self.save_project(
            notify=False
        )

    def open_project(self):

        if self.is_execution_mode():

            self.warn_execution_mode()

            return

        if not self.show_desktop_project_manager(
            startup=False
        ):

            return

    def get_current_project_info(self):

        if not self.current_project_dir:

            return {
                "name": "",
                "path": "",
                "has_project": False
            }

        return {
            "name": self.project_name,
            "path": self.current_project_dir,
            "has_project": True
        }

    # =========================================================
    # SERVIDOR WEB
    # =========================================================

    def get_local_ip_address(self):

        probe = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM
        )

        try:

            probe.connect((
                "8.8.8.8",
                80
            ))

            ip = probe.getsockname()[0]

            if ip:
                return ip

        except Exception:

            pass

        finally:

            probe.close()

        return "127.0.0.1"

    def get_web_ping_payload(self):

        return {
            "service": "piano_mapping_game",
            "ip": str(self.web_host_ip or self.get_local_ip_address()),
            "host": socket.gethostname(),
            "port": int(self.web_port)
        }

    def get_discovery_candidate_ips(self):

        candidates = []

        def append_candidate(raw_value):

            if raw_value is None:
                return

            try:
                ip_value = ipaddress.ip_address(
                    str(raw_value).strip()
                )
            except ValueError:
                return

            if (
                ip_value.version != 4
                or ip_value.is_loopback
                or ip_value.is_link_local
            ):
                return

            candidates.append(
                str(ip_value)
            )

        append_candidate(
            self.web_host_ip
        )

        append_candidate(
            self.get_local_ip_address()
        )

        try:
            _host, _aliases, addresses = socket.gethostbyname_ex(
                socket.gethostname()
            )
        except Exception:
            addresses = []

        for address in addresses:
            append_candidate(address)

        try:
            address_info = socket.getaddrinfo(
                socket.gethostname(),
                None,
                socket.AF_INET,
                socket.SOCK_DGRAM
            )
        except Exception:
            address_info = []

        for info in address_info:
            try:
                append_candidate(info[4][0])
            except (TypeError, IndexError):
                continue

        unique_candidates = []
        seen = set()

        for candidate in candidates:
            if candidate in seen:
                continue
            seen.add(candidate)
            unique_candidates.append(candidate)

        return unique_candidates

    def discover_web_devices(
        self,
        timeout_seconds=0.35
    ):

        local_device = self.get_web_ping_payload()
        local_ip = local_device["ip"]
        local_port = local_device["port"]
        candidate_local_ips = set(
            self.get_discovery_candidate_ips()
        )
        if local_ip:
            candidate_local_ips.add(local_ip)

        devices = {
            (
                local_device["ip"],
                local_device["port"]
            ): {
                "ip": local_device["ip"],
                "host": local_device["host"],
                "port": local_device["port"]
            }
        }

        ports_to_probe = sorted({
            int(local_port),
            8082
        })

        probe_targets = []
        seen_targets = set()

        for candidate_ip in candidate_local_ips:
            try:
                local_address = ipaddress.ip_address(candidate_ip)
            except ValueError:
                continue

            if (
                local_address.version != 4
                or local_address.is_loopback
            ):
                continue

            network = ipaddress.ip_network(
                f"{candidate_ip}/24",
                strict=False
            )

            for host in network.hosts():
                host_ip = str(host)

                if host_ip in candidate_local_ips:
                    continue

                for probe_port in ports_to_probe:
                    target = (host_ip, probe_port)
                    if target in seen_targets:
                        continue
                    seen_targets.add(target)
                    probe_targets.append(target)

        if not probe_targets:
            return list(devices.values())

        def probe_device(target):

            ip_address, probe_port = target

            request = urllib.request.Request(
                f"http://{ip_address}:{probe_port}/api/ping",
                method="GET"
            )

            try:
                with urllib.request.urlopen(
                    request,
                    timeout=timeout_seconds
                ) as response:

                    if response.status != 200:
                        return None

                    payload = response.read().decode("utf-8")

            except (
                OSError,
                TimeoutError,
                urllib.error.HTTPError,
                urllib.error.URLError
            ):
                return None

            try:
                data = json.loads(payload)
            except (TypeError, ValueError):
                return None

            if (
                not isinstance(data, dict)
                or data.get("service") != "piano_mapping_game"
            ):
                return None

            remote_ip = str(
                data.get("ip", ip_address)
            ).strip() or ip_address

            remote_host = str(
                data.get("host", remote_ip)
            ).strip() or remote_ip

            try:
                remote_port = int(
                    data.get("port", probe_port)
                )
            except (TypeError, ValueError):
                return None

            if not 1 <= remote_port <= 65535:
                return None

            return {
                "ip": remote_ip,
                "host": remote_host,
                "port": remote_port
            }

        with ThreadPoolExecutor(max_workers=24) as executor:
            for found_device in executor.map(probe_device, probe_targets):
                if found_device is None:
                    continue
                devices[(
                    found_device["ip"],
                    found_device["port"]
                )] = found_device

        ordered_devices = list(devices.values())
        ordered_devices.sort(
            key=lambda item: (
                item["ip"] != local_ip,
                item["ip"],
                item["port"]
            )
        )

        return ordered_devices

    def start_web_server(
        self,
        notify=True
    ):

        self.web_host_ip = self.get_local_ip_address()

        if self.web_thread and self.web_thread.is_alive():

            if notify:

                messagebox.showinfo(
                    "Web",
                    (
                        "Editor web activo.\n"
                        f"Local: http://127.0.0.1:{self.web_port}\n"
                        f"Red: http://{self.web_host_ip}:{self.web_port}"
                    )
                )

            return

        try:

            from flask import Flask

            app = Flask(
                __name__,
                template_folder="templates",
                static_folder="static"
            )

            self.configure_web_routes(
                app
            )

            self.web_server = app

            self.web_thread = threading.Thread(
                target=lambda: app.run(
                    host="0.0.0.0",
                    port=self.web_port,
                    debug=False,
                    use_reloader=False,
                    threaded=True
                ),
                daemon=True
            )

            self.web_thread.start()

            if notify:

                messagebox.showinfo(
                    "Web",
                    (
                        "Editor web activo.\n"
                        f"Local: http://127.0.0.1:{self.web_port}\n"
                        f"Red: http://{self.web_host_ip}:{self.web_port}"
                    )
                )

        except ImportError:

            if notify:

                messagebox.showerror(
                    "Web",
                    "Flask no está instalado. Instalalo con: pip install flask"
                )

            else:

                print(
                    "Flask no está instalado. Instalalo con: pip install flask"
                )

        except Exception as e:

            if notify:

                messagebox.showerror(
                    "Web",
                    str(e)
                )

            else:

                print(
                    "No se pudo iniciar servidor web:",
                    e
                )

    def configure_web_routes(
        self,
        app
    ):

        from flask import Response, jsonify, request, render_template, send_from_directory

        @app.after_request
        def web_disable_api_cache(response):
            if request.path.startswith("/api/"):
                response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
                response.headers["Pragma"] = "no-cache"
                response.headers["Expires"] = "0"
            return response

        @app.route("/")
        def web_index():

            return render_template(
                "index.html"
            )

        @app.route("/api/state")
        def web_state():

            return jsonify(
                self.get_web_state()
            )

        @app.route("/api/ping")
        def web_ping():

            return jsonify(
                self.get_web_ping_payload()
            )

        @app.route("/api/devices/discover")
        def web_discover_devices():

            timeout_raw = request.args.get(
                "timeout",
                "0.35"
            )

            try:
                timeout_seconds = float(timeout_raw)
            except (TypeError, ValueError):
                return jsonify({
                    "ok": False,
                    "error": "Tiempo de búsqueda inválido."
                }), 400

            if (
                not math.isfinite(timeout_seconds)
                or not 0.05 <= timeout_seconds <= 2.0
            ):
                return jsonify({
                    "ok": False,
                    "error": "Tiempo de búsqueda fuera de rango (0.05 a 2.0 segundos)."
                }), 400

            return jsonify({
                "service": "piano_mapping_game",
                "devices": self.discover_web_devices(timeout_seconds=timeout_seconds)
            })

        @app.route("/api/gallery")
        def web_gallery():

            return jsonify(self.get_gallery_items())

        @app.route("/api/gallery/media/<path:filename>")
        def web_gallery_media(filename):

            return send_from_directory(
                self.get_gallery_dir(),
                os.path.basename(filename)
            )

        @app.route("/api/gallery", methods=["POST"])
        def web_add_gallery_item():

            uploaded = request.files.get("file")

            if uploaded is None or not self.is_allowed_media_file(uploaded.filename):
                return jsonify({"ok": False, "error": "Formato no permitido."}), 400

            filename = self.safe_upload_filename(uploaded.filename)
            base_name, extension = os.path.splitext(filename)
            target_path = os.path.join(self.get_gallery_dir(), filename)
            suffix = 1

            while os.path.exists(target_path):
                target_path = os.path.join(
                    self.get_gallery_dir(),
                    f"{base_name}_{suffix:02d}{extension}"
                )
                suffix += 1

            uploaded.save(target_path)
            return jsonify(self.get_gallery_items())

        @app.route("/api/gallery/<path:filename>", methods=["DELETE"])
        def web_delete_gallery_item(filename):

            self.delete_gallery_item(filename)
            return jsonify(self.get_gallery_items())

        @app.route("/api/gallery/use", methods=["POST"])
        def web_use_gallery_item():

            data = request.get_json(silent=True) or {}
            filename = os.path.basename(data.get("filename", ""))
            mode = data.get("mode")
            shape = data.get("shape", "rectangle")
            scene_index = data.get("scene_index")
            gallery_path = os.path.join(self.get_gallery_dir(), filename)

            if shape not in ("rectangle", "circle"):
                return jsonify({"ok": False, "error": "Forma inválida."}), 400

            if not filename or not os.path.isfile(gallery_path):
                return jsonify({"ok": False, "error": "Elemento de galería inválido."}), 404

            with self.web_lock:

                if not self.ensure_current_project():
                    return jsonify({
                        "ok": False,
                        "project_required": True,
                        "error": "Debes abrir o crear un proyecto."
                    }), 409

                scene = self.get_scene_by_index(scene_index)

                if scene is None:
                    return jsonify({"ok": False}), 404

                stored_path = self.save_source_file_to_assets(gallery_path, scene)

                if mode == "add":
                    face = Face(shape=shape)
                    offset = len(scene.faces) * 30
                    face.points = [
                        [300 + offset, 200 + offset],
                        [600 + offset, 200 + offset],
                        [600 + offset, 500 + offset],
                        [300 + offset, 500 + offset]
                    ]
                    scene.faces.append(face)
                elif mode == "replace":
                    face = self.get_face_by_index(scene_index, data.get("face_index"))
                    if face is None:
                        return jsonify({"ok": False}), 404
                else:
                    return jsonify({"ok": False, "error": "Acción inválida."}), 400

                face.filename = stored_path
                face.content_source = None
                face.load_file()
                self.save_project(notify=False)

            self.schedule_ui_refresh()
            return jsonify(self.get_web_state())

        @app.route("/api/projects")
        def web_projects():

            projects = [
                project["name"]
                for project in self.get_project_list()
            ]

            return jsonify({
                "projects": projects,
                "current": self.project_name if self.current_project_dir else ""
            })

        @app.route("/api/projects", methods=["POST"])
        def web_create_project():

            data = request.get_json(
                silent=True
            ) or {}

            name = data.get(
                "name",
                "Proyecto"
            )

            def create_in_ui():

                with self.web_lock:

                    project_dir = self.create_project_folder(
                        name
                    )

                    self.initialize_project(
                        project_dir,
                        create_default_scene=True
                    )

                    self.save_project(
                        notify=False
                    )

            self.run_on_ui_thread(
                create_in_ui
            )

            return jsonify(
                self.get_web_state()
            )

        @app.route("/api/projects/open", methods=["POST"])
        def web_open_project():

            data = request.get_json(
                silent=True
            ) or {}

            project_name = data.get(
                "name",
                ""
            )

            if not project_name:

                return jsonify({
                    "ok": False,
                    "error": "Proyecto inválido."
                }), 400

            try:
                project_dir = self.get_project_dir_by_name(
                    project_name
                )
            except ValueError as error:
                return jsonify({
                    "ok": False,
                    "error": str(error)
                }), 400

            if not os.path.isdir(project_dir):

                return jsonify({
                    "ok": False,
                    "error": "Proyecto no encontrado."
                }), 404

            def open_in_ui():

                with self.web_lock:

                    self.load_project_by_dir(
                        project_dir
                    )

            self.run_on_ui_thread(
                open_in_ui
            )

            return jsonify(
                self.get_web_state()
            )

        @app.route("/api/projects/<path:project_name>", methods=["DELETE"])
        def web_delete_project(project_name):

            try:

                def delete_in_ui():

                    with self.web_lock:
                        self.delete_project_folder(project_name)

                self.run_on_ui_thread(
                    delete_in_ui
                )

            except FileNotFoundError as error:
                return jsonify({
                    "ok": False,
                    "error": str(error)
                }), 404
            except RuntimeError as error:
                return jsonify({
                    "ok": False,
                    "error": str(error)
                }), 409
            except ValueError as error:
                return jsonify({
                    "ok": False,
                    "error": str(error)
                }), 400

            return jsonify(
                self.get_web_state()
            )

        @app.route("/api/midi")
        def web_list_project_midis():

            if not self.ensure_current_project():
                return jsonify({
                    "ok": False,
                    "project_required": True,
                    "error": "Debes abrir o crear un proyecto."
                }), 409

            with self.web_lock:
                items = self.piano_session.list_project_midis()
                current = (
                    self.piano_session.settings.midi_file
                    if self.piano_session.source_mode == "midi"
                    else ""
                )

            return jsonify({
                "items": [{
                    "path": item,
                    "name": os.path.basename(item)
                } for item in items],
                "current": current,
                "source_mode": self.piano_session.source_mode
            })

        @app.route("/api/midi", methods=["POST"])
        def web_import_project_midi():

            if not self.ensure_current_project():
                return jsonify({
                    "ok": False,
                    "project_required": True,
                    "error": "Debes abrir o crear un proyecto."
                }), 409

            uploaded = request.files.get("file")
            requested_name = request.form.get("name", "")

            if uploaded is None or not uploaded.filename:
                return jsonify({
                    "ok": False,
                    "error": "Debes subir un archivo MIDI."
                }), 400

            extension = os.path.splitext(uploaded.filename)[1].lower()

            if extension not in (".mid", ".midi"):
                return jsonify({
                    "ok": False,
                    "error": "Seleccioná un archivo .mid o .midi."
                }), 400

            temp_file = tempfile.NamedTemporaryFile(
                delete=False,
                suffix=extension
            )
            temp_path = temp_file.name
            temp_file.close()
            cleanup_warning = ""

            try:
                uploaded.save(temp_path)

                def import_in_ui():

                    with self.web_lock:
                        target_name = (
                            requested_name.strip()
                            if isinstance(requested_name, str) and requested_name.strip()
                            else uploaded.filename
                        )
                        self.piano_session.import_midi(temp_path, target_name=target_name)
                        self.piano_session.save_project()

                self.run_on_ui_thread(
                    import_in_ui
                )
            except (OSError, RuntimeError, ValueError) as error:
                return jsonify({
                    "ok": False,
                    "error": str(error)
                }), 400
            finally:
                if os.path.isfile(temp_path):
                    try:
                        os.remove(temp_path)
                    except OSError as error:
                        cleanup_warning = (
                            "No se pudo limpiar el archivo temporal de importación MIDI: "
                            f"{error}"
                        )
                        print(cleanup_warning)

            self.schedule_ui_refresh()

            with self.web_lock:
                items = self.piano_session.list_project_midis()
                current = (
                    self.piano_session.settings.midi_file
                    if self.piano_session.source_mode == "midi"
                    else ""
                )
                response = {
                    "ok": True,
                    "piano": self._piano_state_payload(),
                    "midi": {
                        "items": [{
                            "path": item,
                            "name": os.path.basename(item)
                        } for item in items],
                        "current": current,
                        "source_mode": self.piano_session.source_mode
                    }
                }
                if cleanup_warning:
                    response["warning"] = cleanup_warning

            return jsonify(response)

        @app.route("/api/midi/rename", methods=["POST"])
        def web_rename_project_midi():

            if not self.ensure_current_project():
                return jsonify({
                    "ok": False,
                    "project_required": True,
                    "error": "Debes abrir o crear un proyecto."
                }), 409

            data = request.get_json(
                silent=True
            ) or {}
            midi_reference = data.get(
                "path",
                ""
            )
            new_name = data.get(
                "name",
                ""
            )

            if not isinstance(midi_reference, str) or not midi_reference.strip():
                return jsonify({
                    "ok": False,
                    "error": "Archivo MIDI inválido."
                }), 400
            if not isinstance(new_name, str) or not new_name.strip():
                return jsonify({
                    "ok": False,
                    "error": "Ingresá un nombre de archivo MIDI."
                }), 400

            try:

                def rename_midi_in_ui():

                    with self.web_lock:
                        self.piano_session.rename_project_midi(midi_reference, new_name)
                        self.piano_session.save_project()

                self.run_on_ui_thread(
                    rename_midi_in_ui
                )

            except FileNotFoundError as error:
                return jsonify({
                    "ok": False,
                    "error": str(error)
                }), 404
            except (OSError, RuntimeError, ValueError) as error:
                return jsonify({
                    "ok": False,
                    "error": str(error)
                }), 400

            self.schedule_ui_refresh()

            return jsonify(
                self.get_web_state()
            )

        @app.route("/api/midi/use", methods=["POST"])
        def web_use_project_midi():

            if not self.ensure_current_project():
                return jsonify({
                    "ok": False,
                    "project_required": True,
                    "error": "Debes abrir o crear un proyecto."
                }), 409

            data = request.get_json(
                silent=True
            ) or {}
            midi_reference = data.get(
                "path",
                ""
            )

            if not isinstance(midi_reference, str) or not midi_reference.strip():
                return jsonify({
                    "ok": False,
                    "error": "Archivo MIDI inválido."
                }), 400

            try:

                def use_in_ui():

                    with self.web_lock:
                        self.piano_session.use_project_midi(midi_reference)
                        self.piano_session.save_project()

                self.run_on_ui_thread(
                    use_in_ui
                )

            except FileNotFoundError as error:
                return jsonify({
                    "ok": False,
                    "error": str(error)
                }), 404
            except (OSError, RuntimeError, ValueError) as error:
                return jsonify({
                    "ok": False,
                    "error": str(error)
                }), 400

            self.schedule_ui_refresh()

            return jsonify(
                self.get_web_state()
            )

        @app.route("/api/midi/<path:midi_reference>", methods=["DELETE"])
        def web_delete_project_midi(midi_reference):

            if not self.ensure_current_project():
                return jsonify({
                    "ok": False,
                    "project_required": True,
                    "error": "Debes abrir o crear un proyecto."
                }), 409

            try:

                def delete_midi_in_ui():

                    with self.web_lock:
                        self.piano_session.delete_project_midi(midi_reference)
                        self.piano_session.save_project()

                self.run_on_ui_thread(
                    delete_midi_in_ui
                )

            except FileNotFoundError as error:
                return jsonify({
                    "ok": False,
                    "error": str(error)
                }), 404
            except (OSError, RuntimeError, ValueError) as error:
                return jsonify({
                    "ok": False,
                    "error": str(error)
                }), 400

            self.schedule_ui_refresh()

            return jsonify(
                self.get_web_state()
            )

        @app.route("/api/projects/close", methods=["POST"])
        def web_close_program():

            self.root.after(
                0,
                self.root.destroy
            )

            return jsonify({
                "ok": True
            })

        @app.route("/api/control/execute-paused", methods=["POST"])
        def web_execute_paused():

            if not self.ensure_current_project():

                return jsonify({
                    "ok": False,
                    "project_required": True,
                    "error": "Debes abrir o crear un proyecto."
                }), 409

            try:
                started = self.run_on_ui_thread(
                    lambda: self.execute_scenes(
                        notify=False,
                        start_playback=False
                    )
                )
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"ok": False, "error": str(error)}), 400
            if not started:
                return jsonify({
                    "ok": False, "error": "No se pudo iniciar la salida de escenas."
                }), 409

            return jsonify({
                "ok": True
            })

        @app.route(
            "/api/scenes/<int:scene_index>/faces/<int:face_index>/depth",
            methods=["POST"]
        )
        def web_update_face_depth(scene_index, face_index):

            data = request.get_json(silent=True) or {}

            with self.web_lock:

                face = self.get_face_by_index(scene_index, face_index)

                if face is None:
                    return jsonify({"ok": False}), 404

                if data.get("enabled", True):
                    depth_point = self.normalize_face_depth_point(
                        face,
                        data.get("depth_point", [0.5, 0.25])
                    )

                    if depth_point is None:
                        return jsonify({"ok": False}), 400

                    face.depth_point = depth_point
                else:
                    face.depth_point = None

                self.save_project(notify=False)

            self.schedule_ui_refresh()

            return jsonify(self.get_web_state())

        @app.route("/api/scenes", methods=["POST"])
        def web_add_scene():

            data = request.get_json(
                silent=True
            ) or {}

            name = data.get(
                "name",
                f"Escena {len(self.scenes) + 1}"
            )

            screen_index = int(
                data.get(
                    "screen_index",
                    0
                )
            )

            with self.web_lock:

                if not self.ensure_current_project():

                    return jsonify({
                        "ok": False,
                        "project_required": True,
                        "error": "Debes abrir o crear un proyecto."
                    }), 409

                scene = Scene(
                    name,
                    screen_index,
                    orientation=data.get("orientation", "horizontal")
                )

                scene.space_width, scene.space_height = self.get_target_scene_space(
                    scene
                )

                self.scenes.append(
                    scene
                )

                self.current_scene = scene

                self.save_project(
                    notify=False
                )

            self.schedule_ui_refresh()

            return jsonify(
                self.get_web_state()
            )

        @app.route("/api/scenes/<int:index>", methods=["DELETE"])
        def web_delete_scene(index):

            with self.web_lock:

                if len(self.scenes) <= 1:

                    return jsonify({
                        "ok": False,
                        "error": "Debe quedar al menos una escena."
                    }), 400

                if index < 0 or index >= len(self.scenes):

                    return jsonify({
                        "ok": False,
                        "error": "Escena inválida."
                    }), 404

                scene = self.scenes[index]

                self.root.after(
                    0,
                    lambda scene=scene: self.close_scene_player(scene)
                )

                for face in scene.faces:

                    face.close_media()

                self.scenes.remove(
                    scene
                )

                if self.current_scene == scene:

                    self.current_scene = self.scenes[0]

                self.save_project(
                    notify=False
                )

            self.schedule_ui_refresh()

            return jsonify(
                self.get_web_state()
            )

        @app.route("/api/scenes/<int:index>/select", methods=["POST"])
        def web_select_scene(index):

            with self.web_lock:

                scene = self.get_scene_by_index(
                    index
                )

                if scene is None:

                    return jsonify({
                        "ok": False
                    }), 404

                self.current_scene = scene
                self.selected_face = None
                self.selected_corner = None

                changed = self.adapt_scene_to_assigned_screen(
                    scene
                )

                if changed:

                    self.save_project(
                        notify=False
                    )

            self.schedule_ui_refresh()

            return jsonify(
                self.get_web_state()
            )

        @app.route("/api/scenes/<int:index>/screen", methods=["POST"])
        def web_assign_scene_screen(index):

            data = request.get_json(
                silent=True
            ) or {}

            with self.web_lock:

                scene = self.get_scene_by_index(
                    index
                )

                if scene is None:

                    return jsonify({
                        "ok": False
                    }), 404

                previous_width, previous_height = self.get_scene_space(
                    scene
                )

                scene.screen_index = int(
                    data.get(
                        "screen_index",
                        0
                    )
                )

                self.adapt_scene_to_assigned_screen(
                    scene,
                    source_width=previous_width,
                    source_height=previous_height,
                    force=True
                )

                self.save_project(
                    notify=False
                )

            self.schedule_ui_refresh()

            return jsonify(
                self.get_web_state()
            )

        @app.route("/api/scenes/<int:index>/rescale", methods=["POST"])
        def web_rescale_scene(index):

            data = request.get_json(
                silent=True
            ) or {}

            with self.web_lock:

                scene = self.get_scene_by_index(
                    index
                )

                if scene is None:

                    return jsonify({
                        "ok": False
                    }), 404

                source_width = data.get(
                    "source_width"
                )

                source_height = data.get(
                    "source_height"
                )

                self.adapt_scene_to_assigned_screen(
                    scene,
                    source_width=source_width,
                    source_height=source_height,
                    force=True
                )

                self.save_project(
                    notify=False
                )

            self.schedule_ui_refresh()

            return jsonify(
                self.get_web_state()
            )

        @app.route("/api/scenes/<int:index>/orientation", methods=["POST"])
        def web_assign_scene_orientation(index):

            data = request.get_json(
                silent=True
            ) or {}
            orientation = data.get("orientation", "horizontal")

            if orientation not in (
                "horizontal",
                "vertical",
                "horizontal_inverted",
                "vertical_inverted"
            ):

                return jsonify({
                    "ok": False,
                    "error": "Orientación inválida."
                }), 400

            with self.web_lock:

                scene = self.get_scene_by_index(index)

                if scene is None:

                    return jsonify({"ok": False}), 404

                previous_width, previous_height = self.get_scene_space(scene)
                scene.orientation = orientation

                self.adapt_scene_to_assigned_screen(
                    scene,
                    source_width=previous_width,
                    source_height=previous_height,
                    force=True
                )

                self.save_project(notify=False)

            self.schedule_ui_refresh()

            return jsonify(self.get_web_state())

        @app.route("/api/scenes/<int:index>/faces", methods=["POST"])
        def web_add_face(index):

            uploaded = request.files.get(
                "file"
            )

            if uploaded is None:

                return jsonify({
                    "ok": False,
                    "error": "Debes subir una imagen o GIF."
                }), 400

            with self.web_lock:

                if not self.ensure_current_project():

                    return jsonify({
                        "ok": False,
                        "project_required": True,
                        "error": "Debes abrir o crear un proyecto."
                    }), 409

                scene = self.get_scene_by_index(
                    index
                )

                if scene is None:

                    return jsonify({
                        "ok": False
                    }), 404

                shape = request.form.get("shape", "rectangle")

                if shape not in ("rectangle", "circle"):
                    return jsonify({
                        "ok": False,
                        "error": "Forma inválida."
                    }), 400

                face = Face(shape=shape)

                offset = len(scene.faces) * 30

                face.points = [
                    [300 + offset, 200 + offset],
                    [600 + offset, 200 + offset],
                    [600 + offset, 500 + offset],
                    [300 + offset, 500 + offset]
                ]

                scene.faces.append(
                    face
                )

                try:

                    path = self.save_uploaded_file_to_assets(
                        uploaded,
                        scene
                    )

                except Exception as e:

                    scene.faces.remove(
                        face
                    )

                    return jsonify({
                        "ok": False,
                        "error": str(e)
                    }), 400

                face.filename = path
                face.content_source = None
                face.load_file()

                self.save_project(
                    notify=False
                )

            self.schedule_ui_refresh()

            return jsonify(
                self.get_web_state()
            )

        @app.route(
            "/api/scenes/<int:scene_index>/faces/<int:face_index>",
            methods=["DELETE"]
        )
        def web_delete_face(scene_index, face_index):

            with self.web_lock:

                face = self.get_face_by_index(
                    scene_index,
                    face_index
                )

                scene = self.get_scene_by_index(
                    scene_index
                )

                if face is None or scene is None:

                    return jsonify({
                        "ok": False
                    }), 404

                face.close_media()

                scene.faces.remove(
                    face
                )

                self.save_project(
                    notify=False
                )

            self.schedule_ui_refresh()

            return jsonify(
                self.get_web_state()
            )

        @app.route(
            "/api/scenes/<int:scene_index>/faces/<int:face_index>/points",
            methods=["POST"]
        )
        def web_update_face_points(scene_index, face_index):

            data = request.get_json(
                silent=True
            ) or {}
            commit = data.get(
                "commit",
                False
            )

            if not isinstance(commit, bool):
                return jsonify({
                    "ok": False,
                    "error": "El indicador de commit debe ser booleano."
                }), 400

            points = data.get(
                "points",
                []
            )

            if len(points) != 4:

                return jsonify({
                    "ok": False
                }), 400

            with self.web_lock:

                face = self.get_face_by_index(
                    scene_index,
                    face_index
                )

                if face is None:

                    return jsonify({
                        "ok": False
                    }), 404

                face.points = [
                    [
                        int(point[0]),
                        int(point[1])
                    ]
                    for point in points
                ]

                if commit:
                    self.save_project(
                        notify=False
                    )

            if commit:
                self.schedule_ui_refresh()

            return jsonify({
                "ok": True,
                "committed": commit
            })

        @app.route(
            "/api/scenes/<int:scene_index>/faces/<int:face_index>/flip",
            methods=["POST"]
        )
        def web_flip_face(scene_index, face_index):

            data = request.get_json(
                silent=True
            ) or {}

            axis = data.get(
                "axis"
            )

            with self.web_lock:

                face = self.get_face_by_index(
                    scene_index,
                    face_index
                )

                if face is None:

                    return jsonify({
                        "ok": False
                    }), 404

                if axis == "x":

                    face.flip_x = not face.flip_x

                elif axis == "y":

                    face.flip_y = not face.flip_y

                self.save_project(
                    notify=False
                )

            self.schedule_ui_refresh()

            return jsonify(
                self.get_web_state()
            )

        @app.route(
            "/api/scenes/<int:scene_index>/faces/<int:face_index>/rotate",
            methods=["POST"]
        )
        def web_rotate_face(scene_index, face_index):

            data = request.get_json(
                silent=True
            ) or {}

            degrees = data.get(
                "degrees"
            )

            if not isinstance(degrees, (int, float)):

                return jsonify({
                    "ok": False
                }), 400

            with self.web_lock:

                face = self.get_face_by_index(
                    scene_index,
                    face_index
                )

                if face is None:

                    return jsonify({
                        "ok": False
                    }), 404

                face.rotation_degrees = (
                    face.rotation_degrees + degrees
                ) % 360

                self.save_project(
                    notify=False
                )

            self.schedule_ui_refresh()

            return jsonify(
                self.get_web_state()
            )

        @app.route(
            "/api/scenes/<int:scene_index>/faces/<int:face_index>/file",
            methods=["POST"]
        )
        def web_change_face_file(scene_index, face_index):

            uploaded = request.files.get(
                "file"
            )

            if uploaded is None:

                return jsonify({
                    "ok": False
                }), 400

            with self.web_lock:

                scene = self.get_scene_by_index(
                    scene_index
                )

                if scene is None:

                    return jsonify({
                        "ok": False
                    }), 404

                try:

                    path = self.save_uploaded_file_to_assets(
                        uploaded,
                        scene
                    )

                except Exception as e:

                    return jsonify({
                        "ok": False,
                        "error": str(e)
                    }), 400

                face = self.get_face_by_index(
                    scene_index,
                    face_index
                )

                if face is None:

                    return jsonify({
                        "ok": False
                    }), 404

                face.filename = path
                face.content_source = None
                face.load_file()

                self.save_project(
                    notify=False
                )

            self.schedule_ui_refresh()

            return jsonify(
                self.get_web_state()
            )

        @app.route("/api/control/take", methods=["POST"])
        def web_take_control():

            self.root.after(
                0,
                self.enter_web_control
            )

            return jsonify({
                "ok": True
            })

        @app.route("/api/control/release", methods=["POST"])
        def web_release_control():

            self.root.after(
                0,
                self.release_web_control
            )

            return jsonify({
                "ok": True
            })

        @app.route("/api/control/execute", methods=["POST"])
        def web_execute():

            if not self.ensure_current_project():

                return jsonify({
                    "ok": False,
                    "project_required": True,
                    "error": "Debes abrir o crear un proyecto."
                }), 409

            try:
                started = self.run_on_ui_thread(lambda: self.execute_scenes(notify=False))
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"ok": False, "error": str(error)}), 400
            if not started:
                return jsonify({
                    "ok": False, "error": "No se pudo iniciar la salida de escenas."
                }), 409

            return jsonify({
                "ok": True
            })

        @app.route("/api/control/exit", methods=["POST"])
        def web_exit_execution():

            self.root.after(
                0,
                self.exit_execution_mode
            )

            return jsonify({
                "ok": True
            })

        @app.route("/stream/editor")
        def web_editor_stream():

            return Response(
                self.web_stream_frames(),
                mimetype=(
                    "multipart/x-mixed-replace; "
                    "boundary=frame"
                )
            )

        @app.route("/api/piano/settings")
        def web_piano_settings():

            with self.web_lock:
                return jsonify(self.get_piano_settings_payload())

        @app.route("/api/piano/settings", methods=["PUT"])
        def web_update_piano_settings():

            if not self.ensure_current_project():
                return jsonify({
                    "ok": False,
                    "project_required": True,
                    "error": "Debes abrir o crear un proyecto."
                }), 409

            data = request.get_json(silent=True)
            if not isinstance(data, dict):
                return jsonify({"error": "Datos de ajustes de piano inválidos."}), 400

            settings_data = data.get("settings", data)
            if not isinstance(settings_data, dict):
                return jsonify({"error": "Datos de ajustes de piano inválidos."}), 400
            preview = bool(data.get("preview", False))
            highlight_raw = data.get("highlight_pitches", [])
            if highlight_raw is None:
                highlight_raw = []
            if not isinstance(highlight_raw, list):
                return jsonify({"error": "highlight_pitches debe ser una lista."}), 400
            highlight_pitches = []
            for value in highlight_raw:
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    return jsonify({"error": "Uno de los valores de highlight_pitches no es válido."}), 400
                if int(value) != value:
                    return jsonify({"error": "Uno de los valores de highlight_pitches no es entero."}), 400
                pitch = int(value)
                if not 0 <= pitch <= 127:
                    return jsonify({"error": "Uno de los valores de highlight_pitches está fuera de rango."}), 400
                highlight_pitches.append(pitch)

            try:
                def apply_settings_in_ui():
                    self.update_piano_settings_from_web(settings_data)
                    if preview:
                        self.piano_session.set_preview_highlight_pitches(highlight_pitches)
                        self._ensure_score_editor_runtime()
                        self.score_editor_session.set_preview_highlight_pitches(highlight_pitches)
                    else:
                        self.piano_session.set_preview_highlight_pitches(())
                        self._ensure_score_editor_runtime()
                        self.score_editor_session.set_preview_highlight_pitches(())
                        self.piano_session.save_project()

                self.run_on_ui_thread(apply_settings_in_ui)
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"error": str(error)}), 400

            self.schedule_ui_refresh()

            with self.web_lock:
                return jsonify(self.get_piano_settings_payload())

        @app.route("/api/piano/surfaces/assign", methods=["POST"])
        def web_assign_piano_surface():

            if not self.ensure_current_project():
                return jsonify({
                    "ok": False,
                    "project_required": True,
                    "error": "Debes abrir o crear un proyecto."
                }), 409

            data = request.get_json(silent=True) or {}
            role = data.get("role")
            scene_index = data.get("scene_index")
            face_index = data.get("face_index")

            if role not in ("piano_keyboard", "piano_anticipation"):
                return jsonify({"error": "Tipo de superficie MIDI no válido."}), 400
            if isinstance(scene_index, bool) or not isinstance(scene_index, int):
                return jsonify({"error": "Escena inválida."}), 400
            if face_index is not None and (
                isinstance(face_index, bool) or not isinstance(face_index, int)
            ):
                return jsonify({"error": "Cara inválida."}), 400

            try:
                with self.web_lock:
                    scene = self.get_scene_by_index(scene_index)
                if scene is None:
                    return jsonify({"error": "La escena seleccionada ya no existe."}), 404
                self.run_on_ui_thread(
                    lambda: self.assign_piano_surface(scene, face_index, role)
                )
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"error": str(error)}), 400

            self.schedule_ui_refresh()

            return jsonify(self.get_web_state())

        @app.route("/api/piano/surfaces/create", methods=["POST"])
        def web_create_piano_surface():

            if not self.ensure_current_project():
                return jsonify({
                    "ok": False,
                    "project_required": True,
                    "error": "Debes abrir o crear un proyecto."
                }), 409

            data = request.get_json(silent=True) or {}
            role = data.get("role")
            scene_index = data.get("scene_index")

            if role not in ("piano_keyboard", "piano_anticipation"):
                return jsonify({"error": "Tipo de superficie MIDI no válido."}), 400
            if isinstance(scene_index, bool) or not isinstance(scene_index, int):
                return jsonify({"error": "Escena inválida."}), 400

            with self.web_lock:
                scene = self.get_scene_by_index(scene_index)
            if scene is None:
                return jsonify({"error": "La escena seleccionada ya no existe."}), 404

            try:
                self.run_on_ui_thread(
                    lambda: self.create_piano_surface(role, scene)
                )
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"error": str(error)}), 400

            self.schedule_ui_refresh()

            return jsonify(self.get_web_state())

        @app.route("/api/piano")
        def web_piano_state():
            try:
                return jsonify(self._piano_state_payload())
            except Exception as error:
                print("Error /api/piano GET:", error)
                traceback.print_exc()
                return jsonify({
                    "error": f"No se pudo obtener el estado de piano: {error}"
                }), 500

        @app.route("/api/piano", methods=["POST"])
        def web_piano_command():
            data = request.get_json(silent=True)
            if not isinstance(data, dict) or not isinstance(data.get("action"), str):
                return jsonify({"error": "Comando MIDI no válido."}), 400
            if not self.piano_session.loaded:
                return jsonify({"error": "No hay una fuente activa (MIDI o partitura)."}), 409
            try:
                result = self.run_on_ui_thread(
                    lambda: self.piano_command(data["action"], data.get("value"))
                )
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"error": str(error)}), 400
            return jsonify(result)

        @app.route("/api/score-editor/playback")
        def web_score_editor_playback_state():
            try:
                state = self.run_on_ui_thread(self.get_score_editor_playback_state)
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"error": str(error)}), 400
            return jsonify(state)

        @app.route("/api/score-editor/playback", methods=["POST"])
        def web_score_editor_playback_command():
            data = request.get_json(silent=True) or {}
            if not isinstance(data, dict):
                return jsonify({"error": "Comando de partitura inválido."}), 400
            action = data.get("action", "state")
            if not isinstance(action, str):
                return jsonify({"error": "Comando de partitura inválido."}), 400
            mode = data.get("mode")
            if mode is not None and not isinstance(mode, str):
                return jsonify({"error": "Modo de partitura inválido."}), 400
            value = data.get("value")
            score_data = data.get("score")
            if score_data is not None and not isinstance(score_data, dict):
                return jsonify({"error": "La partitura del editor no es válida."}), 400
            try:
                result = self.run_on_ui_thread(
                    lambda: self.score_editor_playback_command(
                        action,
                        score_data=score_data,
                        value=value,
                        mode=mode
                    )
                )
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"error": str(error)}), 400
            return jsonify(result)

        @app.route("/api/scores")
        def web_scores():
            return jsonify(self.piano_session.score_catalog())

        @app.route("/api/scores", methods=["POST"])
        def web_create_score():
            data = request.get_json(silent=True) or {}
            name = data.get("name", "Partitura")
            try:
                created = self.run_on_ui_thread(
                    lambda: self.piano_session.create_score(name)
                )
                self.run_on_ui_thread(self.piano_session.save_project)
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"error": str(error)}), 400
            return jsonify(created)

        @app.route("/api/scores/import-midi", methods=["POST"])
        def web_create_score_from_midi():
            if not self.ensure_current_project():
                return jsonify({
                    "ok": False,
                    "project_required": True,
                    "error": "Debes abrir o crear un proyecto."
                }), 409

            data = request.get_json(silent=True) or {}
            midi_reference = data.get("path", "")
            if not isinstance(midi_reference, str) or not midi_reference.strip():
                return jsonify({"error": "Archivo MIDI inválido."}), 400

            score_name = data.get("name")
            if score_name is not None and not isinstance(score_name, str):
                return jsonify({"error": "Nombre de partitura inválido."}), 400

            try:
                created = self.run_on_ui_thread(
                    lambda: self.piano_session.create_score_from_midi(
                        midi_reference,
                        score_name
                    )
                )
                self.run_on_ui_thread(self.piano_session.save_project)
                self.schedule_ui_refresh()
            except FileNotFoundError as error:
                return jsonify({"error": str(error)}), 404
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"error": str(error)}), 400

            return jsonify({
                "score": created,
                "piano": self._piano_state_payload()
            })

        @app.route("/api/scores/import-musicxml", methods=["POST"])
        def web_create_score_from_musicxml():
            if not self.ensure_current_project():
                return jsonify({
                    "ok": False,
                    "project_required": True,
                    "error": "Debes abrir o crear un proyecto."
                }), 409

            uploaded = request.files.get("file")
            score_name = request.form.get("name", "")
            if uploaded is None or not uploaded.filename:
                return jsonify({"error": "Debes subir un archivo MusicXML."}), 400

            extension = os.path.splitext(uploaded.filename)[1].lower()
            if extension not in (".musicxml", ".xml", ".mxl"):
                return jsonify({"error": "Seleccioná un archivo .musicxml, .xml o .mxl."}), 400

            temp_file = tempfile.NamedTemporaryFile(
                delete=False,
                suffix=extension
            )
            temp_path = temp_file.name
            temp_file.close()

            try:
                uploaded.save(temp_path)

                def import_in_ui():
                    with self.web_lock:
                        return self.piano_session.create_score_from_musicxml(
                            temp_path,
                            score_name
                        )

                created = self.run_on_ui_thread(import_in_ui)
                self.run_on_ui_thread(self.piano_session.save_project)
                self.schedule_ui_refresh()
            except FileNotFoundError as error:
                return jsonify({"error": str(error)}), 404
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"error": str(error)}), 400
            finally:
                if os.path.isfile(temp_path):
                    try:
                        os.remove(temp_path)
                    except OSError as error:
                        print("No se pudo limpiar archivo temporal de MusicXML:", error)

            return jsonify({
                "score": created,
                "piano": self._piano_state_payload()
            })

        @app.route("/api/scores/<score_id>")
        def web_get_score(score_id):
            score = self.piano_session.get_score(score_id)
            if score is None:
                return jsonify({"error": "Partitura no encontrada."}), 404
            return jsonify(score)

        @app.route("/api/scores/<score_id>", methods=["PUT"])
        def web_update_score(score_id):
            data = request.get_json(silent=True)
            if not isinstance(data, dict):
                return jsonify({"error": "Datos de partitura inválidos."}), 400
            if data.get("id") != score_id:
                return jsonify({"error": "La partitura no coincide con la ruta."}), 400
            try:
                updated = self.run_on_ui_thread(
                    lambda: self.piano_session.update_score(data)
                )
                self.run_on_ui_thread(self.piano_session.save_project)
                self.schedule_ui_refresh()
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"error": str(error)}), 400
            return jsonify(updated)

        @app.route("/api/scores/<score_id>", methods=["DELETE"])
        def web_delete_score(score_id):
            try:
                self.run_on_ui_thread(lambda: self.piano_session.delete_score(score_id))
                self.run_on_ui_thread(self.piano_session.save_project)
                self.schedule_ui_refresh()
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"error": str(error)}), 400
            return jsonify({"ok": True})

        @app.route("/api/scores/use", methods=["POST"])
        def web_use_score():
            data = request.get_json(silent=True) or {}
            score_id = data.get("id")
            if not isinstance(score_id, str) or not score_id:
                return jsonify({"error": "Partitura inválida."}), 400
            try:
                self.run_on_ui_thread(lambda: self.piano_session.use_score(score_id))
                self.run_on_ui_thread(self.piano_session.save_project)
                self.schedule_ui_refresh()
            except (OSError, ValueError, RuntimeError) as error:
                return jsonify({"error": str(error)}), 400
            return jsonify(self._piano_state_payload())

    def safe_upload_filename(
        self,
        filename
    ):

        name = os.path.basename(
            filename or "archivo"
        )

        name = re.sub(
            r"[^A-Za-z0-9_.-]",
            "_",
            name
        )

        stamp = int(
            time.time() * 1000
        )

        return f"{stamp}_{name}"

    def get_scene_by_index(
        self,
        index
    ):

        if index < 0 or index >= len(
            self.scenes
        ):
            return None

        return self.scenes[
            index
        ]

    def get_face_by_index(
        self,
        scene_index,
        face_index
    ):

        scene = self.get_scene_by_index(
            scene_index
        )

        if scene is None:
            return None

        if face_index < 0 or face_index >= len(
            scene.faces
        ):
            return None

        return scene.faces[
            face_index
        ]

    def schedule_ui_refresh(self):

        self.root.after(
            0,
            self.refresh_desktop_ui
        )

    def run_on_ui_thread(
        self,
        callback
    ):

        done = threading.Event()
        state = {
            "error": None,
            "value": None
        }

        def wrapper():

            try:

                state["value"] = callback()

            except Exception as e:

                state["error"] = e

            finally:

                done.set()

        self.root.after(
            0,
            wrapper
        )

        done.wait()

        if state["error"] is not None:

            raise state["error"]

        return state["value"]

    def refresh_desktop_ui(self):

        self.update_scene_combo()
        self.update_scene_label()
        self.redraw()

        if self.player_windows and not self.execution_mode:

            self.show_edit_outputs()

    def update_piano_settings_from_web(self, values):

        if not isinstance(values, dict):
            raise ValueError("Datos de ajustes de piano inválidos.")

        allowed = {
            "left_color",
            "left_upcoming_color",
            "left_active_color",
            "right_color",
            "right_upcoming_color",
            "right_active_color",
            "left_black_upcoming_color",
            "left_black_active_color",
            "right_black_upcoming_color",
            "right_black_active_color",
            "incorrect_color",
            "show_note_names",
            "show_midi_numbers",
            "keyboard_progressive_upcoming_fill",
            "sound_enabled",
            "metronome_enabled",
            "metronome_tempo_mode",
            "metronome_bpm",
            "metronome_subdivision",
            "audio_output_name",
            "audio_muted",
            "audio_volume_percent",
            "note_notation",
            "keyboard_min_pitch",
            "keyboard_max_pitch",
            "left_max_pitch",
            "keyboard_semitone_offset",
            "anticipation_seconds",
            "anticipation_scale",
            "keyboard_entry_zone_eighths",
            "keyboard_upcoming_segment_gap_pixels",
            "white_key_width_offset_percent",
            "black_key_width_offset_percent",
            "note_spacing",
            "indicator_size",
            "score_symbol_size_offset_percent",
            "score_note_duration_line_enabled",
            "anticipation_orientation",
            "key_widths"
        }
        unknown = set(values) - allowed
        if unknown:
            unknown_label = ", ".join(sorted(unknown))
            raise ValueError(
                f"Los ajustes no son válidos: {unknown_label}."
            )

        settings = self.piano_session.settings
        current = settings.to_dict()
        changes = {}

        color_keys = (
            "left_color",
            "left_upcoming_color",
            "left_active_color",
            "right_color",
            "right_upcoming_color",
            "right_active_color",
            "left_black_upcoming_color",
            "left_black_active_color",
            "right_black_upcoming_color",
            "right_black_active_color",
            "incorrect_color"
        )
        for key in color_keys:
            if key not in values:
                continue
            value = values.get(key)
            if (
                not isinstance(value, str)
                or not re.fullmatch(r"#[0-9a-fA-F]{6}", value)
            ):
                raise ValueError("Uno de los colores no tiene formato HEX válido.")
            changes[key] = value.lower()

        bool_keys = (
            "show_note_names",
            "show_midi_numbers",
            "keyboard_progressive_upcoming_fill",
            "sound_enabled",
            "metronome_enabled",
            "audio_muted",
            "score_note_duration_line_enabled"
        )
        for key in bool_keys:
            if key not in values:
                continue
            value = values.get(key)
            if not isinstance(value, bool):
                raise ValueError("Las opciones booleanas no son válidas.")
            changes[key] = value

        if "audio_output_name" in values:
            output_name = values.get("audio_output_name")
            if not isinstance(output_name, str):
                raise ValueError("La salida de audio debe ser texto.")
            changes["audio_output_name"] = output_name.strip()

        if "note_notation" in values:
            notation = values.get("note_notation")
            if notation not in ("C", "DO"):
                raise ValueError("La nomenclatura debe ser C o DO.")
            changes["note_notation"] = notation

        if "metronome_tempo_mode" in values:
            tempo_mode = str(values.get("metronome_tempo_mode") or "").strip().lower()
            if tempo_mode not in ("sync", "manual"):
                raise ValueError("El modo de tempo del metrónomo no es válido.")
            changes["metronome_tempo_mode"] = tempo_mode

        if "metronome_subdivision" in values:
            subdivision = str(values.get("metronome_subdivision") or "").strip()
            if subdivision not in self.piano_session.METRONOME_SUBDIVISION_MAP:
                raise ValueError("La subdivisión del metrónomo no es válida.")
            changes["metronome_subdivision"] = subdivision

        if "anticipation_orientation" in values:
            orientation = values.get("anticipation_orientation")
            if orientation not in ("vertical", "horizontal"):
                raise ValueError("La orientación debe ser vertical u horizontal.")
            changes["anticipation_orientation"] = orientation

        def read_number(name, integer=True):
            value = values.get(name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"El ajuste {name} no es numérico.")
            if not math.isfinite(float(value)):
                raise ValueError(f"El ajuste {name} no es válido.")
            return int(value) if integer else float(value)

        int_keys = (
            "keyboard_min_pitch",
            "keyboard_max_pitch",
            "left_max_pitch",
            "keyboard_semitone_offset",
            "keyboard_entry_zone_eighths",
            "keyboard_upcoming_segment_gap_pixels",
            "metronome_bpm"
        )
        for key in int_keys:
            if key in values:
                changes[key] = read_number(key, integer=True)
        if "metronome_bpm" in values and "metronome_tempo_mode" not in changes:
            changes["metronome_tempo_mode"] = "manual"

        float_keys = (
            "anticipation_seconds",
            "anticipation_scale",
            "white_key_width_offset_percent",
            "black_key_width_offset_percent",
            "note_spacing",
            "indicator_size",
            "score_symbol_size_offset_percent",
            "audio_volume_percent"
        )
        for key in float_keys:
            if key in values:
                changes[key] = read_number(key, integer=False)

        if "key_widths" in values:
            widths = values.get("key_widths")
            if not isinstance(widths, dict):
                raise ValueError("key_widths debe ser un objeto de teclas.")
            normalized = {}
            for pitch, ratio in widths.items():
                if isinstance(pitch, bool) or not str(pitch).isdigit():
                    raise ValueError("Una tecla de key_widths no es válida.")
                pitch_number = int(pitch)
                if not 0 <= pitch_number <= 127:
                    raise ValueError("Una tecla de key_widths está fuera de rango.")
                if isinstance(ratio, bool) or not isinstance(ratio, (int, float)):
                    raise ValueError("El ancho de una tecla no es numérico.")
                ratio_value = float(ratio)
                if not math.isfinite(ratio_value):
                    raise ValueError("El ancho de una tecla no es válido.")
                if not 0.5 <= ratio_value <= 1.5:
                    raise ValueError("Cada ancho de tecla debe estar entre -50% y +50%.")
                normalized[str(pitch_number)] = ratio_value
            current_widths = current.get("key_widths", {})
            if not isinstance(current_widths, dict):
                current_widths = {}
            merged_widths = dict(current_widths)
            for pitch, ratio in normalized.items():
                if abs(ratio - 1.0) < 1e-9:
                    merged_widths.pop(pitch, None)
                else:
                    merged_widths[pitch] = ratio
            changes["key_widths"] = merged_widths

        merged = dict(current)
        merged.update(changes)

        if not 0 <= merged["keyboard_min_pitch"] <= 127:
            raise ValueError("keyboard_min_pitch debe estar entre 0 y 127.")
        if not merged["keyboard_min_pitch"] <= merged["keyboard_max_pitch"] <= 127:
            raise ValueError("keyboard_max_pitch debe estar entre min y 127.")
        if not (
            merged["keyboard_min_pitch"]
            <= merged["left_max_pitch"]
            <= merged["keyboard_max_pitch"]
        ):
            raise ValueError("left_max_pitch debe quedar dentro del rango del teclado.")
        if not -4 <= merged["keyboard_semitone_offset"] <= 4:
            raise ValueError("keyboard_semitone_offset debe estar entre -4 y 4.")
        if not 0.25 <= merged["anticipation_seconds"] <= 30.0:
            raise ValueError("anticipation_seconds debe estar entre 0.25 y 30.")
        if not 0.1 <= merged["anticipation_scale"] <= 5.0:
            raise ValueError("anticipation_scale debe estar entre 0.1 y 5.")
        if not 1 <= merged["keyboard_entry_zone_eighths"] <= 7:
            raise ValueError("keyboard_entry_zone_eighths debe estar entre 1 y 7.")
        if not 0 <= merged["keyboard_upcoming_segment_gap_pixels"] <= 12:
            raise ValueError("keyboard_upcoming_segment_gap_pixels debe estar entre 0 y 12.")
        if not -50.0 <= merged["white_key_width_offset_percent"] <= 50.0:
            raise ValueError("white_key_width_offset_percent debe estar entre -50 y 50.")
        if not -50.0 <= merged["black_key_width_offset_percent"] <= 50.0:
            raise ValueError("black_key_width_offset_percent debe estar entre -50 y 50.")
        if not 0.1 <= merged["note_spacing"] <= 4.0:
            raise ValueError("note_spacing debe estar entre 0.1 y 4.")
        if not 0.1 <= merged["indicator_size"] <= 1.0:
            raise ValueError("indicator_size debe estar entre 0.1 y 1.")
        if not -50.0 <= merged["score_symbol_size_offset_percent"] <= 50.0:
            raise ValueError("score_symbol_size_offset_percent debe estar entre -50 y 50.")
        if not 0.0 <= merged["audio_volume_percent"] <= 100.0:
            raise ValueError("audio_volume_percent debe estar entre 0 y 100.")
        if merged.get("metronome_tempo_mode") not in ("sync", "manual"):
            raise ValueError("metronome_tempo_mode debe ser sync o manual.")
        if not (
            self.piano_session.METRONOME_BPM_MIN
            <= merged["metronome_bpm"]
            <= self.piano_session.METRONOME_BPM_MAX
        ):
            raise ValueError(
                "metronome_bpm debe estar entre "
                f"{self.piano_session.METRONOME_BPM_MIN} y "
                f"{self.piano_session.METRONOME_BPM_MAX}."
            )

        settings.update(**changes)
        if {"sound_enabled", "audio_output_name", "metronome_enabled"} & set(changes):
            self.piano_session.apply_audio_preferences()
        if hasattr(self, "score_editor_session") and self.score_editor_session is not None:
            self.score_editor_session.settings.update(**settings.to_dict())
            if {"sound_enabled", "audio_output_name", "metronome_enabled"} & set(changes):
                self.score_editor_session.apply_audio_preferences()

    def get_piano_settings_payload(self):

        current_scene_index = -1
        if self.current_scene in self.scenes:
            current_scene_index = self.scenes.index(self.current_scene)

        scenes = []
        assignments = {
            "piano_keyboard": None,
            "piano_anticipation": None
        }

        for scene_index, scene in enumerate(self.scenes):
            face_items = []
            for face_index, face in enumerate(scene.faces):
                if face.content_source == "piano_keyboard":
                    label = "Teclado MIDI"
                elif face.content_source == "piano_anticipation":
                    label = "Anticipación MIDI"
                else:
                    label = os.path.basename(face.filename) or "Cara vacía"
                if face.content_source in assignments:
                    assignments[face.content_source] = {
                        "scene_index": scene_index,
                        "face_index": face_index
                    }
                face_items.append({
                    "index": face_index,
                    "label": label,
                    "content_source": face.content_source
                })
            scenes.append({
                "index": scene_index,
                "name": scene.name,
                "faces": face_items
            })

        audio_outputs = self.piano_session.list_audio_outputs()
        selected_output = self.piano_session.settings.audio_output_name
        selected_is_probably_silent = (
            bool(selected_output)
            and self.piano_session.is_probably_silent_audio_output(selected_output)
        )
        return {
            "settings": self.piano_session.settings.to_dict(),
            "audio_outputs": audio_outputs,
            "audio_selected_available": (
                not selected_output
                or selected_output in audio_outputs
            ),
            "audio_selected_probably_silent": selected_is_probably_silent,
            "scenes": scenes,
            "current_scene_index": current_scene_index,
            "surfaces": assignments
        }

    def get_web_state(self):

        with self.web_lock:

            current_scene_index = -1

            if self.current_scene in self.scenes:

                current_scene_index = self.scenes.index(
                    self.current_scene
                )

            scenes = []

            canvas_width, canvas_height = self.get_scene_space(
                self.current_scene
            )

            for scene in self.scenes:

                faces = []

                for face in scene.faces:

                    faces.append({
                        "points": face.points,
                        "file": os.path.basename(
                            face.filename
                        ),
                        "content_source": face.content_source,
                        "flip_x": face.flip_x,
                        "flip_y": face.flip_y,
                        "rotation_degrees": face.rotation_degrees,
                        "shape": face.shape,
                        "depth_point": face.depth_point
                    })

                scenes.append({
                    "name": scene.name,
                    "screen_index": scene.screen_index,
                    "space_width": scene.space_width,
                    "space_height": scene.space_height,
                    "orientation": self.get_scene_orientation(scene),
                    "faces": faces,
                    "game": (
                        scene.game_config.to_dict()
                        if getattr(scene, "game_config", None) is not None
                        else None
                    )
                })

            return {
                "scenes": scenes,
                "current_scene_index": current_scene_index,
                "screens": self.available_screens,
                "execution_mode": self.execution_mode,
                "web_control_active": self.web_control_active,
                "single_screen": len(self.available_screens) <= 1,
                "canvas_width": canvas_width,
                "canvas_height": canvas_height,
                "web_local_url": f"http://127.0.0.1:{self.web_port}",
                "web_lan_url": f"http://{self.web_host_ip}:{self.web_port}",
                "project": self.get_current_project_info(),
                "projects": [
                    {
                        "name": project["name"],
                        "path": project["path"]
                    }
                    for project in self.get_project_list()
                ],
                "piano": self._piano_state_payload()
            }

    def web_stream_frames(self):

        while True:

            if self.execution_mode and not self.piano_session.loaded:

                time.sleep(
                    0.1
                )

                continue

            try:
                with self.web_lock:

                    width, height = self.get_scene_space(
                        self.current_scene
                    )

                    width = max(width, 2)
                    height = max(height, 2)

                    frame = self.render_scene(
                        width,
                        height,
                        self.current_scene,
                        playback=self.execution_mode
                    )

                ok, buffer = cv2.imencode(
                    ".jpg",
                    frame,
                    [
                        int(cv2.IMWRITE_JPEG_QUALITY),
                        80
                    ]
                )

                if ok:

                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n\r\n"
                        + buffer.tobytes()
                        + b"\r\n"
                    )

            except Exception as e:

                print(
                    "Error stream web:",
                    e
                )

            time.sleep(
                0.04
            )

    def enter_web_control(self):

        self.web_control_active = True

        self.execution_mode = False

        self.stop_execution_workers()

        self.root.withdraw()

        self.close_all_players()

        if self.current_scene:

            self.play_scene(
                self.current_scene
            )

    def apply_web_control_cursor(
        self,
        *widgets
    ):

        cursor = "none" if self.web_control_active else ""

        for widget in widgets:

            if widget is None:
                continue

            try:

                widget.configure(
                    cursor=cursor
                )

            except tk.TclError:

                pass

    def release_web_control(self):

        self.web_control_active = False

        self.execution_mode = False

        self.stop_execution_workers()

        self.close_all_players()

        self.root.deiconify()
        self.root.lift()
        self.apply_web_control_cursor(
            self.root,
            self.canvas
        )

    # =========================================================
    # REPRODUCCIÓN
    # =========================================================

    def execute_scenes(self, notify=True, start_playback=True):

        if not self.require_project_for_desktop_action():
            return False

        if not self.scenes:
            return False

        if not self.validate_scene_outputs():
            return False

        self._ensure_score_editor_runtime()
        self._cancel_score_editor_step_pause()
        self.score_editor_session.stop()
        self.score_editor_playback_mode = "edit"
        self.score_editor_visual_until = 0.0
        self.score_editor_force_visual = False

        if self.piano_session.loaded:
            if start_playback:
                try:
                    self.piano_session.start(
                        delayed=True,
                        delay_seconds=self.piano_start_delay_seconds()
                    )
                    self.piano_delay_after_stop = False
                except (OSError, ValueError, RuntimeError) as error:
                    if not notify:
                        raise
                    messagebox.showerror("Piano MIDI", str(error))
                    return False
            else:
                self.piano_session.stop()
                self.piano_delay_after_stop = True

        self.execution_mode = True

        self.dragging = False
        self.selected_corner = None
        self.dragging_face_move = False
        self.face_last_drag_scene_point = None

        for scene in self.scenes:

            for face in scene.faces:

                face.start_animation()

            game = getattr(scene, "game_config", None)
            if game is not None:
                self.vision_backend.start(
                    camera_index=game.camera_index,
                    aruco_layout=game.aruco_layout,
                    detection_mode=getattr(game, "detection_mode", "yolo"),
                    tracking_marker_id=getattr(game, "tracking_marker_id", 3)
                )

        self.close_all_players()

        for scene in self.scenes:

            self.play_scene(
                scene
            )
        if self.piano_session.loaded:
            self.show_piano_transport()
            if self.piano_preview_after is None:
                self.piano_preview_after = self.root.after(100, self.refresh_piano_preview)
        return True

    def exit_execution_mode(self):

        self.execution_mode = False

        self.stop_execution_workers()

        self.dragging = False
        self.selected_corner = None
        self.dragging_face_move = False
        self.face_last_drag_scene_point = None

        self.close_all_players()
        self.player_running = False
        self.redraw()
        self.show_edit_outputs()

    def enter_edit_mode(self):

        if self.web_control_active:

            self.release_web_control()

            return

        self.exit_execution_mode()
        self.root.deiconify()
        self.root.lift()

    def stop_execution_workers(self):
        self._set_piano_repeat_active(False)
        self.close_piano_controls()
        self.piano_session.stop()
        if hasattr(self, "score_editor_session") and self.score_editor_session is not None:
            self._cancel_score_editor_step_pause()
            self.score_editor_session.stop()
            self.score_editor_visual_until = 0.0
            self.score_editor_force_visual = False

        for scene in self.scenes:

            for face in scene.faces:

                face.stop_animation()

        for player in self.player_windows.values():

            stop_event = player.get(
                "render_stop_event"
            )

            if stop_event is not None:
                stop_event.set()

    def close_piano_controls(self):
        if getattr(self, "piano_preview_after", None) is not None:
            self.root.after_cancel(self.piano_preview_after)
            self.piano_preview_after = None
        if getattr(self, "piano_transport_window", None) is not None:
            self.piano_transport_window.destroy()
            self.piano_transport_window = None

    def show_edit_outputs(self):

        if self.current_scene is None:
            return

        for scene in list(self.player_windows):

            if scene != self.current_scene:

                self.close_scene_player(scene)

        if self.current_scene not in self.player_windows:

            self.play_scene(self.current_scene)

        self.player_running = bool(
            self.player_windows
        )

    def play_scene(
        self,
        scene=None
    ):

        if scene is None:

            scene = self.current_scene

        if scene is None:
            return

        self.close_scene_player(
            scene
        )

        screen = self.get_screen(
            scene.screen_index
        )

        player_window = tk.Toplevel(
            self.root
        )

        player_window.title(
            scene.name
        )

        player_window.configure(
            bg="black"
        )

        player_window.overrideredirect(
            True
        )

        geometry = self.build_screen_geometry(
            screen
        )

        player_window.geometry(
            geometry
        )

        try:

            player_window.attributes(
                "-topmost",
                True
            )

        except tk.TclError:

            pass

        player_canvas = tk.Canvas(
            player_window,
            bg="black",
            width=screen["width"],
            height=screen["height"],
            highlightthickness=0
        )

        player_canvas.pack(
            fill="both",
            expand=True
        )
        self.apply_web_control_cursor(
            player_window,
            player_canvas
        )

        player_window.bind(
            "<Escape>",
            self.escape
        )

        player_window.bind(
            "<F11>",
            self.escape
        )

        self.player_windows[
            scene
        ] = {
            "window": player_window,
            "canvas": player_canvas,
            "screen_width": screen["width"],
            "screen_height": screen["height"],
            "image_item": None,
            "latest_output": None,
            "latest_output_id": 0,
            "displayed_output_id": -1,
            "render_stop_event": threading.Event(),
            "running": True
        }

        player = self.player_windows[
            scene
        ]

        if self.execution_mode or scene == self.current_scene:

            threading.Thread(
                target=self.player_render_worker,
                args=(scene, player),
                daemon=True
            ).start()

        self.player_running = True

        print(
            f"[player] Ventana creada para '{scene.name}' "
            f"-> {screen['name']} ({screen['width']}x{screen['height']})"
        )

        player_window.after(
            50,
            lambda: self.player_loop(scene)
        )

        # Reafirma tamaño exacto de salida en pantalla asignada.
        player_window.update_idletasks()
        player_window.geometry(
            self.build_screen_geometry(screen)
        )

        player_window.lift()

    def player_render_worker(
        self,
        scene,
        player
    ):

        stop_event = player[
            "render_stop_event"
        ]

        width = int(
            player["screen_width"]
        )

        height = int(
            player["screen_height"]
        )

        render_scale = 1.0

        render_width = max(
            int(width * render_scale),
            1
        )

        render_height = max(
            int(height * render_scale),
            1
        )

        while (
            not stop_event.is_set()
            and player.get("running", False)
            and (self.execution_mode or scene == self.current_scene)
        ):

            started_at = time.perf_counter()

            try:

                output = self.render_scene(
                    render_width,
                    render_height,
                    scene,
                    playback=self.execution_mode,
                    show_screen_border=(
                        (not self.execution_mode)
                        and (not self._score_editor_visual_active())
                    )
                )

                if render_width != width or render_height != height:

                    output = cv2.resize(
                        output,
                        (
                            width,
                            height
                        ),
                        interpolation=cv2.INTER_LINEAR
                    )

                if (
                    stop_event.is_set()
                    or (
                        not self.execution_mode
                        and scene != self.current_scene
                    )
                ):
                    return

                player["latest_output"] = output
                player["latest_output_id"] += 1

            except Exception as e:

                print(
                    f"[player] Error renderizando '{scene.name}': {e}"
                )

                traceback.print_exc()

                if stop_event.wait(0.1):
                    return

            elapsed = time.perf_counter() - started_at
            target_fps = 30 if self.execution_mode else 12
            remaining = (1.0 / target_fps) - elapsed

            if remaining > 0 and stop_event.wait(remaining):
                return

    # =========================================================
    # LOOP DEL PLAYER
    # =========================================================

    def player_loop(
        self,
        scene
    ):

        if not self.player_running:
            return

        player = self.player_windows.get(
            scene
        )

        if player is None:
            return

        if not player.get(
            "running",
            False
        ):
            return

        player_window = player[
            "window"
        ]

        player_canvas = player[
            "canvas"
        ]

        try:

            frame_started_at = time.perf_counter()

            width = int(
                player.get(
                    "screen_width",
                    0
                )
            )

            height = int(
                player.get(
                    "screen_height",
                    0
                )
            )

            if width <= 1 or height <= 1:

                screen = self.get_screen(
                    scene.screen_index
                )

                width = int(screen["width"])
                height = int(screen["height"])

            output = player.get("latest_output")
            output_id = player.get("latest_output_id", 0)

            if (
                output is None
                or output_id == player.get("displayed_output_id")
            ):

                player_window.after(
                    16,
                    lambda: self.player_loop(scene)
                )

                return

            player["displayed_output_id"] = output_id

            output = cv2.cvtColor(
                output,
                cv2.COLOR_BGR2RGB
            )

            image = Image.fromarray(
                output
            )

            photo = ImageTk.PhotoImage(
                image
            )

            image_item = player.get(
                "image_item"
            )

            if image_item is None:

                image_item = player_canvas.create_image(
                    0,
                    0,
                    image=photo,
                    anchor="nw",
                    tags="player_image"
                )

                player["image_item"] = image_item

            else:

                player_canvas.itemconfig(
                    image_item,
                    image=photo
                )

            player_canvas.photo = photo

            elapsed_ms = int(
                (time.perf_counter() - frame_started_at) * 1000
            )

            next_delay = max(
                1,
                33 - elapsed_ms
            )

            player_window.after(
                next_delay,
                lambda: self.player_loop(scene)
            )

        except tk.TclError as e:

            window_alive = False

            try:
                window_alive = player_window.winfo_exists()
            except Exception:
                window_alive = False

            print(
                f"[player] TclError en '{scene.name}' "
                f"(ventana viva: {window_alive}): {e}"
            )

            if window_alive:

                player_window.after(
                    100,
                    lambda: self.player_loop(scene)
                )

                return

            self.player_windows.pop(
                scene,
                None
            )

            if self.execution_mode or scene == self.current_scene:

                self.play_scene(
                    scene
                )

        except Exception as e:

            print(
                f"[player] Error inesperado en '{scene.name}': {e}"
            )

            traceback.print_exc()

            player_window.after(
                100,
                lambda: self.player_loop(scene)
            )

    # =========================================================
    # CERRAR PLAYER
    # =========================================================

    def close_scene_player(
        self,
        scene
    ):

        player = self.player_windows.pop(
            scene,
            None
        )

        if not player:
            return

        player[
            "running"
        ] = False

        stop_event = player.get(
            "render_stop_event"
        )

        if stop_event is not None:
            stop_event.set()

        window = player.get(
            "window"
        )

        if window:

            try:

                window.destroy()

            except:
                pass

        self.player_running = bool(
            self.player_windows
        )

    def close_all_players(
        self,
        event=None
    ):

        for scene in list(
            self.player_windows.keys()
        ):

            self.close_scene_player(
                scene
            )

        self.player_running = False

    # =========================================================
    # CERRAR MEDIOS
    # =========================================================

    def close_all_media(self):
        self.close_piano_controls()
        self.piano_session.stop()
        if hasattr(self, "score_editor_session") and self.score_editor_session is not None:
            self._cancel_score_editor_step_pause()
            self.score_editor_session.stop()
            self.score_editor_visual_until = 0.0
            self.score_editor_force_visual = False

        for scene in self.scenes:

            for face in scene.faces:

                face.close_media()

        self.game_engines = {}

    # =========================================================
    # ESCAPE
    # =========================================================

    def escape(
        self,
        event=None
    ):

        if self.execution_mode:

            self.exit_execution_mode()

        elif self.player_windows:

            self.close_all_players()

        else:

            self.piano_session.stop()
            if hasattr(self, "score_editor_session") and self.score_editor_session is not None:
                self._cancel_score_editor_step_pause()
                self.score_editor_session.stop()
                self.score_editor_force_visual = False
            self.vision_backend.stop()
            self.root.destroy()


# =============================================================
# MAIN
# =============================================================

if __name__ == "__main__":

    configure_windows_dpi_awareness()

    root = tk.Tk()

    app = VideoMapper(
        root
    )

    root.mainloop()
