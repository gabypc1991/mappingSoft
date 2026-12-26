let state = null;
let selectedFace = -1;
let dragging = -1;
let draggingFaceMove = false;
let draggingFaceResize = false;
let draggingEdge = -1;
let faceResizeStartPoints = null;
let faceLastDragWorldPoint = null;
let menuFace = -1;
let projectsModal = null;
let midiLibraryModal = null;
let devicesModal = null;
let galleryModal = null;
let galleryMode = "add";
let galleryShape = "rectangle";
let gallerySelection = null;
let dragSyncInFlight = false;
let dragSyncPending = false;
let dragSyncPendingForce = false;
let lastDragSyncAt = 0;
let activePointerId = null;
let longPressTimer = null;
let longPressTriggered = false;
let touchStartX = 0;
let touchStartY = 0;
let pianoState = null;
let pianoPolling = false;
let pianoSeeking = false;
let pianoSeekPending = null;
let pianoSeekInFlight = false;
let pianoSeekTimer = null;
let pianoCommandError = "";
let pianoStateSyncAtMs = 0;
let pianoTransportEntryZoneEighths = 4;
let pianoTransportEntryZoneSaving = false;
let scoreSymbolSizeOffsetPercent = 0;
let scoreSymbolSizeSaving = false;
let scoreNoteDurationLineEnabled = false;
let scoreNoteDurationLineSaving = false;
let scoreSymbolPulseRunning = false;
let scoreAutoPulseTickRunning = false;
let scoreAutoPulseEnabled = false;
let scoreAutoPulseIntervalId = null;
let mainTransportExpanded = true;
let scoreExecImmersiveMode = false;
let scoreExecFullscreenWakeLock = null;
let scoreExecTransportHeightUpdateScheduled = false;
let scoreLibraryModal = null;
let scoreCatalogLoadingModal = null;
let uploadTaskModal = null;
let uploadTaskAutoCloseTimer = null;
let scoreFromMidiModal = null;
let scoreMusicXmlImportModal = null;
let scoreEditorModal = null;
let scoreStaffEditorModal = null;
let scoreCatalog = null;
let scoreSelectedId = null;
let scoreFromMidiSelectedPath = null;
let scoreEditing = null;
let scoreGeometry = [];
let scoreEditButtons = [];
let scoreStaffEditing = null;
let scoreStaffGeometry = null;
let scoreStaffGuidePoint = null;
let scoreStaffEditMode = "add";
let scoreMainGuidePoint = null;
let scoreEditorPlaybackMode = "edit";
let scoreEditorPlaybackState = null;
let scoreEditorPlaybackStateSyncAtMs = 0;
let scoreEditorPlaybackPolling = false;
let scoreEditorPlaybackDirty = false;
let scoreEditorLocalDirty = false;
let scoreEditorPlaybackSeekPending = null;
let scoreEditorPlaybackSeekTimer = null;
let scoreEditorPlaybackSeekInFlight = false;
let scoreEditorPlaybackPostQueue = Promise.resolve();
let scoreStaffMappingPreviewEnabled = false;
let scoreStaffMappingPreviewInFlight = false;
let scoreStaffMappingPreviewPending = null;
let scoreStaffMappingPreviewTimer = null;
let scoreStaffMappingPreviewLastKey = "";
let scoreExecScore = null;
let scoreExecLoading = false;
let scoreExecLoadError = "";
let scoreExecZoom = 1;
let scoreExecOffsetX = 0;
let scoreExecOffsetY = 0;
let scoreExecManualUntil = 0;
let scoreExecManualStartPage = 0;
let scoreExecManualSyncPage = 0;
let scoreExecRenderScheduled = false;
let scoreExecRenderForcePending = false;
let scoreExecLastRenderAtMs = 0;
let scoreExecLastPageLayout = null;
let scoreExecAutoScrollState = {
  left: { top: 0, atMs: 0 },
  right: { top: 0, atMs: 0 }
};
let scoreExecLastRightPageIndex = null;
let scoreExecPagesExpanded = true;
let scoreSymbolsStarted = false;
let scoreSymbolsReadyCount = 0;
const scoreSymbolCache = {};
const scoreExecPageBufferCache = new Map();
let midiCatalog = null;
let midiSelectedPath = null;
const uploadProgressHideTimers = { midi: null, gallery: null, scoreMusicXml: null };
let scoreMusicXmlImportXhr = null;
let scoreMusicXmlImportRunning = false;
let pianoSettingsModal = null;
let pianoSettingsData = null;
let pianoGlobalWidthOffsets = { white: 0, black: 0 };
let pianoKeyWidthRatios = {};
let pianoSettingsOriginalSnapshot = null;
let pianoSettingsPreviewDirty = false;
let pianoSettingsPreviewTimer = null;
let pianoSettingsPreviewInFlight = false;
let pianoSettingsPreviewQueued = false;
let pianoSettingsPreviewPromise = null;
let pianoSettingsFormHydrating = false;
let bannerTimer = null;
let webEditorStreamEnabled = true;
let webLayoutMode = "horizontal";
let verticalToolbarExpanded = true;
let webStartupExecutionBootstrapDone = false;
let webStartupExecutionBootstrapRunning = false;
let scoreEditorExecutionRestorePending = false;
let scoreEditorExecutionModeBeforePlayback = false;
let scoreEditorExecutionRestoreInFlight = false;

const LONG_PRESS_MS = 520;
const LONG_PRESS_MOVE_THRESHOLD = 12;
const FACE_EDGE_HIT_TOLERANCE_PX = 14;
const FACE_RESIZE_MIN_SIZE = 24;
const SCORE_PREVIEW_HOLD_MS = 2000;
const SCORE_EXEC_MIN_RENDER_INTERVAL_MS = 90;
const WEB_EDITOR_STREAM_URL = "/stream/editor";
const WEB_LAYOUT_MODE_STORAGE_KEY = "mappingsoft.web.layout.mode";
const WEB_LAYOUT_VERTICAL_TOOLBAR_STORAGE_KEY = "mappingsoft.web.layout.vertical.toolbar";
const PIANO_KEY_WIDTH_STEP_PERCENT = 0.5;
const PIANO_KEY_WIDTH_MIN_PERCENT = -50;
const PIANO_KEY_WIDTH_MAX_PERCENT = 50;
const SCORE_SYMBOL_SIZE_OFFSET_STEP_PERCENT = 1;
const SCORE_SYMBOL_SIZE_PULSE_DELTA_PERCENT = 0.01;
const SCORE_SYMBOL_SIZE_OFFSET_MIN_PERCENT = -50;
const SCORE_SYMBOL_SIZE_OFFSET_MAX_PERCENT = 50;
const SCORE_CLICK_ZONE_FILL_ALPHA = 0.06;
const SCORE_CLICK_ZONE_TIME_LINE_ALPHA = 0.16;
const SCORE_CLICK_ZONE_PITCH_LINE_ALPHA = 0.11;
const SCORE_DYNAMIC_MAX_SYSTEMS_PER_PAGE = 5;
const SCORE_DYNAMIC_MIN_SPACING = 2.15;
const SCORE_MAIN_CANVAS_RIGHT_MARGIN = 78;
const PIANO_BLACK_NOTES = new Set([1, 3, 6, 8, 10]);
const PIANO_NOTE_NAMES_C = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const PIANO_NOTE_NAMES_DO = ["DO", "DO#", "RE", "RE#", "MI", "FA", "FA#", "SOL", "SOL#", "LA", "LA#", "SI"];
const SCORE_PAGE_ASPECT = 216 / 330;

const CLEF_ICON_MAP = {
  sol: { label: "SOL", symbol: "𝄞", anchorPitch: 64 },
  fa: { label: "FA", symbol: "𝄢", anchorPitch: 43 },
  do: { label: "DO", symbol: "𝄡", anchorPitch: 60 }
};

const SCORE_SYMBOL_FILES = {
  clef_sol: "clef_sol.png",
  clef_fa: "clef_fa.png",
  clef_do: "clef_do.png",
  staff_bracket: "staff_bracket.svg",
  note_whole: "note_whole.png",
  note_half: "note_half.png",
  note_quarter: "note_quarter.png",
  note_eighth: "note_eighth.png",
  note_sixteenth: "note_sixteenth.png",
  note_thirty_second: "note_thirty_second.png",
  note_sixty_fourth: "note_sixty_fourth.png",
  accidental_flat: "accidental_flat.png",
  accidental_sharp: "accidental_sharp.png",
  rest_whole: "rest_whole.png",
  rest_half: "rest_half.png",
  rest_quarter: "rest_quarter.png",
  rest_eighth: "rest_eighth.png",
  rest_sixteenth: "rest_sixteenth.png",
  rest_thirty_second: "rest_thirty_second.png",
  rest_sixty_fourth: "rest_sixty_fourth.png"
};

const SCORE_HIGHLIGHT_COLOR_DEFAULTS = {
  left_upcoming_color: "#ffd28a",
  left_active_color: "#ff6b00",
  right_upcoming_color: "#a8dcff",
  right_active_color: "#0066ff"
};
const SCORE_NOTE_HEAD_ANCHOR_RATIO = {
  x: 0.344,
  y: 0.701
};

const SIDE_GROUP_DEFAULT_EXPANDED = {
  project: true,
  midi: true,
  control: false,
  red: false
};

const SIDE_SUBGROUP_DEFAULT_EXPANDED = {
  controlweb: true,
  scene: false
};

const canvas = document.getElementById("overlay");
const ctx = canvas.getContext("2d");
const menu = document.getElementById("menu");

function api(url, opts = {}) {
  return fetch(url, opts)
    .then((r) => readJsonBody(r, url))
    .catch((error) => {
      showBanner(error.message || "Error de red.", "error");
      throw error;
    });
}

async function fetchWithTimeout(url, options = {}, timeoutMs = 1200) {
  if (typeof AbortController === "undefined") {
    return fetch(url, options);
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, {
      ...options,
      signal: controller.signal
    });
  } finally {
    clearTimeout(timer);
  }
}

function updateSidebarToggleButton() {
  const button = document.getElementById("sidePanelToggle");
  if (!button) {
    return;
  }
  const collapsed = document.body.classList.contains("sidebar-collapsed");
  button.textContent = collapsed ? "☰ Panel" : "✕ Panel";
  button.setAttribute("aria-expanded", collapsed ? "false" : "true");
}

function normalizeWebLayoutMode(value) {
  return String(value || "").trim().toLowerCase() === "vertical"
    ? "vertical"
    : "horizontal";
}

function isWebLayoutVertical() {
  return webLayoutMode === "vertical";
}

function shouldUseSinglePageScoreExecutionLayout(totalPages = 1) {
  if (isWebLayoutVertical()) {
    return true;
  }
  if (totalPages <= 1) {
    return true;
  }
  if (typeof window === "undefined") {
    return false;
  }
  const width = Math.max(
    Number(window.innerWidth) || 0,
    Number(
      typeof document !== "undefined"
      && document.documentElement
      && document.documentElement.clientWidth
    ) || 0
  );
  const height = Math.max(
    Number(window.innerHeight) || 0,
    Number(
      typeof document !== "undefined"
      && document.documentElement
      && document.documentElement.clientHeight
    ) || 0
  );
  const hasCoarsePointer = (
    typeof window.matchMedia === "function"
    && window.matchMedia("(pointer: coarse)").matches
  );
  if (!hasCoarsePointer) {
    return false;
  }
  return width <= 1366 && height <= 1400;
}

function readUiStorage(key) {
  if (
    typeof window === "undefined"
    || !window.localStorage
    || typeof window.localStorage.getItem !== "function"
  ) {
    return null;
  }
  try {
    return window.localStorage.getItem(key);
  } catch (error) {
    console.error("No se pudo leer almacenamiento de interfaz:", error);
    return null;
  }
}

function writeUiStorage(key, value) {
  if (
    typeof window === "undefined"
    || !window.localStorage
    || typeof window.localStorage.setItem !== "function"
  ) {
    return;
  }
  try {
    window.localStorage.setItem(key, value);
  } catch (error) {
    console.error("No se pudo guardar almacenamiento de interfaz:", error);
  }
}

function refreshWebLayoutModeToggleButton() {
  const button = document.getElementById("webLayoutModeToggle");
  if (!button) {
    return;
  }
  const vertical = isWebLayoutVertical();
  button.textContent = vertical ? "🔄 Horizontal" : "🔄 Vertical";
  button.setAttribute(
    "aria-label",
    vertical ? "Cambiar a modo horizontal" : "Cambiar a modo vertical"
  );
  button.setAttribute(
    "title",
    vertical ? "Cambiar a modo horizontal" : "Cambiar a modo vertical"
  );
}

function setVerticalToolbarExpanded(expanded, options = {}) {
  const persist = !(options && options.persist === false);
  verticalToolbarExpanded = Boolean(expanded);
  const sideShell = document.getElementById("sideShell");
  if (sideShell && sideShell.classList) {
    sideShell.classList.toggle("vertical-toolbar-collapsed", !verticalToolbarExpanded);
  }
  const toggleButton = document.getElementById("verticalToolbarToggle");
  if (toggleButton) {
    toggleButton.textContent = verticalToolbarExpanded ? "▾ Herramientas" : "▸ Herramientas";
    toggleButton.setAttribute("aria-expanded", verticalToolbarExpanded ? "true" : "false");
  }
  if (persist) {
    writeUiStorage(
      WEB_LAYOUT_VERTICAL_TOOLBAR_STORAGE_KEY,
      verticalToolbarExpanded ? "expanded" : "collapsed"
    );
  }
}

function toggleVerticalToolbar() {
  setVerticalToolbarExpanded(!verticalToolbarExpanded);
}

function setWebLayoutMode(mode, options = {}) {
  const persist = !(options && options.persist === false);
  webLayoutMode = normalizeWebLayoutMode(mode);
  const vertical = isWebLayoutVertical();
  if (document.body && document.body.classList) {
    document.body.classList.toggle("web-layout-vertical", vertical);
  }
  refreshWebLayoutModeToggleButton();
  if (vertical) {
    if (document.body && document.body.classList && document.body.classList.contains("sidebar-collapsed")) {
      setSidebarCollapsed(false);
    }
    setVerticalToolbarExpanded(verticalToolbarExpanded, { persist: false });
  } else {
    const sideShell = document.getElementById("sideShell");
    if (sideShell && sideShell.classList) {
      sideShell.classList.remove("vertical-toolbar-collapsed");
    }
  }
  if (persist) {
    writeUiStorage(WEB_LAYOUT_MODE_STORAGE_KEY, webLayoutMode);
  }
  updateSidebarToggleButton();
  draw();
  updateScoreExecutionViewer({ force: true });
}

function toggleWebLayoutMode() {
  setWebLayoutMode(isWebLayoutVertical() ? "horizontal" : "vertical");
}

function initializeWebLayoutMode() {
  verticalToolbarExpanded = readUiStorage(WEB_LAYOUT_VERTICAL_TOOLBAR_STORAGE_KEY) !== "collapsed";
  const storedMode = normalizeWebLayoutMode(readUiStorage(WEB_LAYOUT_MODE_STORAGE_KEY));
  setWebLayoutMode(storedMode, { persist: false });
}

function clearUploadProgressHideTimer(kind) {
  if (!Object.prototype.hasOwnProperty.call(uploadProgressHideTimers, kind)) {
    return;
  }
  const timer = uploadProgressHideTimers[kind];
  if (timer !== null) {
    clearTimeout(timer);
    uploadProgressHideTimers[kind] = null;
  }
}

function setUploadProgress(kind, options = {}) {
  const root = document.getElementById(kind + "UploadProgress");
  const text = document.getElementById(kind + "UploadProgressText");
  const bar = document.getElementById(kind + "UploadProgressBar");
  if (!root || !text || !bar) {
    return;
  }

  const visible = options.visible !== false;
  if (!visible) {
    root.hidden = true;
    return;
  }

  clearUploadProgressHideTimer(kind);
  root.hidden = false;
  const indeterminate = options.indeterminate === true;
  const statusText = String(options.statusText || "Subiendo archivo...");
  text.textContent = statusText;

  const variant = String(options.variant || "info");
  bar.className = "progress-bar";
  if (indeterminate) {
    bar.classList.add("progress-bar-striped", "progress-bar-animated");
  }
  if (variant === "success") {
    bar.classList.add("bg-success");
  } else if (variant === "danger") {
    bar.classList.add("bg-danger");
  } else if (variant === "warning") {
    bar.classList.add("bg-warning", "text-dark");
  } else {
    bar.classList.add("bg-info", "text-dark");
  }

  if (indeterminate) {
    bar.style.width = "100%";
    bar.setAttribute("aria-valuenow", "0");
    bar.textContent = "…";
    return;
  }

  const numeric = Number(options.percent);
  const percent = Number.isFinite(numeric)
    ? Math.max(0, Math.min(100, numeric))
    : 0;
  bar.style.width = percent.toFixed(1) + "%";
  bar.setAttribute("aria-valuenow", percent.toFixed(1));
  bar.textContent = percent.toFixed(0) + "%";
}

function hideUploadProgressLater(kind, delayMs = 1000) {
  clearUploadProgressHideTimer(kind);
  uploadProgressHideTimers[kind] = setTimeout(() => {
    setUploadProgress(kind, { visible: false });
    uploadProgressHideTimers[kind] = null;
  }, Math.max(0, Number(delayMs) || 0));
}

function uploadFormDataWithProgress(url, formData, kind, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url, true);

    xhr.upload.addEventListener("progress", (event) => {
      const progressOptions = event.lengthComputable && event.total > 0
        ? {
          visible: true,
          percent: (event.loaded / event.total) * 100,
          statusText: "Subiendo archivo...",
          variant: "info"
        }
        : {
          visible: true,
          indeterminate: true,
          statusText: "Subiendo archivo...",
          variant: "info"
        };
      if (typeof onProgress === "function") {
        onProgress(progressOptions);
        return;
      }
      setUploadProgress(kind, progressOptions);
    });

    xhr.onerror = () => {
      reject(new Error("Error de red durante la subida."));
    };

    xhr.onabort = () => {
      reject(new Error("La subida fue cancelada."));
    };

    xhr.onload = () => {
      const raw = typeof xhr.responseText === "string" ? xhr.responseText : "";
      let payload = {};
      if (raw.trim()) {
        try {
          payload = JSON.parse(raw);
        } catch {
          const snippet = raw.replace(/\s+/g, " ").trim().slice(0, 180);
          const details = snippet ? " Respuesta: " + snippet : "";
          reject(new Error(
            "Respuesta JSON inválida en " + url + " (HTTP " + xhr.status + ")." + details
          ));
          return;
        }
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(payload);
        return;
      }

      const error = new Error(
        (payload && payload.error) ? payload.error : "No se pudo subir el archivo."
      );
      error.payload = payload;
      error.status = xhr.status;
      reject(error);
    };

    xhr.send(formData);
  });
}

function ensureScoreMusicXmlImportModal() {
  const modalElement = document.getElementById("scoreMusicXmlImportModal");
  if (!modalElement) {
    return null;
  }
  if (!scoreMusicXmlImportModal) {
    scoreMusicXmlImportModal = new bootstrap.Modal(modalElement, {
      backdrop: "static",
      keyboard: false
    });
  }
  return modalElement;
}

function setScoreMusicXmlImportModalState(options = {}) {
  const modalElement = ensureScoreMusicXmlImportModal();
  if (!modalElement) {
    return;
  }

  const statusText = document.getElementById("scoreMusicXmlImportStatusText");
  const errorBox = document.getElementById("scoreMusicXmlImportError");
  const cancelButton = document.getElementById("scoreMusicXmlImportCancelButton");
  const closeButton = document.getElementById("scoreMusicXmlImportCloseButton");
  const headerCloseButton = document.getElementById("scoreMusicXmlImportHeaderClose");

  if (statusText) {
    statusText.textContent = String(
      options.statusText || "Preparando importación MusicXML..."
    );
  }

  if (options.progressHidden === true) {
    setUploadProgress("scoreMusicXml", { visible: false });
  } else {
    setUploadProgress("scoreMusicXml", {
      visible: true,
      indeterminate: options.indeterminate === true,
      percent: options.percent,
      statusText: options.progressText || options.statusText,
      variant: options.variant || "info"
    });
  }

  if (errorBox) {
    if (options.errorMessage) {
      errorBox.hidden = false;
      errorBox.textContent = String(options.errorMessage);
    } else {
      errorBox.hidden = true;
      errorBox.textContent = "";
    }
  }

  const canCancel = options.canCancel === true;
  if (cancelButton) {
    cancelButton.hidden = !canCancel;
    cancelButton.disabled = !canCancel;
  }

  const canClose = options.canClose === true;
  if (closeButton) {
    closeButton.hidden = !canClose;
    closeButton.disabled = !canClose;
  }
  if (headerCloseButton) {
    headerCloseButton.hidden = !canClose;
  }
}

function openScoreMusicXmlImportModal() {
  const modalElement = ensureScoreMusicXmlImportModal();
  if (!modalElement || !scoreMusicXmlImportModal) {
    return;
  }
  setScoreMusicXmlImportModalState({
    statusText: "Preparando importación MusicXML...",
    indeterminate: true,
    progressText: "Preparando importación MusicXML...",
    variant: "info",
    errorMessage: "",
    canCancel: false,
    canClose: false
  });
  scoreMusicXmlImportModal.show();
}

function closeScoreMusicXmlImportModal() {
  if (!scoreMusicXmlImportModal) {
    return;
  }
  scoreMusicXmlImportModal.hide();
}

function ensureUploadTaskModal() {
  const modalElement = document.getElementById("uploadTaskModal");
  if (!modalElement) {
    return null;
  }
  if (!uploadTaskModal) {
    uploadTaskModal = new bootstrap.Modal(modalElement, {
      backdrop: "static",
      keyboard: false
    });
  }
  return modalElement;
}

function setUploadTaskModalState(options = {}) {
  const modalElement = ensureUploadTaskModal();
  if (!modalElement) {
    return;
  }

  const title = document.getElementById("uploadTaskModalTitle");
  const statusText = document.getElementById("uploadTaskStatusText");
  const progressText = document.getElementById("uploadTaskProgressText");
  const progressBar = document.getElementById("uploadTaskProgressBar");
  const errorBox = document.getElementById("uploadTaskError");
  const closeButton = document.getElementById("uploadTaskCloseButton");
  const headerCloseButton = document.getElementById("uploadTaskHeaderClose");

  if (title) {
    title.textContent = String(options.titleText || "Importando archivo");
  }
  if (statusText) {
    statusText.textContent = String(options.statusText || "Preparando importación...");
  }
  if (progressText) {
    progressText.textContent = String(options.progressText || options.statusText || "Subiendo archivo...");
  }
  if (progressBar) {
    progressBar.className = "progress-bar";
    const variant = String(options.variant || "info");
    if (variant === "success") {
      progressBar.classList.add("bg-success");
    } else if (variant === "danger") {
      progressBar.classList.add("bg-danger");
    } else if (variant === "warning") {
      progressBar.classList.add("bg-warning", "text-dark");
    } else {
      progressBar.classList.add("bg-info", "text-dark");
    }

    const indeterminate = options.indeterminate === true;
    if (indeterminate) {
      progressBar.classList.add("progress-bar-striped", "progress-bar-animated");
      progressBar.style.width = "100%";
      progressBar.setAttribute("aria-valuenow", "0");
      progressBar.textContent = "…";
    } else {
      const numeric = Number(options.percent);
      const percent = Number.isFinite(numeric)
        ? Math.max(0, Math.min(100, numeric))
        : 0;
      progressBar.style.width = percent.toFixed(1) + "%";
      progressBar.setAttribute("aria-valuenow", percent.toFixed(1));
      progressBar.textContent = percent.toFixed(0) + "%";
    }
  }

  if (errorBox) {
    if (options.errorMessage) {
      errorBox.hidden = false;
      errorBox.textContent = String(options.errorMessage);
    } else {
      errorBox.hidden = true;
      errorBox.textContent = "";
    }
  }

  const canClose = options.canClose === true;
  if (closeButton) {
    closeButton.hidden = !canClose;
    closeButton.disabled = !canClose;
  }
  if (headerCloseButton) {
    headerCloseButton.hidden = !canClose;
  }
}

function openUploadTaskModal(options = {}) {
  const modalElement = ensureUploadTaskModal();
  if (!modalElement || !uploadTaskModal) {
    return;
  }
  if (uploadTaskAutoCloseTimer !== null) {
    clearTimeout(uploadTaskAutoCloseTimer);
    uploadTaskAutoCloseTimer = null;
  }
  setUploadTaskModalState({
    titleText: options.titleText || "Importando archivo",
    statusText: options.statusText || "Preparando importación...",
    progressText: options.progressText || options.statusText || "Preparando importación...",
    indeterminate: options.indeterminate !== false,
    variant: options.variant || "info",
    errorMessage: "",
    canClose: false
  });
  uploadTaskModal.show();
}

function closeUploadTaskModal() {
  if (uploadTaskAutoCloseTimer !== null) {
    clearTimeout(uploadTaskAutoCloseTimer);
    uploadTaskAutoCloseTimer = null;
  }
  if (!uploadTaskModal) {
    return;
  }
  uploadTaskModal.hide();
}

function scheduleUploadTaskModalAutoClose(delayMs = 800) {
  if (uploadTaskAutoCloseTimer !== null) {
    clearTimeout(uploadTaskAutoCloseTimer);
  }
  uploadTaskAutoCloseTimer = setTimeout(() => {
    uploadTaskAutoCloseTimer = null;
    closeUploadTaskModal();
  }, Math.max(0, Number(delayMs) || 0));
}

function cancelScoreMusicXmlImport() {
  if (!scoreMusicXmlImportRunning || !scoreMusicXmlImportXhr) {
    return;
  }
  scoreMusicXmlImportXhr.abort();
}

function uploadScoreMusicXmlWithProgress(formData) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    scoreMusicXmlImportXhr = xhr;
    xhr.open("POST", "/api/scores/import-musicxml", true);

    xhr.upload.addEventListener("progress", (event) => {
      if (!scoreMusicXmlImportRunning) {
        return;
      }
      if (event.lengthComputable && event.total > 0) {
        const percent = (event.loaded / event.total) * 100;
        setScoreMusicXmlImportModalState({
          statusText: "Subiendo archivo MusicXML...",
          progressText: "Subiendo archivo MusicXML...",
          percent,
          variant: "info",
          canCancel: true,
          canClose: false
        });
      } else {
        setScoreMusicXmlImportModalState({
          statusText: "Subiendo archivo MusicXML...",
          indeterminate: true,
          progressText: "Subiendo archivo MusicXML...",
          variant: "info",
          canCancel: true,
          canClose: false
        });
      }
    });

    xhr.upload.addEventListener("loadend", () => {
      if (!scoreMusicXmlImportRunning) {
        return;
      }
      setScoreMusicXmlImportModalState({
        statusText: "Convirtiendo y guardando partitura...",
        indeterminate: true,
        progressText: "Convirtiendo y guardando partitura...",
        variant: "info",
        canCancel: true,
        canClose: false
      });
    });

    xhr.onerror = () => {
      reject(new Error("Error de red durante la importación MusicXML."));
    };

    xhr.onabort = () => {
      const error = new Error("Importación MusicXML cancelada.");
      error.canceled = true;
      reject(error);
    };

    xhr.onload = () => {
      const raw = typeof xhr.responseText === "string" ? xhr.responseText : "";
      let payload = {};
      if (raw.trim()) {
        try {
          payload = JSON.parse(raw);
        } catch {
          const snippet = raw.replace(/\s+/g, " ").trim().slice(0, 180);
          const details = snippet ? " Respuesta: " + snippet : "";
          reject(new Error(
            "Respuesta JSON inválida en /api/scores/import-musicxml (HTTP " + xhr.status + ")." + details
          ));
          return;
        }
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(payload);
        return;
      }

      const error = new Error(
        (payload && payload.error) ? payload.error : "No se pudo importar el archivo MusicXML."
      );
      error.payload = payload;
      error.status = xhr.status;
      reject(error);
    };

    xhr.send(formData);
  });
}

function setSidebarCollapsed(collapsed) {
  document.body.classList.toggle("sidebar-collapsed", Boolean(collapsed));
  updateSidebarToggleButton();
  draw();
  updateScoreExecutionViewer();
}

function toggleSidebar() {
  setSidebarCollapsed(!document.body.classList.contains("sidebar-collapsed"));
}

function setSideGroupExpanded(groupName, expanded) {
  const panel = document.getElementById("sideGroup-" + groupName);
  if (!panel) {
    return;
  }
  const button = panel.querySelector(".side-group-toggle");
  const body = panel.querySelector(".side-group-body");
  panel.classList.toggle("collapsed", !expanded);
  if (button) {
    button.setAttribute("aria-expanded", expanded ? "true" : "false");
  }
  if (body) {
    body.hidden = !expanded;
  }
}

function toggleSideGroup(groupName) {
  const panel = document.getElementById("sideGroup-" + groupName);
  if (!panel) {
    return;
  }
  const expanded = !panel.classList.contains("collapsed");
  setSideGroupExpanded(groupName, !expanded);
}

function setSideSubgroupExpanded(subgroupName, expanded) {
  const panel = document.getElementById("sideSubgroup-" + subgroupName);
  if (!panel) {
    return;
  }
  const button = panel.querySelector(".side-subgroup-toggle");
  const body = panel.querySelector(".side-subgroup-body");
  panel.classList.toggle("collapsed", !expanded);
  if (button) {
    button.setAttribute("aria-expanded", expanded ? "true" : "false");
  }
  if (body) {
    body.hidden = !expanded;
  }
}

function toggleSideSubgroup(subgroupName) {
  const panel = document.getElementById("sideSubgroup-" + subgroupName);
  if (!panel) {
    return;
  }
  const expanded = !panel.classList.contains("collapsed");
  setSideSubgroupExpanded(subgroupName, !expanded);
}

function initializeSideSubgroups() {
  Object.entries(SIDE_SUBGROUP_DEFAULT_EXPANDED).forEach(([subgroupName, expanded]) => {
    setSideSubgroupExpanded(subgroupName, expanded);
  });
}

function initializeSidePanels() {
  Object.entries(SIDE_GROUP_DEFAULT_EXPANDED).forEach(([groupName, expanded]) => {
    setSideGroupExpanded(groupName, expanded);
  });
  initializeSideSubgroups();
  setSidebarCollapsed(false);
}

function setMainTransportExpanded(expanded) {
  mainTransportExpanded = Boolean(expanded);
  const body = document.getElementById("mainTransportBody");
  const toggle = document.getElementById("mainTransportToggle");
  if (body) {
    body.hidden = !mainTransportExpanded;
  }
  if (toggle) {
    toggle.setAttribute("aria-expanded", mainTransportExpanded ? "true" : "false");
  }
  requestScoreExecTransportHeightUpdate();
}

function toggleMainTransport() {
  setMainTransportExpanded(!mainTransportExpanded);
}

async function apiWithProjectGuard(url, opts = {}) {
  const response = await fetch(url, opts);
  let data = {};
  try {
    data = await readJsonBody(response, url);
  } catch (error) {
    showBanner(error.message || "Error de red.", "error");
    throw error;
  }

  if (!response.ok && data.project_required) {
    openProjectsModal();
    showBanner(data.error || "Debes abrir o crear un proyecto.", "warning");
    throw new Error("project_required");
  }

  if (!response.ok) {
    const message = data.error || "Error en solicitud.";
    showBanner(message, "error");
    throw new Error(message);
  }

  return data;
}

async function loadState() {
  state = await api("/api/state?_=" + Date.now());
  syncControls();
  draw();
}

function currentScene() {
  if (!state || !Array.isArray(state.scenes) || state.scenes.length === 0) {
    return null;
  }
  const sceneIndex = Number(state.current_scene_index);
  const safeIndex = Number.isFinite(sceneIndex) ? sceneIndex : 0;
  return state.scenes[safeIndex] || null;
}

function syncControls() {
  if (!state || !Array.isArray(state.scenes) || !Array.isArray(state.screens)) {
    return;
  }
  const scenes = document.getElementById("sceneSelect");
  scenes.innerHTML = "";
  state.scenes.forEach((scene, index) => {
    scenes.add(new Option((index + 1) + " - " + scene.name, index));
  });
  scenes.value = state.current_scene_index;

  const screens = document.getElementById("screenSelect");
  screens.innerHTML = "";
  state.screens.forEach((screen, index) => {
    screens.add(new Option(screen.name, index));
  });

  const scene = currentScene();
  if (scene) {
    screens.value = scene.screen_index;
    document.getElementById("orientationSelect").value = scene.orientation || "horizontal";
  }

  const status = document.getElementById("status");
  if (state.execution_mode) {
    status.className = "badge text-bg-warning";
    status.textContent = "Ejecucion";
  } else if (state.web_control_active) {
    status.className = "badge text-bg-primary";
    status.textContent = "Control web";
  } else {
    status.className = "badge text-bg-success";
    status.textContent = "Edicion";
  }

  const projectTag = document.getElementById("projectTag");
  if (projectTag) {
    const projectName = (state.project && state.project.name) ? state.project.name : "Sin proyecto";
    projectTag.textContent = "Proyecto: " + projectName;
  }

  const lanUrlTag = document.getElementById("lanUrlTag");
  if (lanUrlTag) {
    lanUrlTag.textContent = "LAN: " + (state.web_lan_url || "N/A");
  }

  syncProjectControls();
  syncPianoControls(state.piano);
  updateScoreExecutionViewer({ force: true });
}

function syncProjectControls() {
  const projectSelect = document.getElementById("projectSelect");
  if (!projectSelect) {
    return;
  }

  projectSelect.innerHTML = "";
  const projects = state.projects || [];
  projects.forEach((project) => {
    projectSelect.add(new Option(project.name, project.name));
  });

  if (state.project && state.project.name) {
    projectSelect.value = state.project.name;
  }

  const currentProjectPath = document.getElementById("currentProjectPath");
  if (currentProjectPath) {
    currentProjectPath.textContent = (state.project && state.project.path)
      ? state.project.path
      : "Sin proyecto activo";
  }

  syncSelectedProjectPath();
}

function syncSelectedProjectPath() {
  const projectSelect = document.getElementById("projectSelect");
  const selectedProjectPath = document.getElementById("selectedProjectPath");
  if (!projectSelect || !selectedProjectPath) {
    return;
  }

  const selectedName = projectSelect.value;
  const projects = state.projects || [];
  const selectedProject = projects.find((project) => project.name === selectedName);

  selectedProjectPath.textContent = selectedProject
    ? "Ruta: " + selectedProject.path
    : "";
}

async function copyLanUrl() {
  const lanUrl = state && state.web_lan_url ? state.web_lan_url : "";
  if (!lanUrl) {
    showBanner("No hay URL LAN disponible.", "warning");
    return;
  }

  try {
    await navigator.clipboard.writeText(lanUrl);
    showBanner("URL copiada: " + lanUrl, "success");
  } catch {
    showBanner("No se pudo copiar automaticamente. URL: " + lanUrl, "error");
  }
}

function fit() {
  canvas.width = canvas.clientWidth;
  canvas.height = canvas.clientHeight;
}

function displayGeometry() {
  const scene = currentScene();
  const width = scene.space_width || state.canvas_width || 1280;
  const height = scene.space_height || state.canvas_height || 720;
  const scale = Math.min(canvas.width / width, canvas.height / height);
  return {
    scale,
    offsetX: (canvas.width - width * scale) / 2,
    offsetY: (canvas.height - height * scale) / 2,
    width,
    height,
    orientation: scene.orientation || "horizontal"
  };
}

function toScreen(point) {
  const f = displayGeometry();
  let [x, y] = point;
  if (f.orientation === "horizontal_inverted" || f.orientation === "vertical_inverted") {
    x = f.width - x;
    y = f.height - y;
  }
  return [f.offsetX + x * f.scale, f.offsetY + y * f.scale];
}

function toWorld(x, y) {
  const f = displayGeometry();
  let worldX = (x - f.offsetX) / f.scale;
  let worldY = (y - f.offsetY) / f.scale;
  if (f.orientation === "horizontal_inverted" || f.orientation === "vertical_inverted") {
    worldX = f.width - worldX;
    worldY = f.height - worldY;
  }
  return [Math.round(worldX), Math.round(worldY)];
}

function createProjectiveGuide(points) {
  const sourcePoints = [[0, 0], [1, 0], [1, 1], [0, 1]];
  const equations = [];

  sourcePoints.forEach((source, index) => {
    const [u, v] = source;
    const [x, y] = points[index];
    equations.push([u, v, 1, 0, 0, 0, -u * x, -v * x, x]);
    equations.push([0, 0, 0, u, v, 1, -u * y, -v * y, y]);
  });

  for (let pivotIndex = 0; pivotIndex < 8; pivotIndex += 1) {
    let pivotRow = pivotIndex;
    for (let rowIndex = pivotIndex + 1; rowIndex < 8; rowIndex += 1) {
      if (Math.abs(equations[rowIndex][pivotIndex]) > Math.abs(equations[pivotRow][pivotIndex])) {
        pivotRow = rowIndex;
      }
    }
    [equations[pivotIndex], equations[pivotRow]] = [equations[pivotRow], equations[pivotIndex]];
    const pivot = equations[pivotIndex][pivotIndex];
    if (Math.abs(pivot) < 1e-8) {
      return null;
    }
    for (let columnIndex = pivotIndex; columnIndex < 9; columnIndex += 1) {
      equations[pivotIndex][columnIndex] /= pivot;
    }
    for (let rowIndex = 0; rowIndex < 8; rowIndex += 1) {
      if (rowIndex === pivotIndex) {
        continue;
      }
      const factor = equations[rowIndex][pivotIndex];
      for (let columnIndex = pivotIndex; columnIndex < 9; columnIndex += 1) {
        equations[rowIndex][columnIndex] -= factor * equations[pivotIndex][columnIndex];
      }
    }
  }

  const coefficients = equations.map((equation) => equation[8]);
  return (u, v) => {
    const divisor = coefficients[6] * u + coefficients[7] * v + 1;
    return [
      (coefficients[0] * u + coefficients[1] * v + coefficients[2]) / divisor,
      (coefficients[3] * u + coefficients[4] * v + coefficients[5]) / divisor
    ];
  };
}

function draw() {
  fit();
  const overlaysHidden = updateSceneOverlayCanvasVisibility();
  if (overlaysHidden) {
    return;
  }

  const scene = currentScene();
  if (!scene) {
    return;
  }
  if (selectedFace >= scene.faces.length) {
    selectedFace = -1;
    resetFaceDragInteraction();
  }

  const geometry = displayGeometry();
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 2;
  ctx.strokeRect(
    geometry.offsetX,
    geometry.offsetY,
    geometry.width * geometry.scale,
    geometry.height * geometry.scale
  );

  scene.faces.forEach((face, index) => {
    const isSelected = index === selectedFace;
    const borderColor = isSelected ? "#ffe066" : "#ffffff";
    const guideColor = isSelected ? "#ffe066" : "#ffffff";
    const screenPoints = face.points.map(toScreen);
    ctx.beginPath();
    screenPoints.forEach((point, pointIndex) => {
      const p = point;
      if (pointIndex === 0) {
        ctx.moveTo(p[0], p[1]);
      } else {
        ctx.lineTo(p[0], p[1]);
      }
    });
    ctx.closePath();
    if (isSelected) {
      ctx.fillStyle = "rgba(255, 224, 102, 0.12)";
      ctx.fill();
    }
    ctx.strokeStyle = borderColor;
    ctx.lineWidth = isSelected ? 3 : 2;
    ctx.stroke();

    if (isSelected) {
      const edgePairs = [[0, 1], [1, 2], [3, 2], [0, 3]];
      edgePairs.forEach(([startIndex, endIndex], edgeIndex) => {
        const startPoint = screenPoints[startIndex];
        const endPoint = screenPoints[endIndex];
        const midX = (startPoint[0] + endPoint[0]) * 0.5;
        const midY = (startPoint[1] + endPoint[1]) * 0.5;
        const handleSize = 12;
        ctx.fillStyle = (draggingFaceResize && draggingEdge === edgeIndex)
          ? "#74c0fc"
          : "#4dabf7";
        ctx.fillRect(midX - handleSize / 2, midY - handleSize / 2, handleSize, handleSize);
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 1;
        ctx.strokeRect(midX - handleSize / 2, midY - handleSize / 2, handleSize, handleSize);
      });
    }

    ctx.strokeStyle = guideColor;
    ctx.lineWidth = 1;
    if (face.shape === "circle") {
      const guidePoint = createProjectiveGuide(screenPoints);

      if (!guidePoint) {
        return;
      }

      [0.25, 0.5, 0.75, 1].forEach((radius) => {
        ctx.beginPath();
        for (let step = 0; step <= 32; step += 1) {
          const angle = Math.PI * 2 * step / 32;
          const point = guidePoint(
            0.5 + Math.cos(angle) * radius * 0.5,
            0.5 + Math.sin(angle) * radius * 0.5
          );
          if (step === 0) {
            ctx.moveTo(point[0], point[1]);
          } else {
            ctx.lineTo(point[0], point[1]);
          }
        }
        ctx.stroke();
      });

      for (let step = 0; step < 8; step += 1) {
        const angle = Math.PI * 2 * step / 8;
        const outer = guidePoint(
          0.5 + Math.cos(angle) * 0.5,
          0.5 + Math.sin(angle) * 0.5
        );
        const center = guidePoint(0.5, 0.5);
        ctx.beginPath();
        ctx.moveTo(center[0], center[1]);
        ctx.lineTo(outer[0], outer[1]);
        ctx.stroke();
      }
    } else {
      [0.25, 0.5, 0.75].forEach((fraction) => {
        const top = [
          screenPoints[0][0] + (screenPoints[1][0] - screenPoints[0][0]) * fraction,
          screenPoints[0][1] + (screenPoints[1][1] - screenPoints[0][1]) * fraction
        ];
        const bottom = [
          screenPoints[3][0] + (screenPoints[2][0] - screenPoints[3][0]) * fraction,
          screenPoints[3][1] + (screenPoints[2][1] - screenPoints[3][1]) * fraction
        ];
        const left = [
          screenPoints[0][0] + (screenPoints[3][0] - screenPoints[0][0]) * fraction,
          screenPoints[0][1] + (screenPoints[3][1] - screenPoints[0][1]) * fraction
        ];
        const right = [
          screenPoints[1][0] + (screenPoints[2][0] - screenPoints[1][0]) * fraction,
          screenPoints[1][1] + (screenPoints[2][1] - screenPoints[1][1]) * fraction
        ];
        ctx.beginPath();
        ctx.moveTo(top[0], top[1]);
        ctx.lineTo(bottom[0], bottom[1]);
        ctx.moveTo(left[0], left[1]);
        ctx.lineTo(right[0], right[1]);
        ctx.stroke();
      });
    }

    face.points.forEach((point) => {
      const p = toScreen(point);
      ctx.beginPath();
      ctx.arc(p[0], p[1], 8, 0, Math.PI * 2);
      ctx.fillStyle = isSelected ? "#ffd43b" : "#ff0000";
      ctx.fill();
      ctx.strokeStyle = "#ffffff";
      ctx.stroke();
    });
  });
}

function clampFaceTranslation(points, dx, dy, sceneWidth, sceneHeight) {
  if (!points || points.length === 0) {
    return [0, 0];
  }
  const width = Math.max(2, Number(sceneWidth) || 2);
  const height = Math.max(2, Number(sceneHeight) || 2);
  const minX = Math.min(...points.map((point) => point[0]));
  const maxX = Math.max(...points.map((point) => point[0]));
  const minY = Math.min(...points.map((point) => point[1]));
  const maxY = Math.max(...points.map((point) => point[1]));
  const limitedDx = Math.min(Math.max(dx, -minX), (width - 1) - maxX);
  const limitedDy = Math.min(Math.max(dy, -minY), (height - 1) - maxY);
  return [limitedDx, limitedDy];
}

function faceAt(x, y) {
  const scene = currentScene();
  if (!scene) {
    return -1;
  }

  for (let faceIndex = scene.faces.length - 1; faceIndex >= 0; faceIndex -= 1) {
    const points = scene.faces[faceIndex].points.map(toScreen);
    let inside = false;
    let j = points.length - 1;

    for (let i = 0; i < points.length; i += 1) {
      const xi = points[i][0];
      const yi = points[i][1];
      const xj = points[j][0];
      const yj = points[j][1];

      if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / (yj - yi + 0.00001) + xi)) {
        inside = !inside;
      }
      j = i;
    }

    if (inside) {
      return faceIndex;
    }
  }

  return -1;
}

function openFaceMenuAt(clientX, clientY) {
  if (state.execution_mode) {
    return;
  }

  const rect = canvas.getBoundingClientRect();
  menuFace = faceAt(clientX - rect.left, clientY - rect.top);
  if (menuFace < 0) {
    return;
  }

  selectedFace = menuFace;
  draw();

  menu.style.left = clientX + "px";
  menu.style.top = clientY + "px";
  menu.style.display = "block";
}

function clearLongPressTimer() {
  if (longPressTimer) {
    clearTimeout(longPressTimer);
    longPressTimer = null;
  }
}

function resetFaceDragInteraction() {
  dragging = -1;
  draggingFaceMove = false;
  draggingFaceResize = false;
  draggingEdge = -1;
  faceLastDragWorldPoint = null;
  faceResizeStartPoints = null;
}

function cloneFacePoints(points) {
  return points.map((point) => [Number(point[0]), Number(point[1])]);
}

function pointToSegmentDistance(px, py, ax, ay, bx, by) {
  const segmentX = bx - ax;
  const segmentY = by - ay;
  const segmentLengthSquared = segmentX * segmentX + segmentY * segmentY;
  if (segmentLengthSquared <= 1e-9) {
    return Math.hypot(px - ax, py - ay);
  }
  const projection = Math.min(
    1,
    Math.max(
      0,
      ((px - ax) * segmentX + (py - ay) * segmentY) / segmentLengthSquared
    )
  );
  const closestX = ax + segmentX * projection;
  const closestY = ay + segmentY * projection;
  return Math.hypot(px - closestX, py - closestY);
}

function faceEdgeAt(x, y, face, tolerancePx = FACE_EDGE_HIT_TOLERANCE_PX) {
  if (!face || !Array.isArray(face.points) || face.points.length < 4) {
    return -1;
  }
  const screenPoints = face.points.map(toScreen);
  const edgePairs = [[0, 1], [1, 2], [3, 2], [0, 3]];
  let closestEdge = -1;
  let closestDistance = Number.POSITIVE_INFINITY;
  edgePairs.forEach(([startIndex, endIndex], edgeIndex) => {
    const startPoint = screenPoints[startIndex];
    const endPoint = screenPoints[endIndex];
    const distance = pointToSegmentDistance(
      x,
      y,
      startPoint[0],
      startPoint[1],
      endPoint[0],
      endPoint[1]
    );
    if (distance <= tolerancePx && distance < closestDistance) {
      closestDistance = distance;
      closestEdge = edgeIndex;
    }
  });
  return closestEdge;
}

function getFaceResizeDefinition(edgeIndex) {
  const definitions = {
    0: { active: [0, 1], opposite: [3, 2], moved: [[0, 3], [1, 2]] },
    1: { active: [1, 2], opposite: [0, 3], moved: [[1, 0], [2, 3]] },
    2: { active: [3, 2], opposite: [0, 1], moved: [[3, 0], [2, 1]] },
    3: { active: [0, 3], opposite: [1, 2], moved: [[0, 1], [3, 2]] }
  };
  return definitions[edgeIndex] || null;
}

function linearTBounds(anchorValue, deltaValue, minimum, maximum) {
  if (Math.abs(deltaValue) <= 1e-9) {
    if (anchorValue < minimum || anchorValue > maximum) {
      return null;
    }
    return [-Infinity, Infinity];
  }
  const first = (minimum - anchorValue) / deltaValue;
  const second = (maximum - anchorValue) / deltaValue;
  return [Math.min(first, second), Math.max(first, second)];
}

function resizeFaceFromEdge(startPoints, edgeIndex, worldPoint, sceneWidth, sceneHeight) {
  const definition = getFaceResizeDefinition(edgeIndex);
  if (!definition || !Array.isArray(startPoints) || startPoints.length !== 4) {
    return null;
  }

  const points = cloneFacePoints(startPoints);
  const activeStart = points[definition.active[0]];
  const activeEnd = points[definition.active[1]];
  const oppositeStart = points[definition.opposite[0]];
  const oppositeEnd = points[definition.opposite[1]];
  const activeMid = [
    (activeStart[0] + activeEnd[0]) * 0.5,
    (activeStart[1] + activeEnd[1]) * 0.5
  ];
  const oppositeMid = [
    (oppositeStart[0] + oppositeEnd[0]) * 0.5,
    (oppositeStart[1] + oppositeEnd[1]) * 0.5
  ];
  const axis = [
    activeMid[0] - oppositeMid[0],
    activeMid[1] - oppositeMid[1]
  ];
  const axisLengthSquared = axis[0] * axis[0] + axis[1] * axis[1];
  if (axisLengthSquared <= 1e-6) {
    return null;
  }

  const requestedT = (
    (worldPoint[0] - oppositeMid[0]) * axis[0]
    + (worldPoint[1] - oppositeMid[1]) * axis[1]
  ) / axisLengthSquared;
  const baseSize = Math.sqrt(axisLengthSquared);
  const minimumT = Math.max(FACE_RESIZE_MIN_SIZE / Math.max(baseSize, 1e-6), 0);

  let lowerT = minimumT;
  let upperT = Number.POSITIVE_INFINITY;
  const maxX = Math.max(0, Math.round(Number(sceneWidth) - 1));
  const maxY = Math.max(0, Math.round(Number(sceneHeight) - 1));

  definition.moved.forEach(([movingIndex, anchorIndex]) => {
    const anchorPoint = points[anchorIndex];
    const deltaPoint = [
      points[movingIndex][0] - anchorPoint[0],
      points[movingIndex][1] - anchorPoint[1]
    ];
    const boundsX = linearTBounds(anchorPoint[0], deltaPoint[0], 0, maxX);
    const boundsY = linearTBounds(anchorPoint[1], deltaPoint[1], 0, maxY);
    if (!boundsX || !boundsY) {
      lowerT = Number.POSITIVE_INFINITY;
      upperT = Number.NEGATIVE_INFINITY;
      return;
    }
    lowerT = Math.max(lowerT, boundsX[0], boundsY[0]);
    upperT = Math.min(upperT, boundsX[1], boundsY[1]);
  });

  if (lowerT > upperT) {
    return null;
  }

  const t = Math.min(Math.max(requestedT, lowerT), upperT);
  const resized = cloneFacePoints(points);
  definition.moved.forEach(([movingIndex, anchorIndex]) => {
    const anchorPoint = points[anchorIndex];
    const deltaPoint = [
      points[movingIndex][0] - anchorPoint[0],
      points[movingIndex][1] - anchorPoint[1]
    ];
    const movedX = anchorPoint[0] + deltaPoint[0] * t;
    const movedY = anchorPoint[1] + deltaPoint[1] * t;
    resized[movingIndex] = [
      Math.min(maxX, Math.max(0, Math.round(movedX))),
      Math.min(maxY, Math.max(0, Math.round(movedY)))
    ];
  });

  return resized;
}

function beginPointerInteraction(clientX, clientY) {
  menu.style.display = "none";
  if (state.execution_mode) {
    return;
  }

  const scene = currentScene();
  if (!scene) {
    return;
  }

  const rect = canvas.getBoundingClientRect();
  const x = clientX - rect.left;
  const y = clientY - rect.top;
  resetFaceDragInteraction();

  if (selectedFace >= 0 && selectedFace < scene.faces.length) {
    const face = scene.faces[selectedFace];
    for (let i = 0; i < 4; i += 1) {
      const p = toScreen(face.points[i]);
      if (Math.hypot(x - p[0], y - p[1]) < 18) {
        dragging = i;
        return;
      }
    }
    const edgeIndex = faceEdgeAt(x, y, face);
    if (edgeIndex >= 0) {
      draggingFaceResize = true;
      draggingEdge = edgeIndex;
      faceResizeStartPoints = cloneFacePoints(face.points);
      return;
    }
    if (faceAt(x, y) === selectedFace) {
      draggingFaceMove = true;
      faceLastDragWorldPoint = toWorld(x, y);
      return;
    }
  }

  selectedFace = faceAt(x, y);
  draw();
}

function movePointerInteraction(clientX, clientY) {
  if (selectedFace < 0 || state.execution_mode) {
    return;
  }

  const scene = currentScene();
  if (!scene || selectedFace >= scene.faces.length) {
    return;
  }

  const rect = canvas.getBoundingClientRect();
  const worldPoint = toWorld(clientX - rect.left, clientY - rect.top);
  const face = scene.faces[selectedFace];
  const sceneWidth = scene.space_width || state.canvas_width || 1280;
  const sceneHeight = scene.space_height || state.canvas_height || 720;

  if (draggingFaceResize) {
    if (!faceResizeStartPoints || draggingEdge < 0) {
      return;
    }
    const resizedPoints = resizeFaceFromEdge(
      faceResizeStartPoints,
      draggingEdge,
      worldPoint,
      sceneWidth,
      sceneHeight
    );
    if (resizedPoints) {
      face.points = resizedPoints;
      draw();
      syncDraggedFacePoints(false);
    }
    return;
  }

  if (draggingFaceMove) {
    if (faceLastDragWorldPoint === null) {
      faceLastDragWorldPoint = worldPoint;
      return;
    }
    const dx = worldPoint[0] - faceLastDragWorldPoint[0];
    const dy = worldPoint[1] - faceLastDragWorldPoint[1];
    const [limitedDx, limitedDy] = clampFaceTranslation(
      face.points,
      dx,
      dy,
      sceneWidth,
      sceneHeight
    );
    if (limitedDx !== 0 || limitedDy !== 0) {
      face.points = face.points.map((point) => ([
        Math.round(point[0] + limitedDx),
        Math.round(point[1] + limitedDy)
      ]));
      draw();
      syncDraggedFacePoints(false);
    }
    faceLastDragWorldPoint = worldPoint;
    return;
  }

  if (dragging < 0) {
    return;
  }

  face.points[dragging] = worldPoint;
  draw();
  syncDraggedFacePoints(false);
}

async function endPointerInteraction() {
  if ((dragging < 0 && !draggingFaceMove && !draggingFaceResize) || selectedFace < 0) {
    return;
  }

  resetFaceDragInteraction();
  await syncDraggedFacePoints(true);
}

canvas.addEventListener("pointerdown", (e) => {
  activePointerId = e.pointerId;
  longPressTriggered = false;

  if (canvas.setPointerCapture) {
    canvas.setPointerCapture(e.pointerId);
  }

  if (e.pointerType === "touch") {
    e.preventDefault();
    touchStartX = e.clientX;
    touchStartY = e.clientY;
  }

  beginPointerInteraction(e.clientX, e.clientY);

  if (e.pointerType === "touch" && dragging < 0 && !draggingFaceMove && !draggingFaceResize) {
    clearLongPressTimer();
    longPressTimer = setTimeout(() => {
      longPressTriggered = true;
      openFaceMenuAt(e.clientX, e.clientY);
    }, LONG_PRESS_MS);
  }
});

canvas.addEventListener("pointermove", (e) => {
  if (activePointerId !== null && e.pointerId !== activePointerId) {
    return;
  }

  if (e.pointerType === "touch") {
    e.preventDefault();

    const dx = e.clientX - touchStartX;
    const dy = e.clientY - touchStartY;
    if (Math.hypot(dx, dy) > LONG_PRESS_MOVE_THRESHOLD) {
      clearLongPressTimer();
    }
  }

  movePointerInteraction(e.clientX, e.clientY);
});

canvas.addEventListener("pointerup", async (e) => {
  if (activePointerId !== null && e.pointerId !== activePointerId) {
    return;
  }

  activePointerId = null;
  clearLongPressTimer();

  if (canvas.releasePointerCapture) {
    try {
      canvas.releasePointerCapture(e.pointerId);
    } catch {
      // No action needed when pointer capture is already released.
    }
  }

  if (longPressTriggered) {
    resetFaceDragInteraction();
    return;
  }

  await endPointerInteraction();
});

canvas.addEventListener("pointercancel", async (e) => {
  if (activePointerId !== null && e.pointerId !== activePointerId) {
    return;
  }

  activePointerId = null;
  clearLongPressTimer();
  resetFaceDragInteraction();

  if (canvas.releasePointerCapture) {
    try {
      canvas.releasePointerCapture(e.pointerId);
    } catch {
      // No action needed when pointer capture is already released.
    }
  }

  await syncDraggedFacePoints(true);
});

async function syncDraggedFacePoints(force) {
  if (!state || selectedFace < 0 || state.current_scene_index < 0) {
    return;
  }

  const scene = currentScene();
  if (!scene || !Array.isArray(scene.faces) || selectedFace >= scene.faces.length) {
    return;
  }

  const now = Date.now();
  if (!force && now - lastDragSyncAt < 60) {
    return;
  }

  if (dragSyncInFlight) {
    dragSyncPending = true;
    if (force) {
      dragSyncPendingForce = true;
    }
    return;
  }

  dragSyncInFlight = true;
  lastDragSyncAt = now;

  try {
    await api(
      "/api/scenes/" + state.current_scene_index + "/faces/" + selectedFace + "/points",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          points: scene.faces[selectedFace].points,
          commit: Boolean(force)
        })
      }
    );
  } finally {
    dragSyncInFlight = false;
    if (dragSyncPending) {
      const pendingForce = dragSyncPendingForce;
      dragSyncPending = false;
      dragSyncPendingForce = false;
      await syncDraggedFacePoints(pendingForce);
    }
  }
}

function isFaceDragInteractionActive() {
  return Boolean(
    activePointerId !== null
    || dragging >= 0
    || draggingFaceMove
    || draggingFaceResize
    || dragSyncInFlight
    || dragSyncPending
  );
}

canvas.addEventListener("contextmenu", (e) => {
  e.preventDefault();
  openFaceMenuAt(e.clientX, e.clientY);
});

async function selectScene() {
  await api("/api/scenes/" + document.getElementById("sceneSelect").value + "/select", { method: "POST" });
  selectedFace = -1;
  resetFaceDragInteraction();
  await loadState();
}

async function newScene() {
  const sceneCount = state && Array.isArray(state.scenes) ? state.scenes.length : 0;
  const name = prompt("Nombre de escena", "Escena " + (sceneCount + 1));
  if (!name) {
    return;
  }

  try {
    await apiWithProjectGuard("/api/scenes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name })
    });
  } catch {
    return;
  }
  await loadState();
}

async function deleteScene() {
  if (!confirm("Eliminar escena?")) {
    return;
  }

  await api("/api/scenes/" + state.current_scene_index, { method: "DELETE" });
  selectedFace = -1;
  resetFaceDragInteraction();
  await loadState();
}

async function assignScreen() {
  await api("/api/scenes/" + state.current_scene_index + "/screen", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ screen_index: +document.getElementById("screenSelect").value })
  });
  await loadState();
}

async function assignOrientation() {
  await api("/api/scenes/" + state.current_scene_index + "/orientation", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ orientation: document.getElementById("orientationSelect").value })
  });
  await loadState();
}

async function rescaleScene() {
  await api("/api/scenes/" + state.current_scene_index + "/rescale", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({})
  });
  await loadState();
}

async function addFace() {
  await openGallery("add");
}

async function deleteFace() {
  if (menuFace < 0 || !confirm("Eliminar cara?")) {
    return;
  }

  await api("/api/scenes/" + state.current_scene_index + "/faces/" + menuFace, { method: "DELETE" });
  menu.style.display = "none";
  selectedFace = -1;
  resetFaceDragInteraction();
  await loadState();
}

async function toggleFaceDepth() {
  if (menuFace < 0) {
    return;
  }

  const face = currentScene().faces[menuFace];
  await api("/api/scenes/" + state.current_scene_index + "/faces/" + menuFace + "/depth", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      enabled: !face.depth_point,
      depth_point: [0.5, 0.25]
    })
  });
  menu.style.display = "none";
  await loadState();
}

async function flipFace(axis) {
  if (menuFace < 0) {
    return;
  }

  await api("/api/scenes/" + state.current_scene_index + "/faces/" + menuFace + "/flip", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ axis })
  });
  menu.style.display = "none";
  await loadState();
}

async function rotateFace(degrees) {
  if (menuFace < 0) {
    return;
  }

  await api("/api/scenes/" + state.current_scene_index + "/faces/" + menuFace + "/rotate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ degrees })
  });
  menu.style.display = "none";
  await loadState();
}

async function openGallery(mode, shape = "rectangle") {
  if (!state || state.execution_mode) {
    return;
  }
  if (mode === "replace" && menuFace < 0) {
    return;
  }
  const finishOpeningLoading = startDeferredOpeningLoading("galleryModal");
  let canOpenModal = false;

  galleryMode = mode;
  galleryShape = shape;
  gallerySelection = null;
  document.getElementById("galleryUseButton").textContent = mode === "add"
    ? (shape === "circle" ? "+ Círculo" : "+ Cara")
    : "Usar";
  document.getElementById("galleryUploadButton").hidden = mode === "replace";
  document.getElementById("galleryDeleteButton").hidden = mode === "replace";
  try {
    await loadGallery();
    const galleryElement = document.getElementById("galleryModal");
    if (!galleryModal) {
      galleryModal = new bootstrap.Modal(galleryElement);
    }
    bindOpeningLoadingHideOnShown(galleryElement);
    canOpenModal = true;
  } catch (error) {
    showBanner(error.message, "error");
  } finally {
    finishOpeningLoading();
  }
  if (canOpenModal) {
    galleryModal.show();
    hideScoreCatalogLoadingModal();
  }
}

function renderGalleryItems(elementId, items) {
  const grid = document.getElementById(elementId);
  grid.innerHTML = "";
  items.forEach((item) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "gallery-item text-start";
    button.innerHTML = '<img src="/api/gallery/media/' + encodeURIComponent(item.name) + '" alt=""><span></span>';
    button.querySelector("span").textContent = item.name;
    button.addEventListener("click", () => {
      document.querySelectorAll(".gallery-item.selected").forEach((entry) => entry.classList.remove("selected"));
      button.classList.add("selected");
      gallerySelection = item.name;
    });
    grid.append(button);
  });
}

async function loadGallery() {
  const gallery = await api("/api/gallery");
  renderGalleryItems("galleryImageGrid", gallery.images || []);
  renderGalleryItems("galleryAnimationGrid", gallery.animations || []);
}

async function uploadGalleryItem() {
  const input = document.getElementById("galleryUploadInput");
  const file = input.files[0];
  if (!file) {
    return;
  }
  const formData = new FormData();
  formData.append("file", file);
  try {
    openUploadTaskModal({
      titleText: "Importando galería",
      statusText: "Preparando importación de galería...",
      progressText: "Preparando importación de galería...",
      indeterminate: true,
      variant: "info"
    });
    await uploadFormDataWithProgress(
      "/api/gallery",
      formData,
      "gallery",
      (progress) => {
        setUploadTaskModalState({
          titleText: "Importando galería",
          statusText: "Subiendo archivo de galería...",
          progressText: "Subiendo archivo de galería...",
          indeterminate: progress.indeterminate === true,
          percent: progress.percent,
          variant: progress.variant || "info",
          canClose: false
        });
      }
    );
    setUploadTaskModalState({
      titleText: "Importando galería",
      statusText: "Actualizando galería...",
      progressText: "Actualizando galería...",
      indeterminate: true,
      variant: "info",
      canClose: false
    });
    await loadGallery();
    setUploadTaskModalState({
      titleText: "Importando galería",
      statusText: "Galería importada correctamente.",
      progressText: "Importación completada.",
      percent: 100,
      variant: "success",
      canClose: true
    });
    scheduleUploadTaskModalAutoClose(800);
  } catch (error) {
    setUploadTaskModalState({
      titleText: "Importando galería",
      statusText: "Error durante la importación de galería.",
      progressText: "Error durante la importación de galería.",
      percent: 100,
      variant: "danger",
      errorMessage: error.message || "No se pudo subir el archivo de galería.",
      canClose: true
    });
    showBanner(error.message || "No se pudo subir el archivo de galería.", "error");
  } finally {
    input.value = "";
  }
}

async function deleteGalleryItem() {
  if (!gallerySelection) {
    return;
  }
  await api("/api/gallery/" + encodeURIComponent(gallerySelection), { method: "DELETE" });
  gallerySelection = null;
  await loadGallery();
}

async function useGalleryItem() {
  if (!gallerySelection) {
    return;
  }
  const payload = {
    filename: gallerySelection,
    mode: galleryMode,
    shape: galleryShape,
    scene_index: state.current_scene_index
  };
  if (galleryMode === "replace") {
    payload.face_index = menuFace;
  }
  try {
    await apiWithProjectGuard("/api/gallery/use", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
  } catch {
    return;
  }
  menu.style.display = "none";
  galleryModal.hide();
  await loadState();
}

async function takeControl() {
  await api("/api/control/take", { method: "POST" });
  setTimeout(() => { loadState().catch((error) => showBanner(error.message, "error")); }, 300);
}

function hideScoreExecutionViewerImmediately() {
  const viewer = document.getElementById("scoreExecutionViewer");
  const stream = document.getElementById("stream");
  const overlay = document.getElementById("overlay");
  setWebEditorStreamEnabled(true);
  if (viewer) viewer.hidden = true;
  if (stream) stream.hidden = false;
  if (overlay) overlay.hidden = false;
  updateSceneOverlayCanvasVisibility();
  scoreExecManualUntil = 0;
  scoreExecLastRightPageIndex = null;
  scoreExecAutoScrollState = {
    left: { top: 0, atMs: 0 },
    right: { top: 0, atMs: 0 }
  };
  resetScoreExecImmersiveMode();
}

async function releaseControl() {
  hideScoreExecutionViewerImmediately();
  await api("/api/control/release", { method: "POST" });
  hideScoreExecutionViewerImmediately();
  setTimeout(() => {
    loadState()
      .then(() => updateScoreExecutionViewer({ force: true }))
      .catch((error) => showBanner(error.message, "error"));
  }, 300);
}

async function executeAll() {
  try {
    await apiWithProjectGuard("/api/control/execute", { method: "POST" });
  } catch (error) {
    if (error.message !== "project_required") showBanner(error.message, "error");
    return;
  }
  setTimeout(() => { loadState().catch((error) => showBanner(error.message, "error")); }, 300);
}

function resetScoreEditorExecutionRestoreState() {
  scoreEditorExecutionRestorePending = false;
  scoreEditorExecutionModeBeforePlayback = false;
}

async function prepareScoreEditorPlaybackExecutionTransition() {
  if (!state || typeof state.execution_mode !== "boolean") {
    await loadState();
  }
  const executionWasActive = Boolean(state && state.execution_mode);
  scoreEditorExecutionModeBeforePlayback = executionWasActive;
  if (!executionWasActive) {
    scoreEditorExecutionRestorePending = false;
    return;
  }
  await apiWithProjectGuard("/api/control/exit", { method: "POST" });
  await loadState();
  scoreEditorExecutionRestorePending = true;
}

async function restoreScoreEditorExecutionStateIfNeeded() {
  if (!scoreEditorExecutionRestorePending || !scoreEditorExecutionModeBeforePlayback) {
    return false;
  }
  if (scoreEditorExecutionRestoreInFlight) {
    return false;
  }
  scoreEditorExecutionRestoreInFlight = true;
  try {
    await apiWithProjectGuard("/api/control/execute-paused", { method: "POST" });
    await loadState();
    resetScoreEditorExecutionRestoreState();
    return true;
  } finally {
    scoreEditorExecutionRestoreInFlight = false;
  }
}

async function bootstrapExecutionPausedOnWebStartup(options = {}) {
  const force = options && options.force === true;
  if (force) {
    webStartupExecutionBootstrapDone = false;
  }
  if (webStartupExecutionBootstrapDone || webStartupExecutionBootstrapRunning) {
    return;
  }
  webStartupExecutionBootstrapRunning = true;
  try {
    await loadState();
    const hasProject = Boolean(state && state.project && state.project.has_project);
    const hasPlayableSource = Boolean(state && state.piano && state.piano.loaded);
    const hasScenes = Boolean(state && Array.isArray(state.scenes) && state.scenes.length > 0);
    if (!hasProject || !hasPlayableSource || !hasScenes) {
      webStartupExecutionBootstrapDone = true;
      return;
    }
    try {
      await apiWithProjectGuard("/api/control/execute-paused", { method: "POST" });
    } catch (error) {
      if (error && error.message === "project_required") {
        webStartupExecutionBootstrapDone = true;
        return;
      }
      webStartupExecutionBootstrapDone = true;
      return;
    }
    await loadState();
    webStartupExecutionBootstrapDone = true;
  } finally {
    webStartupExecutionBootstrapRunning = false;
  }
}

async function exitExecution() {
  hideScoreExecutionViewerImmediately();
  await api("/api/control/exit", { method: "POST" });
  hideScoreExecutionViewerImmediately();
  setTimeout(() => {
    loadState()
      .then(() => updateScoreExecutionViewer({ force: true }))
      .catch((error) => showBanner(error.message, "error"));
  }, 300);
}

function openProjectsModal() {
  if (!projectsModal) {
    projectsModal = new bootstrap.Modal(document.getElementById("projectsModal"));
  }
  syncProjectControls();
  projectsModal.show();
}

async function createProject() {
  const name = document.getElementById("projectNameInput").value.trim();
  if (!name) {
    showBanner("Ingresa nombre de proyecto.", "warning");
    return;
  }

  const response = await fetch("/api/projects", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name })
  });
  const data = await readJsonBody(response);

  if (!response.ok) {
    showBanner(data.error || "No se pudo crear el proyecto.", "error");
    return;
  }

  document.getElementById("projectNameInput").value = "";
  await loadState();
  if (projectsModal) {
    projectsModal.hide();
  }
}

async function openSelectedProject() {
  const projectName = document.getElementById("projectSelect").value;
  if (!projectName) {
    showBanner("Selecciona un proyecto.", "warning");
    return;
  }

  const response = await fetch("/api/projects/open", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: projectName })
  });
  const data = await readJsonBody(response);

  if (!response.ok) {
    showBanner(data.error || "No se pudo abrir el proyecto.", "error");
    return;
  }

  await loadState();
  await bootstrapExecutionPausedOnWebStartup({ force: true });
  if (projectsModal) {
    projectsModal.hide();
  }
}

async function deleteSelectedProject() {
  const projectName = document.getElementById("projectSelect").value;
  if (!projectName) {
    showBanner("Selecciona un proyecto.", "warning");
    return;
  }

  if (!confirm("¿Eliminar el proyecto seleccionado?")) {
    return;
  }

  const response = await fetch("/api/projects/" + encodeURIComponent(projectName), {
    method: "DELETE"
  });
  const data = await readJsonBody(response);

  if (!response.ok) {
    showBanner(data.error || "No se pudo eliminar el proyecto.", "error");
    return;
  }

  await loadState();
  syncProjectControls();
}

function renderMidiList() {
  const list = document.getElementById("midiList");
  list.innerHTML = "";

  const items = (midiCatalog && midiCatalog.items) || [];
  items.forEach((item) => {
    const option = new Option(item.name, item.path);
    if (item.path === midiCatalog.current) {
      option.text += " (activo)";
    }
    list.add(option);
  });

  if (items.length === 0) {
    midiSelectedPath = null;
    return;
  }

  midiSelectedPath = (
    midiSelectedPath && items.some((item) => item.path === midiSelectedPath)
      ? midiSelectedPath
      : (midiCatalog.current || items[0].path)
  );
  list.value = midiSelectedPath;
  renderScoreFromMidiList();
}

async function loadMidiLibrary() {
  const response = await fetch("/api/midi");
  const data = await readJsonBody(response);

  if (!response.ok) {
    throw new Error(data.error || "No se pudo cargar la biblioteca MIDI.");
  }

  midiCatalog = data;
  renderMidiList();
  return data;
}

async function openMidiLibrary() {
  const finishOpeningLoading = startDeferredOpeningLoading("midiLibraryModal");
  let canOpenModal = false;
  try {
    await loadMidiLibrary();
    const midiLibraryElement = document.getElementById("midiLibraryModal");
    if (!midiLibraryModal) {
      midiLibraryModal = new bootstrap.Modal(midiLibraryElement);
      document.getElementById("midiList").addEventListener("change", (event) => {
        midiSelectedPath = event.target.value || null;
      });
    }
    bindOpeningLoadingHideOnShown(midiLibraryElement);
    canOpenModal = true;
  } catch (error) {
    showBanner(error.message, "error");
  } finally {
    finishOpeningLoading();
  }
  if (canOpenModal) {
    midiLibraryModal.show();
    hideScoreCatalogLoadingModal();
  }
}

function renderScoreFromMidiList() {
  const list = document.getElementById("scoreFromMidiList");
  if (!list) {
    return;
  }
  list.innerHTML = "";
  const items = (midiCatalog && midiCatalog.items) || [];
  items.forEach((item) => {
    list.add(new Option(item.name, item.path));
  });
  if (items.length === 0) {
    scoreFromMidiSelectedPath = null;
    return;
  }
  scoreFromMidiSelectedPath = (
    scoreFromMidiSelectedPath && items.some((item) => item.path === scoreFromMidiSelectedPath)
      ? scoreFromMidiSelectedPath
      : (midiSelectedPath || items[0].path)
  );
  list.value = scoreFromMidiSelectedPath;

  const nameInput = document.getElementById("scoreFromMidiName");
  if (nameInput && !nameInput.value.trim()) {
    const selectedItem = items.find((item) => item.path === scoreFromMidiSelectedPath) || items[0];
    const suggestedName = selectedItem && selectedItem.name
      ? selectedItem.name.replace(/\.[^.]+$/, "")
      : "";
    nameInput.value = suggestedName;
  }
}

async function openScoreFromMidiModal() {
  const finishOpeningLoading = startDeferredOpeningLoading("scoreFromMidiModal");
  let canOpenModal = false;
  try {
    await loadMidiLibrary();
    const items = (midiCatalog && midiCatalog.items) || [];
    if (items.length === 0) {
      showBanner("No hay archivos MIDI disponibles en el proyecto.", "warning");
      return;
    }
    const scoreFromMidiElement = document.getElementById("scoreFromMidiModal");
    if (!scoreFromMidiModal) {
      scoreFromMidiModal = new bootstrap.Modal(scoreFromMidiElement);
      document.getElementById("scoreFromMidiList").addEventListener("change", (event) => {
        scoreFromMidiSelectedPath = event.target.value || null;
        const nameInput = document.getElementById("scoreFromMidiName");
        const selectedOption = event.target.options[event.target.selectedIndex];
        if (nameInput && selectedOption && selectedOption.text) {
          nameInput.value = selectedOption.text.replace(/\.[^.]+$/, "");
        }
      });
    }
    bindOpeningLoadingHideOnShown(scoreFromMidiElement);
    const nameInput = document.getElementById("scoreFromMidiName");
    if (nameInput) {
      nameInput.value = "";
    }
    renderScoreFromMidiList();
    canOpenModal = true;
  } catch (error) {
    showBanner(error.message, "error");
  } finally {
    finishOpeningLoading();
  }
  if (canOpenModal) {
    scoreFromMidiModal.show();
    hideScoreCatalogLoadingModal();
  }
}

async function uploadMidiFile() {
  const input = document.getElementById("midiUploadInput");
  const file = input.files[0];

  if (!file) {
    return;
  }

  const defaultName = (file.name || "archivo.mid").replace(/^.*[\\/]/, "");
  const requestedName = prompt("Nombre del archivo MIDI en la biblioteca:", defaultName);
  if (requestedName === null) {
    input.value = "";
    return;
  }
  const targetName = requestedName.trim() || defaultName;

  const formData = new FormData();
  formData.append("file", file);
  formData.append("name", targetName);
  try {
    openUploadTaskModal({
      titleText: "Importando MIDI",
      statusText: "Preparando importación MIDI...",
      progressText: "Preparando importación MIDI...",
      indeterminate: true,
      variant: "info"
    });
    await uploadFormDataWithProgress(
      "/api/midi",
      formData,
      "midi",
      (progress) => {
        setUploadTaskModalState({
          titleText: "Importando MIDI",
          statusText: "Subiendo archivo MIDI...",
          progressText: "Subiendo archivo MIDI...",
          indeterminate: progress.indeterminate === true,
          percent: progress.percent,
          variant: progress.variant || "info",
          canClose: false
        });
      }
    );
    setUploadTaskModalState({
      titleText: "Importando MIDI",
      statusText: "Actualizando biblioteca MIDI...",
      progressText: "Actualizando biblioteca MIDI...",
      indeterminate: true,
      variant: "info",
      canClose: false
    });
    await loadState();
    await loadMidiLibrary();
    setUploadTaskModalState({
      titleText: "Importando MIDI",
      statusText: "MIDI importado correctamente.",
      progressText: "Importación completada.",
      percent: 100,
      variant: "success",
      canClose: true
    });
    scheduleUploadTaskModalAutoClose(800);
  } catch (error) {
    if (error && error.payload && error.payload.project_required) {
      openProjectsModal();
    }
    setUploadTaskModalState({
      titleText: "Importando MIDI",
      statusText: "Error durante la importación MIDI.",
      progressText: "Error durante la importación MIDI.",
      percent: 100,
      variant: "danger",
      errorMessage: error.message || "No se pudo importar el archivo MIDI.",
      canClose: true
    });
    showBanner(error.message || "No se pudo importar el archivo MIDI.", "error");
  } finally {
    input.value = "";
  }
}

async function useSelectedMidi() {
  const selected = midiSelectedPath || document.getElementById("midiList").value;
  if (!selected) return;

  const response = await fetch("/api/midi/use", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path: selected })
  });
  const data = await readJsonBody(response);

  if (!response.ok) {
    showBanner(data.error || "No se pudo activar el MIDI.", "error");
    return;
  }

  await loadState();
  await loadMidiLibrary();
}

async function renameSelectedMidi() {
  const selected = midiSelectedPath || document.getElementById("midiList").value;
  if (!selected) return;

  const items = (midiCatalog && midiCatalog.items) || [];
  const selectedItem = items.find((item) => item.path === selected);
  const defaultName = selectedItem && selectedItem.name
    ? selectedItem.name
    : selected.replace(/^.*[\\/]/, "");
  const requestedName = prompt("Nuevo nombre del archivo MIDI:", defaultName);
  if (requestedName === null) return;
  const targetName = requestedName.trim() || defaultName;

  const response = await fetch("/api/midi/rename", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path: selected, name: targetName })
  });
  const data = await readJsonBody(response);

  if (!response.ok) {
    showBanner(data.error || "No se pudo renombrar el MIDI.", "error");
    return;
  }

  await loadState();
  await loadMidiLibrary();
}

async function deleteSelectedMidi() {
  const selected = midiSelectedPath || document.getElementById("midiList").value;
  if (!selected) return;

  if (!confirm("¿Eliminar el archivo MIDI seleccionado?")) return;

  const response = await fetch("/api/midi/" + encodeURIComponent(selected), {
    method: "DELETE"
  });
  const data = await readJsonBody(response);

  if (!response.ok) {
    showBanner(data.error || "No se pudo eliminar el MIDI.", "error");
    return;
  }

  await loadState();
  await loadMidiLibrary();
}

function safeColor(value, fallback = "#000000") {
  return /^#[0-9a-f]{6}$/i.test(String(value || "")) ? String(value).toLowerCase() : fallback;
}

function clampPianoKeyWidthOffsetPercent(value) {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) {
    return 0;
  }
  const clamped = Math.max(PIANO_KEY_WIDTH_MIN_PERCENT, Math.min(PIANO_KEY_WIDTH_MAX_PERCENT, numeric));
  return Math.round(clamped / PIANO_KEY_WIDTH_STEP_PERCENT) * PIANO_KEY_WIDTH_STEP_PERCENT;
}

function pianoWidthRatioFromOffsetPercent(percent) {
  return 1 + clampPianoKeyWidthOffsetPercent(percent) / 100;
}

function pianoWidthOffsetPercentFromRatio(ratio) {
  const numeric = Number(ratio);
  if (!Number.isFinite(numeric)) {
    return 0;
  }
  return clampPianoKeyWidthOffsetPercent((numeric - 1) * 100);
}

function pianoNoteLabel(pitch, notation) {
  const names = notation === "DO" ? PIANO_NOTE_NAMES_DO : PIANO_NOTE_NAMES_C;
  return names[pitch % 12] + String(Math.floor(pitch / 12) - 1);
}

function pianoKeyColorLabel(pitch) {
  return PIANO_BLACK_NOTES.has(pitch % 12) ? "negra" : "blanca";
}

function pianoActiveRangeFromInputs() {
  const minInput = document.getElementById("pianoKeyboardMin");
  const maxInput = document.getElementById("pianoKeyboardMax");
  const rawMin = Number(minInput ? minInput.value : 21);
  const rawMax = Number(maxInput ? maxInput.value : 108);
  let low = Number.isFinite(rawMin) ? Math.round(rawMin) : 21;
  let high = Number.isFinite(rawMax) ? Math.round(rawMax) : 108;
  low = Math.max(0, Math.min(127, low));
  high = Math.max(0, Math.min(127, high));
  if (high < low) {
    high = low;
  }
  return { low, high };
}

function initPianoKeyWidthState(settings) {
  const widths = (settings && settings.key_widths && typeof settings.key_widths === "object")
    ? settings.key_widths
    : {};
  const normalized = {};
  Object.entries(widths).forEach(([pitch, ratio]) => {
    if (!/^\d+$/.test(String(pitch))) {
      return;
    }
    const pitchNumber = Number(pitch);
    const ratioNumber = Number(ratio);
    if (!Number.isFinite(ratioNumber) || pitchNumber < 0 || pitchNumber > 127) {
      return;
    }
    normalized[String(pitchNumber)] = ratioNumber;
  });
  pianoKeyWidthRatios = normalized;
  pianoGlobalWidthOffsets.white = clampPianoKeyWidthOffsetPercent(
    settings && settings.white_key_width_offset_percent
  );
  pianoGlobalWidthOffsets.black = clampPianoKeyWidthOffsetPercent(
    settings && settings.black_key_width_offset_percent
  );
}

function refreshPianoKeyWidthOffsetLabels() {
  const whiteLabel = document.getElementById("pianoWhiteKeyOffsetLabel");
  const blackLabel = document.getElementById("pianoBlackKeyOffsetLabel");
  if (whiteLabel) {
    whiteLabel.textContent = pianoGlobalWidthOffsets.white.toFixed(1) + "%";
  }
  if (blackLabel) {
    blackLabel.textContent = pianoGlobalWidthOffsets.black.toFixed(1) + "%";
  }
}

function refreshPianoKeyWidthSelectionLabel() {
  const label = document.getElementById("pianoKeyWidthSelectionLabel");
  const list = document.getElementById("pianoKeyWidthList");
  if (!label || !list) {
    return;
  }
  const selected = Array.from(list.selectedOptions).map((option) => option.value);
  if (selected.length === 0) {
    label.textContent = "Sin selección.";
    return;
  }
  label.textContent = selected.length === 1
    ? "1 tecla seleccionada."
    : String(selected.length) + " teclas seleccionadas.";
}

function refreshPianoKeyWidthList() {
  const list = document.getElementById("pianoKeyWidthList");
  if (!list) {
    return;
  }
  const selectedValues = new Set(
    Array.from(list.selectedOptions).map((option) => option.value)
  );
  list.innerHTML = "";
  const notation = document.getElementById("pianoNotation").value === "DO" ? "DO" : "C";
  const range = pianoActiveRangeFromInputs();
  for (let pitch = range.low; pitch <= range.high; pitch += 1) {
    const ratio = Number(pianoKeyWidthRatios[String(pitch)] ?? 1);
    const offset = pianoWidthOffsetPercentFromRatio(ratio);
    const option = new Option(
      String(pitch) + " - " + pianoNoteLabel(pitch, notation)
      + " (" + offset.toFixed(1) + "%, " + pianoKeyColorLabel(pitch) + ")",
      String(pitch)
    );
    if (selectedValues.has(String(pitch))) {
      option.selected = true;
    }
    list.add(option);
  }
  refreshPianoKeyWidthSelectionLabel();
}

function adjustPianoGlobalKeyWidthOffset(kind, delta) {
  if (kind !== "white" && kind !== "black") {
    return;
  }
  const current = kind === "white" ? pianoGlobalWidthOffsets.white : pianoGlobalWidthOffsets.black;
  const next = clampPianoKeyWidthOffsetPercent(current + Number(delta || 0));
  if (kind === "white") {
    pianoGlobalWidthOffsets.white = next;
  } else {
    pianoGlobalWidthOffsets.black = next;
  }
  refreshPianoKeyWidthOffsetLabels();
  queuePianoSettingsPreview();
}

function resetPianoGlobalKeyWidthOffset(kind) {
  if (kind !== "white" && kind !== "black") {
    return;
  }
  if (kind === "white") {
    pianoGlobalWidthOffsets.white = 0;
  } else {
    pianoGlobalWidthOffsets.black = 0;
  }
  refreshPianoKeyWidthOffsetLabels();
  queuePianoSettingsPreview();
}

function selectedPianoKeyPitches() {
  const list = document.getElementById("pianoKeyWidthList");
  if (!list) {
    return [];
  }
  return Array.from(list.selectedOptions)
    .map((option) => Number(option.value))
    .filter((pitch) => Number.isInteger(pitch) && pitch >= 0 && pitch <= 127);
}

function getPianoKeyWidthOffsetPercentForPitch(pitch) {
  const ratio = Number(pianoKeyWidthRatios[String(pitch)] ?? 1);
  return pianoWidthOffsetPercentFromRatio(ratio);
}

function setPianoKeyWidthOffsetPercentForPitch(pitch, offsetPercent) {
  const nextOffset = clampPianoKeyWidthOffsetPercent(offsetPercent);
  const nextRatio = Number(pianoWidthRatioFromOffsetPercent(nextOffset).toFixed(4));
  if (Math.abs(nextRatio - 1.0) < 1e-9) {
    delete pianoKeyWidthRatios[String(pitch)];
  } else {
    pianoKeyWidthRatios[String(pitch)] = nextRatio;
  }
}

function redistributePianoOffsetToFollowingKeys(followingPitches, compensationPercent) {
  let remaining = Number(compensationPercent || 0);
  if (!Number.isFinite(remaining) || Math.abs(remaining) < 1e-9) {
    return 0;
  }
  let candidates = followingPitches.slice();
  for (let pass = 0; pass < 16; pass += 1) {
    if (candidates.length === 0 || Math.abs(remaining) < 1e-9) {
      break;
    }
    const direction = remaining > 0 ? 1 : -1;
    const weighted = [];
    let totalWeight = 0;
    candidates.forEach((pitch) => {
      const currentOffset = getPianoKeyWidthOffsetPercentForPitch(pitch);
      const capacity = direction > 0
        ? PIANO_KEY_WIDTH_MAX_PERCENT - currentOffset
        : currentOffset - PIANO_KEY_WIDTH_MIN_PERCENT;
      if (capacity <= 1e-9) {
        return;
      }
      const weight = Math.max(0.0001, Number(pianoKeyWidthRatios[String(pitch)] ?? 1));
      weighted.push({
        pitch,
        capacity,
        weight
      });
      totalWeight += weight;
    });
    if (weighted.length === 0 || totalWeight <= 1e-9) {
      break;
    }

    let applied = 0;
    weighted.forEach((item) => {
      const share = remaining * (item.weight / totalWeight);
      const clampedShare = direction > 0
        ? Math.min(share, item.capacity)
        : Math.max(share, -item.capacity);
      const currentOffset = getPianoKeyWidthOffsetPercentForPitch(item.pitch);
      setPianoKeyWidthOffsetPercentForPitch(item.pitch, currentOffset + clampedShare);
      const appliedOffset = getPianoKeyWidthOffsetPercentForPitch(item.pitch) - currentOffset;
      applied += appliedOffset;
    });

    if (Math.abs(applied) < 1e-9) {
      break;
    }
    remaining -= applied;
    candidates = weighted.map((item) => item.pitch);
  }
  return remaining;
}

function applyPianoIndividualKeyDelta(pitch, deltaPercent) {
  const range = pianoActiveRangeFromInputs();
  const currentOffset = getPianoKeyWidthOffsetPercentForPitch(pitch);
  const requestedOffset = currentOffset + Number(deltaPercent || 0);
  const nextOffset = clampPianoKeyWidthOffsetPercent(requestedOffset);
  const appliedDelta = nextOffset - currentOffset;
  if (Math.abs(appliedDelta) < 1e-9) {
    return;
  }

  setPianoKeyWidthOffsetPercentForPitch(pitch, nextOffset);
  const following = [];
  for (let follower = pitch + 1; follower <= range.high; follower += 1) {
    following.push(follower);
  }
  redistributePianoOffsetToFollowingKeys(following, -appliedDelta);
}

function adjustSelectedPianoKeyWidths(delta) {
  const selected = selectedPianoKeyPitches();
  if (selected.length === 0) {
    showBanner("Selecciona al menos una tecla del rango activo.", "warning");
    return;
  }
  const deltaPercent = Number(delta || 0);
  selected
    .slice()
    .sort((a, b) => a - b)
    .forEach((pitch) => {
      applyPianoIndividualKeyDelta(pitch, deltaPercent);
    });
  refreshPianoKeyWidthList();
  queuePianoSettingsPreview();
}

function resetSelectedPianoKeyWidths() {
  const selected = selectedPianoKeyPitches();
  if (selected.length === 0) {
    showBanner("Selecciona al menos una tecla del rango activo.", "warning");
    return;
  }
  selected.forEach((pitch) => {
    delete pianoKeyWidthRatios[String(pitch)];
  });
  refreshPianoKeyWidthList();
  queuePianoSettingsPreview();
}

function populatePianoSurfaceSceneOptions() {
  const sceneSelect = document.getElementById("pianoSurfaceScene");
  if (!sceneSelect || !pianoSettingsData) {
    return;
  }
  const scenes = pianoSettingsData.scenes || [];
  sceneSelect.innerHTML = "";
  scenes.forEach((scene) => {
    sceneSelect.add(new Option((scene.index + 1) + " - " + scene.name, String(scene.index)));
  });
  if (scenes.length === 0) {
    return;
  }
  const preferredIndex = (
    state && Number.isInteger(state.current_scene_index) && state.current_scene_index >= 0
      ? state.current_scene_index
      : (pianoSettingsData.current_scene_index >= 0 ? pianoSettingsData.current_scene_index : scenes[0].index)
  );
  sceneSelect.value = String(preferredIndex);
  if (sceneSelect.value === "" && scenes.length > 0) {
    sceneSelect.value = String(scenes[0].index);
  }
}

function refreshPianoSurfaceFaceOptions() {
  const sceneSelect = document.getElementById("pianoSurfaceScene");
  const keyboardSelect = document.getElementById("pianoSurfaceKeyboard");
  const anticipationSelect = document.getElementById("pianoSurfaceAnticipation");
  if (!sceneSelect || !keyboardSelect || !anticipationSelect || !pianoSettingsData) {
    return;
  }
  const selectedSceneIndex = Number(sceneSelect.value);
  const scene = (pianoSettingsData.scenes || []).find((item) => item.index === selectedSceneIndex);
  const faces = (scene && scene.faces) || [];

  function fill(select, role) {
    select.innerHTML = "";
    select.add(new Option("Sin asignar", ""));
    faces.forEach((face) => {
      select.add(new Option((face.index + 1) + ". " + (face.label || "Cara"), String(face.index)));
    });
    const assigned = faces.find((face) => face.content_source === role);
    select.value = assigned ? String(assigned.index) : "";
  }

  fill(keyboardSelect, "piano_keyboard");
  fill(anticipationSelect, "piano_anticipation");
}

function buildPianoSettingsPayloadFromForm() {
  const range = pianoActiveRangeFromInputs();
  const widthPatch = {};
  for (let pitch = range.low; pitch <= range.high; pitch += 1) {
    const ratio = Number(pianoKeyWidthRatios[String(pitch)] ?? 1);
    const offset = pianoWidthOffsetPercentFromRatio(ratio);
    widthPatch[String(pitch)] = Number(pianoWidthRatioFromOffsetPercent(offset).toFixed(4));
  }
  return {
    highlight_pitches: selectedPianoKeyPitches(),
    settings: {
      sound_enabled: document.getElementById("pianoSoundEnabledSetting").checked,
      audio_output_name: document.getElementById("pianoAudioOutput").value || "",
      audio_muted: document.getElementById("pianoAudioMuted").checked,
      audio_volume_percent: Number(document.getElementById("pianoAudioVolume").value),
      left_color: document.getElementById("pianoColorLeft").value,
      left_upcoming_color: document.getElementById("pianoColorLeftUpcoming").value,
      left_active_color: document.getElementById("pianoColorLeftActive").value,
      left_black_upcoming_color: document.getElementById("pianoColorLeftBlackUpcoming").value,
      left_black_active_color: document.getElementById("pianoColorLeftBlackActive").value,
      right_color: document.getElementById("pianoColorRight").value,
      right_upcoming_color: document.getElementById("pianoColorRightUpcoming").value,
      right_active_color: document.getElementById("pianoColorRightActive").value,
      right_black_upcoming_color: document.getElementById("pianoColorRightBlackUpcoming").value,
      right_black_active_color: document.getElementById("pianoColorRightBlackActive").value,
      incorrect_color: document.getElementById("pianoColorIncorrect").value,
      show_note_names: document.getElementById("pianoShowNames").checked,
      show_midi_numbers: document.getElementById("pianoShowMidiNumbers").checked,
      keyboard_progressive_upcoming_fill: document.getElementById("pianoProgressiveUpcomingFill").checked,
      note_notation: document.getElementById("pianoNotation").value,
      keyboard_min_pitch: Number(document.getElementById("pianoKeyboardMin").value),
      keyboard_max_pitch: Number(document.getElementById("pianoKeyboardMax").value),
      left_max_pitch: Number(document.getElementById("pianoLeftMax").value),
      keyboard_semitone_offset: Number(document.getElementById("pianoSemitoneOffset").value),
      anticipation_seconds: Number(document.getElementById("pianoAnticipationSeconds").value),
      anticipation_scale: Number(document.getElementById("pianoAnticipationScale").value),
      keyboard_entry_zone_eighths: Number(document.getElementById("pianoEntryZone").value),
      keyboard_upcoming_segment_gap_pixels: Number(document.getElementById("pianoUpcomingSegmentGapPixels").value),
      white_key_width_offset_percent: Number(pianoGlobalWidthOffsets.white),
      black_key_width_offset_percent: Number(pianoGlobalWidthOffsets.black),
      key_widths: widthPatch,
      note_spacing: Number(document.getElementById("pianoNoteSpacing").value),
      indicator_size: Number(document.getElementById("pianoIndicatorSize").value),
      anticipation_orientation: document.getElementById("pianoOrientation").value
    }
  };
}

function activatePianoSettingsTab(tabName) {
  const target = String(tabName || "general").toLowerCase();
  const triggerId = target === "audio" ? "pianoSettingsAudioTab" : "pianoSettingsGeneralTab";
  const trigger = document.getElementById(triggerId);
  if (!trigger || !window.bootstrap || !window.bootstrap.Tab) {
    return;
  }
  window.bootstrap.Tab.getOrCreateInstance(trigger).show();
}

function isProbablyLoopbackMidiOutputName(name) {
  const value = String(name || "").toLowerCase();
  return value.includes("midi through") || value.includes("through port") || value.includes("loopback");
}

function refreshPianoAudioOutputWarning() {
  const outputWarning = document.getElementById("pianoAudioOutputWarning");
  if (!outputWarning) {
    return;
  }
  const selected = document.getElementById("pianoAudioOutput");
  const selectedValue = selected ? String(selected.value || "") : "";
  if (selectedValue && isProbablyLoopbackMidiOutputName(selectedValue)) {
    outputWarning.hidden = false;
    outputWarning.textContent = "La salida seleccionada parece de reenvío (tipo MIDI Through) y puede no generar audio.";
    return;
  }
  if (pianoSettingsData && pianoSettingsData.audio_selected_available === false) {
    outputWarning.hidden = false;
    outputWarning.textContent = "La salida MIDI guardada no está disponible en este equipo.";
    return;
  }
  outputWarning.hidden = true;
  outputWarning.textContent = "";
}

async function applyPianoSettingsPayload(payload, preview = false) {
  const body = {
    settings: payload.settings,
    preview
  };
  if (Array.isArray(payload.highlight_pitches)) {
    body.highlight_pitches = payload.highlight_pitches;
  }
  return apiWithProjectGuard("/api/piano/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
}

function queuePianoSettingsPreview() {
  if (pianoSettingsFormHydrating || !pianoSettingsModal) {
    return;
  }
  const modalElement = document.getElementById("pianoSettingsModal");
  if (!modalElement || !modalElement.classList.contains("show")) {
    return;
  }
  pianoSettingsPreviewDirty = true;
  if (pianoSettingsPreviewTimer !== null) {
    clearTimeout(pianoSettingsPreviewTimer);
  }
  pianoSettingsPreviewTimer = setTimeout(() => {
    pianoSettingsPreviewTimer = null;
    pianoSettingsPreviewPromise = flushQueuedPianoSettingsPreview();
  }, 90);
}

async function flushQueuedPianoSettingsPreview() {
  if (pianoSettingsPreviewInFlight) {
    pianoSettingsPreviewQueued = true;
    return;
  }
  pianoSettingsPreviewInFlight = true;
  try {
    do {
      pianoSettingsPreviewQueued = false;
      const payload = buildPianoSettingsPayloadFromForm();
      await applyPianoSettingsPayload(payload, true);
    } while (pianoSettingsPreviewQueued);
  } catch {
    // Error manejado por apiWithProjectGuard.
  } finally {
    pianoSettingsPreviewInFlight = false;
  }
}

async function waitForPianoSettingsPreviewIdle() {
  if (pianoSettingsPreviewTimer !== null) {
    clearTimeout(pianoSettingsPreviewTimer);
    pianoSettingsPreviewTimer = null;
    pianoSettingsPreviewPromise = flushQueuedPianoSettingsPreview();
  }
  if (pianoSettingsPreviewPromise) {
    await pianoSettingsPreviewPromise;
  }
}

async function restorePianoSettingsPreviewSnapshot() {
  if (!pianoSettingsPreviewDirty || !pianoSettingsOriginalSnapshot) {
    return;
  }
  try {
    await waitForPianoSettingsPreviewIdle();
    await applyPianoSettingsPayload({
      settings: pianoSettingsOriginalSnapshot,
      highlight_pitches: []
    }, true);
    await loadState();
  } catch {
    // Error manejado por apiWithProjectGuard.
  } finally {
    pianoSettingsPreviewDirty = false;
  }
}

function fillPianoSettingsForm(data) {
  const settings = (data && data.settings) || {};
  pianoSettingsFormHydrating = true;
  initPianoKeyWidthState(settings);
  document.getElementById("pianoSoundEnabledSetting").checked = Boolean(settings.sound_enabled);
  document.getElementById("pianoAudioMuted").checked = Boolean(settings.audio_muted);
  document.getElementById("pianoAudioVolume").value = Math.max(
    0,
    Math.min(100, Number(settings.audio_volume_percent ?? 100))
  );
  const audioOutputSelect = document.getElementById("pianoAudioOutput");
  if (audioOutputSelect) {
    const outputs = Array.isArray(data && data.audio_outputs) ? data.audio_outputs : [];
    const selectedOutput = String(settings.audio_output_name || "");
    audioOutputSelect.innerHTML = "";
    audioOutputSelect.add(new Option("Automática (predeterminada)", ""));
    outputs.forEach((name) => {
      const label = isProbablyLoopbackMidiOutputName(name) ? (name + " (reenvío)") : name;
      audioOutputSelect.add(new Option(label, name));
    });
    if (selectedOutput && !outputs.includes(selectedOutput)) {
      audioOutputSelect.add(new Option(selectedOutput + " (no disponible)", selectedOutput));
    }
    audioOutputSelect.value = selectedOutput;
    if (audioOutputSelect.value !== selectedOutput) {
      audioOutputSelect.value = "";
    }
  }
  refreshPianoAudioOutputWarning();
  document.getElementById("pianoColorLeft").value = safeColor(settings.left_color, "#ff9f43");
  document.getElementById("pianoColorLeftUpcoming").value = safeColor(settings.left_upcoming_color, "#ffd28a");
  document.getElementById("pianoColorLeftActive").value = safeColor(settings.left_active_color, "#ff6b00");
  document.getElementById("pianoColorLeftBlackUpcoming").value = safeColor(
    settings.left_black_upcoming_color,
    safeColor(settings.left_upcoming_color, "#ffd28a")
  );
  document.getElementById("pianoColorLeftBlackActive").value = safeColor(
    settings.left_black_active_color,
    safeColor(settings.left_active_color, "#ff6b00")
  );
  document.getElementById("pianoColorRight").value = safeColor(settings.right_color, "#3da5ff");
  document.getElementById("pianoColorRightUpcoming").value = safeColor(settings.right_upcoming_color, "#a8dcff");
  document.getElementById("pianoColorRightActive").value = safeColor(settings.right_active_color, "#0066ff");
  document.getElementById("pianoColorRightBlackUpcoming").value = safeColor(
    settings.right_black_upcoming_color,
    safeColor(settings.right_upcoming_color, "#a8dcff")
  );
  document.getElementById("pianoColorRightBlackActive").value = safeColor(
    settings.right_black_active_color,
    safeColor(settings.right_active_color, "#0066ff")
  );
  document.getElementById("pianoColorIncorrect").value = safeColor(settings.incorrect_color, "#ff5555");
  document.getElementById("pianoShowNames").checked = Boolean(settings.show_note_names);
  document.getElementById("pianoShowMidiNumbers").checked = Boolean(settings.show_midi_numbers);
  document.getElementById("pianoProgressiveUpcomingFill").checked = settings.keyboard_progressive_upcoming_fill !== false;
  document.getElementById("pianoNotation").value = settings.note_notation === "DO" ? "DO" : "C";
  document.getElementById("pianoKeyboardMin").value = Number(settings.keyboard_min_pitch ?? 21);
  document.getElementById("pianoKeyboardMax").value = Number(settings.keyboard_max_pitch ?? 108);
  document.getElementById("pianoLeftMax").value = Number(settings.left_max_pitch ?? 59);
  document.getElementById("pianoSemitoneOffset").value = Number(settings.keyboard_semitone_offset ?? 0);
  document.getElementById("pianoAnticipationSeconds").value = Number(settings.anticipation_seconds ?? 5);
  document.getElementById("pianoAnticipationScale").value = Number(settings.anticipation_scale ?? 1);
  document.getElementById("pianoEntryZone").value = String(Number(settings.keyboard_entry_zone_eighths ?? 4));
  document.getElementById("pianoUpcomingSegmentGapPixels").value = Number(settings.keyboard_upcoming_segment_gap_pixels ?? 1);
  pianoTransportEntryZoneEighths = sanitizePianoEntryZoneEighths(
    settings.keyboard_entry_zone_eighths ?? 4
  );
  refreshPianoTransportEntryZoneLabel();
  scoreSymbolSizeOffsetPercent = clampScoreSymbolSizeOffsetPercent(
    settings.score_symbol_size_offset_percent ?? 0
  );
  refreshScoreSymbolSizeLabels();
  document.getElementById("pianoNoteSpacing").value = Number(settings.note_spacing ?? 1);
  document.getElementById("pianoIndicatorSize").value = Number(settings.indicator_size ?? 0.8);
  document.getElementById("pianoOrientation").value = settings.anticipation_orientation === "horizontal"
    ? "horizontal"
    : "vertical";
  refreshPianoKeyWidthOffsetLabels();
  refreshPianoKeyWidthList();
  populatePianoSurfaceSceneOptions();
  refreshPianoSurfaceFaceOptions();
  pianoSettingsFormHydrating = false;
}

async function loadPianoSettings() {
  const response = await fetch("/api/piano/settings");
  const data = await readJsonBody(response);
  if (!response.ok) {
    throw new Error(data.error || "No se pudieron cargar los ajustes de piano.");
  }
  pianoSettingsData = data;
  fillPianoSettingsForm(data);
  pianoSettingsOriginalSnapshot = JSON.parse(JSON.stringify((data && data.settings) || {}));
  pianoSettingsPreviewDirty = false;
  return data;
}

async function openPianoSettings(tabName = "general") {
  const finishOpeningLoading = startDeferredOpeningLoading("pianoSettingsModal");
  let canOpenModal = false;
  try {
    await loadPianoSettings();
    if (!pianoSettingsModal) {
      const modalElement = document.getElementById("pianoSettingsModal");
      pianoSettingsModal = new bootstrap.Modal(modalElement);
      bindOpeningLoadingHideOnShown(modalElement);
      document.getElementById("pianoSurfaceScene").addEventListener("change", refreshPianoSurfaceFaceOptions);
      document.getElementById("pianoAudioOutput").addEventListener("change", refreshPianoAudioOutputWarning);
      document.getElementById("pianoKeyboardMin").addEventListener("change", refreshPianoKeyWidthList);
      document.getElementById("pianoKeyboardMax").addEventListener("change", refreshPianoKeyWidthList);
      document.getElementById("pianoNotation").addEventListener("change", refreshPianoKeyWidthList);
      document.getElementById("pianoKeyWidthList").addEventListener("change", () => {
        refreshPianoKeyWidthSelectionLabel();
        queuePianoSettingsPreview();
      });
      [
        "pianoColorLeft",
        "pianoColorLeftUpcoming",
        "pianoColorLeftActive",
        "pianoColorLeftBlackUpcoming",
        "pianoColorLeftBlackActive",
        "pianoColorRight",
        "pianoColorRightUpcoming",
        "pianoColorRightActive",
        "pianoColorRightBlackUpcoming",
        "pianoColorRightBlackActive",
        "pianoColorIncorrect",
        "pianoSoundEnabledSetting",
        "pianoAudioMuted",
        "pianoAudioVolume",
        "pianoAudioOutput",
        "pianoShowNames",
        "pianoShowMidiNumbers",
        "pianoProgressiveUpcomingFill",
        "pianoNotation",
        "pianoKeyboardMin",
        "pianoKeyboardMax",
        "pianoLeftMax",
        "pianoSemitoneOffset",
        "pianoAnticipationSeconds",
        "pianoAnticipationScale",
        "pianoEntryZone",
        "pianoUpcomingSegmentGapPixels",
        "pianoNoteSpacing",
        "pianoIndicatorSize",
        "pianoOrientation"
      ].forEach((id) => {
        const element = document.getElementById(id);
        if (element) {
          element.addEventListener("change", queuePianoSettingsPreview);
        }
      });
      modalElement.addEventListener("hidden.bs.modal", () => {
        restorePianoSettingsPreviewSnapshot().catch(() => {});
      });
    } else {
      bindOpeningLoadingHideOnShown(document.getElementById("pianoSettingsModal"));
    }
    canOpenModal = true;
  } catch (error) {
    showBanner(error.message, "error");
  } finally {
    finishOpeningLoading();
  }
  if (canOpenModal) {
    pianoSettingsModal.show();
    hideScoreCatalogLoadingModal();
    activatePianoSettingsTab(tabName);
  }
}

function openPianoSettingsAtTab(tabName) {
  openPianoSettings(tabName);
}

async function savePianoSettings() {
  await waitForPianoSettingsPreviewIdle();
  const payload = buildPianoSettingsPayloadFromForm();
  try {
    const data = await applyPianoSettingsPayload(payload, false);
    pianoSettingsData = data;
    fillPianoSettingsForm(data);
    pianoSettingsOriginalSnapshot = JSON.parse(JSON.stringify((data && data.settings) || {}));
    pianoSettingsPreviewDirty = false;
    await loadState();
    showBanner("Ajustes de piano guardados.", "success");
  } catch {
    // Error manejado por apiWithProjectGuard.
  }
}

async function assignPianoSurface(role) {
  const sceneRaw = document.getElementById("pianoSurfaceScene").value;
  if (sceneRaw === "") {
    showBanner("Selecciona una escena para asignar la superficie.", "warning");
    return;
  }
  const sceneIndex = Number(sceneRaw);
  if (!Number.isInteger(sceneIndex)) {
    showBanner("Escena inválida.", "error");
    return;
  }
  const faceSelect = document.getElementById(
    role === "piano_keyboard" ? "pianoSurfaceKeyboard" : "pianoSurfaceAnticipation"
  );
  const selectedFace = faceSelect ? faceSelect.value : "";
  const faceIndex = selectedFace === "" ? null : Number(selectedFace);
  try {
    await apiWithProjectGuard("/api/piano/surfaces/assign", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        role,
        scene_index: sceneIndex,
        face_index: faceIndex
      })
    });
    await loadState();
    await loadPianoSettings();
    showBanner("Superficie actualizada.", "success");
  } catch {
    // Error manejado por apiWithProjectGuard.
  }
}

async function createPianoSurface(role) {
  const sceneRaw = document.getElementById("pianoSurfaceScene").value;
  if (sceneRaw === "") {
    showBanner("Selecciona una escena para crear la superficie.", "warning");
    return;
  }
  const sceneIndex = Number(sceneRaw);
  if (!Number.isInteger(sceneIndex)) {
    showBanner("Escena inválida.", "error");
    return;
  }
  try {
    await apiWithProjectGuard("/api/piano/surfaces/create", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        role,
        scene_index: sceneIndex
      })
    });
    await loadState();
    await loadPianoSettings();
    showBanner("Superficie creada.", "success");
  } catch {
    // Error manejado por apiWithProjectGuard.
  }
}

function renderDevicesTable(devices) {
  const body = document.getElementById("devicesTableBody");
  body.innerHTML = "";

  if (!devices || devices.length === 0) {
    const row = document.createElement("tr");
    row.innerHTML = "<td colspan=\"3\">Sin dispositivos detectados</td>";
    body.append(row);
    return;
  }

  devices.forEach((device) => {
    const row = document.createElement("tr");
    row.innerHTML =
      "<td>" + (device.host || "") + "</td>" +
      "<td>" + (device.ip || "") + "</td>" +
      "<td>" + (device.port || "") + "</td>";
    body.append(row);
  });
}

function openDevicesModal() {
  if (!devicesModal) {
    devicesModal = new bootstrap.Modal(document.getElementById("devicesModal"));
  }
  devicesModal.show();
  searchDevices().catch((error) => showBanner(error.message, "error"));
}

async function searchDevices() {
  const response = await fetch("/api/devices/discover");
  const data = await readJsonBody(response);

  if (!response.ok) {
    throw new Error(data.error || "No se pudo buscar dispositivos.");
  }

  renderDevicesTable(data.devices || []);
}

window.addEventListener("resize", draw);
initializeSidePanels();
initializeWebLayoutMode();
setInterval(() => {
  if (isFaceDragInteractionActive()) {
    return;
  }
  loadState().catch((error) => showBanner("Error actualizando estado: " + error.message, "error"));
}, 1500);
bootstrapExecutionPausedOnWebStartup().catch((error) => showBanner(error.message, "error"));

function pianoTime(seconds) {
  const ticks = Math.max(0, Math.round(seconds * 100));
  const minutes = Math.floor(ticks / 6000);
  return String(minutes).padStart(2, "0") + ":" + ((ticks % 6000) / 100).toFixed(2).padStart(5, "0");
}

async function readJsonBody(response, endpointLabel = "") {
  const endpoint = endpointLabel || response.url || "endpoint desconocido";
  const statusLabel = typeof response.status === "number"
    ? "HTTP " + response.status
    : "HTTP desconocido";

  function invalidJsonError(rawBody) {
    const snippet = String(rawBody || "")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 180);
    const details = snippet ? " Respuesta: " + snippet : "";
    return new Error(
      "Respuesta JSON inválida en " + endpoint + " (" + statusLabel + ")." + details
    );
  }

  if (typeof response.text === "function") {
    const raw = await response.text();
    if (!raw || !raw.trim()) {
      return {};
    }
    try {
      return JSON.parse(raw);
    } catch {
      throw invalidJsonError(raw);
    }
  }

  if (typeof response.json === "function") {
    try {
      return await response.json();
    } catch {
      throw invalidJsonError("");
    }
  }

  throw new Error("No se pudo leer la respuesta del servidor.");
}

function showBanner(message, type = "error") {
  const banner = document.getElementById("appBanner");
  const text = document.getElementById("appBannerText");
  if (!banner || !text) {
    return;
  }

  const normalizedType = ["error", "warning", "success", "info"].includes(type)
    ? type
    : "info";

  banner.className = "app-banner app-banner-" + normalizedType;
  banner.role = normalizedType === "error" ? "alert" : "status";
  text.textContent = message || "Operación finalizada.";
  banner.hidden = false;

  if (bannerTimer !== null) {
    clearTimeout(bannerTimer);
  }

  const timeoutMs = normalizedType === "error" ? 8000 : 4500;
  bannerTimer = setTimeout(hideBanner, timeoutMs);
}

function hideBanner() {
  const banner = document.getElementById("appBanner");
  if (banner) {
    banner.hidden = true;
  }
  if (bannerTimer !== null) {
    clearTimeout(bannerTimer);
    bannerTimer = null;
  }
}

function sanitizePianoEntryZoneEighths(value) {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) {
    return 4;
  }
  return Math.max(1, Math.min(7, Math.round(parsed)));
}

function refreshPianoTransportEntryZoneLabel() {
  const label = document.getElementById("pianoTransportEntryZoneLabel");
  if (!label) {
    return;
  }
  const value = sanitizePianoEntryZoneEighths(pianoTransportEntryZoneEighths);
  label.textContent = "Zona teclado: " + value + "/8";
}

function scoreSymbolSizeStepPercent() {
  const fallback = 1;
  return (
    typeof SCORE_SYMBOL_SIZE_OFFSET_STEP_PERCENT === "number"
      ? SCORE_SYMBOL_SIZE_OFFSET_STEP_PERCENT
      : fallback
  );
}

function scoreSymbolSizeOffsetMinPercent() {
  return (
    typeof SCORE_SYMBOL_SIZE_OFFSET_MIN_PERCENT === "number"
      ? SCORE_SYMBOL_SIZE_OFFSET_MIN_PERCENT
      : -50
  );
}

function scoreSymbolSizeOffsetMaxPercent() {
  return (
    typeof SCORE_SYMBOL_SIZE_OFFSET_MAX_PERCENT === "number"
      ? SCORE_SYMBOL_SIZE_OFFSET_MAX_PERCENT
      : 50
  );
}

function scoreSymbolSizePulseDeltaPercent() {
  return (
    typeof SCORE_SYMBOL_SIZE_PULSE_DELTA_PERCENT === "number"
      ? SCORE_SYMBOL_SIZE_PULSE_DELTA_PERCENT
      : 0.01
  );
}

function clampScoreSymbolSizeOffsetPercentRaw(value) {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) {
    return 0;
  }
  return Math.max(
    scoreSymbolSizeOffsetMinPercent(),
    Math.min(scoreSymbolSizeOffsetMaxPercent(), numeric)
  );
}

function quantizeScoreSymbolSizeOffsetPercent(value) {
  const clamped = clampScoreSymbolSizeOffsetPercentRaw(value);
  const step = scoreSymbolSizeStepPercent();
  return Math.round(clamped / step) * step;
}

function clampScoreSymbolSizeOffsetPercent(value) {
  return quantizeScoreSymbolSizeOffsetPercent(value);
}

function scoreSymbolSizeScaleFactor() {
  return 1 + clampScoreSymbolSizeOffsetPercentRaw(scoreSymbolSizeOffsetPercent) / 100;
}

function refreshScoreSymbolSizeLabels() {
  const text = "🎵: " + clampScoreSymbolSizeOffsetPercentRaw(scoreSymbolSizeOffsetPercent).toFixed(1) + "%";
  const execLabel = document.getElementById("scoreExecSymbolSizeLabel");
  if (execLabel) {
    execLabel.textContent = text;
  }
  const editorLabel = document.getElementById("scoreEditorSymbolSizeLabel");
  if (editorLabel) {
    editorLabel.textContent = text;
  }
}

function syncScoreNoteDurationLineToggleInputs() {
  const enabled = Boolean(scoreNoteDurationLineEnabled);
  const transportToggle = document.getElementById("scoreNoteDurationLineToggleTransport");
  if (transportToggle && transportToggle.checked !== enabled) {
    transportToggle.checked = enabled;
  }
  const editorToggle = document.getElementById("scoreNoteDurationLineToggleEditor");
  if (editorToggle && editorToggle.checked !== enabled) {
    editorToggle.checked = enabled;
  }
}

function shouldShowScoreNoteDurationLine() {
  return Boolean(scoreNoteDurationLineEnabled);
}

async function setScoreNoteDurationLineEnabled(enabled) {
  const target = Boolean(enabled);
  if (scoreNoteDurationLineSaving) {
    syncScoreNoteDurationLineToggleInputs();
    return;
  }
  const previous = Boolean(scoreNoteDurationLineEnabled);
  if (target === previous) {
    syncScoreNoteDurationLineToggleInputs();
    return;
  }
  scoreNoteDurationLineSaving = true;
  try {
    const data = await apiWithProjectGuard("/api/piano/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        settings: {
          score_note_duration_line_enabled: target
        }
      })
    });
    const savedValue = Boolean(
      data
      && data.settings
      && data.settings.score_note_duration_line_enabled
    );
    scoreNoteDurationLineEnabled = savedValue;
    if (pianoState) {
      pianoState.score_note_duration_line_enabled = savedValue;
    }
    if (pianoSettingsData && pianoSettingsData.settings) {
      pianoSettingsData.settings.score_note_duration_line_enabled = savedValue;
    }
    syncScoreNoteDurationLineToggleInputs();
    if (scoreEditing) {
      drawScoreCanvas();
    }
    if (scoreStaffEditing) {
      drawScoreStaffEditorCanvas();
    }
    requestScoreExecutionViewerRender(true);
  } catch {
    scoreNoteDurationLineEnabled = previous;
    syncScoreNoteDurationLineToggleInputs();
    if (scoreEditing) {
      drawScoreCanvas();
    }
    if (scoreStaffEditing) {
      drawScoreStaffEditorCanvas();
    }
    requestScoreExecutionViewerRender(true);
    // Error manejado por apiWithProjectGuard.
  } finally {
    scoreNoteDurationLineSaving = false;
  }
}

function onScoreNoteDurationLineToggleChange(checked) {
  setScoreNoteDurationLineEnabled(Boolean(checked));
}

function clampPianoMetronomeBpm(rawValue, minimum = 20, maximum = 280, fallback = 120) {
  const parsed = Number(rawValue);
  const boundedFallback = Math.max(minimum, Math.min(maximum, Math.round(Number(fallback) || 120)));
  if (!Number.isFinite(parsed)) {
    return boundedFallback;
  }
  const rounded = Math.round(parsed);
  return Math.max(minimum, Math.min(maximum, rounded));
}

function syncPianoMetronomeControls(data) {
  const enabledInput = document.getElementById("pianoMetronomeEnabled");
  if (enabledInput) {
    enabledInput.checked = Boolean(data && data.metronome_enabled);
  }
  const bpmInput = document.getElementById("pianoMetronomeBpm");
  const syncButton = document.getElementById("pianoMetronomeSync");
  const minBpm = clampPianoMetronomeBpm(data && data.metronome_bpm_min, 20, 280, 20);
  const maxBpm = clampPianoMetronomeBpm(data && data.metronome_bpm_max, minBpm, 280, 280);
  const manualBpm = clampPianoMetronomeBpm(data && data.metronome_bpm, minBpm, maxBpm, 120);
  const mode = data && data.metronome_tempo_mode === "manual" ? "manual" : "sync";
  const effectiveBpm = clampPianoMetronomeBpm(
    data && data.metronome_effective_bpm,
    minBpm,
    maxBpm,
    manualBpm
  );
  const displayBpm = mode === "sync" ? effectiveBpm : manualBpm;

  if (bpmInput) {
    bpmInput.min = String(minBpm);
    bpmInput.max = String(maxBpm);
    if (document.activeElement !== bpmInput || !bpmInput.value) {
      bpmInput.value = String(displayBpm);
    }
  }

  if (syncButton) {
    syncButton.disabled = mode === "sync";
  }
}

async function onPianoMetronomeBpmChange(input) {
  const minimum = clampPianoMetronomeBpm(
    pianoState && pianoState.metronome_bpm_min,
    20,
    280,
    20
  );
  const maximum = clampPianoMetronomeBpm(
    pianoState && pianoState.metronome_bpm_max,
    minimum,
    280,
    280
  );
  const fallback = clampPianoMetronomeBpm(
    pianoState && pianoState.metronome_bpm,
    minimum,
    maximum,
    120
  );
  const bpm = clampPianoMetronomeBpm(input && input.value, minimum, maximum, fallback);
  if (input) {
    input.value = String(bpm);
  }
  const result = await pianoCommand("metronome_bpm", bpm);
  if (!result && pianoState) {
    syncPianoMetronomeControls(pianoState);
  }
}

async function syncPianoMetronomeTempo() {
  const result = await pianoCommand("metronome_sync");
  if (!result && pianoState) {
    syncPianoMetronomeControls(pianoState);
  }
}

function normalizedPianoSpeedValue(rawValue, fallback = 1) {
  const numeric = Number(rawValue);
  const safe = Number.isFinite(numeric) ? numeric : Number(fallback);
  const bounded = Math.max(0.25, Math.min(2.5, Number.isFinite(safe) ? safe : 1));
  const steps = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.25, 2.5];
  return steps.reduce((closest, candidate) => {
    if (Math.abs(candidate - bounded) < Math.abs(closest - bounded)) {
      return candidate;
    }
    return closest;
  }, 1);
}

function syncPianoControls(data) {
  if (!data) return;
  pianoState = data;
  pianoStateSyncAtMs = Date.now();
  if (Object.prototype.hasOwnProperty.call(data, "keyboard_entry_zone_eighths")) {
    pianoTransportEntryZoneEighths = sanitizePianoEntryZoneEighths(
      data.keyboard_entry_zone_eighths
    );
  }
  if (Object.prototype.hasOwnProperty.call(data, "score_symbol_size_offset_percent")) {
    scoreSymbolSizeOffsetPercent = clampScoreSymbolSizeOffsetPercent(
      data.score_symbol_size_offset_percent
    );
  }
  if (Object.prototype.hasOwnProperty.call(data, "score_note_duration_line_enabled")) {
    scoreNoteDurationLineEnabled = Boolean(data.score_note_duration_line_enabled);
  }
  refreshPianoTransportEntryZoneLabel();
  refreshScoreSymbolSizeLabels();
  syncScoreNoteDurationLineToggleInputs();
  document.getElementById("pianoCommands").hidden = false;
  const sourceTag = document.getElementById("pianoSource");
  const sourceName = data.source_name ? data.source_name : "Sin fuente";
  sourceTag.textContent = (data.source_mode === "score" ? "Partitura: " : "MIDI: ") + sourceName;
  syncPianoRepeatButton(data);
  const slider = document.getElementById("pianoPosition");
  slider.max = Math.max(data.duration, 0.01);
  const speed = document.getElementById("pianoSpeed");
  if (speed && document.activeElement !== speed) {
    speed.value = String(normalizedPianoSpeedValue(data.speed, 1));
  }
  document.getElementById("pianoSound").checked = data.sound_enabled;
  syncPianoMetronomeControls(data);
  document.getElementById("pianoError").textContent = data.error || pianoCommandError;
  refreshPianoTransportView();
  refreshScoreAutoPulseStatus();
  const scoreEditorElement = document.getElementById("scoreEditorModal");
  if (
    scoreEditing
    && scoreEditorElement
    && scoreEditorElement.classList.contains("show")
  ) {
    drawScoreCanvas();
    if (scoreStaffEditing) {
      drawScoreStaffEditorCanvas();
    }
  }
  refreshScoreEditorPlaybackUi();
  updateScoreExecutionViewer();
}

function syncPianoRepeatButton(data) {
  const repeatButton = document.getElementById("pianoPlayRepeatButton");
  if (!repeatButton) {
    return;
  }
  const enabled = Boolean(data && data.repeat_enabled);
  if (repeatButton.classList && typeof repeatButton.classList.toggle === "function") {
    repeatButton.classList.toggle("btn-warning", enabled);
    repeatButton.classList.toggle("btn-outline-warning", !enabled);
  }
  const label = enabled
    ? "Repetición automática activa"
    : "Play con repetición automática";
  repeatButton.setAttribute("aria-pressed", enabled ? "true" : "false");
  repeatButton.setAttribute("title", label);
  repeatButton.setAttribute("aria-label", label);
}

function effectivePianoPositionSeconds() {
  if (!pianoState) {
    return 0;
  }
  let position = Math.max(0, Number(pianoState.position) || 0);
  if (pianoState.playing) {
    const elapsed = Math.max(0, (Date.now() - pianoStateSyncAtMs) / 1000);
    const speed = Math.max(0.25, Number(pianoState.speed) || 1);
    position += elapsed * speed;
  }
  const duration = Math.max(0, Number(pianoState.duration) || 0);
  if (duration > 0) {
    return Math.max(0, Math.min(duration, position));
  }
  return position;
}

function refreshPianoTransportView() {
  if (!pianoState) {
    return;
  }
  const slider = document.getElementById("pianoPosition");
  if (slider) {
    slider.max = Math.max(pianoState.duration, 0.01);
    if (!pianoSeeking && !pianoSeekInFlight && pianoSeekPending === null) {
      slider.value = effectivePianoPositionSeconds();
    }
  }
  const timeLabel = document.getElementById("pianoTime");
  if (timeLabel) {
    timeLabel.textContent =
      (pianoState.playing ? "Play" : "Pausa")
      + " | " + pianoTime(effectivePianoPositionSeconds())
      + " / " + pianoTime(pianoState.duration);
  }
  refreshScoreAutoPulseStatus();
}

async function refreshPianoTransportState(timeoutMs = 1200) {
  if (pianoPolling) {
    return false;
  }
  pianoPolling = true;
  try {
    const fetchPiano = typeof fetchWithTimeout === "function"
      ? (url) => fetchWithTimeout(url, {}, timeoutMs)
      : (url) => fetch(url);
    const response = await fetchPiano("/api/piano?_=" + Date.now());
    if (!response.ok) throw new Error("No se pudo actualizar el transporte MIDI.");
    syncPianoControls(await readJsonBody(response));
    return true;
  } catch (error) {
    const pianoError = document.getElementById("pianoError");
    if (pianoError) {
      if (error && error.name === "AbortError") {
        pianoError.textContent = "Esperando respuesta del transporte...";
      } else {
        pianoError.textContent = error.message;
      }
    }
    return false;
  } finally {
    pianoPolling = false;
  }
}

function currentPianoMetronomeEnabledValue(fallback = false) {
  const metronomeToggle = document.getElementById("pianoMetronomeEnabled");
  if (metronomeToggle) {
    return Boolean(metronomeToggle.checked);
  }
  return Boolean(fallback);
}

async function pianoCommand(action, value) {
  try {
    const payload = { action, value };
    if (action === "metronome_enabled") {
      payload.value = currentPianoMetronomeEnabledValue(value);
    }
    const response = await fetch("/api/piano", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await readJsonBody(response);
    if (!response.ok) throw new Error(data.error || "Error en comando MIDI.");
    pianoCommandError = "";
    syncPianoControls(data);
    if (action === "play" || action === "restart" || action === "play_repeat") {
      await loadState();
    }
    return data;
  } catch (error) {
    pianoCommandError = error.message;
    document.getElementById("pianoError").textContent = error.message;
    showBanner(error.message, "error");
    return null;
  }
}

function isScoreEditorModalVisible() {
  const scoreEditorElement = document.getElementById("scoreEditorModal");
  return Boolean(
    scoreEditorElement
    && scoreEditorElement.classList
    && scoreEditorElement.classList.contains("show")
  );
}

function isScoreStaffEditorVisible() {
  const scoreStaffEditorElement = document.getElementById("scoreStaffEditorModal");
  return Boolean(
    scoreStaffEditorElement
    && scoreStaffEditorElement.classList
    && scoreStaffEditorElement.classList.contains("show")
  );
}

function shouldHideSceneOverlays() {
  return Boolean(
    isScoreStaffEditorVisible()
    || (isScoreEditorModalVisible() && isScoreEditorPlaybackMode())
  );
}

function updateSceneOverlayCanvasVisibility() {
  const runtimeState = (typeof state === "undefined") ? null : state;
  const hideSceneOverlays = Boolean(
    (runtimeState && runtimeState.execution_mode)
    || shouldHideSceneOverlays()
  );
  if (
    typeof canvas === "undefined"
    || typeof ctx === "undefined"
    || !canvas
    || !ctx
  ) {
    return hideSceneOverlays;
  }
  if (hideSceneOverlays) {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (canvas && canvas.style) {
      canvas.style.display = "none";
      canvas.style.pointerEvents = "none";
    }
    if (canvas) {
      canvas.hidden = true;
    }
  } else {
    if (canvas && canvas.style) {
      canvas.style.display = "block";
      canvas.style.pointerEvents = "";
    }
    if (canvas) {
      canvas.hidden = false;
    }
  }
  return hideSceneOverlays;
}

function isScoreEditorPlaybackMode() {
  return scoreEditorPlaybackMode === "playback";
}

function scoreEditorEffectivePositionSeconds() {
  if (!scoreEditorPlaybackState) {
    return 0;
  }
  let position = Math.max(0, Number(scoreEditorPlaybackState.position) || 0);
  if (scoreEditorPlaybackState.playing) {
    const elapsed = Math.max(0, (Date.now() - scoreEditorPlaybackStateSyncAtMs) / 1000);
    const speed = Math.max(0.25, Number(scoreEditorPlaybackState.speed) || 1);
    position += elapsed * speed;
  }
  const duration = Math.max(0, Number(scoreEditorPlaybackState.duration) || 0);
  if (duration > 0) {
    return Math.max(0, Math.min(duration, position));
  }
  return position;
}

function refreshScoreEditorPlaybackUi() {
  const controls = document.getElementById("scoreEditorPlaybackControls");
  const modeButton = document.getElementById("scoreEditorModeToggle");
  const timeBadge = document.getElementById("scoreEditorPlaybackTime");
  const hint = document.getElementById("scoreEditorHint");
  if (controls) {
    controls.hidden = !isScoreEditorPlaybackMode();
  }
  if (modeButton) {
    modeButton.textContent = isScoreEditorPlaybackMode()
      ? "Modo: Reproducción"
      : "Modo: Edición";
    if (modeButton.classList) {
      modeButton.classList.toggle("btn-primary", !isScoreEditorPlaybackMode());
      modeButton.classList.toggle("btn-success", isScoreEditorPlaybackMode());
    }
  }
  if (hint) {
    hint.hidden = isScoreEditorPlaybackMode();
  }
  if (timeBadge) {
    const position = scoreEditorEffectivePositionSeconds();
    const duration = scoreEditorPlaybackState
      ? Math.max(0, Number(scoreEditorPlaybackState.duration) || 0)
      : 0;
    timeBadge.textContent = `${pianoTime(position)} / ${pianoTime(duration)}`;
  }
  if (
    typeof updateSceneOverlayCanvasVisibility === "function"
    && typeof canvas !== "undefined"
    && typeof ctx !== "undefined"
    && canvas
    && ctx
  ) {
    updateSceneOverlayCanvasVisibility();
  }
}

function markScoreEditorPlaybackDirty(markLocal = true) {
  scoreEditorPlaybackDirty = true;
  if (markLocal) {
    scoreEditorLocalDirty = true;
  }
}

function hasScoreEditorLocalUnsavedChanges() {
  if (!scoreEditing) {
    return false;
  }
  if (scoreEditorLocalDirty) {
    return true;
  }
  const scoreNameInput = document.getElementById("scoreName");
  const scoreTempoInput = document.getElementById("scoreTempo");
  const scoreNumeratorInput = document.getElementById("scoreNumerator");
  const scoreDenominatorInput = document.getElementById("scoreDenominator");
  const scoreUpperClefInput = document.getElementById("scoreUpperClef");
  const scoreLowerClefInput = document.getElementById("scoreLowerClef");
  if (!scoreNameInput || !scoreTempoInput || !scoreNumeratorInput || !scoreDenominatorInput) {
    return false;
  }
  const currentName = scoreNameInput.value.trim() || "Partitura";
  const currentTempo = Number(scoreTempoInput.value) || 120;
  const currentNumerator = Number(scoreNumeratorInput.value) || 4;
  const currentDenominator = Number(scoreDenominatorInput.value) || 4;
  if (currentName !== String(scoreEditing.name || "Partitura")) {
    return true;
  }
  if (currentTempo !== (Number(scoreEditing.tempo) || 120)) {
    return true;
  }
  const currentSignature = scoreEditing.time_signature || [4, 4];
  if (currentNumerator !== (Number(currentSignature[0]) || 4)) {
    return true;
  }
  if (currentDenominator !== (Number(currentSignature[1]) || 4)) {
    return true;
  }
  if (scoreUpperClefInput && normalizeClef(scoreUpperClefInput.value, "sol") !== normalizeClef(scoreEditing.upper_clef, "sol")) {
    return true;
  }
  if (scoreLowerClefInput && normalizeClef(scoreLowerClefInput.value, "fa") !== normalizeClef(scoreEditing.lower_clef, "fa")) {
    return true;
  }
  return false;
}

async function scoreEditorPlaybackApi(payload) {
  const execute = async () => {
    const response = await fetch("/api/score-editor/playback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload || {})
    });
    const data = await readJsonBody(response);
    if (!response.ok) {
      throw new Error(data.error || "No se pudo actualizar reproducción de partitura.");
    }
    scoreEditorPlaybackState = data;
    scoreEditorPlaybackStateSyncAtMs = Date.now();
    refreshScoreEditorPlaybackUi();
    return data;
  };
  const request = scoreEditorPlaybackPostQueue.then(execute, execute);
  scoreEditorPlaybackPostQueue = request.then(
    () => null,
    () => null
  );
  return request;
}

function scoreEditorCommandPayload(action, value, options = {}) {
  const payload = { action };
  if (options.includeMode === true) {
    payload.mode = options.mode === "playback" ? "playback" : "edit";
  }
  if (value !== undefined) {
    payload.value = value;
  }
  const forceScore = Boolean(options.forceScore);
  if (scoreEditing && (forceScore || scoreEditorPlaybackDirty)) {
    payload.score = scoreEditing;
  }
  return payload;
}

async function refreshScoreEditorPlaybackState() {
  if (!isScoreEditorModalVisible() || !isScoreEditorPlaybackMode()) {
    return false;
  }
  if (scoreEditorPlaybackPolling) {
    return false;
  }
  scoreEditorPlaybackPolling = true;
  try {
    const response = await fetch("/api/score-editor/playback?_=" + Date.now());
    const data = await readJsonBody(response);
    if (!response.ok) {
      throw new Error(data.error || "No se pudo consultar reproducción de partitura.");
    }
    scoreEditorPlaybackState = data;
    scoreEditorPlaybackStateSyncAtMs = Date.now();
    refreshScoreEditorPlaybackUi();
    return true;
  } catch (error) {
    const pianoError = document.getElementById("pianoError");
    if (pianoError) {
      pianoError.textContent = error.message;
    }
    return false;
  } finally {
    scoreEditorPlaybackPolling = false;
  }
}

async function setScoreEditorMode(mode, options = {}) {
  const nextMode = mode === "playback" ? "playback" : "edit";
  if (!scoreEditing) {
    return null;
  }
  if (nextMode === "playback") {
    await prepareScoreEditorPlaybackExecutionTransition();
  }
  try {
    const payload = scoreEditorCommandPayload(
      "sync",
      undefined,
      {
        forceScore: nextMode === "playback" || Boolean(options.forceScore),
        includeMode: true,
        mode: nextMode
      }
    );
    const data = await scoreEditorPlaybackApi(payload);
    scoreEditorPlaybackMode = data.mode === "playback" ? "playback" : "edit";
    scoreEditorPlaybackDirty = false;
    if (scoreEditorPlaybackMode === "playback") {
      await scoreEditorPlaybackCommand("set_visual", false);
      closeScoreStaffEditor();
      clearScoreStaffMappingPreview();
      if (scoreMainGuidePoint && Number.isFinite(scoreMainGuidePoint.positionSeconds)) {
        await scoreEditorPlaybackCommand("seek", scoreMainGuidePoint.positionSeconds);
      }
    } else {
      await scoreEditorPlaybackCommand("set_visual", false);
      await restoreScoreEditorExecutionStateIfNeeded();
    }
    refreshScoreEditorPlaybackUi();
    drawScoreCanvas();
    draw();
    return data;
  } catch (error) {
    if (nextMode === "playback") {
      try {
        await restoreScoreEditorExecutionStateIfNeeded();
      } catch {}
    }
    throw error;
  }
}

async function toggleScoreEditorMode() {
  try {
    const target = isScoreEditorPlaybackMode() ? "edit" : "playback";
    await setScoreEditorMode(target, { forceScore: true });
  } catch (error) {
    showBanner(error.message, "error");
  }
}

async function scoreEditorPlaybackCommand(action, value, options = {}) {
  if (!scoreEditing) {
    return null;
  }
  const normalizedAction = String(action || "").trim();
  if (!normalizedAction) {
    return null;
  }
  try {
    const payload = scoreEditorCommandPayload(
      normalizedAction,
      value,
      { forceScore: Boolean(options.forceScore) }
    );
    const data = await scoreEditorPlaybackApi(payload);
    scoreEditorPlaybackMode = data.mode === "playback" ? "playback" : "edit";
    if (payload.score) {
      scoreEditorPlaybackDirty = false;
    }
    refreshScoreEditorPlaybackUi();
    drawScoreCanvas();
    return data;
  } catch (error) {
    showBanner(error.message, "error");
    return null;
  }
}

function queueScoreEditorSeek(seconds) {
  const target = Number(seconds);
  if (!Number.isFinite(target)) {
    return;
  }
  scoreEditorPlaybackSeekPending = target;
  if (scoreEditorPlaybackSeekTimer === null) {
    scoreEditorPlaybackSeekTimer = setTimeout(sendScoreEditorSeek, 70);
  }
}

async function sendScoreEditorSeek() {
  scoreEditorPlaybackSeekTimer = null;
  if (scoreEditorPlaybackSeekInFlight || scoreEditorPlaybackSeekPending === null) {
    return;
  }
  const position = scoreEditorPlaybackSeekPending;
  scoreEditorPlaybackSeekPending = null;
  scoreEditorPlaybackSeekInFlight = true;
  try {
    await scoreEditorPlaybackCommand("seek", position);
  } finally {
    scoreEditorPlaybackSeekInFlight = false;
    if (scoreEditorPlaybackSeekPending !== null) {
      sendScoreEditorSeek();
    }
  }
}

function scoreStaffMappingPreviewKey(pitches) {
  const values = Array.isArray(pitches) ? pitches : [];
  return values.map((pitch) => String(pitch)).join(",");
}

function queueScoreStaffMappingPreview(pitches) {
  const normalized = Array.isArray(pitches)
    ? pitches
      .filter((pitch) => Number.isInteger(pitch) && pitch >= 0 && pitch <= 127)
      .sort((a, b) => a - b)
    : [];
  const nextKey = scoreStaffMappingPreviewKey(normalized);
  if (nextKey === scoreStaffMappingPreviewLastKey) {
    return;
  }
  scoreStaffMappingPreviewPending = normalized;
  if (scoreStaffMappingPreviewTimer === null) {
    scoreStaffMappingPreviewTimer = setTimeout(sendScoreStaffMappingPreview, 70);
  }
}

async function sendScoreStaffMappingPreview() {
  scoreStaffMappingPreviewTimer = null;
  if (scoreStaffMappingPreviewInFlight || scoreStaffMappingPreviewPending === null) {
    return;
  }
  const pitches = scoreStaffMappingPreviewPending;
  scoreStaffMappingPreviewPending = null;
  scoreStaffMappingPreviewInFlight = true;
  try {
    await apiWithProjectGuard("/api/piano/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        preview: true,
        settings: {},
        highlight_pitches: pitches
      })
    });
    scoreStaffMappingPreviewLastKey = scoreStaffMappingPreviewKey(pitches);
  } catch {
    // Error manejado por apiWithProjectGuard.
  } finally {
    scoreStaffMappingPreviewInFlight = false;
    if (scoreStaffMappingPreviewPending !== null) {
      sendScoreStaffMappingPreview();
    }
  }
}

function clearScoreStaffMappingPreview() {
  scoreStaffMappingPreviewPending = [];
  if (scoreStaffMappingPreviewTimer === null) {
    scoreStaffMappingPreviewTimer = setTimeout(sendScoreStaffMappingPreview, 0);
  }
}

async function adjustPianoTransportEntryZone(delta) {
  const step = Number(delta);
  if (!Number.isFinite(step)) {
    return;
  }
  const current = sanitizePianoEntryZoneEighths(pianoTransportEntryZoneEighths);
  const target = Math.max(1, Math.min(7, current + Math.round(step)));
  await setPianoTransportEntryZone(target);
}

async function resetPianoTransportEntryZone() {
  await setPianoTransportEntryZone(4);
}

async function setPianoTransportEntryZone(targetValue) {
  if (pianoTransportEntryZoneSaving) {
    return;
  }
  const current = sanitizePianoEntryZoneEighths(pianoTransportEntryZoneEighths);
  const target = sanitizePianoEntryZoneEighths(targetValue);
  if (target === current) {
    refreshPianoTransportEntryZoneLabel();
    return;
  }

  pianoTransportEntryZoneSaving = true;
  try {
    const data = await apiWithProjectGuard("/api/piano/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        settings: {
          keyboard_entry_zone_eighths: target
        }
      })
    });
    const savedValue = sanitizePianoEntryZoneEighths(
      data && data.settings ? data.settings.keyboard_entry_zone_eighths : target
    );
    pianoTransportEntryZoneEighths = savedValue;
    if (pianoSettingsData && pianoSettingsData.settings) {
      pianoSettingsData.settings.keyboard_entry_zone_eighths = savedValue;
    }
    const pianoEntryZoneField = document.getElementById("pianoEntryZone");
    if (pianoEntryZoneField) {
      pianoEntryZoneField.value = String(savedValue);
    }
    refreshPianoTransportEntryZoneLabel();
    await loadState();
    showBanner("Zona de ingreso guardada: " + savedValue + "/8.", "success");
  } catch {
    // Error manejado por apiWithProjectGuard.
    refreshPianoTransportEntryZoneLabel();
  } finally {
    pianoTransportEntryZoneSaving = false;
  }
}

async function adjustScoreSymbolSizeOffset(deltaPercent) {
  const delta = Number(deltaPercent);
  if (!Number.isFinite(delta)) {
    return;
  }
  const current = clampScoreSymbolSizeOffsetPercent(scoreSymbolSizeOffsetPercent);
  const target = clampScoreSymbolSizeOffsetPercent(current + delta);
  await setScoreSymbolSizeOffset(target);
}

async function resetScoreSymbolSizeOffset() {
  await setScoreSymbolSizeOffset(0);
}

async function pulseScoreSymbolSizeOffset() {
  if (scoreSymbolSizeSaving || scoreSymbolPulseRunning) {
    return;
  }
  scoreSymbolPulseRunning = true;
  try {
    const pulse = scoreSymbolSizePulseDeltaPercent();
    const base = clampScoreSymbolSizeOffsetPercentRaw(scoreSymbolSizeOffsetPercent);
    let first = clampScoreSymbolSizeOffsetPercentRaw(base - pulse);
    if (Math.abs(first - base) < 1e-9) {
      first = clampScoreSymbolSizeOffsetPercentRaw(base + pulse);
    }
    if (Math.abs(first - base) < 1e-9) {
      refreshScoreSymbolSizeLabels();
      return;
    }
    await setScoreSymbolSizeOffset(first, { allowSubstep: true });
    await setScoreSymbolSizeOffset(base, { allowSubstep: true });
  } finally {
    scoreSymbolPulseRunning = false;
  }
}

function isScoreAutoPulseEnabled() {
  const toggle = document.getElementById("scoreAutoPulseToggle");
  if (toggle) {
    scoreAutoPulseEnabled = Boolean(toggle.checked);
  }
  return Boolean(scoreAutoPulseEnabled);
}

function syncScoreAutoPulseToggleInput() {
  const toggle = document.getElementById("scoreAutoPulseToggle");
  if (!toggle) {
    return;
  }
  if (toggle.checked !== scoreAutoPulseEnabled) {
    toggle.checked = scoreAutoPulseEnabled;
  }
}

function startScoreAutoPulseTimer() {
  if (scoreAutoPulseIntervalId !== null) {
    return;
  }
  scoreAutoPulseIntervalId = setInterval(() => {
    runScoreAutoPulseTick().catch((error) => {
      const pianoError = document.getElementById("pianoError");
      if (pianoError && error && error.message) {
        pianoError.textContent = error.message;
      }
    });
  }, 250);
}

function stopScoreAutoPulseTimer() {
  if (scoreAutoPulseIntervalId === null) {
    return;
  }
  clearInterval(scoreAutoPulseIntervalId);
  scoreAutoPulseIntervalId = null;
}

function onScoreAutoPulseToggleChange(checked) {
  const nextEnabled = Boolean(checked);
  const changed = scoreAutoPulseEnabled !== nextEnabled;
  scoreAutoPulseEnabled = nextEnabled;
  syncScoreAutoPulseToggleInput();
  refreshScoreAutoPulseStatus();
  if (scoreAutoPulseEnabled) {
    startScoreAutoPulseTimer();
    if (changed) {
      runScoreAutoPulseTick().catch((error) => {
        const pianoError = document.getElementById("pianoError");
        if (pianoError && error && error.message) {
          pianoError.textContent = error.message;
        }
      });
    }
    return;
  }
  stopScoreAutoPulseTimer();
}

function refreshScoreAutoPulseStatus() {
  const badge = document.getElementById("scoreAutoPulseStatus");
  const enabled = isScoreAutoPulseEnabled();
  if (enabled) {
    startScoreAutoPulseTimer();
  } else {
    stopScoreAutoPulseTimer();
  }
  if (!badge) {
    return;
  }
  const active = enabled && shouldShowScoreExecutionViewer();
  badge.hidden = !enabled;
  badge.className = active
    ? "badge text-bg-success"
    : "badge text-bg-secondary";
  badge.textContent = active
    ? "Auto 🔄 activo"
    : "Auto 🔄 en espera";
}

async function runScoreAutoPulseTick() {
  refreshScoreAutoPulseStatus();
  if (!shouldShowScoreExecutionViewer()) {
    return false;
  }
  if (!isScoreAutoPulseEnabled()) {
    return false;
  }
  if (scoreAutoPulseTickRunning) {
    return false;
  }
  scoreAutoPulseTickRunning = true;
  try {
    const result = await pianoCommand(
      "metronome_enabled",
      currentPianoMetronomeEnabledValue(pianoState && pianoState.metronome_enabled)
    );
    return Boolean(result);
  } finally {
    scoreAutoPulseTickRunning = false;
  }
}

async function setScoreSymbolSizeOffset(targetPercent, options = {}) {
  if (scoreSymbolSizeSaving) {
    return;
  }
  const allowSubstep = options && options.allowSubstep === true;
  const normalize = allowSubstep
    ? clampScoreSymbolSizeOffsetPercentRaw
    : clampScoreSymbolSizeOffsetPercent;
  const current = normalize(scoreSymbolSizeOffsetPercent);
  const target = normalize(targetPercent);
  if (Math.abs(target - current) < 1e-9) {
    refreshScoreSymbolSizeLabels();
    return;
  }

  scoreSymbolSizeSaving = true;
  try {
    const data = await apiWithProjectGuard("/api/piano/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        settings: {
          score_symbol_size_offset_percent: target
        }
      })
    });
    const savedValue = normalize(
      data && data.settings
        ? data.settings.score_symbol_size_offset_percent
        : target
    );
    scoreSymbolSizeOffsetPercent = savedValue;
    if (pianoState) {
      pianoState.score_symbol_size_offset_percent = savedValue;
    }
    if (pianoSettingsData && pianoSettingsData.settings) {
      pianoSettingsData.settings.score_symbol_size_offset_percent = savedValue;
    }
    refreshScoreSymbolSizeLabels();
    if (scoreEditing) {
      drawScoreCanvas();
    }
    requestScoreExecutionViewerRender(true);
  } catch {
    refreshScoreSymbolSizeLabels();
    // Error manejado por apiWithProjectGuard.
  } finally {
    scoreSymbolSizeSaving = false;
  }
}

async function sendPianoSeek() {
  pianoSeekTimer = null;
  if (pianoSeekInFlight || pianoSeekPending === null) return;
  const position = pianoSeekPending;
  pianoSeekPending = null;
  pianoSeekInFlight = true;
  try {
    await pianoCommand("seek", position);
  } finally {
    pianoSeekInFlight = false;
    if (pianoSeekPending !== null) sendPianoSeek();
  }
}

const pianoSlider = document.getElementById("pianoPosition");
pianoSlider.addEventListener("pointerdown", () => { pianoSeeking = true; });
pianoSlider.addEventListener("input", () => {
  pianoSeekPending = Number(pianoSlider.value);
  if (pianoSeekTimer === null) pianoSeekTimer = setTimeout(sendPianoSeek, 60);
});
function endPianoSeek() {
  pianoSeeking = false;
  if (pianoSeekTimer !== null) clearTimeout(pianoSeekTimer);
  pianoSeekTimer = null;
  sendPianoSeek();
}
pianoSlider.addEventListener("change", endPianoSeek);
window.addEventListener("pointerup", () => {
  if (pianoSeeking) endPianoSeek();
});
window.addEventListener("pointercancel", endPianoSeek);
const scoreAutoPulseToggle = document.getElementById("scoreAutoPulseToggle");
if (scoreAutoPulseToggle) {
  scoreAutoPulseEnabled = false;
  scoreAutoPulseToggle.checked = false;
  scoreAutoPulseToggle.addEventListener("change", () => {
    onScoreAutoPulseToggleChange(scoreAutoPulseToggle.checked);
  });
}
syncScoreAutoPulseToggleInput();
refreshScoreAutoPulseStatus();
syncScoreNoteDurationLineToggleInputs();
setInterval(async () => {
  await refreshPianoTransportState(1200);
  await refreshScoreEditorPlaybackState();
}, 200);

setInterval(() => {
  refreshPianoTransportView();
  refreshScoreEditorPlaybackUi();
}, 120);

setInterval(() => {
  updateScoreExecutionViewer();
}, 220);

function scorePageCount(score) {
  const explicitPageCount = Math.max(
    1,
    Number(
      (score && (score.page_count ?? score.pages))
      || 1
    ) || 1
  );
  const events = (score && score.events) || [];
  let pages = explicitPageCount;
  for (const event of events) {
    pages = Math.max(pages, Number(event.page || 0) + 1);
  }
  return pages;
}

function scoreTypeMap() {
  const result = {};
  const list = (scoreCatalog && scoreCatalog.note_types) || [];
  list.forEach((item) => { result[item.key] = item; });
  return result;
}

function bindOpeningLoadingHideOnShown(modalElement) {
  if (!modalElement || modalElement._openingLoadingHideBound) {
    return;
  }
  modalElement._openingLoadingHideBound = true;
  modalElement.addEventListener("shown.bs.modal", () => {
    hideScoreCatalogLoadingModal();
  });
}

function startDeferredOpeningLoading(targetModalId, delayMs = 180) {
  let cancelled = false;
  let visible = false;
  const timer = setTimeout(() => {
    if (cancelled) {
      return;
    }
    const targetElement = document.getElementById(targetModalId);
    if (targetElement && targetElement.classList && targetElement.classList.contains("show")) {
      return;
    }
    visible = true;
    showScoreCatalogLoadingModal();
  }, Math.max(0, Number(delayMs) || 0));
  return () => {
    cancelled = true;
    clearTimeout(timer);
    if (visible) {
      hideScoreCatalogLoadingModal();
    }
  };
}

function ensureScoreCatalogLoadingModal() {
  const modalElement = document.getElementById("scoreCatalogLoadingModal");
  if (!modalElement) {
    return null;
  }
  if (!scoreCatalogLoadingModal) {
    scoreCatalogLoadingModal = new bootstrap.Modal(modalElement, {
      backdrop: "static",
      keyboard: false
    });
  }
  return scoreCatalogLoadingModal;
}

function showScoreCatalogLoadingModal() {
  const modal = ensureScoreCatalogLoadingModal();
  if (!modal) {
    return;
  }
  modal.show();
}

function hideScoreCatalogLoadingModal() {
  if (!scoreCatalogLoadingModal) {
    return;
  }
  scoreCatalogLoadingModal.hide();
}

async function loadScoreCatalog() {
  const response = await fetch("/api/scores");
  const data = await readJsonBody(response);
  if (!response.ok) throw new Error(data.error || "No se pudo cargar partituras.");
  scoreCatalog = data;
  scoreExecScore = getActiveScoreFromCatalog();
  updateScoreExecutionViewer();
  return data;
}

function renderScoreList() {
  const list = document.getElementById("scoreList");
  list.innerHTML = "";
  const scores = (scoreCatalog && scoreCatalog.scores) || [];
  scores.forEach((score) => {
    const option = new Option(
      score.name + " | " + score.tempo + " BPM | " + score.time_signature[0] + "/" + score.time_signature[1]
      + " | " + scorePageCount(score) + " hoja(s)",
      score.id
    );
    if (score.id === scoreCatalog.active_score_id) {
      option.text += " (activa)";
    }
    list.add(option);
  });
  if (scores.length > 0) {
    scoreSelectedId = scoreSelectedId && scores.some((score) => score.id === scoreSelectedId)
      ? scoreSelectedId
      : scores[0].id;
    list.value = scoreSelectedId;
  } else {
    scoreSelectedId = null;
  }
}

async function openScoreLibrary() {
  const finishOpeningLoading = startDeferredOpeningLoading("scoreLibraryModal");
  let canOpenModal = false;
  try {
    await loadScoreCatalog();
    const scoreLibraryElement = document.getElementById("scoreLibraryModal");
    if (!scoreLibraryModal) {
      scoreLibraryModal = new bootstrap.Modal(scoreLibraryElement);
      document.getElementById("scoreList").addEventListener("change", (event) => {
        scoreSelectedId = event.target.value || null;
      });
    }
    bindOpeningLoadingHideOnShown(scoreLibraryElement);
    renderScoreList();
    canOpenModal = true;
  } catch (error) {
    showBanner(error.message, "error");
  } finally {
    finishOpeningLoading();
  }
  if (canOpenModal) {
    scoreLibraryModal.show();
    hideScoreCatalogLoadingModal();
  }
}

async function createScore() {
  const name = prompt("Nombre de la partitura", "Partitura");
  if (name === null) return;
  const response = await fetch("/api/scores", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name })
  });
  const data = await readJsonBody(response);
  if (!response.ok) {
    showBanner(data.error || "No se pudo crear la partitura.", "error");
    return;
  }
  scoreSelectedId = data.id;
  await loadScoreCatalog();
  renderScoreList();
}

async function renameSelectedScore() {
  const selected = document.getElementById("scoreList").value;
  if (!selected) return;
  const scores = (scoreCatalog && scoreCatalog.scores) || [];
  const current = scores.find((score) => score.id === selected);
  const defaultName = (current && current.name) ? current.name : "Partitura";
  const requestedName = prompt("Nuevo nombre de la partitura:", defaultName);
  if (requestedName === null) return;
  const targetName = requestedName.trim() || defaultName;

  let payload = current ? JSON.parse(JSON.stringify(current)) : null;
  if (!payload) {
    const fetchResponse = await fetch("/api/scores/" + encodeURIComponent(selected));
    const fetched = await readJsonBody(fetchResponse);
    if (!fetchResponse.ok) {
      showBanner(fetched.error || "No se pudo cargar la partitura.", "error");
      return;
    }
    payload = fetched;
  }
  payload.name = targetName;

  const response = await fetch("/api/scores/" + encodeURIComponent(selected), {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  const data = await readJsonBody(response);
  if (!response.ok) {
    showBanner(data.error || "No se pudo renombrar la partitura.", "error");
    return;
  }

  if (scoreEditing && scoreEditing.id === selected) {
    scoreEditing.name = targetName;
    const scoreNameInput = document.getElementById("scoreName");
    if (scoreNameInput) {
      scoreNameInput.value = targetName;
    }
    scoreEditorLocalDirty = false;
  }
  await loadScoreCatalog();
  renderScoreList();
  await loadState();
}

async function useSelectedScore() {
  const selected = document.getElementById("scoreList").value;
  if (!selected) return;
  const response = await fetch("/api/scores/use", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: selected })
  });
  const data = await readJsonBody(response);
  if (!response.ok) {
    showBanner(data.error || "No se pudo activar la partitura.", "error");
    return;
  }
  syncPianoControls(data);
  await loadScoreCatalog();
  renderScoreList();
}

async function deleteSelectedScore() {
  const selected = document.getElementById("scoreList").value;
  if (!selected) return;
  if (!confirm("¿Eliminar la partitura seleccionada?")) return;
  const response = await fetch("/api/scores/" + encodeURIComponent(selected), { method: "DELETE" });
  const data = await readJsonBody(response);
  if (!response.ok) {
    showBanner(data.error || "No se pudo eliminar.", "error");
    return;
  }
  await loadScoreCatalog();
  renderScoreList();
  await loadState();
}

async function editSelectedScore() {
  const selected = document.getElementById("scoreList").value;
  if (!selected) return;
  await editScoreById(selected);
}

async function editScoreById(scoreId) {
  if (!scoreId) return;
  const finishOpeningLoading = startDeferredOpeningLoading("scoreEditorModal");
  let canOpenModal = false;
  try {
    const response = await fetch("/api/scores/" + encodeURIComponent(scoreId));
    const data = await readJsonBody(response);
    if (!response.ok) {
      showBanner(data.error || "No se pudo cargar la partitura.", "error");
      return;
    }
    scoreEditing = data;
    scoreEditorPlaybackMode = "edit";
    scoreEditorPlaybackState = null;
    scoreEditorPlaybackStateSyncAtMs = 0;
    scoreEditorPlaybackDirty = true;
    scoreEditorLocalDirty = false;
    resetScoreEditorExecutionRestoreState();
    scoreMainGuidePoint = null;
    scoreStaffMappingPreviewEnabled = false;
    scoreStaffMappingPreviewLastKey = "";
    fillScoreEditor();
    refreshScoreEditorPlaybackUi();
    ensureScoreStaffModal();
    const scoreEditorElement = document.getElementById("scoreEditorModal");
    if (!scoreEditorModal) {
      scoreEditorModal = new bootstrap.Modal(scoreEditorElement);
      scoreEditorElement.addEventListener("shown.bs.modal", () => {
        if (scoreEditing) {
          window.requestAnimationFrame(() => {
            drawScoreCanvas();
          });
          scoreEditorPlaybackCommand("sync", undefined, { forceScore: true }).catch(() => null);
        }
      });
      scoreEditorElement.addEventListener("hidden.bs.modal", () => {
        scoreGeometry = [];
        scoreEditButtons = [];
        scoreMainGuidePoint = null;
        renderScoreEditButtons([]);
        closeScoreStaffEditor();
        clearScoreStaffMappingPreview();
        scoreEditorPlaybackCommand("close").catch(() => null);
        if (scoreEditorPlaybackSeekTimer !== null) {
          clearTimeout(scoreEditorPlaybackSeekTimer);
        }
        scoreEditorPlaybackSeekTimer = null;
        scoreEditorPlaybackSeekPending = null;
        scoreEditorPlaybackSeekInFlight = false;
        scoreEditorPlaybackPostQueue = Promise.resolve();
        scoreEditorPlaybackMode = "edit";
        scoreEditorPlaybackState = null;
        scoreEditorPlaybackStateSyncAtMs = 0;
        scoreEditorPlaybackDirty = false;
        scoreEditorLocalDirty = false;
        refreshScoreEditorPlaybackUi();
        draw();
        restoreScoreEditorExecutionStateIfNeeded().catch((error) => {
          showBanner(error.message, "error");
        });
      });
    }
    bindOpeningLoadingHideOnShown(scoreEditorElement);
    canOpenModal = true;
  } catch (error) {
    showBanner(error.message || "No se pudo cargar la partitura.", "error");
  } finally {
    finishOpeningLoading();
  }
  if (canOpenModal) {
    scoreEditorModal.show();
    hideScoreCatalogLoadingModal();
  }
}

async function createScoreFromSelectedMidi() {
  const list = document.getElementById("scoreFromMidiList");
  const nameInput = document.getElementById("scoreFromMidiName");
  const selected = scoreFromMidiSelectedPath || (list ? list.value : "");
  if (!selected) {
    showBanner("Selecciona un archivo MIDI para convertir.", "warning");
    return;
  }
  const customName = nameInput ? nameInput.value.trim() : "";

  const response = await fetch("/api/scores/import-midi", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      path: selected,
      name: customName
    })
  });
  const data = await readJsonBody(response);
  if (!response.ok) {
    showBanner(data.error || "No se pudo crear la partitura desde MIDI.", "error");
    return;
  }

  if (scoreFromMidiModal) {
    scoreFromMidiModal.hide();
  }
  await loadState();
  await loadScoreCatalog();
  if (data.score && data.score.id) {
    scoreSelectedId = data.score.id;
  }
  renderScoreList();
  await editScoreById(scoreSelectedId);
}

function triggerScoreMusicXmlImport() {
  const input = document.getElementById("scoreMusicXmlUploadInput");
  if (!input) {
    showBanner("No se encontró el selector de archivos MusicXML.", "error");
    return;
  }
  input.click();
}

async function uploadScoreMusicXml() {
  const input = document.getElementById("scoreMusicXmlUploadInput");
  const file = input && input.files ? input.files[0] : null;
  if (!file) {
    return;
  }

  if (
    hasScoreEditorLocalUnsavedChanges()
    && !confirm("Hay cambios sin guardar en la partitura actual. ¿Deseas descartarlos e importar MusicXML?")
  ) {
    input.value = "";
    return;
  }

  const defaultName = (file.name || "partitura.musicxml").replace(/\.[^.]+$/, "");
  const requestedName = prompt("Nombre de la nueva partitura:", defaultName);
  if (requestedName === null) {
    input.value = "";
    return;
  }
  const targetName = requestedName.trim() || defaultName;

  const formData = new FormData();
  formData.append("file", file);
  formData.append("name", targetName);

  if (scoreMusicXmlImportRunning) {
    showBanner("Ya hay una importación MusicXML en curso.", "warning");
    input.value = "";
    return;
  }

  scoreMusicXmlImportRunning = true;
  openScoreMusicXmlImportModal();
  setScoreMusicXmlImportModalState({
    statusText: "Subiendo archivo MusicXML...",
    indeterminate: true,
    progressText: "Subiendo archivo MusicXML...",
    variant: "info",
    errorMessage: "",
    canCancel: true,
    canClose: false
  });

  try {
    const data = await uploadScoreMusicXmlWithProgress(formData);
    setScoreMusicXmlImportModalState({
      statusText: "Actualizando editor y catálogo...",
      indeterminate: true,
      progressText: "Actualizando editor y catálogo...",
      variant: "info",
      canCancel: false,
      canClose: false
    });

    await loadState();
    await loadScoreCatalog();
    if (data.score && data.score.id) {
      scoreSelectedId = data.score.id;
    }
    renderScoreList();
    await editScoreById(scoreSelectedId);

    setScoreMusicXmlImportModalState({
      statusText: "MusicXML importado correctamente.",
      percent: 100,
      progressText: "Importación completada.",
      variant: "success",
      canCancel: false,
      canClose: true
    });
    closeScoreMusicXmlImportModal();
    showBanner("MusicXML importado correctamente.", "success");
  } catch (error) {
    if (error && error.canceled) {
      setScoreMusicXmlImportModalState({
        statusText: "Importación MusicXML cancelada.",
        progressHidden: true,
        variant: "warning",
        errorMessage: "",
        canCancel: false,
        canClose: true
      });
      showBanner("Importación MusicXML cancelada.", "warning");
      return;
    }

    if (error && error.payload && error.payload.project_required) {
      if (error.payload.project_required) {
        openProjectsModal();
      }
    }
    const message = error && error.message
      ? error.message
      : "No se pudo importar el archivo MusicXML.";
    setScoreMusicXmlImportModalState({
      statusText: "Error durante la importación MusicXML.",
      progressHidden: true,
      variant: "danger",
      errorMessage: message,
      canCancel: false,
      canClose: true
    });
    showBanner(error.message || "No se pudo importar el archivo MusicXML.", "error");
  } finally {
    scoreMusicXmlImportXhr = null;
    scoreMusicXmlImportRunning = false;
    input.value = "";
  }
}

function fillScoreEditor() {
  document.getElementById("scoreName").value = scoreEditing.name || "Partitura";
  document.getElementById("scoreTempo").value = scoreEditing.tempo || 120;
  document.getElementById("scoreNumerator").value = (scoreEditing.time_signature && scoreEditing.time_signature[0]) || 4;
  document.getElementById("scoreDenominator").value = (scoreEditing.time_signature && scoreEditing.time_signature[1]) || 4;
  const upperClefSelect = document.getElementById("scoreUpperClef");
  const lowerClefSelect = document.getElementById("scoreLowerClef");
  if (upperClefSelect && lowerClefSelect) {
    const clefOptions = (scoreCatalog && scoreCatalog.clef_options && scoreCatalog.clef_options.length > 0)
      ? scoreCatalog.clef_options
      : Object.keys(CLEF_ICON_MAP);
    upperClefSelect.innerHTML = "";
    lowerClefSelect.innerHTML = "";
    clefOptions.forEach((value) => {
      const info = CLEF_ICON_MAP[value] || CLEF_ICON_MAP.sol;
      upperClefSelect.add(new Option(info.label, value));
      lowerClefSelect.add(new Option(info.label, value));
    });
    upperClefSelect.value = normalizeClef(scoreEditing.upper_clef, "sol");
    lowerClefSelect.value = normalizeClef(scoreEditing.lower_clef, "fa");
  }
  const pageInput = document.getElementById("scorePage");
  if (pageInput) {
    const pages = scorePageCount(scoreEditing);
    pageInput.min = 1;
    pageInput.max = pages;
    const current = Math.max(1, Math.min(pages, Number(pageInput.value) || 1));
    pageInput.value = String(current);
  }
  syncScoreStaffNoteTypeOptions();
  syncScoreStaffAccidentalOptions();
  drawScoreCanvas();
  refreshScoreEditorPlaybackUi();
}

function applyScoreHeader() {
  if (!scoreEditing) return;
  scoreEditing.name = document.getElementById("scoreName").value.trim() || "Partitura";
  scoreEditing.tempo = Number(document.getElementById("scoreTempo").value) || 120;
  scoreEditing.time_signature = [
    Number(document.getElementById("scoreNumerator").value) || 4,
    Number(document.getElementById("scoreDenominator").value) || 4
  ];
  scoreEditing.upper_clef = normalizeClef(document.getElementById("scoreUpperClef").value, "sol");
  scoreEditing.lower_clef = normalizeClef(document.getElementById("scoreLowerClef").value, "fa");
  markScoreEditorPlaybackDirty();
  drawScoreCanvas();
  if (scoreStaffEditing) {
    drawScoreStaffEditorCanvas();
  }
  if (isScoreEditorPlaybackMode() || scoreStaffEditing) {
    scoreEditorPlaybackCommand("sync", undefined, { forceScore: true }).catch(() => null);
  }
}

function addScoreEditorPage() {
  if (!scoreEditing) {
    return;
  }
  const nextCount = scorePageCount(scoreEditing) + 1;
  scoreEditing.page_count = nextCount;
  const pageInput = document.getElementById("scorePage");
  if (pageInput) {
    pageInput.value = String(nextCount);
  }
  markScoreEditorPlaybackDirty();
  drawScoreCanvas();
  if (isScoreEditorPlaybackMode() || scoreStaffEditing) {
    scoreEditorPlaybackCommand("sync", undefined, { forceScore: true }).catch(() => null);
  }
  showBanner("Se agregó una nueva hoja.", "success");
}

function normalizeClef(value, fallback = "sol") {
  const clef = String(value || "").trim().toLowerCase();
  return CLEF_ICON_MAP[clef] ? clef : fallback;
}

function clefInfo(value, fallback = "sol") {
  return CLEF_ICON_MAP[normalizeClef(value, fallback)] || CLEF_ICON_MAP[fallback];
}

function scoreSymbolKeyForClef(clefValue) {
  const normalized = normalizeClef(clefValue, "sol");
  return "clef_" + normalized;
}

function scoreSymbolKeyForNoteType(noteType, isRest) {
  const normalized = String(noteType || "quarter").toLowerCase();
  if (isRest) {
    return "rest_" + normalized.replace(/_rest$/, "");
  }
  return "note_" + normalized;
}

function scoreSymbolKeyForAccidental(accidental) {
  const normalized = String(accidental || "").trim().toLowerCase();
  if (normalized === "flat") {
    return "accidental_flat";
  }
  if (normalized === "sharp") {
    return "accidental_sharp";
  }
  return "";
}

function ensureScoreSymbolsLoaded() {
  if (scoreSymbolsStarted || typeof Image === "undefined") {
    return;
  }
  scoreSymbolsStarted = true;
  Object.entries(SCORE_SYMBOL_FILES).forEach(([key, filename]) => {
    const image = new Image();
    scoreSymbolCache[key] = { state: "loading", image };
    image.onload = () => {
      scoreSymbolCache[key].state = "ready";
      scoreSymbolsReadyCount += 1;
      if (scoreEditing) {
        drawScoreCanvas();
      }
      requestScoreExecutionViewerRender(true);
    };
    image.onerror = () => {
      scoreSymbolCache[key].state = "missing";
    };
    image.src = "/static/assets/score-symbols/" + filename;
  });
}

function drawScoreSymbol(context, symbolKey, centerX, centerY, targetHeight, fallbackDraw, options = {}) {
  ensureScoreSymbolsLoaded();
  const cached = scoreSymbolCache[symbolKey];
  const tintColor = safeColor(options.tintColor, "");
  const flipVertical = options.flipVertical === true;
  const anchorXRatio = Math.max(0, Math.min(1, Number(options.anchorXRatio ?? 0.5)));
  const anchorYRatio = Math.max(0, Math.min(1, Number(options.anchorYRatio ?? 0.5)));
  if (
    cached
    && cached.state === "ready"
    && cached.image
    && cached.image.naturalWidth > 0
    && cached.image.naturalHeight > 0
  ) {
    const scale = Math.max(0.1, targetHeight / cached.image.naturalHeight);
    const drawWidth = cached.image.naturalWidth * scale;
    const drawHeight = cached.image.naturalHeight * scale;
    const drawImageCentered = (imageSource) => {
      context.save();
      context.translate(centerX, centerY);
      if (flipVertical) {
        context.scale(1, -1);
      }
      context.drawImage(
        imageSource,
        -drawWidth * anchorXRatio,
        -drawHeight * anchorYRatio,
        drawWidth,
        drawHeight
      );
      context.restore();
    };
    if (tintColor) {
      const tintCanvas = document.createElement("canvas");
      tintCanvas.width = Math.max(1, Math.round(drawWidth));
      tintCanvas.height = Math.max(1, Math.round(drawHeight));
      const tintContext = tintCanvas.getContext("2d");
      if (tintContext) {
        tintContext.drawImage(cached.image, 0, 0, tintCanvas.width, tintCanvas.height);
        tintContext.globalCompositeOperation = "source-in";
        tintContext.fillStyle = tintColor;
        tintContext.fillRect(0, 0, tintCanvas.width, tintCanvas.height);
        drawImageCentered(tintCanvas);
      } else {
        drawImageCentered(cached.image);
      }
    } else {
      drawImageCentered(cached.image);
    }
    return true;
  }
  fallbackDraw();
  return false;
}

function getScoreHighlightColors() {
  const palette = (pianoState && pianoState.score_highlight_colors) || {};
  return {
    left_upcoming_color: safeColor(
      palette.left_upcoming_color,
      SCORE_HIGHLIGHT_COLOR_DEFAULTS.left_upcoming_color
    ),
    left_active_color: safeColor(
      palette.left_active_color,
      SCORE_HIGHLIGHT_COLOR_DEFAULTS.left_active_color
    ),
    right_upcoming_color: safeColor(
      palette.right_upcoming_color,
      SCORE_HIGHLIGHT_COLOR_DEFAULTS.right_upcoming_color
    ),
    right_active_color: safeColor(
      palette.right_active_color,
      SCORE_HIGHLIGHT_COLOR_DEFAULTS.right_active_color
    )
  };
}

function scoreCurrentBeat(score) {
  if (!score || !pianoState || pianoState.source_mode !== "score") {
    return null;
  }
  if (score.id && pianoState.active_score_id && score.id !== pianoState.active_score_id) {
    return null;
  }
  const tempo = Math.max(20, Number(score.tempo) || 120);
  return effectivePianoPositionSeconds() * (tempo / 60);
}

function scoreMeasuresPerSystem() {
  const defaults = (scoreCatalog && scoreCatalog.defaults) || {};
  return Math.max(1, Number(defaults.measures_per_system) || 4);
}

function scoreStorageSystemsPerPage(score) {
  const defaults = (scoreCatalog && scoreCatalog.defaults) || {};
  const fallback = Math.max(1, Number(defaults.systems_per_page) || 5);
  return Math.max(1, Number((score && score.systems_per_page) || fallback) || fallback);
}

function scoreBeatsPerSystem(score) {
  return beatsPerMeasureFromSignature(score && score.time_signature) * scoreMeasuresPerSystem();
}

function scoreStorageBeatsPerPage(score) {
  return scoreBeatsPerSystem(score) * scoreStorageSystemsPerPage(score);
}

function scoreEventAbsoluteStartBeat(event, beatsPerPage) {
  const start = Math.max(0, Number(event && event.start_beat) || 0);
  const span = Math.max(0.001, Number(beatsPerPage) || 0);
  const page = Math.max(0, Number(event && event.page) || 0);
  return page * span + start;
}

function scoreEventSystemIndex(score, event) {
  const beatsPerSystem = Math.max(0.001, scoreBeatsPerSystem(score));
  const startBeat = scoreEventAbsoluteStartBeat(event, scoreStorageBeatsPerPage(score));
  return Math.max(0, Math.floor(startBeat / beatsPerSystem));
}

function drawScoreStaffLineAccidentalSymbol(context, options = {}) {
  const accidental = normalizeScoreAccidental(options.accidental, "");
  const symbolKey = scoreSymbolKeyForAccidental(accidental);
  if (!symbolKey) {
    return false;
  }
  const x = Number(options.x);
  const y = Number(options.y);
  const spacing = Math.max(6, Number(options.spacing) || 16);
  const symbolScale = Math.max(0.5, Number(options.symbolScale) || 1);
  const tintColor = safeColor(options.tintColor, "#153f63");
  if (!Number.isFinite(x) || !Number.isFinite(y)) {
    return false;
  }
  const fallbackSymbol = accidental === "flat" ? "♭" : "♯";
  const targetHeight = Math.max(14, spacing * 2.45 * symbolScale);
  return drawScoreSymbol(
    context,
    symbolKey,
    x,
    y,
    targetHeight,
    () => {
      context.save();
      context.fillStyle = tintColor;
      context.font = `${Math.max(14, spacing * 1.6 * symbolScale)}px "Georgia", "Times New Roman", serif`;
      context.textAlign = "center";
      context.textBaseline = "middle";
      context.fillText(fallbackSymbol, x, y);
      context.restore();
    },
    {
      tintColor,
      anchorXRatio: accidental === "flat" ? 0.62 : 0.5,
      anchorYRatio: accidental === "flat" ? 0.56 : 0.5
    }
  );
}

function scoreStaffLineAccidentalStaggerOffset(step, spacing, symbolScale = 1) {
  const safeStep = Math.trunc(Number(step) || 0);
  const safeScale = Math.max(0.5, Number(symbolScale) || 1);
  const symbolWidth = Math.max(8, Number(spacing) * 0.95 * safeScale);
  const shift = symbolWidth * 1.5;
  const isOdd = Math.abs(safeStep) % 2 === 1;
  return isOdd ? shift : -shift;
}

function scoreStaffLineAccidentalXByStep(rules, baseX, spacing, symbolScale = 1) {
  const source = Array.isArray(rules) ? rules.slice() : [];
  const map = new Map();
  source.forEach((rule) => {
    const step = Math.trunc(Number(rule && rule.step) || 0);
    map.set(
      step,
      Number(baseX) + scoreStaffLineAccidentalStaggerOffset(step, spacing, symbolScale)
    );
  });
  return map;
}

function scoreResolveAccidentalCollisionX(options = {}) {
  const noteX = Number(options.noteX);
  const noteY = Number(options.noteY);
  const rowX = Number(options.rowX);
  const rowY = Number(options.rowY);
  const noteHeadX = Number(options.noteHeadX);
  const spacing = Math.max(1, Number(options.spacing) || 1);
  const symbolScale = Math.max(0.5, Number(options.symbolScale) || 1);
  if (
    !Number.isFinite(noteX)
    || !Number.isFinite(noteY)
    || !Number.isFinite(rowX)
    || !Number.isFinite(rowY)
    || !Number.isFinite(noteHeadX)
  ) {
    return {
      noteX,
      moved: false
    };
  }
  const verticalTolerance = Math.max(2, spacing * 0.44 * symbolScale);
  if (Math.abs(noteY - rowY) > verticalTolerance) {
    return {
      noteX,
      moved: false
    };
  }
  const minimumGap = Math.max(2.5, spacing * 0.42 * symbolScale);
  const currentGap = noteX - rowX;
  if (currentGap >= minimumGap) {
    return {
      noteX,
      moved: false
    };
  }
  const headClearance = Math.max(1.8, spacing * 0.22 * symbolScale);
  const maxNoteX = noteHeadX - headClearance;
  const availableShift = Math.max(0, maxNoteX - noteX);
  const requiredShift = minimumGap - currentGap;
  const appliedShift = Math.min(requiredShift, availableShift);
  return {
    noteX: noteX + appliedShift,
    moved: appliedShift > 0
  };
}

function scoreStoredPositionFromAbsoluteBeat(score, absoluteBeat) {
  const beatsPerPage = Math.max(0.001, scoreStorageBeatsPerPage(score));
  const safeBeat = Math.max(0, Number(absoluteBeat) || 0);
  const page = Math.max(0, Math.floor(safeBeat / beatsPerPage));
  const startBeat = safeBeat - page * beatsPerPage;
  return {
    page,
    startBeat: Number(startBeat.toFixed(4))
  };
}

function scoreEventStaff(event) {
  return event && event.staff === "bass" ? "bass" : "treble";
}

function buildScoreHighlightMap(score, typeMap, currentBeat) {
  if (!Number.isFinite(currentBeat)) {
    return null;
  }
  const beatsPerPage = scoreStorageBeatsPerPage(score);
  const nextStartByStaff = { treble: null, bass: null };
  (score.events || []).forEach((event) => {
    const noteType = typeMap[event.note_type] || { is_rest: false };
    if (noteType.is_rest) {
      return;
    }
    const startBeat = scoreEventAbsoluteStartBeat(event, beatsPerPage);
    if (!Number.isFinite(startBeat) || startBeat <= currentBeat) {
      return;
    }
    const staff = scoreEventStaff(event);
    if (nextStartByStaff[staff] === null || startBeat < nextStartByStaff[staff]) {
      nextStartByStaff[staff] = startBeat;
    }
  });
  return {
    currentBeat,
    nextStartByStaff,
    beatsPerPage
  };
}

function scoreEventHighlightColor(event, noteType, highlightMap, palette) {
  if (!highlightMap || (noteType && noteType.is_rest)) {
    return "";
  }
  const staff = scoreEventStaff(event);
  const hand = staff === "bass" ? "left" : "right";
  const startBeat = scoreEventAbsoluteStartBeat(event, highlightMap.beatsPerPage);
  if (!Number.isFinite(startBeat)) {
    return "";
  }
  const duration = Math.max(0.0001, Number(event.duration_beats || 0));
  const endBeat = startBeat + duration;
  if (highlightMap.currentBeat >= startBeat && highlightMap.currentBeat < endBeat) {
    return hand === "left" ? palette.left_active_color : palette.right_active_color;
  }
  const nextStart = highlightMap.nextStartByStaff[staff];
  if (nextStart !== null && Math.abs(startBeat - nextStart) < 0.0001) {
    return hand === "left" ? palette.left_upcoming_color : palette.right_upcoming_color;
  }
  return "";
}

function scoreEventDurationBeats(event, noteType) {
  const fallbackBeats = noteType && Number.isFinite(noteType.beats)
    ? Number(noteType.beats)
    : 1;
  return Math.max(0.0001, Number(event.duration_beats || fallbackBeats));
}

function scoreEventActiveAtBeat(event, noteType, currentBeat, beatsPerPage) {
  if (!Number.isFinite(currentBeat)) {
    return false;
  }
  const startBeat = scoreEventAbsoluteStartBeat(event, beatsPerPage);
  if (!Number.isFinite(startBeat)) {
    return false;
  }
  const endBeat = startBeat + scoreEventDurationBeats(event, noteType);
  return currentBeat >= startBeat && currentBeat < endBeat;
}

function scoreDurationLineColorForStaff(staff, colors) {
  if (staff === "bass") {
    return safeColor(
      colors && colors.left_active_color,
      SCORE_HIGHLIGHT_COLOR_DEFAULTS.left_active_color
    );
  }
  return safeColor(
    colors && colors.right_active_color,
    SCORE_HIGHLIGHT_COLOR_DEFAULTS.right_active_color
  );
}

function scoreExecutionHighlightSignature(score, currentBeat, typeMap, pageSystems = null) {
  if (!score || !Number.isFinite(currentBeat)) {
    return "idle";
  }
  const beatsPerPage = scoreStorageBeatsPerPage(score);
  const beatsInSystem = Math.max(0.001, scoreBeatsPerSystem(score));
  const selectedSystems = Array.isArray(pageSystems)
    ? new Set(pageSystems.map((item) => Number(item.systemGlobalIndex)).filter((value) => Number.isFinite(value) && value >= 0))
    : null;
  const activeByStaff = { treble: "", bass: "" };
  const nextByStaff = { treble: "", bass: "" };
  const nextStartByStaff = { treble: Infinity, bass: Infinity };
  const events = score.events || [];
  const map = typeMap || scoreTypeMap();

  events.forEach((event) => {
    const noteType = map[event.note_type] || { is_rest: false, beats: 1 };
    if (noteType.is_rest) {
      return;
    }
    const startBeat = scoreEventAbsoluteStartBeat(event, beatsPerPage);
    if (!Number.isFinite(startBeat)) {
      return;
    }
    if (selectedSystems && selectedSystems.size > 0) {
      const systemIndex = Math.floor(startBeat / beatsInSystem);
      if (!selectedSystems.has(systemIndex)) {
        return;
      }
    }
    const duration = Math.max(0.0001, Number(event.duration_beats || noteType.beats || 1));
    const endBeat = startBeat + duration;
    const staff = scoreEventStaff(event);
    const token = event.id || `${staff}@${startBeat.toFixed(4)}`;
    if (currentBeat >= startBeat && currentBeat < endBeat) {
      activeByStaff[staff] = token;
    }
    if (startBeat > currentBeat && startBeat < nextStartByStaff[staff]) {
      nextStartByStaff[staff] = startBeat;
      nextByStaff[staff] = token;
    }
  });

  return [
    activeByStaff.treble,
    activeByStaff.bass,
    nextByStaff.treble,
    nextByStaff.bass
  ].join("|");
}

function beatsPerMeasureFromSignature(signature) {
  const numerator = Math.max(1, Number(signature && signature[0]) || 4);
  const denominator = [1, 2, 4, 8, 16, 32, 64].includes(Number(signature && signature[1]))
    ? Number(signature[1])
    : 4;
  return numerator * (4 / denominator);
}

function computeScoreLayoutMeta(score, width, height, systems, measuresPerSystem, topMargin = 34, bottomMargin = 12) {
  const ts = (score && score.time_signature) || [4, 4];
  const beatsPerMeasure = beatsPerMeasureFromSignature(ts);
  const beatsInSystem = beatsPerMeasure * measuresPerSystem;
  const block = (height - topMargin - bottomMargin) / systems;
  const upperClef = normalizeClef(score && score.upper_clef, "sol");
  const lowerClef = normalizeClef(score && score.lower_clef, "fa");
  const upperInfo = clefInfo(upperClef, "sol");
  const lowerInfo = clefInfo(lowerClef, "fa");

  return {
    ts,
    beatsPerMeasure,
    beatsInSystem,
    block,
    topMargin,
    lowerBoundary: height - bottomMargin,
    upperClef,
    lowerClef,
    upperInfo,
    lowerInfo
  };
}

function drawClefBadge(context, x, y, clefValue, symbolScale = 1) {
  const info = clefInfo(clefValue, "sol");
  const scale = Math.max(0.5, Math.min(1.5, Number(symbolScale) || 1));
  const boxWidth = 34 * scale;
  const boxHeight = 36 * scale;
  drawScoreSymbol(
    context,
    scoreSymbolKeyForClef(clefValue),
    x + boxWidth * 0.5,
    y + boxHeight * 0.5,
    34 * scale,
    () => {
      context.save();
      context.fillStyle = "#153f63";
      context.strokeStyle = "#0e2d46";
      context.lineWidth = 1;
      context.fillRect(x, y, boxWidth, boxHeight);
      context.strokeRect(x, y, boxWidth, boxHeight);
      context.fillStyle = "#ffffff";
      context.font = "bold " + String(Math.max(8, Math.round(16 * scale))) + "px Segoe UI Symbol, Noto Music, serif";
      context.fillText(info.symbol, x + 7 * scale, y + 18 * scale);
      context.font = "bold " + String(Math.max(6, Math.round(9 * scale))) + "px Segoe UI";
      context.fillText(info.label, x + 5 * scale, y + 30 * scale);
      context.restore();
    }
  );
}

function drawClefOnStaff(context, x, y, clefValue, symbolScale = 1) {
  const info = clefInfo(clefValue, "sol");
  const scale = Math.max(0.5, Math.min(1.5, Number(symbolScale) || 1));
  const targetHeight = Math.max(24, 48 * scale);
  drawScoreSymbol(
    context,
    scoreSymbolKeyForClef(clefValue),
    x,
    y,
    targetHeight,
    () => {
      context.save();
      context.fillStyle = "#153f63";
      context.font = "bold " + String(Math.max(14, Math.round(30 * scale))) + "px Segoe UI Symbol, Noto Music, serif";
      context.fillText(info.symbol, x - 10 * scale, y + 10 * scale);
      context.restore();
    }
  );
}

function drawScoreStaffGroupMarker(context, geometry, options = {}) {
  if (!context || !geometry) {
    return;
  }
  const scale = Math.max(0.5, Math.min(1.5, Number(options.symbolScale) || 1));
  const spacing = Math.max(1, Number(geometry.spacing) || 8);
  const groupTop = Number(geometry.trebleTop) || 0;
  const groupBottom = Number(geometry.bassBottom) || 0;
  const groupCenterY = (groupTop + groupBottom) * 0.5;
  const groupHeight = Math.max(24, groupBottom - groupTop);
  const bracketHeight = Math.max(30, groupHeight + spacing * 0.5);
  const bracketCenterX = Number(geometry.staffLineLeft) - Math.max(12, spacing * 1.5 * scale);
  const labelOffsetX = Math.max(12, spacing * 2.0 * scale);
  const label = String(Math.max(1, Math.trunc(Number(geometry.systemGlobalIndex) || 0) + 1));

  drawScoreSymbol(
    context,
    "staff_bracket",
    bracketCenterX,
    groupCenterY,
    bracketHeight,
    () => {
      const hookLength = Math.max(5, spacing * 0.7 * scale);
      const hookInset = Math.max(1.5, spacing * 0.2 * scale);
      const halfHeight = bracketHeight * 0.5;
      const topY = groupCenterY - halfHeight;
      const bottomY = groupCenterY + halfHeight;
      context.save();
      context.strokeStyle = "#2f2f2f";
      context.lineWidth = Math.max(1.8, spacing * 0.32 * scale);
      context.lineCap = "round";
      context.lineJoin = "round";
      context.beginPath();
      context.moveTo(bracketCenterX, topY + hookInset);
      context.lineTo(bracketCenterX, bottomY - hookInset);
      context.stroke();
      context.beginPath();
      context.moveTo(bracketCenterX, topY + hookInset);
      context.lineTo(bracketCenterX - hookLength, topY + hookInset);
      context.stroke();
      context.beginPath();
      context.moveTo(bracketCenterX, bottomY - hookInset);
      context.lineTo(bracketCenterX - hookLength, bottomY - hookInset);
      context.stroke();
      context.restore();
    },
    {
      tintColor: "#2f2f2f",
      anchorXRatio: 0.58,
      anchorYRatio: 0.5
    }
  );

  context.save();
  context.fillStyle = "#2f2f2f";
  context.font = "700 " + String(Math.max(12, Math.round(spacing * 1.35 * scale))) + "px Segoe UI";
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.fillText(label, bracketCenterX - labelOffsetX, groupCenterY);
  context.restore();
}

function scoreSnapStepBeatsForEditor(score, noteTypeKey, typeMap) {
  const noteInfo = (typeMap && typeMap[noteTypeKey]) || {};
  const noteStep = Math.max(0.0625, Number(noteInfo.beats) || 1);
  const tempo = Math.max(20, Number(score && score.tempo) || 120);
  const tempoStep = tempo >= 140 ? 0.125 : 0.25;
  return Math.max(0.0625, Math.min(noteStep, tempoStep));
}

function drawScoreClickZones(context, geometryList, options = {}) {
  if (!Array.isArray(geometryList) || geometryList.length === 0) {
    return;
  }
  const beatsInSystem = Math.max(
    0.0625,
    Number(options.beatsInSystem || (geometryList[0] && geometryList[0].beatsInSystem) || 4)
  );
  const snapStep = Math.max(0.0625, Number(options.snapStep) || 0.25);
  context.save();
  geometryList.forEach((geometry) => {
    context.fillStyle = "rgba(36, 82, 130, " + SCORE_CLICK_ZONE_FILL_ALPHA + ")";
    context.fillRect(
      geometry.xLeft,
      geometry.top + 2,
      Math.max(2, geometry.xRight - geometry.xLeft),
      Math.max(2, geometry.bottom - geometry.top - 4)
    );

    context.strokeStyle = "rgba(25, 82, 130, " + SCORE_CLICK_ZONE_TIME_LINE_ALPHA + ")";
    context.lineWidth = 1;
    for (let beat = 0; beat <= beatsInSystem + 1e-9; beat += snapStep) {
      const ratio = beat / beatsInSystem;
      const x = geometry.xLeft + ratio * (geometry.xRight - geometry.xLeft);
      context.beginPath();
      context.moveTo(x, geometry.top + 2);
      context.lineTo(x, geometry.bottom - 2);
      context.stroke();
    }

    context.strokeStyle = "rgba(50, 100, 150, " + SCORE_CLICK_ZONE_PITCH_LINE_ALPHA + ")";
    for (let lane = -8; lane <= 16; lane += 1) {
      const yTreble = geometry.trebleBottom - lane * (geometry.spacing / 2);
      const yBass = geometry.bassBottom - lane * (geometry.spacing / 2);
      if (yTreble >= geometry.top && yTreble <= geometry.bottom) {
        context.beginPath();
        context.moveTo(geometry.xLeft, yTreble);
        context.lineTo(geometry.xRight, yTreble);
        context.stroke();
      }
      if (yBass >= geometry.top && yBass <= geometry.bottom) {
        context.beginPath();
        context.moveTo(geometry.xLeft, yBass);
        context.lineTo(geometry.xRight, yBass);
        context.stroke();
      }
    }
  });
  context.restore();
}

function drawLedgerLines(context, x, geometry, stepFromBottom, staff, symbolScale = 1) {
  const scale = Math.max(0.5, Math.min(1.5, Number(symbolScale) || 1));
  const lineHalf = Math.max(8, geometry.spacing * 1.1 * scale);
  const bottom = staff === "bass" ? geometry.bassBottom : geometry.trebleBottom;
  const minimumStaffStep = 0;
  const maximumStaffStep = 8;
  const lineSteps = [];
  if (stepFromBottom < minimumStaffStep) {
    for (let step = -2; step >= stepFromBottom; step -= 2) {
      lineSteps.push(step);
    }
  } else if (stepFromBottom > maximumStaffStep) {
    for (let step = 10; step <= stepFromBottom; step += 2) {
      lineSteps.push(step);
    }
  }
  if (lineSteps.length === 0) {
    return;
  }
  context.save();
  context.strokeStyle = "#3e3e3e";
  context.lineWidth = Math.max(1, Math.min(2.2, scale));
  lineSteps.forEach((step) => {
    const y = bottom - step * (geometry.spacing / 2);
    context.beginPath();
    context.moveTo(x - lineHalf, y);
    context.lineTo(x + lineHalf, y);
    context.stroke();
  });
  context.restore();
}

function scoreNaturalPitch(basePitch, steps) {
  const naturals = [];
  for (let pitch = 0; pitch < 128; pitch += 1) {
    if ([0, 2, 4, 5, 7, 9, 11].includes(pitch % 12)) naturals.push(pitch);
  }
  const base = Math.max(0, naturals.indexOf(basePitch));
  return naturals[Math.max(0, Math.min(naturals.length - 1, base + steps))];
}

function scorePitchClass(pitch) {
  const numeric = Number(pitch);
  if (!Number.isFinite(numeric)) {
    return null;
  }
  return ((Math.trunc(numeric) % 12) + 12) % 12;
}

function scoreIsBlackPitch(pitch) {
  const pitchClass = scorePitchClass(pitch);
  return pitchClass !== null && [1, 3, 6, 8, 10].includes(pitchClass);
}

function scoreDefaultAccidentalForPitch(pitch) {
  return scoreIsBlackPitch(pitch) ? "flat" : "natural";
}

function normalizeScoreAccidental(value, fallback = "natural") {
  const normalized = String(value || "").trim().toLowerCase();
  if (normalized === "flat" || normalized === "sharp" || normalized === "natural") {
    return normalized;
  }
  return fallback === "flat" || fallback === "sharp" ? fallback : "natural";
}

function scoreAccidentalFromEvent(event) {
  const pitch = Number(event && event.pitch);
  const fallback = scoreDefaultAccidentalForPitch(pitch);
  return normalizeScoreAccidental(event && event.accidental, fallback);
}

function scoreNaturalPitchForAccidentalPitch(pitch, accidental) {
  const numeric = Number(pitch);
  if (!Number.isFinite(numeric)) {
    return null;
  }
  const rounded = Math.trunc(numeric);
  const normalized = normalizeScoreAccidental(accidental, scoreDefaultAccidentalForPitch(rounded));
  if (normalized === "flat") {
    return rounded + 1;
  }
  if (normalized === "sharp") {
    return rounded - 1;
  }
  return rounded;
}

function scorePitchFromNaturalAndAccidental(naturalPitch, accidental) {
  const natural = Math.trunc(Number(naturalPitch));
  if (!Number.isFinite(natural) || natural < 0 || natural > 127) {
    return null;
  }
  const normalized = normalizeScoreAccidental(accidental, "natural");
  if (normalized === "natural") {
    return natural;
  }
  const pitchClass = scorePitchClass(natural);
  if (normalized === "flat") {
    if (natural <= 0 || pitchClass === 0 || pitchClass === 5) {
      return null;
    }
    const flattened = natural - 1;
    return scoreIsBlackPitch(flattened) ? flattened : null;
  }
  if (natural >= 127 || pitchClass === 4 || pitchClass === 11) {
    return null;
  }
  const sharpened = natural + 1;
  return scoreIsBlackPitch(sharpened) ? sharpened : null;
}

function scoreDisplayPitchForEvent(event, fallbackPitch = 60) {
  const rawPitch = Number(event && event.pitch);
  if (!Number.isFinite(rawPitch)) {
    return Math.trunc(Number(fallbackPitch) || 60);
  }
  const accidental = scoreAccidentalFromEvent(event);
  const displayPitch = scoreNaturalPitchForAccidentalPitch(rawPitch, accidental);
  if (!Number.isFinite(displayPitch)) {
    return Math.trunc(rawPitch);
  }
  return Math.trunc(Math.max(0, Math.min(127, displayPitch)));
}

function scoreStaffAnchorPitch(score, staff) {
  const safeStaff = staff === "bass" ? "bass" : "treble";
  const upperClef = String((score && score.upper_clef) || "sol").trim().toLowerCase();
  const lowerClef = String((score && score.lower_clef) || "fa").trim().toLowerCase();
  if (safeStaff === "bass") {
    if (lowerClef === "sol") return 64;
    if (lowerClef === "do") return 60;
    return 43;
  }
  if (upperClef === "fa") return 43;
  if (upperClef === "do") return 60;
  return 64;
}

function scoreStaffLineAccidentalRules(score = scoreEditing) {
  if (!score || typeof score !== "object") {
    return [];
  }
  const source = Array.isArray(score.staff_line_accidentals)
    ? score.staff_line_accidentals
    : [];
  const merged = new Map();
  source.forEach((item) => {
    if (!item || typeof item !== "object") {
      return;
    }
    const staff = item.staff === "bass" ? "bass" : "treble";
    const accidental = normalizeScoreAccidental(item.accidental, "");
    if (accidental !== "flat" && accidental !== "sharp") {
      return;
    }
    const systemIndex = Math.max(0, Math.trunc(Number(item.system_index) || 0));
    const step = Math.trunc(Number(item.step) || 0);
    merged.set(
      `${systemIndex}:${staff}:${step}`,
      {
        system_index: systemIndex,
        staff,
        step,
        accidental
      }
    );
  });
  const normalized = Array.from(merged.values()).sort((a, b) => {
    if (a.system_index !== b.system_index) {
      return a.system_index - b.system_index;
    }
    if (a.staff !== b.staff) {
      return a.staff.localeCompare(b.staff);
    }
    return a.step - b.step;
  });
  score.staff_line_accidentals = normalized;
  return normalized;
}

function scoreStaffLineAccidentalRulesForSystem(score, systemGlobalIndex, staff) {
  const safeStaff = staff === "bass" ? "bass" : "treble";
  const targetSystem = Math.max(0, Math.trunc(Number(systemGlobalIndex) || 0));
  return scoreStaffLineAccidentalRules(score).filter((rule) => (
    Number(rule.system_index) === targetSystem
    && String(rule.staff) === safeStaff
  ));
}

function scoreStaffLineAccidentalRuleForStep(score, systemGlobalIndex, staff, step) {
  const targetStep = Math.trunc(Number(step) || 0);
  return scoreStaffLineAccidentalRulesForSystem(score, systemGlobalIndex, staff).find(
    (rule) => Number(rule.step) === targetStep
  ) || null;
}

function scoreApplyStaffLineAccidentalRule(score, systemGlobalIndex, staff, step, accidental) {
  if (!score || typeof score !== "object" || !Array.isArray(score.events)) {
    return { ok: false, error: "No hay partitura activa." };
  }
  const safeStaff = staff === "bass" ? "bass" : "treble";
  const safeSystemIndex = Math.max(0, Math.trunc(Number(systemGlobalIndex) || 0));
  const safeStep = Math.trunc(Number(step) || 0);
  const targetAccidental = normalizeScoreAccidental(accidental, "natural");
  const previousRule = scoreStaffLineAccidentalRuleForStep(
    score,
    safeSystemIndex,
    safeStaff,
    safeStep
  );
  const nextRule = targetAccidental === "natural"
    ? null
    : {
      system_index: safeSystemIndex,
      staff: safeStaff,
      step: safeStep,
      accidental: targetAccidental
    };
  const rulesUnchanged = (
    previousRule
    && nextRule
    && previousRule.step === nextRule.step
    && previousRule.accidental === nextRule.accidental
  );
  const beatsInSystem = Math.max(0.001, scoreBeatsPerSystem(score));
  const beatsPerPage = scoreStorageBeatsPerPage(score);
  const anchorPitch = scoreStaffAnchorPitch(score, safeStaff);
  const typeMap = scoreTypeMap();
  const updates = new Map();

  function collectRuleUpdates(rule, accidentalValue) {
    if (!rule) {
      return { ok: true };
    }
    const normalizedAccidental = normalizeScoreAccidental(accidentalValue, "natural");
    const naturalPitch = scoreNaturalPitch(anchorPitch, Number(rule.step) || 0);
    const targetPitch = scorePitchFromNaturalAndAccidental(
      naturalPitch,
      normalizedAccidental
    );
    if (!Number.isInteger(targetPitch)) {
      return { ok: false, error: "La alteración no aplica al renglón seleccionado." };
    }
    score.events.forEach((event, index) => {
      const noteType = typeMap[event && event.note_type] || { is_rest: false };
      if (noteType.is_rest || event.accidental_override === true) {
        return;
      }
      if (scoreEventStaff(event) !== safeStaff) {
        return;
      }
      const startBeat = scoreEventAbsoluteStartBeat(event, beatsPerPage);
      const currentSystem = Math.floor(startBeat / beatsInSystem);
      if (currentSystem !== safeSystemIndex) {
        return;
      }
      const displayPitch = scoreDisplayPitchForEvent(event, anchorPitch);
      const displayStep = scoreStepsFromPitch(anchorPitch, displayPitch);
      if (displayStep !== Number(rule.step)) {
        return;
      }
      updates.set(index, {
        pitch: targetPitch,
        accidental: normalizedAccidental
      });
    });
    return { ok: true };
  }

  if (previousRule && !rulesUnchanged) {
    const removed = collectRuleUpdates(previousRule, "natural");
    if (!removed.ok) {
      return removed;
    }
  }
  if (nextRule) {
    const applied = collectRuleUpdates(nextRule, nextRule.accidental);
    if (!applied.ok) {
      return applied;
    }
  }

  const pitchesByStart = new Map();
  for (let index = 0; index < score.events.length; index += 1) {
    const event = score.events[index];
    const noteType = typeMap[event && event.note_type] || { is_rest: false };
    if (noteType.is_rest || scoreEventStaff(event) !== safeStaff) {
      continue;
    }
    const startBeat = scoreEventAbsoluteStartBeat(event, beatsPerPage);
    const currentSystem = Math.floor(startBeat / beatsInSystem);
    if (currentSystem !== safeSystemIndex) {
      continue;
    }
    const targetPitch = updates.has(index)
      ? Number(updates.get(index).pitch)
      : Number(event.pitch);
    if (!Number.isInteger(targetPitch)) {
      continue;
    }
    const key = Number(startBeat.toFixed(4));
    const bucket = pitchesByStart.get(key) || new Set();
    if (bucket.has(targetPitch)) {
      return { ok: false, error: "La alteración del renglón superpone notas en el mismo tiempo." };
    }
    bucket.add(targetPitch);
    pitchesByStart.set(key, bucket);
  }

  updates.forEach((change, index) => {
    const event = score.events[index];
    if (!event) {
      return;
    }
    event.pitch = change.pitch;
    event.accidental = change.accidental;
    delete event.accidental_override;
  });

  const rules = scoreStaffLineAccidentalRules(score).filter((rule) => !(
    Number(rule.system_index) === safeSystemIndex
    && String(rule.staff) === safeStaff
    && Number(rule.step) === safeStep
  ));
  if (nextRule) {
    rules.push(nextRule);
  }
  score.staff_line_accidentals = rules.sort((a, b) => {
    if (a.system_index !== b.system_index) {
      return a.system_index - b.system_index;
    }
    if (a.staff !== b.staff) {
      return a.staff.localeCompare(b.staff);
    }
    return a.step - b.step;
  });
  return { ok: true, changed: updates.size };
}

function scoreStepsFromPitch(basePitch, pitch) {
  const naturals = [];
  for (let value = 0; value < 128; value += 1) {
    if ([0, 2, 4, 5, 7, 9, 11].includes(value % 12)) naturals.push(value);
  }
  const base = Math.max(0, naturals.indexOf(basePitch));
  let closest = naturals[0];
  for (const value of naturals) {
    if (Math.abs(value - pitch) < Math.abs(closest - pitch)) closest = value;
  }
  return naturals.indexOf(closest) - base;
}

function scoreStemDownFromStep(stepFromBottom) {
  return Number(stepFromBottom) >= 4;
}

function scoreEventStemDown(event, stepFromBottom) {
  if (event && typeof event.stem_down === "boolean") {
    return event.stem_down;
  }
  if (Number.isFinite(stepFromBottom)) {
    return scoreStemDownFromStep(stepFromBottom);
  }
  return false;
}

function scoreTotalSystemCount(score, beatsInSystem, beatsPerPage, events) {
  const drawEvents = Array.isArray(events) ? events : ((score && score.events) || []);
  let maxSystemIndex = -1;
  drawEvents.forEach((event) => {
    const absoluteStartBeat = scoreEventAbsoluteStartBeat(event, beatsPerPage);
    if (!Number.isFinite(absoluteStartBeat) || absoluteStartBeat < 0) {
      return;
    }
    const duration = Math.max(0.0625, Number(event.duration_beats || 0.25));
    const absoluteEndBeat = absoluteStartBeat + Math.max(0, duration - 0.0001);
    const systemIndex = Math.floor(absoluteEndBeat / Math.max(0.001, beatsInSystem));
    maxSystemIndex = Math.max(maxSystemIndex, systemIndex);
  });
  scoreStaffLineAccidentalRules(score).forEach((rule) => {
    const systemIndex = Math.max(0, Math.trunc(Number(rule.system_index) || 0));
    maxSystemIndex = Math.max(maxSystemIndex, systemIndex);
  });
  return Math.max(1, scoreStorageSystemsPerPage(score), maxSystemIndex + 1);
}

function scoreSystemNoteRanges(score, drawEvents, totalSystems, beatsInSystem, beatsPerPage, typeMap, anchors) {
  const ranges = Array.from({ length: Math.max(1, totalSystems) }, () => ({
    trebleMinStep: 0,
    trebleMaxStep: 8,
    bassMinStep: 0,
    bassMaxStep: 8
  }));
  (drawEvents || []).forEach((event) => {
    const noteType = typeMap[event.note_type] || { is_rest: false };
    if (noteType.is_rest) {
      return;
    }
    const absoluteStartBeat = scoreEventAbsoluteStartBeat(event, beatsPerPage);
    const systemIndex = Math.floor(absoluteStartBeat / Math.max(0.001, beatsInSystem));
    if (systemIndex < 0 || systemIndex >= ranges.length) {
      return;
    }
    const staff = scoreEventStaff(event);
    const displayPitch = scoreDisplayPitchForEvent(
      event,
      staff === "bass" ? anchors.lower : anchors.upper
    );
    if (!Number.isFinite(displayPitch)) {
      return;
    }
    if (staff === "bass") {
      const step = scoreStepsFromPitch(anchors.lower, displayPitch);
      ranges[systemIndex].bassMinStep = Math.min(ranges[systemIndex].bassMinStep, step);
      ranges[systemIndex].bassMaxStep = Math.max(ranges[systemIndex].bassMaxStep, step);
      return;
    }
    const step = scoreStepsFromPitch(anchors.upper, displayPitch);
    ranges[systemIndex].trebleMinStep = Math.min(ranges[systemIndex].trebleMinStep, step);
    ranges[systemIndex].trebleMaxStep = Math.max(ranges[systemIndex].trebleMaxStep, step);
  });
  scoreStaffLineAccidentalRules(score).forEach((rule) => {
    const systemIndex = Math.max(0, Math.trunc(Number(rule.system_index) || 0));
    if (systemIndex < 0 || systemIndex >= ranges.length) {
      return;
    }
    const step = Math.trunc(Number(rule.step) || 0);
    if (String(rule.staff) === "bass") {
      ranges[systemIndex].bassMinStep = Math.min(ranges[systemIndex].bassMinStep, step);
      ranges[systemIndex].bassMaxStep = Math.max(ranges[systemIndex].bassMaxStep, step);
      return;
    }
    ranges[systemIndex].trebleMinStep = Math.min(ranges[systemIndex].trebleMinStep, step);
    ranges[systemIndex].trebleMaxStep = Math.max(ranges[systemIndex].trebleMaxStep, step);
  });
  return ranges;
}

function scoreSystemUnitsFromRange(range) {
  const trebleInnerUnits = Math.max(0, -range.trebleMinStep) / 2;
  const bassInnerUnits = Math.max(0, range.bassMaxStep - 8) / 2;
  const trebleOuterUnits = Math.max(0, range.trebleMaxStep - 8) / 2;
  const bassOuterUnits = Math.max(0, -range.bassMinStep) / 2;
  const requiredInnerUnits = Math.max(2.8, trebleInnerUnits + bassInnerUnits + 1.4);
  const topReserveUnits = trebleOuterUnits + 0.7;
  const bottomReserveUnits = bassOuterUnits + 0.7;
  const totalUnits = topReserveUnits + 4 + requiredInnerUnits + 4 + bottomReserveUnits;
  return {
    ...range,
    requiredInnerUnits,
    topReserveUnits,
    bottomReserveUnits,
    totalUnits: Math.max(10, totalUnits)
  };
}

function scorePaginateSystems(unitProfiles, availableHeight, maxSystemsPerPage = SCORE_DYNAMIC_MAX_SYSTEMS_PER_PAGE) {
  const pages = [];
  const minSpacing = Math.max(1.1, SCORE_DYNAMIC_MIN_SPACING);
  let index = 0;
  while (index < unitProfiles.length) {
    const maxCount = Math.max(1, Math.min(maxSystemsPerPage, unitProfiles.length - index));
    let bestCount = 1;
    let bestUnits = Math.max(1, unitProfiles[index].totalUnits);
    for (let count = 1; count <= maxCount; count += 1) {
      let units = 0;
      for (let step = 0; step < count; step += 1) {
        units += unitProfiles[index + step].totalUnits;
      }
      const spacing = availableHeight / Math.max(1, units);
      if (spacing >= minSpacing || count === 1) {
        bestCount = count;
        bestUnits = units;
        continue;
      }
      break;
    }
    pages.push({
      startSystem: index,
      count: bestCount,
      totalUnits: bestUnits,
      spacing: availableHeight / Math.max(1, bestUnits)
    });
    index += bestCount;
  }
  if (pages.length === 0) {
    pages.push({
      startSystem: 0,
      count: 1,
      totalUnits: 10,
      spacing: availableHeight / 10
    });
  }
  return pages;
}

function buildScorePageLayout(score, width, height, includeHeader, options = {}) {
  const measuresPerSystem = Number(options.measuresPerSystem || scoreMeasuresPerSystem());
  const topMargin = includeHeader ? 34 : 18;
  const bottomMargin = 12;
  const meta = computeScoreLayoutMeta(score, width, height, 1, measuresPerSystem, topMargin, bottomMargin);
  const beatsInSystem = Math.max(0.001, Number(meta.beatsInSystem) || 16);
  const beatsPerPage = Math.max(0.001, scoreStorageBeatsPerPage(score));
  const drawEvents = Array.isArray(options.events) ? options.events : (score.events || []);
  const totalSystems = scoreTotalSystemCount(score, beatsInSystem, beatsPerPage, drawEvents);
  const typeMap = options.typeMap || scoreTypeMap();
  const systemRanges = scoreSystemNoteRanges(
    score,
    drawEvents,
    totalSystems,
    beatsInSystem,
    beatsPerPage,
    typeMap,
    {
      upper: meta.upperInfo.anchorPitch,
      lower: meta.lowerInfo.anchorPitch
    }
  );
  const systemProfiles = systemRanges.map((item) => scoreSystemUnitsFromRange(item));
  const availableHeight = Math.max(80, height - topMargin - bottomMargin);
  const maxSystemsPerPage = Math.max(1, Math.min(
    SCORE_DYNAMIC_MAX_SYSTEMS_PER_PAGE,
    Number(options.maxSystemsPerPage || SCORE_DYNAMIC_MAX_SYSTEMS_PER_PAGE)
  ));
  const pages = scorePaginateSystems(systemProfiles, availableHeight, maxSystemsPerPage);
  const requestedPages = scorePageCount(score);
  if (pages.length < requestedPages) {
    const defaultProfile = scoreSystemUnitsFromRange({
      trebleMinStep: 0,
      trebleMaxStep: 8,
      bassMinStep: 0,
      bassMaxStep: 8
    });
    const systemsPerStoredPage = Math.max(1, scoreStorageSystemsPerPage(score));
    const virtualSystemsPerPage = Math.max(1, Math.min(maxSystemsPerPage, systemsPerStoredPage));
    let nextSystemIndex = systemProfiles.length;
    while (pages.length < requestedPages) {
      for (let step = 0; step < virtualSystemsPerPage; step += 1) {
        systemProfiles.push({ ...defaultProfile });
      }
      const totalUnits = defaultProfile.totalUnits * virtualSystemsPerPage;
      pages.push({
        startSystem: nextSystemIndex,
        count: virtualSystemsPerPage,
        totalUnits,
        spacing: availableHeight / Math.max(1, totalUnits)
      });
      nextSystemIndex += virtualSystemsPerPage;
    }
  }
  return {
    topMargin,
    bottomMargin,
    measuresPerSystem,
    beatsInSystem,
    beatsPerPage,
    drawEvents,
    systemProfiles,
    pages,
    availableHeight,
    meta
  };
}

function drawScorePage(context, score, page, options = {}) {
  const width = Number(options.width || context.canvas.width || 900);
  const height = Number(options.height || context.canvas.height || 520);
  const includeHeader = options.includeHeader !== false;

  context.clearRect(0, 0, width, height);
  context.fillStyle = "#ffffff";
  context.fillRect(0, 0, width, height);
  context.fillStyle = "#333333";
  context.font = "bold 12px Segoe UI";
  const typeMap = options.typeMap || scoreTypeMap();
  const layout = buildScorePageLayout(score, width, height, includeHeader, {
    ...options,
    typeMap
  });
  const totalPages = Math.max(1, layout.pages.length);
  const safePage = Math.max(0, Math.min(totalPages - 1, Number(page) || 0));
  const pageLayout = layout.pages[safePage] || layout.pages[0];
  const meta = layout.meta;

  if (includeHeader) {
    context.fillText(
      (score.name || "Partitura") + " - " + (score.tempo || 120) + " BPM - " + meta.ts[0] + "/" + meta.ts[1],
      Math.max(12, width / 2 - 220),
      18
    );
  }

  const selectedNoteType = String(options.selectedNoteType || "quarter");
  const snapStep = scoreSnapStepBeatsForEditor(score, selectedNoteType, typeMap);
  const showClickZones = options.showClickZones === true;
  const geometryList = [];
  const editAnchors = [];
  const currentBeat = (
    typeof options.currentBeat === "number" && Number.isFinite(options.currentBeat)
      ? options.currentBeat
      : null
  );
  const highlightColors = options.highlightColors || getScoreHighlightColors();
  const highlightMap = options.highlightMap || buildScoreHighlightMap(score, typeMap, currentBeat);
  const symbolScale = Number.isFinite(options.symbolScale)
    ? Math.max(0.5, Math.min(1.5, Number(options.symbolScale)))
    : scoreSymbolSizeScaleFactor();
  const staffLineWidth = Math.max(1, Math.min(2.5, symbolScale));
  const showDurationLines = options.showDurationLines === true;
  const durationLineMode = options.durationLineMode === "active" ? "active" : "all";
  const beatsInSystem = layout.beatsInSystem;
  const beatsPerPage = layout.beatsPerPage;
  const drawEvents = layout.drawEvents;
  const rightMargin = Math.max(26, Number(options.rightMargin) || 26);
  const xRight = Math.max(180, width - rightMargin);
  const staffLineLeft = Math.max(46, Math.round(width * 0.07));
  const clefSlotWidth = Math.max(30, Math.min(44, Math.round((xRight - staffLineLeft) * 0.11)));
  const beatStartX = Math.max(staffLineLeft + 20, Math.min(xRight - 100, staffLineLeft + clefSlotWidth));
  const pageUsedHeight = pageLayout.totalUnits * pageLayout.spacing;
  const pageSlack = Math.max(0, layout.availableHeight - pageUsedHeight);
  let cursorY = layout.topMargin + (pageSlack * 0.5);

  for (let localSystemIndex = 0; localSystemIndex < pageLayout.count; localSystemIndex += 1) {
    const systemGlobalIndex = pageLayout.startSystem + localSystemIndex;
    const profile = layout.systemProfiles[systemGlobalIndex] || scoreSystemUnitsFromRange({
      trebleMinStep: 0,
      trebleMaxStep: 8,
      bassMinStep: 0,
      bassMaxStep: 8
    });
    const blockHeight = Math.max(26, profile.totalUnits * pageLayout.spacing);
    const y0 = cursorY;
    const y1 = y0 + blockHeight - 4;
    const spacing = Math.max(1.0, Math.min(12, pageLayout.spacing));
    const trebleTop = y0 + profile.topReserveUnits * spacing;
    const trebleBottom = trebleTop + 4 * spacing;
    const bassTop = trebleBottom + profile.requiredInnerUnits * spacing;
    const bassBottom = bassTop + 4 * spacing;
    const divider = (trebleBottom + bassTop) / 2;

    context.strokeStyle = "#505050";
    context.lineWidth = staffLineWidth;
    for (let line = 0; line < 5; line += 1) {
      let y = trebleTop + line * spacing;
      context.beginPath();
      context.moveTo(staffLineLeft, y);
      context.lineTo(xRight, y);
      context.stroke();
      y = bassTop + line * spacing;
      context.beginPath();
      context.moveTo(staffLineLeft, y);
      context.lineTo(xRight, y);
      context.stroke();
    }

    drawScoreStaffGroupMarker(context, {
      trebleTop,
      bassBottom,
      staffLineLeft,
      spacing,
      systemGlobalIndex
    }, {
      symbolScale
    });

    drawClefOnStaff(
      context,
      staffLineLeft + (clefSlotWidth * 0.52),
      trebleTop + (2 * spacing),
      meta.upperClef,
      symbolScale
    );
    drawClefOnStaff(
      context,
      staffLineLeft + (clefSlotWidth * 0.52),
      bassTop + (2 * spacing),
      meta.lowerClef,
      symbolScale
    );
    const accidentalSymbolX = beatStartX - Math.max(10, spacing * 1.15 * symbolScale);
    const trebleRules = scoreStaffLineAccidentalRulesForSystem(score, systemGlobalIndex, "treble");
    const trebleAccidentalXByStep = scoreStaffLineAccidentalXByStep(
      trebleRules,
      accidentalSymbolX,
      spacing,
      symbolScale
    );
    trebleRules.forEach((trebleRule) => {
      const step = Math.trunc(Number(trebleRule.step) || 0);
      drawScoreStaffLineAccidentalSymbol(context, {
        accidental: trebleRule.accidental,
        x: Number(trebleAccidentalXByStep.get(step) || accidentalSymbolX),
        y: trebleBottom - step * (spacing / 2),
        spacing,
        symbolScale,
        tintColor: "#2b6cb0"
      });
    });
    const bassRules = scoreStaffLineAccidentalRulesForSystem(score, systemGlobalIndex, "bass");
    const bassAccidentalXByStep = scoreStaffLineAccidentalXByStep(
      bassRules,
      accidentalSymbolX,
      spacing,
      symbolScale
    );
    bassRules.forEach((bassRule) => {
      const step = Math.trunc(Number(bassRule.step) || 0);
      drawScoreStaffLineAccidentalSymbol(context, {
        accidental: bassRule.accidental,
        x: Number(bassAccidentalXByStep.get(step) || accidentalSymbolX),
        y: bassBottom - step * (spacing / 2),
        spacing,
        symbolScale,
        tintColor: "#2b6cb0"
      });
    });

    const totalBeats = Math.max(1, Math.round(beatsInSystem));
    for (let beat = 0; beat <= totalBeats; beat += 1) {
      const ratio = beat / totalBeats;
      const x = beatStartX + ratio * (xRight - beatStartX);
      context.strokeStyle = beat % Math.max(1, Math.round(meta.beatsPerMeasure)) === 0 ? "#7a7a7a" : "#cfcfcf";
      if (context.strokeStyle === "#cfcfcf") context.setLineDash([2, 3]); else context.setLineDash([]);
      context.lineWidth = Math.max(1, Math.min(2, symbolScale * 0.9));
      context.beginPath();
      context.moveTo(x, trebleTop);
      context.lineTo(x, bassBottom);
      context.stroke();
    }
    context.setLineDash([]);
    context.lineWidth = 1;

    geometryList.push({
      top: y0,
      bottom: y1,
      xLeft: beatStartX,
      xRight,
      spacing,
      trebleTop,
      bassTop,
      trebleBottom,
      bassBottom,
      divider,
      staffLineLeft,
      accidentalSymbolX,
      trebleAccidentalXByStep,
      bassAccidentalXByStep,
      beatsInSystem,
      upperAnchorPitch: meta.upperInfo.anchorPitch,
      lowerAnchorPitch: meta.lowerInfo.anchorPitch,
      systemGlobalIndex
    });
    editAnchors.push({
      systemGlobalIndex,
      staff: "treble",
      x: Math.min(width - 18, xRight + 24),
      y: trebleTop + (2 * spacing)
    });
    editAnchors.push({
      systemGlobalIndex,
      staff: "bass",
      x: Math.min(width - 18, xRight + 24),
      y: bassTop + (2 * spacing)
    });
    cursorY += blockHeight;
  }

  if (showClickZones) {
    drawScoreClickZones(context, geometryList, {
      beatsInSystem,
      snapStep
    });
  }

  const geometryBySystem = new Map();
  geometryList.forEach((item) => {
    geometryBySystem.set(item.systemGlobalIndex, item);
  });

  if (showDurationLines) {
    context.save();
    context.lineWidth = Math.max(1.5, staffLineWidth * 3);
    context.lineCap = "round";
    drawEvents.forEach((event) => {
      const noteType = typeMap[event.note_type] || { is_rest: false };
      if (noteType.is_rest) {
        return;
      }
      if (
        durationLineMode === "active"
        && !scoreEventActiveAtBeat(event, noteType, currentBeat, beatsPerPage)
      ) {
        return;
      }
      const startBeat = scoreEventAbsoluteStartBeat(event, beatsPerPage);
      if (!Number.isFinite(startBeat)) {
        return;
      }
      const duration = scoreEventDurationBeats(event, noteType);
      const endBeat = startBeat + duration;
      if (!(endBeat > startBeat)) {
        return;
      }
      const staff = scoreEventStaff(event);
      const lineColor = scoreDurationLineColorForStaff(staff, highlightColors);
      const pitch = Number(event.pitch);
      if (!Number.isFinite(pitch)) {
        return;
      }
      const displayPitch = scoreDisplayPitchForEvent(
        event,
        staff === "bass" ? 50 : 64
      );
      const firstSystem = Math.max(0, Math.floor(startBeat / Math.max(0.001, beatsInSystem)));
      const lastSystem = Math.max(firstSystem, Math.floor((endBeat - 0.0001) / Math.max(0.001, beatsInSystem)));
      for (let systemIndex = firstSystem; systemIndex <= lastSystem; systemIndex += 1) {
        const geometry = geometryBySystem.get(systemIndex);
        if (!geometry) {
          continue;
        }
        const systemStart = systemIndex * beatsInSystem;
        const systemEnd = systemStart + beatsInSystem;
        const segmentStart = Math.max(startBeat, systemStart);
        const segmentEnd = Math.min(endBeat, systemEnd);
        if (!(segmentEnd > segmentStart)) {
          continue;
        }
        const startRatio = (segmentStart - systemStart) / Math.max(0.001, beatsInSystem);
        const endRatio = (segmentEnd - systemStart) / Math.max(0.001, beatsInSystem);
        const xStart = geometry.xLeft + startRatio * (geometry.xRight - geometry.xLeft);
        const xEnd = geometry.xLeft + endRatio * (geometry.xRight - geometry.xLeft);
        if (!(xEnd > xStart + 0.2)) {
          continue;
        }
        let y;
        if (staff === "bass") {
          const step = scoreStepsFromPitch(geometry.lowerAnchorPitch, displayPitch);
          y = geometry.bassBottom - step * (geometry.spacing / 2);
        } else {
          const step = scoreStepsFromPitch(geometry.upperAnchorPitch, displayPitch);
          y = geometry.trebleBottom - step * (geometry.spacing / 2);
        }
        context.strokeStyle = lineColor;
        context.beginPath();
        context.moveTo(xStart, y);
        context.lineTo(xEnd, y);
        context.stroke();
      }
    });
    context.restore();
  }

  drawEvents.forEach((event) => {
    const absoluteStartBeat = scoreEventAbsoluteStartBeat(event, beatsPerPage);
    const systemIndex = Math.floor(absoluteStartBeat / beatsInSystem);
    const geometry = geometryBySystem.get(systemIndex);
    if (!geometry) return;
    const beat = absoluteStartBeat - systemIndex * beatsInSystem;
    const ratio = beat / Math.max(0.001, beatsInSystem);
    const x = geometry.xLeft + ratio * (geometry.xRight - geometry.xLeft);
    const noteType = typeMap[event.note_type] || { is_rest: false };
    if (noteType.is_rest) {
      drawScoreSymbol(
        context,
        scoreSymbolKeyForNoteType(event.note_type, true),
        x,
        geometry.divider,
        Math.max(16, geometry.spacing * 3.2 * symbolScale),
        () => {
          context.fillStyle = "#6d2fb8";
          context.font = "bold 11px Segoe UI";
          context.fillText("R", x - 3, geometry.divider + 3);
        }
      );
      return;
    }
    let y = geometry.trebleBottom;
    let stepFromBottom = 0;
    const accidental = scoreAccidentalFromEvent(event);
    const displayPitch = scoreDisplayPitchForEvent(
      event,
      event.staff === "bass" ? geometry.lowerAnchorPitch : geometry.upperAnchorPitch
    );
    if (event.staff === "bass") {
      stepFromBottom = scoreStepsFromPitch(geometry.lowerAnchorPitch, displayPitch);
      y = geometry.bassBottom - stepFromBottom * (geometry.spacing / 2);
    } else {
      stepFromBottom = scoreStepsFromPitch(geometry.upperAnchorPitch, displayPitch);
      y = geometry.trebleBottom - stepFromBottom * (geometry.spacing / 2);
    }
    drawLedgerLines(
      context,
      x,
      geometry,
      stepFromBottom,
      event.staff === "bass" ? "bass" : "treble",
      symbolScale
    );
    const stemDown = scoreEventStemDown(event, stepFromBottom);
    const highlightColor = scoreEventHighlightColor(event, noteType, highlightMap, highlightColors);
    drawScoreSymbol(
      context,
      scoreSymbolKeyForNoteType(event.note_type, false),
      x,
      y,
      Math.max(18, geometry.spacing * 4.2 * symbolScale),
      () => {
        context.fillStyle = highlightColor || "#111111";
        context.beginPath();
        context.ellipse(x, y, 5 * symbolScale, 4 * symbolScale, 0, 0, Math.PI * 2);
        context.fill();
        context.strokeStyle = highlightColor || "#111111";
        context.lineWidth = Math.max(1, symbolScale);
        const stemLength = Math.max(16, geometry.spacing * 3.2 * symbolScale);
        const stemOffsetX = 4.6 * symbolScale;
        if (stemDown) {
          context.beginPath();
          context.moveTo(x - stemOffsetX, y - 1);
          context.lineTo(x - stemOffsetX, y + stemLength);
          context.stroke();
        } else {
          context.beginPath();
          context.moveTo(x + stemOffsetX, y + 1);
          context.lineTo(x + stemOffsetX, y - stemLength);
          context.stroke();
        }
      },
      {
        tintColor: highlightColor,
        flipVertical: stemDown,
        anchorXRatio: SCORE_NOTE_HEAD_ANCHOR_RATIO.x,
        anchorYRatio: SCORE_NOTE_HEAD_ANCHOR_RATIO.y
      }
    );
    if (accidental !== "natural") {
      const accidentalSymbolKey = scoreSymbolKeyForAccidental(accidental);
      if (accidentalSymbolKey) {
        let accidentalX = x - Math.max(8, geometry.spacing * 1.1 * symbolScale);
        const eventStaff = event.staff === "bass" ? "bass" : "treble";
        const staffLineRule = scoreStaffLineAccidentalRuleForStep(
          score,
          systemIndex,
          eventStaff,
          stepFromBottom
        );
        if (staffLineRule) {
          const rowXByStep = eventStaff === "bass"
            ? geometry.bassAccidentalXByStep
            : geometry.trebleAccidentalXByStep;
          const rowX = (
            rowXByStep instanceof Map
            && rowXByStep.has(Math.trunc(Number(staffLineRule.step) || 0))
          )
            ? Number(rowXByStep.get(Math.trunc(Number(staffLineRule.step) || 0)))
            : Number(geometry.accidentalSymbolX);
          const ruleY = eventStaff === "bass"
            ? geometry.bassBottom - Number(staffLineRule.step || 0) * (geometry.spacing / 2)
            : geometry.trebleBottom - Number(staffLineRule.step || 0) * (geometry.spacing / 2);
          const resolved = scoreResolveAccidentalCollisionX({
            noteX: accidentalX,
            noteY: y,
            rowX,
            rowY: ruleY,
            noteHeadX: x,
            spacing: geometry.spacing,
            symbolScale
          });
          accidentalX = resolved.noteX;
        }
        drawScoreSymbol(
          context,
          accidentalSymbolKey,
          accidentalX,
          y,
          Math.max(16, geometry.spacing * 2.8 * symbolScale),
          () => {
            context.save();
            context.fillStyle = highlightColor || "#111111";
            context.font = `bold ${Math.max(14, geometry.spacing * 2.2 * symbolScale)}px Segoe UI`;
            context.textAlign = "center";
            context.textBaseline = "middle";
            context.fillText(accidental === "flat" ? "♭" : "♯", accidentalX, y);
            context.restore();
          },
          {
            tintColor: highlightColor,
            anchorXRatio: 0.5,
            anchorYRatio: 0.54
          }
        );
      }
    }
  });

  context.save();
  context.fillStyle = "#5f5f5f";
  context.font = "600 12px Segoe UI";
  context.textAlign = "right";
  context.textBaseline = "bottom";
  context.fillText(`pág ${safePage + 1}/${totalPages}`, width - 12, height - 8);
  context.restore();

  return {
    systems: pageLayout.count,
    measuresPerSystem: layout.measuresPerSystem,
    meta,
    geometryList,
    editAnchors,
    pageLayout,
    totalPages,
    page: safePage
  };
}

function drawScoreCanvas() {
  if (!scoreEditing) return;
  const canvasScore = document.getElementById("scoreCanvas");
  if (!canvasScore) return;
  const context = canvasScore.getContext("2d");
  if (!context) return;
  const width = Math.max(1, Math.round(canvasScore.clientWidth || 900));
  const height = Math.max(1, Math.round(canvasScore.clientHeight || 520));
  const dpr = Math.max(1, Number(window.devicePixelRatio) || 1);
  const backingWidth = Math.max(1, Math.round(width * dpr));
  const backingHeight = Math.max(1, Math.round(height * dpr));
  if (canvasScore.width !== backingWidth) canvasScore.width = backingWidth;
  if (canvasScore.height !== backingHeight) canvasScore.height = backingHeight;
  canvasScore.dataset.logicalWidth = String(width);
  canvasScore.dataset.logicalHeight = String(height);
  context.setTransform(dpr, 0, 0, dpr, 0, 0);
  const pageInput = document.getElementById("scorePage");
  const selectedPage = Math.max(0, Number((pageInput && pageInput.value) || 1) - 1);
  const staffNoteTypeInput = document.getElementById("scoreStaffNoteType");
  const selectedNoteType = String((staffNoteTypeInput && staffNoteTypeInput.value) || "quarter");
  const pageRender = drawScorePage(context, scoreEditing, selectedPage, {
    width,
    height,
    includeHeader: true,
    currentBeat: scoreEditorCurrentBeatForCanvas(),
    highlightColors: getScoreHighlightColors(),
    symbolScale: scoreSymbolSizeScaleFactor(),
    selectedNoteType,
    rightMargin: SCORE_MAIN_CANVAS_RIGHT_MARGIN,
    showClickZones: false,
    showDurationLines: shouldShowScoreNoteDurationLine(),
    durationLineMode: "all"
  });
  scoreGeometry = pageRender.geometryList;
  scoreEditButtons = pageRender.editAnchors || [];
  if (pageInput) {
    const totalPages = Math.max(1, Number(pageRender.totalPages) || 1);
    pageInput.min = 1;
    pageInput.max = totalPages;
    pageInput.value = String(Math.max(1, Math.min(totalPages, Number(pageRender.page || 0) + 1)));
  }
  renderScoreEditButtons(isScoreEditorPlaybackMode() ? [] : scoreEditButtons);
  ensureScoreMainGuidePoint();
  drawScoreMainGuide(context);
}

function scoreEditorCurrentBeatForCanvas() {
  if (!scoreEditing) {
    return null;
  }
  if (isScoreEditorPlaybackMode() && scoreEditorPlaybackState) {
    const tempo = Math.max(20, Number(scoreEditing.tempo) || 120);
    return scoreEditorEffectivePositionSeconds() * (tempo / 60);
  }
  return scoreCurrentBeat(scoreEditing);
}

function scoreGeometryFromPoint(x, y) {
  for (const geometry of scoreGeometry) {
    if (y >= geometry.top && y <= geometry.bottom) return geometry;
  }
  return null;
}

function scoreMainCanvasPoint(clientX, clientY) {
  const canvasScore = document.getElementById("scoreCanvas");
  if (!canvasScore) return null;
  const rect = canvasScore.getBoundingClientRect();
  const logicalWidth = Math.max(1, Number(canvasScore.dataset.logicalWidth || canvasScore.clientWidth || 900));
  const logicalHeight = Math.max(1, Number(canvasScore.dataset.logicalHeight || canvasScore.clientHeight || 520));
  const normalizedX = Math.max(0, Math.min(1, (clientX - rect.left) / Math.max(1, rect.width)));
  const normalizedY = Math.max(0, Math.min(1, (clientY - rect.top) / Math.max(1, rect.height)));
  return {
    x: normalizedX * logicalWidth,
    y: normalizedY * logicalHeight
  };
}

function scoreEditorSubdivisionBeats() {
  if (!scoreEditing || !Array.isArray(scoreEditing.events) || scoreEditing.events.length === 0) {
    return 0.25;
  }
  let minimum = null;
  scoreEditing.events.forEach((event) => {
    const value = Number(event && event.duration_beats);
    if (!Number.isFinite(value)) {
      return;
    }
    const normalized = Math.max(0.0625, value);
    if (minimum === null || normalized < minimum) {
      minimum = normalized;
    }
  });
  return minimum === null ? 0.25 : minimum;
}

function scoreEventsAtAbsoluteBeat(absoluteBeat) {
  if (!scoreEditing) {
    return [];
  }
  const beatsPerPage = scoreStorageBeatsPerPage(scoreEditing);
  const tolerance = 0.0001;
  const target = Number(absoluteBeat) || 0;
  return (scoreEditing.events || []).filter((event) => {
    const noteType = scoreTypeMap()[event.note_type] || { is_rest: false };
    if (noteType.is_rest) {
      return false;
    }
    const startBeat = scoreEventAbsoluteStartBeat(event, beatsPerPage);
    return Math.abs(startBeat - target) <= tolerance;
  });
}

function scoreMainSnapGuidePoint(rawX, rawY) {
  if (!scoreEditing) {
    return null;
  }
  const geometry = scoreGeometryFromPoint(rawX, rawY);
  if (!geometry) {
    return null;
  }
  const clampedX = Math.max(geometry.xLeft, Math.min(geometry.xRight, Number(rawX) || geometry.xLeft));
  const ratio = Math.max(
    0,
    Math.min(
      1,
      (clampedX - geometry.xLeft) / Math.max(1, geometry.xRight - geometry.xLeft)
    )
  );
  const rawBeat = ratio * geometry.beatsInSystem;
  const step = scoreEditorSubdivisionBeats();
  const snappedBeat = Math.max(0, Math.round(rawBeat / step) * step);
  const snappedX = geometry.xLeft
    + (snappedBeat / Math.max(0.001, geometry.beatsInSystem))
    * (geometry.xRight - geometry.xLeft);
  const trebleCenter = (geometry.trebleTop + geometry.trebleBottom) / 2;
  const bassCenter = (geometry.bassTop + geometry.bassBottom) / 2;
  const useBass = Math.abs(rawY - bassCenter) < Math.abs(rawY - trebleCenter);
  const staffBottom = useBass ? geometry.bassBottom : geometry.trebleBottom;
  const anchorPitch = useBass ? geometry.lowerAnchorPitch : geometry.upperAnchorPitch;
  const stepFromBottom = Math.round((staffBottom - rawY) / (geometry.spacing / 2));
  const snappedY = staffBottom - stepFromBottom * (geometry.spacing / 2);
  const absoluteBeat = geometry.systemGlobalIndex * geometry.beatsInSystem + snappedBeat;
  const events = scoreEventsAtAbsoluteBeat(absoluteBeat);
  const pitches = events
    .map((event) => Number(event.pitch))
    .filter((pitch) => Number.isInteger(pitch) && pitch >= 0 && pitch <= 127);
  const tempo = Math.max(20, Number(scoreEditing.tempo) || 120);
  return {
    x: snappedX,
    y: snappedY,
    xLeft: geometry.xLeft,
    xRight: geometry.xRight,
    top: geometry.top,
    bottom: geometry.bottom,
    rawX: clampedX,
    rawY,
    staff: useBass ? "bass" : "treble",
    anchorPitch,
    step: stepFromBottom,
    absoluteBeat,
    positionSeconds: absoluteBeat * (60 / tempo),
    hasActiveNotes: pitches.length > 0,
    pitches: Array.from(new Set(pitches)).sort((a, b) => a - b)
  };
}

function ensureScoreMainGuidePoint() {
  if (!scoreEditing || !Array.isArray(scoreGeometry) || scoreGeometry.length === 0) {
    scoreMainGuidePoint = null;
    return;
  }
  if (!scoreMainGuidePoint) {
    const geometry = scoreGeometry[0];
    const centerX = (geometry.xLeft + geometry.xRight) / 2;
    const centerY = (geometry.trebleTop + geometry.bassBottom) / 2;
    scoreMainGuidePoint = scoreMainSnapGuidePoint(centerX, centerY);
    return;
  }
  scoreMainGuidePoint = scoreMainSnapGuidePoint(scoreMainGuidePoint.rawX, scoreMainGuidePoint.rawY);
}

function drawScoreMainGuide(context) {
  if (!scoreMainGuidePoint || !context) {
    return;
  }
  context.save();
  context.strokeStyle = "rgba(110, 110, 110, 0.9)";
  context.lineWidth = 1;
  context.setLineDash([5, 4]);
  context.beginPath();
  context.moveTo(scoreMainGuidePoint.x, scoreMainGuidePoint.top);
  context.lineTo(scoreMainGuidePoint.x, scoreMainGuidePoint.bottom);
  context.stroke();
  context.beginPath();
  context.moveTo(scoreMainGuidePoint.xLeft, scoreMainGuidePoint.y);
  context.lineTo(scoreMainGuidePoint.xRight, scoreMainGuidePoint.y);
  context.stroke();
  context.setLineDash([]);
  context.fillStyle = "rgba(95, 95, 95, 0.95)";
  context.beginPath();
  context.arc(scoreMainGuidePoint.x, scoreMainGuidePoint.y, 3.1, 0, Math.PI * 2);
  context.fill();
  context.restore();
}

function updateScoreMainGuideFromClientPoint(clientX, clientY, redraw = true) {
  const point = scoreMainCanvasPoint(clientX, clientY);
  if (!point) {
    return;
  }
  const snapped = scoreMainSnapGuidePoint(point.x, point.y);
  if (!snapped) {
    return;
  }
  scoreMainGuidePoint = snapped;
  if (redraw) {
    drawScoreCanvas();
  }
}

function renderScoreEditButtons(buttons) {
  const root = document.getElementById("scoreCanvasEditButtons");
  if (!root) return;
  root.innerHTML = "";
  if (!Array.isArray(buttons) || buttons.length === 0) {
    return;
  }
  buttons.forEach((item) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "score-staff-edit-btn";
    button.textContent = "✏️";
    const staffLabel = item.staff === "bass" ? "mano izquierda" : "mano derecha";
    button.title = "Editar renglón " + (item.systemGlobalIndex + 1) + " (" + staffLabel + ")";
    button.style.left = `${item.x}px`;
    button.style.top = `${item.y}px`;
    button.onclick = () => {
      openScoreStaffEditor(item.systemGlobalIndex, item.staff);
    };
    root.appendChild(button);
  });
}

function openScoreStaffEditorFromCanvasPoint(clientX, clientY) {
  if (isScoreEditorPlaybackMode()) return;
  if (!scoreEditing) return;
  const canvasScore = document.getElementById("scoreCanvas");
  if (!canvasScore) return;
  if (!Array.isArray(scoreGeometry) || scoreGeometry.length === 0) {
    drawScoreCanvas();
  }
  const rect = canvasScore.getBoundingClientRect();
  const logicalWidth = Math.max(1, Number(canvasScore.dataset.logicalWidth || canvasScore.clientWidth || 900));
  const logicalHeight = Math.max(1, Number(canvasScore.dataset.logicalHeight || canvasScore.clientHeight || 520));
  const normalizedX = Math.max(0, Math.min(1, (clientX - rect.left) / Math.max(1, rect.width)));
  const normalizedY = Math.max(0, Math.min(1, (clientY - rect.top) / Math.max(1, rect.height)));
  const x = normalizedX * logicalWidth;
  const y = normalizedY * logicalHeight;
  const geometry = scoreGeometryFromPoint(x, y);
  if (!geometry) return;
  const trebleCenter = (geometry.trebleTop + geometry.trebleBottom) / 2;
  const bassCenter = (geometry.bassTop + geometry.bassBottom) / 2;
  const staff = Math.abs(y - bassCenter) < Math.abs(y - trebleCenter) ? "bass" : "treble";
  openScoreStaffEditor(geometry.systemGlobalIndex, staff);
}

async function seekScoreEditorPlaybackToGuide(guide, options = {}) {
  if (!guide || !isScoreEditorPlaybackMode()) {
    return;
  }
  const position = Math.max(0, Number(guide.positionSeconds) || 0);
  const shouldPause = Boolean(options.pauseBeforeSeek);
  if (shouldPause && scoreEditorPlaybackState && scoreEditorPlaybackState.playing) {
    await scoreEditorPlaybackCommand("pause");
  }
  queueScoreEditorSeek(position);
}

async function onScoreCanvasClick(event) {
  if (!event) return;
  updateScoreMainGuideFromClientPoint(event.clientX, event.clientY, false);
  if (isScoreEditorPlaybackMode()) {
    if (scoreMainGuidePoint && Number.isFinite(scoreMainGuidePoint.positionSeconds)) {
      const positionSeconds = Math.max(0, Number(scoreMainGuidePoint.positionSeconds) || 0);
      if (scoreEditorPlaybackState && scoreEditorPlaybackState.playing) {
        await scoreEditorPlaybackCommand("pause");
      }
      await scoreEditorPlaybackCommand("pulse_at", positionSeconds);
    }
    drawScoreCanvas();
    return;
  }
  if (event.target && event.target.classList && event.target.classList.contains("score-staff-edit-btn")) {
    return;
  }
  openScoreStaffEditorFromCanvasPoint(event.clientX, event.clientY);
}

function onScoreCanvasContextMenu(event) {
  if (!event) return false;
  event.preventDefault();
  if (isScoreEditorPlaybackMode()) {
    updateScoreMainGuideFromClientPoint(event.clientX, event.clientY, true);
    return false;
  }
  if (!scoreEditing) {
    return false;
  }
  openScoreStaffEditorFromCanvasPoint(event.clientX, event.clientY);
  return false;
}

function onScoreCanvasMove(event) {
  if (!event) return;
  updateScoreMainGuideFromClientPoint(event.clientX, event.clientY, true);
}

function onScoreCanvasLeave(_event) {
  if (!scoreEditing) {
    return;
  }
  ensureScoreMainGuidePoint();
  drawScoreCanvas();
}

function scoreEventAbsoluteSortValue(event) {
  return scoreEventAbsoluteStartBeat(event, scoreStorageBeatsPerPage(scoreEditing || {}));
}

function sortScoreEvents() {
  if (!scoreEditing || !Array.isArray(scoreEditing.events)) {
    return;
  }
  scoreEditing.events.sort((a, b) => {
    const diff = scoreEventAbsoluteSortValue(a) - scoreEventAbsoluteSortValue(b);
    if (Math.abs(diff) > 0.0001) {
      return diff;
    }
    return String(a.id || "").localeCompare(String(b.id || ""));
  });
}

function nextScoreEventId() {
  const scoreId = scoreEditing && scoreEditing.id ? scoreEditing.id : "score";
  return `${scoreId}-evt-${Date.now()}-${Math.floor(Math.random() * 100000)}`;
}

function ensureScoreStaffModal() {
  if (scoreStaffEditorModal) {
    return;
  }
  const modalElement = document.getElementById("scoreStaffEditorModal");
  if (!modalElement) {
    return;
  }
  scoreStaffEditorModal = new bootstrap.Modal(modalElement);
  modalElement.addEventListener("shown.bs.modal", () => {
    drawScoreStaffEditorCanvas();
    draw();
  });
  modalElement.addEventListener("hidden.bs.modal", () => {
    scoreStaffEditing = null;
    scoreStaffGeometry = null;
    scoreStaffGuidePoint = null;
    scoreStaffEditMode = "add";
    scoreStaffMappingPreviewEnabled = false;
    refreshScoreStaffMappingPreviewToggle();
    clearScoreStaffMappingPreview();
    if (!isScoreEditorPlaybackMode()) {
      scoreEditorPlaybackCommand("set_visual", false).catch(() => null);
    }
    const touchControls = document.getElementById("scoreStaffTouchControls");
    if (touchControls && touchControls.style) {
      touchControls.style.removeProperty("top");
      touchControls.style.removeProperty("bottom");
    }
    drawScoreCanvas();
    draw();
  });
}

function syncScoreStaffNoteTypeOptions() {
  const select = document.getElementById("scoreStaffNoteType");
  if (!select) {
    return;
  }
  const previous = select.value;
  select.innerHTML = "";
  const types = (scoreCatalog && scoreCatalog.note_types) || [];
  types.forEach((item) => {
    select.add(new Option(item.label, item.key));
  });
  if (types.length === 0) {
    return;
  }
  const defaultValue = types.some((item) => item.key === "quarter") ? "quarter" : types[0].key;
  select.value = previous && types.some((item) => item.key === previous) ? previous : defaultValue;
  refreshScoreStaffAccidentalControl();
}

function syncScoreStaffAccidentalOptions() {
  const select = document.getElementById("scoreStaffAccidental");
  if (!select) {
    return;
  }
  const previous = normalizeScoreAccidental(select.value, "natural");
  select.innerHTML = "";
  const options = Array.isArray(scoreCatalog && scoreCatalog.accidental_options)
    ? scoreCatalog.accidental_options
    : [];
  const fallbackOptions = [
    { key: "natural", label: "Natural" },
    { key: "flat", label: "Bemol" },
    { key: "sharp", label: "Sostenido" }
  ];
  const source = options.length > 0 ? options : fallbackOptions;
  source.forEach((item) => {
    const key = normalizeScoreAccidental(item && item.key, "natural");
    const label = String(item && item.label ? item.label : key);
    select.add(new Option(label, key));
  });
  const valid = Array.from(select.options).map((option) => option.value);
  select.value = valid.includes(previous) ? previous : "natural";
  refreshScoreStaffAccidentalControl();
}

function scoreStaffSelectedAccidental() {
  const select = document.getElementById("scoreStaffAccidental");
  if (!select) {
    return "natural";
  }
  return normalizeScoreAccidental(select.value, "natural");
}

function refreshScoreStaffAccidentalControl() {
  const noteTypeSelect = document.getElementById("scoreStaffNoteType");
  const accidentalSelect = document.getElementById("scoreStaffAccidental");
  if (!noteTypeSelect || !accidentalSelect) {
    return;
  }
  const noteType = String(noteTypeSelect.value || "quarter");
  const noteInfo = scoreTypeMap()[noteType] || { is_rest: false };
  accidentalSelect.disabled = Boolean(noteInfo.is_rest);
  if (noteInfo.is_rest) {
    accidentalSelect.value = "natural";
  }
}

function setScoreStaffEditMode(mode) {
  if (mode === "delete") {
    scoreStaffEditMode = "delete";
  } else if (mode === "flip") {
    scoreStaffEditMode = "flip";
  } else {
    scoreStaffEditMode = "add";
  }
  const addButton = document.getElementById("scoreStaffModeAdd");
  const deleteButton = document.getElementById("scoreStaffModeDelete");
  const flipButton = document.getElementById("scoreStaffModeFlip");
  if (addButton) {
    addButton.classList.toggle("btn-warning", scoreStaffEditMode === "add");
    addButton.classList.toggle("btn-outline-warning", scoreStaffEditMode !== "add");
  }
  if (deleteButton) {
    deleteButton.classList.toggle("btn-danger", scoreStaffEditMode === "delete");
    deleteButton.classList.toggle("btn-outline-danger", scoreStaffEditMode !== "delete");
  }
  if (flipButton) {
    flipButton.classList.toggle("btn-info", scoreStaffEditMode === "flip");
    flipButton.classList.toggle("btn-outline-info", scoreStaffEditMode !== "flip");
  }
}

function refreshScoreStaffMappingPreviewToggle() {
  const button = document.getElementById("scoreStaffMappingPreviewToggle");
  if (!button) {
    return;
  }
  button.classList.toggle("btn-info", scoreStaffMappingPreviewEnabled);
  button.classList.toggle("btn-outline-light", !scoreStaffMappingPreviewEnabled);
}

function toggleScoreStaffMappingPreview() {
  scoreStaffMappingPreviewEnabled = !scoreStaffMappingPreviewEnabled;
  refreshScoreStaffMappingPreviewToggle();
  if (!scoreStaffMappingPreviewEnabled) {
    clearScoreStaffMappingPreview();
    return;
  }
  if (scoreStaffGuidePoint && !scoreStaffGuidePoint.isRest && scoreStaffGeometry) {
    const naturalPitch = scoreNaturalPitch(
      scoreStaffGeometry.anchorPitch,
      Number(scoreStaffGuidePoint.step || 0)
    );
    const previewPitch = scorePitchFromNaturalAndAccidental(
      naturalPitch,
      scoreStaffSelectedAccidental()
    );
    if (Number.isInteger(previewPitch)) {
      queueScoreStaffMappingPreview([previewPitch]);
      return;
    }
  }
  clearScoreStaffMappingPreview();
}

function scoreStaffPreviewPitchFromGuide() {
  if (!scoreStaffMappingPreviewEnabled || !scoreStaffGuidePoint || !scoreStaffGeometry) {
    return [];
  }
  const noteType = String((document.getElementById("scoreStaffNoteType") || {}).value || "quarter");
  const noteInfo = scoreTypeMap()[noteType] || { is_rest: false };
  if (scoreStaffGuidePoint.inAccidentalZone || noteInfo.is_rest || scoreStaffGuidePoint.isRest) {
    return [];
  }
  const naturalPitch = scoreNaturalPitch(
    scoreStaffGeometry.anchorPitch,
    Number(scoreStaffGuidePoint.step || 0)
  );
  const pitch = scorePitchFromNaturalAndAccidental(
    naturalPitch,
    scoreStaffSelectedAccidental()
  );
  if (!Number.isInteger(pitch)) {
    return [];
  }
  return [pitch];
}

function updateScoreStaffMappingPreviewFromGuide() {
  if (!scoreStaffMappingPreviewEnabled) {
    return;
  }
  queueScoreStaffMappingPreview(scoreStaffPreviewPitchFromGuide());
}

function flashScoreStaffMappingPitches(pitches) {
  const normalized = Array.isArray(pitches)
    ? pitches.filter((pitch) => Number.isInteger(pitch))
    : [];
  if (normalized.length === 0) {
    return;
  }
  queueScoreStaffMappingPreview(normalized);
  setTimeout(() => queueScoreStaffMappingPreview([]), 90);
  setTimeout(() => queueScoreStaffMappingPreview(normalized), 180);
  setTimeout(() => queueScoreStaffMappingPreview([]), 270);
}

function triggerScoreStaffInsertedNoteFeedback(event, absoluteBeat) {
  const pitch = Number(event && event.pitch);
  if (!Number.isInteger(pitch)) {
    return;
  }
  flashScoreStaffMappingPitches([pitch]);
  const tempo = Math.max(20, Number(scoreEditing && scoreEditing.tempo) || 120);
  const positionSeconds = Math.max(0, Number(absoluteBeat) || 0) * (60 / tempo);
  setTimeout(() => {
    scoreEditorPlaybackCommand("pulse_at", positionSeconds, { forceScore: true }).catch(() => null);
  }, 320);
}

function scoreEventsForStaffSystem(systemGlobalIndex, staff) {
  if (!scoreEditing || !Array.isArray(scoreEditing.events)) {
    return [];
  }
  const beatsPerPage = scoreStorageBeatsPerPage(scoreEditing);
  const beatsInSystem = scoreBeatsPerSystem(scoreEditing);
  const targetStaff = staff === "bass" ? "bass" : "treble";
  const list = [];
  scoreEditing.events.forEach((event, index) => {
    if (scoreEventStaff(event) !== targetStaff) {
      return;
    }
    const absoluteStartBeat = scoreEventAbsoluteStartBeat(event, beatsPerPage);
    const systemIndex = Math.floor(absoluteStartBeat / Math.max(0.001, beatsInSystem));
    if (systemIndex !== systemGlobalIndex) {
      return;
    }
    list.push({ event, index, absoluteStartBeat });
  });
  return list;
}

function scoreHasOverlappingEventAtPosition(systemGlobalIndex, staff, absoluteBeat, pitch, isRest) {
  const candidates = scoreEventsForStaffSystem(systemGlobalIndex, staff);
  const targetPitch = Number(pitch);
  return candidates.some(({ event, absoluteStartBeat }) => {
    if (Math.abs(Number(absoluteStartBeat) - Number(absoluteBeat)) > 0.0001) {
      return false;
    }
    const noteType = scoreTypeMap()[event.note_type] || { is_rest: false };
    if (isRest) {
      return Boolean(noteType.is_rest);
    }
    if (noteType.is_rest) {
      return false;
    }
    return Number(event.pitch) === targetPitch;
  });
}

function applyScoreStaffLineAccidentalFromGuide() {
  if (
    !scoreEditing
    || !scoreStaffEditing
    || !scoreStaffGeometry
    || !scoreStaffGuidePoint
    || !scoreStaffGuidePoint.inAccidentalZone
  ) {
    return false;
  }
  const accidental = scoreStaffSelectedAccidental();
  const result = scoreApplyStaffLineAccidentalRule(
    scoreEditing,
    scoreStaffEditing.systemGlobalIndex,
    scoreStaffEditing.staff,
    scoreStaffGuidePoint.step,
    accidental
  );
  if (!result.ok) {
    showBanner(result.error || "No se pudo aplicar la alteración de renglón.", "warning");
    return true;
  }
  markScoreEditorPlaybackDirty();
  updateScoreStaffMappingPreviewFromGuide();
  drawScoreStaffEditorCanvas();
  drawScoreCanvas();
  if (isScoreEditorPlaybackMode() || scoreStaffEditing) {
    scoreEditorPlaybackCommand("sync", undefined, { forceScore: true }).catch(() => null);
  }
  showBanner(
    accidental === "natural"
      ? "Se quitó la alteración de renglón."
      : "Alteración aplicada al renglón.",
    "success"
  );
  return true;
}

function openScoreStaffEditor(systemGlobalIndex, staff) {
  if (!scoreEditing || isScoreEditorPlaybackMode()) {
    return;
  }
  ensureScoreStaffModal();
  if (!scoreStaffEditorModal) {
    return;
  }
  syncScoreStaffNoteTypeOptions();
  syncScoreStaffAccidentalOptions();
  const safeStaff = staff === "bass" ? "bass" : "treble";
  scoreStaffEditing = {
    systemGlobalIndex: Math.max(0, Number(systemGlobalIndex) || 0),
    staff: safeStaff
  };
  scoreStaffGuidePoint = null;
  scoreStaffMappingPreviewEnabled = false;
  const title = document.getElementById("scoreStaffEditorTitle");
  if (title) {
    const handLabel = safeStaff === "bass" ? "Mano izquierda" : "Mano derecha";
    title.textContent = `${handLabel} · Renglón ${scoreStaffEditing.systemGlobalIndex + 1}`;
  }
  const info = document.getElementById("scoreStaffEditorInfo");
  if (info) {
    const beats = Number(scoreBeatsPerSystem(scoreEditing) || 0);
    info.textContent = `${beats.toFixed(2)} beats por renglón`;
  }
  setScoreStaffEditMode("add");
  refreshScoreStaffMappingPreviewToggle();
  clearScoreStaffMappingPreview();
  scoreStaffEditorModal.show();
  scoreEditorPlaybackCommand("set_visual", true, { forceScore: true }).catch(() => null);
  window.requestAnimationFrame(() => {
    drawScoreStaffEditorCanvas();
  });
}

function scoreStaffCanvasPoint(clientX, clientY) {
  const canvas = document.getElementById("scoreStaffCanvas");
  if (!canvas) return null;
  const rect = canvas.getBoundingClientRect();
  const logicalWidth = Math.max(1, Number(canvas.dataset.logicalWidth || canvas.clientWidth || 900));
  const logicalHeight = Math.max(1, Number(canvas.dataset.logicalHeight || canvas.clientHeight || 520));
  const normalizedX = Math.max(0, Math.min(1, (clientX - rect.left) / Math.max(1, rect.width)));
  const normalizedY = Math.max(0, Math.min(1, (clientY - rect.top) / Math.max(1, rect.height)));
  return {
    x: normalizedX * logicalWidth,
    y: normalizedY * logicalHeight
  };
}

function scoreStaffGuideTopY() {
  if (!scoreStaffGeometry) {
    return 0;
  }
  return scoreStaffGeometry.staffTop - Math.max(16, scoreStaffGeometry.spacing * 2.2);
}

function scoreStaffGuideBottomY() {
  if (!scoreStaffGeometry) {
    return 0;
  }
  return scoreStaffGeometry.staffBottom + Math.max(16, scoreStaffGeometry.spacing * 2.2);
}

function scoreStaffSnapGuidePoint(rawX, rawY) {
  if (!scoreStaffGeometry) {
    return null;
  }
  const numericRawX = Number(rawX);
  const fallbackX = Number.isFinite(numericRawX) ? numericRawX : scoreStaffGeometry.xLeft;
  const zoneLeft = Number(scoreStaffGeometry.accidentalZoneLeft ?? scoreStaffGeometry.xLeft);
  const zoneRight = Number(scoreStaffGeometry.accidentalZoneRight ?? scoreStaffGeometry.xLeft);
  const inAccidentalZone = fallbackX >= zoneLeft && fallbackX <= zoneRight;
  const clampedX = inAccidentalZone
    ? Math.max(zoneLeft, Math.min(zoneRight, fallbackX))
    : Math.max(scoreStaffGeometry.xLeft, Math.min(scoreStaffGeometry.xRight, fallbackX));
  const topY = scoreStaffGuideTopY();
  const bottomY = scoreStaffGuideBottomY();
  const clampedY = Math.max(topY, Math.min(bottomY, Number(rawY) || (scoreStaffGeometry.staffBottom - 2 * scoreStaffGeometry.spacing)));
  const noteType = String((document.getElementById("scoreStaffNoteType") || {}).value || "quarter");
  const noteInfo = scoreTypeMap()[noteType] || { beats: 1, is_rest: false };
  const ratio = Math.max(
    0,
    Math.min(
      1,
      (clampedX - scoreStaffGeometry.xLeft) / Math.max(1, scoreStaffGeometry.xRight - scoreStaffGeometry.xLeft)
    )
  );
  const rawBeat = ratio * scoreStaffGeometry.beatsInSystem;
  const snap = scoreSnapStepBeatsForEditor(scoreEditing, noteType, scoreTypeMap());
  const snapped = Math.max(0, Math.round(rawBeat / snap) * snap);
  const snappedX = inAccidentalZone
    ? Number(scoreStaffGeometry.accidentalSlotX || ((zoneLeft + zoneRight) / 2))
    : scoreStaffGeometry.xLeft
      + (snapped / Math.max(0.001, scoreStaffGeometry.beatsInSystem))
      * (scoreStaffGeometry.xRight - scoreStaffGeometry.xLeft);
  let snappedY = scoreStaffGeometry.staffBottom - (2 * scoreStaffGeometry.spacing);
  let steps = 4;
  if (!noteInfo.is_rest || inAccidentalZone) {
    steps = Math.round((scoreStaffGeometry.staffBottom - clampedY) / (scoreStaffGeometry.spacing / 2));
    snappedY = scoreStaffGeometry.staffBottom - steps * (scoreStaffGeometry.spacing / 2);
  }
  return {
    x: snappedX,
    y: snappedY,
    rawX: clampedX,
    rawY: clampedY,
    step: steps,
    isRest: Boolean(noteInfo.is_rest),
    inAccidentalZone
  };
}

function updateScoreStaffGuideFromClientPoint(clientX, clientY, redraw = true) {
  if (!scoreStaffGeometry) {
    return;
  }
  const point = scoreStaffCanvasPoint(clientX, clientY);
  if (!point) {
    return;
  }
  const snapped = scoreStaffSnapGuidePoint(point.x, point.y);
  if (!snapped) {
    return;
  }
  scoreStaffGuidePoint = snapped;
  if (redraw) {
    drawScoreStaffEditorCanvas();
  }
}

function ensureScoreStaffGuidePoint() {
  if (!scoreStaffGeometry) {
    return;
  }
  if (!scoreStaffGuidePoint) {
    const centerX = (scoreStaffGeometry.xLeft + scoreStaffGeometry.xRight) / 2;
    const centerY = scoreStaffGeometry.staffBottom - 2 * scoreStaffGeometry.spacing;
    scoreStaffGuidePoint = scoreStaffSnapGuidePoint(centerX, centerY);
    return;
  }
  scoreStaffGuidePoint = scoreStaffSnapGuidePoint(scoreStaffGuidePoint.rawX, scoreStaffGuidePoint.rawY);
}

function positionScoreStaffTouchControls() {
  const controls = document.getElementById("scoreStaffTouchControls");
  const canvas = document.getElementById("scoreStaffCanvas");
  if (!controls || !canvas || !controls.style || !scoreStaffGeometry) {
    return;
  }
  const logicalHeight = Math.max(
    1,
    Number(canvas.dataset.logicalHeight || canvas.clientHeight || 0)
  );
  const controlsRect = typeof controls.getBoundingClientRect === "function"
    ? controls.getBoundingClientRect()
    : null;
  const measuredHeight = Math.max(
    Number(controlsRect && controlsRect.height) || 0,
    Number(controls.offsetHeight) || 0
  );
  const controlsHeight = Math.max(132, measuredHeight);
  const staffBottom = Number(scoreStaffGeometry.staffBottom) || 0;
  const freeBelow = Math.max(0, logicalHeight - staffBottom);
  const preferredTop = staffBottom + Math.max(8, (freeBelow - controlsHeight) * 0.5);
  const minTop = 8;
  const maxTop = Math.max(minTop, logicalHeight - controlsHeight - 8);
  const top = Math.max(minTop, Math.min(maxTop, preferredTop));
  controls.style.top = `${top}px`;
  controls.style.bottom = "auto";
}

function scoreStaffGuideCurrentBeat(guide, geometry) {
  if (!guide || !geometry) {
    return 0;
  }
  if (guide.inAccidentalZone) {
    return 0;
  }
  const ratio = Math.max(
    0,
    Math.min(
      1,
      (Number(guide.x) - Number(geometry.xLeft))
      / Math.max(1, Number(geometry.xRight) - Number(geometry.xLeft))
    )
  );
  return ratio * Math.max(0.001, Number(geometry.beatsInSystem) || 0);
}

function scoreStaffGuideShiftRawPoint(guide, geometry, deltaBeat, deltaStep) {
  if (!guide || !geometry) {
    return null;
  }
  const safeDeltaBeat = Number(deltaBeat) || 0;
  const safeDeltaStep = Number(deltaStep) || 0;
  const beatsInSystem = Math.max(0.001, Number(geometry.beatsInSystem) || 0);
  const currentBeat = scoreStaffGuideCurrentBeat(guide, geometry);
  const nextBeat = Math.max(0, Math.min(beatsInSystem, currentBeat + safeDeltaBeat));
  const targetRawX = (
    safeDeltaBeat === 0 && guide.inAccidentalZone
      ? Number(guide.rawX)
      : Number(geometry.xLeft)
        + (nextBeat / beatsInSystem)
        * (Number(geometry.xRight) - Number(geometry.xLeft))
  );
  const currentStep = Number(guide.step || 0);
  const targetStep = currentStep + safeDeltaStep;
  const targetRawY = Number(geometry.staffBottom) - targetStep * (Number(geometry.spacing) / 2);
  return {
    rawX: targetRawX,
    rawY: targetRawY
  };
}

function scoreStaffGuideClientPoint() {
  const canvas = document.getElementById("scoreStaffCanvas");
  if (!canvas || !scoreStaffGuidePoint || !scoreStaffGeometry) {
    return null;
  }
  const rect = canvas.getBoundingClientRect();
  const logicalWidth = Math.max(1, Number(canvas.dataset.logicalWidth || canvas.clientWidth || 900));
  const logicalHeight = Math.max(1, Number(canvas.dataset.logicalHeight || canvas.clientHeight || 520));
  const normalizedX = Math.max(0, Math.min(1, Number(scoreStaffGuidePoint.x || 0) / logicalWidth));
  const normalizedY = Math.max(0, Math.min(1, Number(scoreStaffGuidePoint.y || 0) / logicalHeight));
  return {
    clientX: rect.left + normalizedX * Math.max(1, rect.width),
    clientY: rect.top + normalizedY * Math.max(1, rect.height)
  };
}

function moveScoreStaffGuide(deltaBeat, deltaStep) {
  if (!scoreStaffEditing || !scoreStaffGeometry || isScoreEditorPlaybackMode()) {
    return false;
  }
  ensureScoreStaffGuidePoint();
  if (!scoreStaffGuidePoint) {
    return false;
  }
  const shifted = scoreStaffGuideShiftRawPoint(
    scoreStaffGuidePoint,
    scoreStaffGeometry,
    deltaBeat,
    deltaStep
  );
  if (!shifted) {
    return false;
  }
  const snapped = scoreStaffSnapGuidePoint(shifted.rawX, shifted.rawY);
  if (!snapped) {
    return false;
  }
  scoreStaffGuidePoint = snapped;
  drawScoreStaffEditorCanvas();
  return true;
}

function moveScoreStaffGuideDirection(direction) {
  if (direction === "left") {
    moveScoreStaffGuide(-1, 0);
    return;
  }
  if (direction === "right") {
    moveScoreStaffGuide(1, 0);
    return;
  }
  if (direction === "up") {
    moveScoreStaffGuide(0, 1);
    return;
  }
  if (direction === "down") {
    moveScoreStaffGuide(0, -1);
  }
}

function drawScoreStaffGuide(context) {
  if (!scoreStaffGeometry || !scoreStaffGuidePoint) {
    return;
  }
  context.save();
  context.strokeStyle = "rgba(120, 120, 120, 0.9)";
  context.lineWidth = 1;
  context.setLineDash([5, 4]);
  context.beginPath();
  context.moveTo(scoreStaffGuidePoint.x, scoreStaffGuideTopY());
  context.lineTo(scoreStaffGuidePoint.x, scoreStaffGuideBottomY());
  context.stroke();
  context.beginPath();
  const horizontalLeft = scoreStaffGuidePoint.inAccidentalZone
    ? Number(scoreStaffGeometry.accidentalZoneLeft ?? scoreStaffGeometry.xLeft)
    : scoreStaffGeometry.xLeft;
  context.moveTo(horizontalLeft, scoreStaffGuidePoint.y);
  context.lineTo(scoreStaffGeometry.xRight, scoreStaffGuidePoint.y);
  context.stroke();
  context.setLineDash([]);
  context.fillStyle = "rgba(110, 110, 110, 0.95)";
  context.beginPath();
  context.arc(scoreStaffGuidePoint.x, scoreStaffGuidePoint.y, 2.8, 0, Math.PI * 2);
  context.fill();
  context.restore();
}

function drawScoreStaffEditorCanvas() {
  if (!scoreEditing || !scoreStaffEditing) {
    return;
  }
  const canvas = document.getElementById("scoreStaffCanvas");
  if (!canvas) {
    return;
  }
  const context = canvas.getContext("2d");
  if (!context) {
    return;
  }
  const width = Math.max(1, Math.round(canvas.clientWidth || 920));
  const height = Math.max(1, Math.round(canvas.clientHeight || 360));
  const dpr = Math.max(1, Number(window.devicePixelRatio) || 1);
  const backingWidth = Math.max(1, Math.round(width * dpr));
  const backingHeight = Math.max(1, Math.round(height * dpr));
  if (canvas.width !== backingWidth) canvas.width = backingWidth;
  if (canvas.height !== backingHeight) canvas.height = backingHeight;
  canvas.dataset.logicalWidth = String(width);
  canvas.dataset.logicalHeight = String(height);
  context.setTransform(dpr, 0, 0, dpr, 0, 0);
  context.clearRect(0, 0, width, height);
  context.fillStyle = "#ffffff";
  context.fillRect(0, 0, width, height);

  const beatsInSystem = Math.max(1, scoreBeatsPerSystem(scoreEditing));
  const staff = scoreStaffEditing.staff === "bass" ? "bass" : "treble";
  const anchorPitch = scoreStaffAnchorPitch(scoreEditing, staff);
  const events = scoreEventsForStaffSystem(scoreStaffEditing.systemGlobalIndex, staff);
  const staffLineRules = scoreStaffLineAccidentalRulesForSystem(
    scoreEditing,
    scoreStaffEditing.systemGlobalIndex,
    staff
  );
  let minStep = 0;
  let maxStep = 8;
  events.forEach(({ event }) => {
    const info = scoreTypeMap()[event.note_type] || { is_rest: false };
    if (info.is_rest) {
      return;
    }
    const step = scoreStepsFromPitch(
      anchorPitch,
      scoreDisplayPitchForEvent(event, anchorPitch)
    );
    minStep = Math.min(minStep, step);
    maxStep = Math.max(maxStep, step);
  });
  staffLineRules.forEach((staffLineRule) => {
    const ruleStep = Math.trunc(Number(staffLineRule.step) || 0);
    minStep = Math.min(minStep, ruleStep);
    maxStep = Math.max(maxStep, ruleStep);
  });
  const topReserve = Math.max(0, maxStep - 8) / 2 + 0.7;
  const bottomReserve = Math.max(0, -minStep) / 2 + 0.7;
  const totalUnits = Math.max(8, topReserve + 4 + bottomReserve);
  const xRight = width - 26;
  const staffLineLeft = Math.max(34, Math.round(width * 0.06));
  const clefSlotWidth = Math.max(28, Math.min(42, Math.round((xRight - staffLineLeft) * 0.11)));
  const xLeft = Math.max(staffLineLeft + 18, Math.min(xRight - 100, staffLineLeft + clefSlotWidth));
  const accidentalZoneLeft = staffLineLeft;
  const accidentalZoneRight = Math.max(accidentalZoneLeft + 6, xLeft - Math.max(6, clefSlotWidth * 0.2));
  const accidentalSlotX = accidentalZoneRight - Math.max(6, clefSlotWidth * 0.18);
  const availableHeight = Math.max(80, height - 46);
  const spacing = Math.max(2, Math.min(18, availableHeight / totalUnits));
  const usedHeight = totalUnits * spacing;
  const slack = Math.max(0, availableHeight - usedHeight);
  let staffTop = 22 + slack * 0.5 + topReserve * spacing;
  let staffBottom = staffTop + 4 * spacing;
  const coarsePointer = (
    typeof window !== "undefined"
    && window
    && typeof window.matchMedia === "function"
    && window.matchMedia("(pointer: coarse)").matches
  );
  if (coarsePointer) {
    const minimumBottomGap = 150;
    const currentBottomGap = height - staffBottom;
    if (currentBottomGap < minimumBottomGap) {
      const shiftUp = Math.min(
        Math.max(0, staffTop - 8),
        minimumBottomGap - currentBottomGap
      );
      staffTop -= shiftUp;
      staffBottom -= shiftUp;
    }
  }
  const middleY = (staffTop + staffBottom) / 2;
  const staffLineWidth = 1.2;
  const showDurationLines = shouldShowScoreNoteDurationLine();

  context.strokeStyle = "#505050";
  context.lineWidth = staffLineWidth;
  for (let line = 0; line < 5; line += 1) {
    const y = staffTop + line * spacing;
    context.beginPath();
    context.moveTo(staffLineLeft, y);
    context.lineTo(xRight, y);
    context.stroke();
  }

  drawClefOnStaff(
    context,
    staffLineLeft + (clefSlotWidth * 0.52),
    middleY,
    staff === "bass" ? normalizeClef(scoreEditing.lower_clef, "fa") : normalizeClef(scoreEditing.upper_clef, "sol"),
    scoreSymbolSizeScaleFactor()
  );
  const staffLineAccidentalXByStep = scoreStaffLineAccidentalXByStep(
    staffLineRules,
    accidentalSlotX,
    spacing,
    scoreSymbolSizeScaleFactor()
  );
  staffLineRules.forEach((staffLineRule) => {
    const step = Math.trunc(Number(staffLineRule.step) || 0);
    drawScoreStaffLineAccidentalSymbol(context, {
      accidental: staffLineRule.accidental,
      x: Number(staffLineAccidentalXByStep.get(step) || accidentalSlotX),
      y: staffBottom - step * (spacing / 2),
      spacing,
      symbolScale: scoreSymbolSizeScaleFactor(),
      tintColor: "#2b6cb0"
    });
  });

  const beatsPerMeasure = Math.max(1, beatsPerMeasureFromSignature(scoreEditing.time_signature));
  const totalBeats = Math.max(1, Math.round(beatsInSystem));
  for (let beat = 0; beat <= totalBeats; beat += 1) {
    const ratio = beat / totalBeats;
    const x = xLeft + ratio * (xRight - xLeft);
    context.strokeStyle = beat % Math.max(1, Math.round(beatsPerMeasure)) === 0 ? "#7a7a7a" : "#cfcfcf";
    if (context.strokeStyle === "#cfcfcf") context.setLineDash([2, 3]); else context.setLineDash([]);
    context.beginPath();
    context.moveTo(x, staffTop);
    context.lineTo(x, staffBottom);
    context.stroke();
  }
  context.setLineDash([]);

  const selectedNoteType = String((document.getElementById("scoreStaffNoteType") || {}).value || "quarter");
  const snapStep = scoreSnapStepBeatsForEditor(scoreEditing, selectedNoteType, scoreTypeMap());
  drawScoreClickZones(context, [{
    top: staffTop - Math.max(16, spacing * 2.2),
    bottom: staffBottom + Math.max(16, spacing * 2.2),
    xLeft,
    xRight,
    spacing,
    trebleBottom: staffBottom,
    bassBottom: staffBottom
  }], {
    beatsInSystem,
    snapStep
  });

  if (showDurationLines) {
    const activeColors = getScoreHighlightColors();
    const lineColor = scoreDurationLineColorForStaff(staff, activeColors);
    const systemStart = scoreStaffEditing.systemGlobalIndex * beatsInSystem;
    const systemEnd = systemStart + beatsInSystem;
    context.save();
    context.strokeStyle = lineColor;
    context.lineWidth = Math.max(1.5, staffLineWidth * 3);
    context.lineCap = "round";
    events.forEach(({ event, absoluteStartBeat }) => {
      const noteType = scoreTypeMap()[event.note_type] || { is_rest: false, beats: 1 };
      if (noteType.is_rest) {
        return;
      }
      const eventEnd = absoluteStartBeat + scoreEventDurationBeats(event, noteType);
      const segmentStart = Math.max(systemStart, absoluteStartBeat);
      const segmentEnd = Math.min(systemEnd, eventEnd);
      if (!(segmentEnd > segmentStart)) {
        return;
      }
      const startRatio = (segmentStart - systemStart) / Math.max(0.001, beatsInSystem);
      const endRatio = (segmentEnd - systemStart) / Math.max(0.001, beatsInSystem);
      const xStart = xLeft + startRatio * (xRight - xLeft);
      const xEnd = xLeft + endRatio * (xRight - xLeft);
      if (!(xEnd > xStart + 0.2)) {
        return;
      }
      const stepFromBottom = scoreStepsFromPitch(
        anchorPitch,
        scoreDisplayPitchForEvent(event, anchorPitch)
      );
      const y = staffBottom - stepFromBottom * (spacing / 2);
      context.beginPath();
      context.moveTo(xStart, y);
      context.lineTo(xEnd, y);
      context.stroke();
    });
    context.restore();
  }

  events.forEach(({ event, absoluteStartBeat }) => {
    const noteType = scoreTypeMap()[event.note_type] || { is_rest: false };
    const beat = absoluteStartBeat - scoreStaffEditing.systemGlobalIndex * beatsInSystem;
    const ratio = beat / Math.max(0.001, beatsInSystem);
    const x = xLeft + ratio * (xRight - xLeft);
    if (noteType.is_rest) {
      drawScoreSymbol(
        context,
        scoreSymbolKeyForNoteType(event.note_type, true),
        x,
        middleY,
        Math.max(16, spacing * 3.2),
        () => {
          context.fillStyle = "#6d2fb8";
          context.font = "bold 11px Segoe UI";
          context.fillText("R", x - 3, middleY + 3);
        }
      );
      return;
    }
    const accidental = scoreAccidentalFromEvent(event);
    const stepFromBottom = scoreStepsFromPitch(
      anchorPitch,
      scoreDisplayPitchForEvent(event, anchorPitch)
    );
    const y = staffBottom - stepFromBottom * (spacing / 2);
    const stemDown = scoreEventStemDown(event, stepFromBottom);
    drawLedgerLines(
      context,
      x,
      {
        spacing,
        trebleBottom: staffBottom,
        bassBottom: staffBottom
      },
      stepFromBottom,
      "treble",
      scoreSymbolSizeScaleFactor()
    );
    drawScoreSymbol(
      context,
      scoreSymbolKeyForNoteType(event.note_type, false),
      x,
      y,
      Math.max(18, spacing * 4.2),
      () => {
        context.fillStyle = "#111111";
        context.beginPath();
        context.ellipse(x, y, 5, 4, 0, 0, Math.PI * 2);
        context.fill();
        context.strokeStyle = "#111111";
        context.lineWidth = 1.2;
        const stemLength = Math.max(16, spacing * 3.2);
        if (stemDown) {
          context.beginPath();
          context.moveTo(x - 5, y - 1);
          context.lineTo(x - 5, y + stemLength);
          context.stroke();
        } else {
          context.beginPath();
          context.moveTo(x + 5, y + 1);
          context.lineTo(x + 5, y - stemLength);
          context.stroke();
        }
      },
      {
        flipVertical: stemDown,
        anchorXRatio: SCORE_NOTE_HEAD_ANCHOR_RATIO.x,
        anchorYRatio: SCORE_NOTE_HEAD_ANCHOR_RATIO.y
      }
    );
    if (accidental !== "natural") {
      const accidentalSymbolKey = scoreSymbolKeyForAccidental(accidental);
      if (accidentalSymbolKey) {
        let accidentalX = x - Math.max(8, spacing * 1.1);
        const rowRule = scoreStaffLineAccidentalRuleForStep(
          scoreEditing,
          scoreStaffEditing.systemGlobalIndex,
          staff,
          stepFromBottom
        );
        if (rowRule) {
          const ruleStep = Math.trunc(Number(rowRule.step) || 0);
          const rowX = staffLineAccidentalXByStep.has(ruleStep)
            ? Number(staffLineAccidentalXByStep.get(ruleStep))
            : accidentalSlotX;
          const ruleY = staffBottom - Number(rowRule.step || 0) * (spacing / 2);
          const resolved = scoreResolveAccidentalCollisionX({
            noteX: accidentalX,
            noteY: y,
            rowX,
            rowY: ruleY,
            noteHeadX: x,
            spacing,
            symbolScale: scoreSymbolSizeScaleFactor()
          });
          accidentalX = resolved.noteX;
        }
        drawScoreSymbol(
          context,
          accidentalSymbolKey,
          accidentalX,
          y,
          Math.max(16, spacing * 2.8),
          () => {
            context.save();
            context.fillStyle = "#111111";
            context.font = `bold ${Math.max(14, spacing * 2.2)}px Segoe UI`;
            context.textAlign = "center";
            context.textBaseline = "middle";
            context.fillText(accidental === "flat" ? "♭" : "♯", accidentalX, y);
            context.restore();
          },
          {
            anchorXRatio: 0.5,
            anchorYRatio: 0.54
          }
        );
      }
    }
  });

  scoreStaffGeometry = {
    xLeft,
    xRight,
    accidentalZoneLeft,
    accidentalZoneRight,
    accidentalSlotX,
    spacing,
    beatsInSystem,
    staffTop,
    staffBottom,
    anchorPitch,
    systemGlobalIndex: scoreStaffEditing.systemGlobalIndex,
    staff
  };
  ensureScoreStaffGuidePoint();
  positionScoreStaffTouchControls();
  drawScoreStaffGuide(context);
  updateScoreStaffMappingPreviewFromGuide();
}

function addScoreEventFromStaffCanvas(clientX, clientY) {
  if (!scoreEditing || !scoreStaffEditing || !scoreStaffGeometry) {
    return;
  }
  updateScoreStaffGuideFromClientPoint(clientX, clientY, false);
  const guide = scoreStaffGuidePoint;
  if (!guide) {
    return;
  }
  if (guide.inAccidentalZone) {
    applyScoreStaffLineAccidentalFromGuide();
    return;
  }
  const noteType = String((document.getElementById("scoreStaffNoteType") || {}).value || "quarter");
  const types = scoreTypeMap();
  const noteInfo = types[noteType] || { beats: 1, is_rest: false };
  const snap = scoreSnapStepBeatsForEditor(scoreEditing, noteType, types);
  const ratio = Math.max(
    0,
    Math.min(
      1,
      (guide.x - scoreStaffGeometry.xLeft) / Math.max(1, scoreStaffGeometry.xRight - scoreStaffGeometry.xLeft)
    )
  );
  const snapped = Math.round((ratio * scoreStaffGeometry.beatsInSystem) / snap) * snap;
  const absoluteBeat = scoreStaffGeometry.systemGlobalIndex * scoreStaffGeometry.beatsInSystem + Math.max(0, snapped);
  const stored = scoreStoredPositionFromAbsoluteBeat(scoreEditing, absoluteBeat);
  let pitch = null;
  let accidental = null;
  let stemDown = null;
  if (!noteInfo.is_rest) {
    const steps = Number(guide.step || 0);
    const naturalPitch = scoreNaturalPitch(scoreStaffGeometry.anchorPitch, steps);
    const rowRule = scoreStaffLineAccidentalRuleForStep(
      scoreEditing,
      scoreStaffGeometry.systemGlobalIndex,
      scoreStaffGeometry.staff,
      steps
    );
    accidental = rowRule ? rowRule.accidental : scoreStaffSelectedAccidental();
    pitch = scorePitchFromNaturalAndAccidental(naturalPitch, accidental);
    if (!Number.isInteger(pitch)) {
      showBanner("La alteración seleccionada no aplica a esa nota.", "warning");
      return;
    }
    stemDown = scoreStemDownFromStep(steps);
  }
  const hasOverlap = scoreHasOverlappingEventAtPosition(
    scoreStaffGeometry.systemGlobalIndex,
    scoreStaffGeometry.staff,
    absoluteBeat,
    pitch,
    noteInfo.is_rest
  );
  if (hasOverlap) {
    showBanner("Ya existe un evento en esa posición.", "warning");
    return;
  }
  scoreEditing.events = scoreEditing.events || [];
  const createdEvent = {
    id: nextScoreEventId(),
    page: stored.page,
    start_beat: stored.startBeat,
    duration_beats: Number((noteInfo.beats || 1).toFixed(4)),
    note_type: noteType,
    staff: scoreStaffGeometry.staff,
    pitch,
    accidental,
    stem_down: stemDown,
    velocity: 84
  };
  scoreEditing.events.push(createdEvent);
  sortScoreEvents();
  markScoreEditorPlaybackDirty();
  drawScoreStaffEditorCanvas();
  drawScoreCanvas();
  if (!noteInfo.is_rest && Number.isInteger(pitch)) {
    triggerScoreStaffInsertedNoteFeedback(createdEvent, absoluteBeat);
  } else if (isScoreEditorPlaybackMode() || scoreStaffEditing) {
    scoreEditorPlaybackCommand("sync", undefined, { forceScore: true }).catch(() => null);
  }
}

function deleteScoreEventFromStaffCanvas(clientX, clientY) {
  const closest = findClosestScoreStaffEventIndex(clientX, clientY, {
    includeRests: true
  });
  if (closest < 0 || !scoreEditing || !Array.isArray(scoreEditing.events)) {
    return;
  }
  scoreEditing.events.splice(closest, 1);
  sortScoreEvents();
  markScoreEditorPlaybackDirty();
  drawScoreStaffEditorCanvas();
  drawScoreCanvas();
  if (isScoreEditorPlaybackMode() || scoreStaffEditing) {
    scoreEditorPlaybackCommand("sync", undefined, { forceScore: true }).catch(() => null);
  }
}

function findClosestScoreStaffEventIndex(clientX, clientY, options = {}) {
  if (!scoreEditing || !scoreStaffEditing || !scoreStaffGeometry || !Array.isArray(scoreEditing.events)) {
    return -1;
  }
  const point = scoreStaffCanvasPoint(clientX, clientY);
  if (!point) {
    return -1;
  }
  const includeRests = options.includeRests !== false;
  const candidates = scoreEventsForStaffSystem(scoreStaffGeometry.systemGlobalIndex, scoreStaffGeometry.staff);
  if (candidates.length === 0) {
    return -1;
  }
  let closest = -1;
  let minDistance = 18;
  candidates.forEach(({ event, index, absoluteStartBeat }) => {
    const beat = absoluteStartBeat - scoreStaffGeometry.systemGlobalIndex * scoreStaffGeometry.beatsInSystem;
    const sx = scoreStaffGeometry.xLeft
      + (beat / Math.max(0.001, scoreStaffGeometry.beatsInSystem))
      * (scoreStaffGeometry.xRight - scoreStaffGeometry.xLeft);
    const noteType = scoreTypeMap()[event.note_type] || { is_rest: false };
    if (!includeRests && noteType.is_rest) {
      return;
    }
    let sy = scoreStaffGeometry.staffBottom - 2 * scoreStaffGeometry.spacing;
    if (!noteType.is_rest) {
      const displayPitch = scoreDisplayPitchForEvent(event, scoreStaffGeometry.anchorPitch);
      sy = scoreStaffGeometry.staffBottom
        - scoreStepsFromPitch(scoreStaffGeometry.anchorPitch, displayPitch)
        * (scoreStaffGeometry.spacing / 2);
    }
    const distance = Math.hypot(sx - point.x, sy - point.y);
    if (distance < minDistance) {
      minDistance = distance;
      closest = index;
    }
  });
  return closest;
}

function toggleScoreEventStemFromStaffCanvas(clientX, clientY) {
  const closest = findClosestScoreStaffEventIndex(clientX, clientY, {
    includeRests: false
  });
  if (closest < 0 || !scoreEditing || !Array.isArray(scoreEditing.events)) {
    return;
  }
  const event = scoreEditing.events[closest];
  if (!event) {
    return;
  }
  const noteType = scoreTypeMap()[event.note_type] || { is_rest: false };
  if (noteType.is_rest) {
    return;
  }
  const step = scoreStepsFromPitch(
    scoreStaffGeometry.anchorPitch,
    scoreDisplayPitchForEvent(event, scoreStaffGeometry.anchorPitch)
  );
  const currentStemDown = scoreEventStemDown(event, step);
  event.stem_down = !currentStemDown;
  markScoreEditorPlaybackDirty();
  drawScoreStaffEditorCanvas();
  drawScoreCanvas();
  if (isScoreEditorPlaybackMode() || scoreStaffEditing) {
    scoreEditorPlaybackCommand("sync", undefined, { forceScore: true }).catch(() => null);
  }
}

function updateScoreEventAccidentalFromStaffCanvas(clientX, clientY) {
  const closest = findClosestScoreStaffEventIndex(clientX, clientY, {
    includeRests: false
  });
  if (closest < 0 || !scoreEditing || !Array.isArray(scoreEditing.events)) {
    return false;
  }
  const event = scoreEditing.events[closest];
  if (!event) {
    return false;
  }
  const noteType = scoreTypeMap()[event.note_type] || { is_rest: false };
  if (noteType.is_rest) {
    return false;
  }
  const targetAccidental = scoreStaffSelectedAccidental();
  const displayPitch = scoreDisplayPitchForEvent(event, scoreStaffGeometry.anchorPitch);
  const targetPitch = scorePitchFromNaturalAndAccidental(displayPitch, targetAccidental);
  if (!Number.isInteger(targetPitch)) {
    showBanner("La alteración seleccionada no aplica a esa nota.", "warning");
    return true;
  }
  const beatsPerPage = scoreStorageBeatsPerPage(scoreEditing);
  const targetStart = scoreEventAbsoluteStartBeat(event, beatsPerPage);
  const targetStaff = scoreEventStaff(event);
  const targetSystem = scoreEventSystemIndex(scoreEditing, event);
  const targetStep = scoreStepsFromPitch(scoreStaffGeometry.anchorPitch, displayPitch);
  const rowRule = scoreStaffLineAccidentalRuleForStep(
    scoreEditing,
    targetSystem,
    targetStaff,
    targetStep
  );
  const shouldOverride = Boolean(rowRule && rowRule.accidental !== targetAccidental);
  const conflict = scoreEditing.events.some((otherEvent, otherIndex) => {
    if (otherIndex === closest) {
      return false;
    }
    const otherType = scoreTypeMap()[otherEvent.note_type] || { is_rest: false };
    if (otherType.is_rest) {
      return false;
    }
    if (scoreEventStaff(otherEvent) !== targetStaff) {
      return false;
    }
    const otherStart = scoreEventAbsoluteStartBeat(otherEvent, beatsPerPage);
    if (Math.abs(otherStart - targetStart) > 0.0001) {
      return false;
    }
    return Number(otherEvent.pitch) === targetPitch;
  });
  if (conflict) {
    showBanner("Ya existe una nota con esa alteración en el mismo tiempo.", "warning");
    return true;
  }
  const currentAccidental = scoreAccidentalFromEvent(event);
  const currentOverride = event.accidental_override === true;
  if (
    Number(event.pitch) === targetPitch
    && currentAccidental === targetAccidental
    && currentOverride === shouldOverride
  ) {
    return true;
  }
  event.pitch = targetPitch;
  event.accidental = targetAccidental;
  if (shouldOverride) {
    event.accidental_override = true;
  } else {
    delete event.accidental_override;
  }
  markScoreEditorPlaybackDirty();
  drawScoreStaffEditorCanvas();
  drawScoreCanvas();
  triggerScoreStaffInsertedNoteFeedback(event, targetStart);
  return true;
}

function applyScoreStaffPrimaryAction(clientX, clientY) {
  if (scoreStaffEditMode === "delete") {
    deleteScoreEventFromStaffCanvas(clientX, clientY);
    return;
  }
  if (scoreStaffEditMode === "flip") {
    toggleScoreEventStemFromStaffCanvas(clientX, clientY);
    return;
  }
  if (scoreStaffGuidePoint && scoreStaffGuidePoint.inAccidentalZone) {
    applyScoreStaffLineAccidentalFromGuide();
    return;
  }
  const currentNoteType = String((document.getElementById("scoreStaffNoteType") || {}).value || "quarter");
  const currentInfo = scoreTypeMap()[currentNoteType] || { is_rest: false };
  if (!currentInfo.is_rest && updateScoreEventAccidentalFromStaffCanvas(clientX, clientY)) {
    return;
  }
  addScoreEventFromStaffCanvas(clientX, clientY);
}

function applyScoreStaffGuidePrimaryAction() {
  if (isScoreEditorPlaybackMode() || !scoreStaffEditing || !scoreStaffGeometry) {
    return;
  }
  ensureScoreStaffGuidePoint();
  if (!scoreStaffGuidePoint) {
    return;
  }
  const point = scoreStaffGuideClientPoint();
  if (!point) {
    return;
  }
  applyScoreStaffPrimaryAction(point.clientX, point.clientY);
}

function onScoreStaffCanvasClick(event) {
  if (!event || isScoreEditorPlaybackMode()) return;
  updateScoreStaffGuideFromClientPoint(event.clientX, event.clientY, false);
  applyScoreStaffPrimaryAction(event.clientX, event.clientY);
}

function onScoreStaffCanvasContextMenu(event) {
  if (!event || isScoreEditorPlaybackMode()) return false;
  event.preventDefault();
  updateScoreStaffGuideFromClientPoint(event.clientX, event.clientY, false);
  deleteScoreEventFromStaffCanvas(event.clientX, event.clientY);
  return false;
}

function onScoreStaffCanvasMove(event) {
  if (!event || isScoreEditorPlaybackMode()) return;
  updateScoreStaffGuideFromClientPoint(event.clientX, event.clientY, true);
  updateScoreStaffMappingPreviewFromGuide();
}

function closeScoreStaffEditor() {
  clearScoreStaffMappingPreview();
  if (!isScoreEditorPlaybackMode()) {
    scoreEditorPlaybackCommand("set_visual", false).catch(() => null);
  }
  if (scoreStaffEditorModal) {
    scoreStaffEditorModal.hide();
  }
}

function getActiveScoreFromCatalog() {
  const runtimeState = typeof state === "undefined" ? null : state;
  const activeId = currentActiveScoreId();
  const scores = (scoreCatalog && scoreCatalog.scores) || [];
  return scores.find((score) => score.id === activeId) || null;
}

function currentActiveScoreId() {
  const runtimeState = typeof state === "undefined" ? null : state;
  return (
    (pianoState && pianoState.active_score_id)
    || (runtimeState && runtimeState.piano && runtimeState.piano.active_score_id)
    || (scoreCatalog && scoreCatalog.active_score_id)
    || ""
  );
}

function scorePageForSystemIndex(pages, systemIndex) {
  if (!Array.isArray(pages) || pages.length === 0) {
    return 0;
  }
  for (let index = 0; index < pages.length; index += 1) {
    const page = pages[index];
    const start = Number(page.startSystem) || 0;
    const end = start + (Number(page.count) || 0);
    if (systemIndex >= start && systemIndex < end) {
      return index;
    }
  }
  return Math.max(0, pages.length - 1);
}

function scoreExecutionCanvasLogicalSize(canvas, options = {}) {
  if (!canvas) {
    return { width: 320, height: 200, pageWidth: 320, pageHeight: 200, contentTop: 12 };
  }
  const width = Math.max(320, Math.round(canvas.clientWidth || 320));
  const zoom = Math.max(0.6, Number(options.zoom) || 1);
  const minHeight = Math.max(200, Number(options.minHeight) || 200);
  const contentTop = 12;
  const pageAspect = (typeof SCORE_PAGE_ASPECT === "number" && SCORE_PAGE_ASPECT > 0)
    ? SCORE_PAGE_ASPECT
    : (216 / 330);
  const pageWidth = Math.max(120, Math.round(width - 18));
  const pageHeight = Math.max(160, Math.round(pageWidth / pageAspect));
  const height = Math.max(minHeight, Math.round(pageHeight * zoom + contentTop + 12));
  return {
    width,
    height,
    pageWidth,
    pageHeight,
    contentTop
  };
}

function scoreExecutionPageLayout(score, canvas) {
  if (!score) {
    return null;
  }
  const size = scoreExecutionCanvasLogicalSize(canvas);
  const layout = buildScorePageLayout(score, size.pageWidth, size.pageHeight, false, {
    maxSystemsPerPage: SCORE_DYNAMIC_MAX_SYSTEMS_PER_PAGE
  });
  return {
    ...size,
    pages: layout.pages
  };
}

function scoreSynchronizedStartPage(score, pageLayout = null, visiblePages = 2) {
  const pages = pageLayout && Array.isArray(pageLayout.pages)
    ? pageLayout.pages
    : [];
  const totalPages = Math.max(1, pages.length || scorePageCount(score));
  const clampedVisiblePages = Math.max(1, Math.min(2, Number(visiblePages) || 2));
  const maxStart = Math.max(0, totalPages - clampedVisiblePages);
  const beatsInSystem = Math.max(0.001, scoreBeatsPerSystem(score));
  const tempo = Math.max(20, Number(score.tempo) || 120);
  const secondsPerBeat = 60 / tempo;
  const positionSeconds = effectivePianoPositionSeconds();
  const currentBeat = positionSeconds / Math.max(0.001, secondsPerBeat);
  const currentSystem = Math.max(0, Math.floor(currentBeat / beatsInSystem));
  const currentPage = pages.length > 0
    ? scorePageForSystemIndex(pages, currentSystem)
    : Math.floor(currentSystem / Math.max(1, scoreStorageSystemsPerPage(score)));
  return Math.max(0, Math.min(maxStart, currentPage));
}

function shouldShowScoreExecutionViewer() {
  const runtimeState = typeof state === "undefined" ? null : state;
  const piano = pianoState || (runtimeState && runtimeState.piano);
  return Boolean(
    runtimeState
    && runtimeState.execution_mode
    && piano
    && piano.source_mode === "score"
  );
}

function scoreExecFullscreenElement() {
  if (typeof document === "undefined" || !document) {
    return null;
  }
  return (
    document.fullscreenElement
    || document.webkitFullscreenElement
    || document.mozFullScreenElement
    || document.msFullscreenElement
    || null
  );
}

function isScoreExecFullscreenActive() {
  return Boolean(scoreExecFullscreenElement());
}

function syncScoreExecFullscreenToggleUi() {
  const fullscreenToggle = document.getElementById("scoreExecFullscreenToggle");
  if (!fullscreenToggle) {
    return;
  }
  const fullscreenEnabled = isScoreExecFullscreenActive();
  fullscreenToggle.textContent = fullscreenEnabled ? "🗗" : "⛶";
  fullscreenToggle.setAttribute("aria-pressed", fullscreenEnabled ? "true" : "false");
  fullscreenToggle.setAttribute(
    "title",
    fullscreenEnabled ? "Salir de pantalla completa" : "Pantalla completa"
  );
  fullscreenToggle.setAttribute(
    "aria-label",
    fullscreenEnabled ? "Salir de pantalla completa" : "Pantalla completa"
  );
}

function updateScoreExecTransportHeightCssVar() {
  if (typeof document === "undefined" || !document || !document.documentElement) {
    return;
  }
  const rootStyle = document.documentElement.style;
  if (!rootStyle || typeof rootStyle.setProperty !== "function") {
    return;
  }
  const immersiveEnabled = Boolean(
    document.body
    && document.body.classList
    && document.body.classList.contains("score-exec-immersive")
  );
  if (!immersiveEnabled) {
    rootStyle.setProperty("--score-exec-transport-height", "170px");
    return;
  }
  const panel = document.getElementById("mainTransportPanel");
  if (!panel) {
    return;
  }
  const panelHeight = Math.max(
    Number(panel.offsetHeight) || 0,
    Number(panel.clientHeight) || 0
  );
  const viewportHeight = (
    typeof window !== "undefined" && window
      ? Math.max(0, Number(window.innerHeight) || 0)
      : 0
  );
  const minHeight = 130;
  const defaultHeight = 170;
  const maxHeight = viewportHeight > 0
    ? Math.max(minHeight, Math.round(viewportHeight * 0.6))
    : 420;
  const safeHeight = Math.max(
    minHeight,
    Math.min(maxHeight, panelHeight > 0 ? Math.round(panelHeight) : defaultHeight)
  );
  rootStyle.setProperty("--score-exec-transport-height", safeHeight + "px");
}

function requestScoreExecTransportHeightUpdate() {
  if (scoreExecTransportHeightUpdateScheduled) {
    return;
  }
  scoreExecTransportHeightUpdateScheduled = true;
  const finish = () => {
    scoreExecTransportHeightUpdateScheduled = false;
    updateScoreExecTransportHeightCssVar();
  };
  const hasAnimationFrame = (
    typeof window !== "undefined"
    && window
    && typeof window.requestAnimationFrame === "function"
  );
  if (hasAnimationFrame) {
    window.requestAnimationFrame(finish);
    return;
  }
  setTimeout(finish, 0);
}

async function releaseScoreExecWakeLock() {
  if (!scoreExecFullscreenWakeLock) {
    return;
  }
  const wakeLock = scoreExecFullscreenWakeLock;
  scoreExecFullscreenWakeLock = null;
  if (typeof wakeLock.release !== "function") {
    return;
  }
  try {
    await wakeLock.release();
  } catch (error) {
    console.error("No se pudo liberar Wake Lock:", error);
  }
}

async function requestScoreExecWakeLock(options = {}) {
  const notifyUnsupported = Boolean(options.notifyUnsupported);
  const wakeLockApi = (
    typeof navigator !== "undefined"
    && navigator
    && navigator.wakeLock
    && typeof navigator.wakeLock.request === "function"
  )
    ? navigator.wakeLock
    : null;
  if (!wakeLockApi) {
    if (notifyUnsupported) {
      showBanner("Wake Lock no disponible.", "info");
    }
    return false;
  }
  if (scoreExecFullscreenWakeLock) {
    return true;
  }
  try {
    const wakeLock = await wakeLockApi.request("screen");
    scoreExecFullscreenWakeLock = wakeLock || null;
    if (
      wakeLock
      && typeof wakeLock.addEventListener === "function"
    ) {
      wakeLock.addEventListener("release", () => {
        if (scoreExecFullscreenWakeLock === wakeLock) {
          scoreExecFullscreenWakeLock = null;
        }
      });
    }
    return Boolean(scoreExecFullscreenWakeLock);
  } catch (error) {
    console.error("No se pudo activar Wake Lock:", error);
    showBanner("No se pudo activar Wake Lock.", "warning");
    return false;
  }
}

async function requestScoreExecFullscreen() {
  if (typeof document === "undefined" || !document) {
    return false;
  }
  const target = document.documentElement || document.body;
  if (!target) {
    return false;
  }
  try {
    if (typeof target.requestFullscreen === "function") {
      await target.requestFullscreen({ navigationUI: "hide" });
      return true;
    }
    if (typeof target.webkitRequestFullscreen === "function") {
      target.webkitRequestFullscreen();
      return true;
    }
    if (typeof target.mozRequestFullScreen === "function") {
      target.mozRequestFullScreen();
      return true;
    }
    if (typeof target.msRequestFullscreen === "function") {
      target.msRequestFullscreen();
      return true;
    }
  } catch (error) {
    console.error("No se pudo entrar en pantalla completa:", error);
    showBanner("No se pudo activar pantalla completa.", "warning");
    return false;
  }
  showBanner("Pantalla completa no disponible.", "warning");
  return false;
}

async function exitScoreExecFullscreen() {
  if (typeof document === "undefined" || !document) {
    return false;
  }
  try {
    if (typeof document.exitFullscreen === "function") {
      await document.exitFullscreen();
      return true;
    }
    if (typeof document.webkitExitFullscreen === "function") {
      document.webkitExitFullscreen();
      return true;
    }
    if (typeof document.mozCancelFullScreen === "function") {
      document.mozCancelFullScreen();
      return true;
    }
    if (typeof document.msExitFullscreen === "function") {
      document.msExitFullscreen();
      return true;
    }
  } catch (error) {
    console.error("No se pudo salir de pantalla completa:", error);
    showBanner("No se pudo salir de pantalla completa.", "warning");
    return false;
  }
  return false;
}

async function toggleScoreExecFullscreenMode() {
  if (!shouldShowScoreExecutionViewer()) {
    showBanner("Pantalla completa solo en ejecución de partitura.", "warning");
    return;
  }
  if (isScoreExecFullscreenActive()) {
    await exitScoreExecFullscreen();
    await releaseScoreExecWakeLock();
    syncScoreExecFullscreenToggleUi();
    return;
  }
  const enteredFullscreen = await requestScoreExecFullscreen();
  if (!enteredFullscreen) {
    syncScoreExecFullscreenToggleUi();
    return;
  }
  syncScoreExecFullscreenToggleUi();
  await requestScoreExecWakeLock({ notifyUnsupported: true });
}

function handleScoreExecFullscreenChange() {
  syncScoreExecFullscreenToggleUi();
  requestScoreExecTransportHeightUpdate();
  if (isScoreExecFullscreenActive()) {
    requestScoreExecWakeLock()
      .catch((error) => console.error("No se pudo recuperar Wake Lock:", error));
    return;
  }
  releaseScoreExecWakeLock()
    .catch((error) => console.error("No se pudo liberar Wake Lock:", error));
}

function handleScoreExecVisibilityChange() {
  if (typeof document === "undefined" || !document || document.visibilityState !== "visible") {
    return;
  }
  if (!isScoreExecFullscreenActive()) {
    return;
  }
  requestScoreExecWakeLock()
    .catch((error) => console.error("No se pudo restablecer Wake Lock:", error));
}

function syncScoreExecImmersiveToggleUi() {
  const toolbarToggle = document.getElementById("scoreExecImmersiveToggle");
  const transportToggle = document.getElementById("scoreExecImmersiveToggleTransport");
  const enabled = Boolean(scoreExecImmersiveMode);
  if (toolbarToggle) {
    toolbarToggle.textContent = enabled ? "🖥️" : "🖥️";
    toolbarToggle.setAttribute("aria-pressed", enabled ? "true" : "false");
    toolbarToggle.setAttribute(
      "title",
      enabled ? "Salir del modo inmersivo" : "Activar modo inmersivo"
    );
    toolbarToggle.setAttribute(
      "aria-label",
      enabled ? "Salir del modo inmersivo" : "Activar modo inmersivo"
    );
  }
  if (transportToggle) {
    transportToggle.setAttribute(
      "title",
      enabled ? "Salir del modo inmersivo" : "Activar modo inmersivo"
    );
    transportToggle.setAttribute(
      "aria-label",
      enabled ? "Salir del modo inmersivo" : "Activar modo inmersivo"
    );
  }
}

function applyScoreExecImmersiveMode() {
  const enabled = Boolean(scoreExecImmersiveMode && shouldShowScoreExecutionViewer());
  if (
    document.body
    && document.body.classList
    && typeof document.body.classList.toggle === "function"
  ) {
    document.body.classList.toggle("score-exec-immersive", enabled);
  }
  if (enabled) {
    mainTransportExpanded = true;
    const body = document.getElementById("mainTransportBody");
    const toggle = document.getElementById("mainTransportToggle");
    if (body) {
      body.hidden = false;
    }
    if (toggle) {
      toggle.setAttribute("aria-expanded", "true");
    }
    setScoreExecPagesExpanded(true, { requestRender: false });
  }
  syncScoreExecImmersiveToggleUi();
  syncScoreExecFullscreenToggleUi();
  requestScoreExecTransportHeightUpdate();
}

function resetScoreExecImmersiveMode() {
  if (!scoreExecImmersiveMode) {
    applyScoreExecImmersiveMode();
    return;
  }
  scoreExecImmersiveMode = false;
  applyScoreExecImmersiveMode();
}

function toggleScoreExecImmersiveMode() {
  if (!shouldShowScoreExecutionViewer() && !scoreExecImmersiveMode) {
    showBanner("El modo inmersivo solo está disponible en ejecución de partitura.", "warning");
    return;
  }
  scoreExecImmersiveMode = !scoreExecImmersiveMode;
  applyScoreExecImmersiveMode();
  requestScoreExecutionViewerRender(true);
}

function setWebEditorStreamEnabled(enabled) {
  const stream = document.getElementById("stream");
  if (!stream) {
    return;
  }
  const streamUrlBase = (typeof WEB_EDITOR_STREAM_URL === "string" && WEB_EDITOR_STREAM_URL)
    ? WEB_EDITOR_STREAM_URL
    : "/stream/editor";
  const shouldEnable = Boolean(enabled);
  if (webEditorStreamEnabled === shouldEnable) {
    return;
  }
  webEditorStreamEnabled = shouldEnable;
  if (shouldEnable) {
    const streamUrl = streamUrlBase + "?_=" + Date.now();
    if (typeof stream.setAttribute === "function") {
      stream.setAttribute("src", streamUrl);
    } else {
      stream.src = streamUrl;
    }
    return;
  }
  if (typeof stream.setAttribute === "function") {
    stream.setAttribute("src", "");
  } else {
    stream.src = "";
  }
}

function resetScoreExecutionRenderCache() {
  scoreExecPageBufferCache.clear();
  scoreExecLastPageLayout = null;
  scoreExecLastRenderAtMs = 0;
}

function requestScoreExecutionViewerRender(force = false) {
  const hasAnimationFrame = (
    typeof window !== "undefined"
    && typeof window.requestAnimationFrame === "function"
  );
  if (!hasAnimationFrame) {
    renderScoreExecutionViewer();
    return;
  }
  if (force) {
    scoreExecRenderForcePending = true;
  }
  if (scoreExecRenderScheduled) {
    return;
  }
  scoreExecRenderScheduled = true;
  window.requestAnimationFrame(() => {
    scoreExecRenderScheduled = false;
    const now = Date.now();
    const forceRender = scoreExecRenderForcePending;
    const minRenderIntervalMs = (
      typeof SCORE_EXEC_MIN_RENDER_INTERVAL_MS === "number"
        ? SCORE_EXEC_MIN_RENDER_INTERVAL_MS
        : 90
    );
    if (!forceRender && now - scoreExecLastRenderAtMs < minRenderIntervalMs) {
      return;
    }
    scoreExecRenderForcePending = false;
    scoreExecLastRenderAtMs = now;
    renderScoreExecutionViewer();
  });
}

function scheduleScoreExecCatalogLoad() {
  if (scoreExecLoading) {
    return;
  }
  const activeId = currentActiveScoreId();
  if (!activeId) {
    scoreExecLoadError = "";
    scoreExecScore = null;
    return;
  }
  scoreExecLoading = true;
  scoreExecLoadError = "";
  const scoresFetch = typeof fetchWithTimeout === "function"
    ? (url) => fetchWithTimeout(url, {}, 1800)
    : (url) => fetch(url);
  scoresFetch("/api/scores/" + encodeURIComponent(activeId) + "?_=" + Date.now())
    .then(async (response) => {
      const data = await readJsonBody(response);
      if (!response.ok) {
        const message = (data && data.error) ? data.error : "No se pudo cargar la partitura activa.";
        throw new Error(message);
      }
      return data;
    })
    .then((data) => {
      if (!data || typeof data !== "object" || !data.id) {
        scoreExecLoadError = "No se recibió una partitura válida.";
        return;
      }
      scoreExecScore = data;
      scoreExecLoadError = "";
      resetScoreExecutionRenderCache();
      requestScoreExecutionViewerRender(true);
    })
    .catch((error) => {
      if (error && error.name === "AbortError") {
        scoreExecLoadError = "Tiempo de espera agotado al cargar partitura activa.";
        scoreExecScore = null;
        resetScoreExecutionRenderCache();
        requestScoreExecutionViewerRender(true);
        return;
      }
      scoreExecScore = null;
      scoreExecLoadError = error && error.message
        ? error.message
        : "No se pudo cargar la partitura activa.";
      resetScoreExecutionRenderCache();
      requestScoreExecutionViewerRender(true);
    })
    .finally(() => {
      scoreExecLoading = false;
    });
}

function getScoreExecutionPageBuffer(score, page, renderOptions = {}, size = {}) {
  const scaledWidth = Math.max(120, Math.round(size.pageWidth || 320));
  const scaledHeight = Math.max(160, Math.round(size.pageHeight || 200));
  const beat = Number.isFinite(renderOptions.currentBeat)
    ? renderOptions.currentBeat
    : scoreCurrentBeat(score);
  const palette = renderOptions.highlightColors || getScoreHighlightColors();
  const typeMap = renderOptions.typeMap || scoreTypeMap();
  const highlightMap = renderOptions.highlightMap || buildScoreHighlightMap(score, typeMap, beat);
  const pageLayouts = Array.isArray(renderOptions.pageLayouts) ? renderOptions.pageLayouts : [];
  const pageLayout = pageLayouts[page] || null;
  const pageSystems = [];
  if (pageLayout) {
    for (let index = 0; index < pageLayout.count; index += 1) {
      pageSystems.push({ systemGlobalIndex: pageLayout.startSystem + index });
    }
  }
  const highlightSignature = scoreExecutionHighlightSignature(score, beat, typeMap, pageSystems);
  const symbolState = scoreSymbolsReadyCount + ":" + Number(scoreSymbolsStarted);
  const scoreToken = [
    score && score.id,
    Number(score && score.tempo) || 120,
    Array.isArray(score && score.time_signature) ? score.time_signature.join("/") : "4/4",
    Array.isArray(score && score.events) ? score.events.length : 0
  ].join("|");
  const renderKey = [
    scoreToken,
    page,
    scaledWidth,
    scaledHeight,
    highlightSignature,
    String(renderOptions.layoutSignature || ""),
    Number(renderOptions.symbolScale || 1).toFixed(4),
    renderOptions.showDurationLines ? "dur:on" : "dur:off",
    renderOptions.durationLineMode || "all",
    palette.left_upcoming_color,
    palette.left_active_color,
    palette.right_upcoming_color,
    palette.right_active_color,
    symbolState
  ].join("|");
  const cacheKey = ["score-exec-page", page, scaledWidth, scaledHeight].join("|");
  let buffer = scoreExecPageBufferCache.get(cacheKey);
  if (!buffer) {
    buffer = {
      canvas: document.createElement("canvas"),
      renderKey: "",
      pageRender: null
    };
    scoreExecPageBufferCache.set(cacheKey, buffer);
  }
  if (buffer.canvas.width !== scaledWidth) buffer.canvas.width = scaledWidth;
  if (buffer.canvas.height !== scaledHeight) buffer.canvas.height = scaledHeight;
  if (buffer.renderKey !== renderKey || !buffer.pageRender) {
    const offContext = buffer.canvas.getContext("2d");
    buffer.pageRender = drawScorePage(offContext, score, page, {
      includeHeader: false,
      width: scaledWidth,
      height: scaledHeight,
      currentBeat: beat,
      highlightColors: palette,
      highlightMap,
      typeMap,
      maxSystemsPerPage: SCORE_DYNAMIC_MAX_SYSTEMS_PER_PAGE,
      symbolScale: renderOptions.symbolScale,
      showDurationLines: renderOptions.showDurationLines === true,
      durationLineMode: renderOptions.durationLineMode
    });
    buffer.renderKey = renderKey;
  }
  return buffer;
}

function drawScoreExecutionCanvas(canvas, score, page, renderOptions = {}) {
  if (!canvas || typeof canvas.getContext !== "function") return null;
  const size = scoreExecutionCanvasLogicalSize(canvas, {
    zoom: scoreExecZoom,
    minHeight: 240
  });
  const width = size.width;
  const height = size.height;
  if (canvas.width !== width) canvas.width = width;
  if (canvas.height !== height) canvas.height = height;
  const context = canvas.getContext("2d");
  context.clearRect(0, 0, width, height);
  context.fillStyle = "#0f192a";
  context.fillRect(0, 0, width, height);

  const pageWidth = size.pageWidth;
  const pageHeight = size.pageHeight;
  const buffer = getScoreExecutionPageBuffer(score, page, renderOptions, {
    pageWidth,
    pageHeight
  });

  const drawWidth = pageWidth * scoreExecZoom;
  const drawHeight = pageHeight * scoreExecZoom;
  const drawX = (width - drawWidth) / 2 + scoreExecOffsetX;
  const drawY = size.contentTop + scoreExecOffsetY;
  context.drawImage(buffer.canvas, drawX, drawY, drawWidth, drawHeight);
  return {
    page,
    canvas,
    size,
    buffer,
    drawX,
    drawY,
    drawWidth,
    drawHeight
  };
}

function scoreExecutionCurrentSystemIndex(score, pageLayouts = []) {
  const beatsInSystem = Math.max(0.001, scoreBeatsPerSystem(score));
  const tempo = Math.max(20, Number(score.tempo) || 120);
  const secondsPerBeat = 60 / tempo;
  const positionSeconds = effectivePianoPositionSeconds();
  const currentBeat = positionSeconds / Math.max(0.001, secondsPerBeat);
  const maxSystemIndex = Array.isArray(pageLayouts) && pageLayouts.length > 0
    ? pageLayouts.reduce((maxValue, item) => {
      const start = Number(item && item.startSystem) || 0;
      const count = Number(item && item.count) || 0;
      return Math.max(maxValue, start + count - 1);
    }, 0)
    : Math.max(0, scoreStorageSystemsPerPage(score) * scorePageCount(score) - 1);
  const systemIndex = Math.max(0, Math.floor(currentBeat / beatsInSystem));
  return Math.max(0, Math.min(maxSystemIndex, systemIndex));
}

function syncScoreExecPagesPanelState() {
  const pagesToggle = document.getElementById("scoreExecPagesToggle");
  const pagesBody = document.getElementById("scoreExecPagesBody");
  const pagesExpanded = Boolean(scoreExecPagesExpanded);
  if (pagesToggle) {
    pagesToggle.setAttribute("aria-expanded", pagesExpanded ? "true" : "false");
    pagesToggle.textContent = pagesExpanded
      ? "▾ Hojas de partitura"
      : "▸ Hojas de partitura";
  }
  if (pagesBody) {
    pagesBody.hidden = !pagesExpanded;
  }
  return pagesExpanded;
}

function toggleScoreExecPagesPanel() {
  scoreExecPagesExpanded = !scoreExecPagesExpanded;
  syncScoreExecPagesPanelState();
  requestScoreExecutionViewerRender(true);
}

function setScoreExecPagesExpanded(value, options = {}) {
  scoreExecPagesExpanded = Boolean(value);
  syncScoreExecPagesPanelState();
  if (options.requestRender !== false) {
    requestScoreExecutionViewerRender(true);
  }
}

function resetScoreExecAutoScrollState(side = "") {
  if (side === "left" || side === "right") {
    scoreExecAutoScrollState[side] = { top: 0, atMs: 0 };
    return;
  }
  scoreExecAutoScrollState = {
    left: { top: 0, atMs: 0 },
    right: { top: 0, atMs: 0 }
  };
}

function autoScrollScoreExecutionPage(scrollContainer, drawInfo, currentSystemIndex, shouldAutoScroll, side = "left") {
  if (!scrollContainer || !drawInfo || !shouldAutoScroll) {
    return;
  }
  if (!drawInfo.canvas) {
    return;
  }
  const systems = (drawInfo.buffer && drawInfo.buffer.pageRender && drawInfo.buffer.pageRender.geometryList) || [];
  const geometry = systems.find((item) => Number(item.systemGlobalIndex) === currentSystemIndex);
  if (!geometry) {
    return;
  }
  const canvas = drawInfo.canvas;
  const scaleY = canvas.height > 0 ? (canvas.clientHeight / canvas.height) : 1;
  const systemCenter = (geometry.trebleTop + geometry.bassBottom) * 0.5;
  const targetContentY = (canvas.offsetTop || 0) + (drawInfo.drawY + systemCenter * scoreExecZoom) * scaleY;
  const rawTargetTop = targetContentY - scrollContainer.clientHeight * 0.5;
  const maxTop = Math.max(0, scrollContainer.scrollHeight - scrollContainer.clientHeight);
  const targetTop = Math.max(0, Math.min(maxTop, rawTargetTop));
  const currentTop = Number(scrollContainer.scrollTop) || 0;
  const distanceToTarget = Math.abs(targetTop - currentTop);
  if (distanceToTarget < 14) {
    return;
  }
  if (side !== "left" && side !== "right") {
    side = "left";
  }
  const autoScrollState = scoreExecAutoScrollState[side] || { top: 0, atMs: 0 };
  scoreExecAutoScrollState[side] = autoScrollState;
  const now = Date.now();
  const targetDrift = Math.abs(targetTop - autoScrollState.top);
  if (now - autoScrollState.atMs < 260 && targetDrift < 140) {
    return;
  }
  autoScrollState.top = targetTop;
  autoScrollState.atMs = now;
  if (typeof scrollContainer.scrollTo === "function") {
    scrollContainer.scrollTo({
      top: targetTop,
      behavior: "smooth"
    });
  } else {
    scrollContainer.scrollTop = targetTop;
  }
}

function renderScoreExecutionViewer() {
  const viewer = document.getElementById("scoreExecutionViewer");
  const stream = document.getElementById("stream");
  const overlay = document.getElementById("overlay");
  const message = document.getElementById("scoreExecMessage");
  const pageInfo = document.getElementById("scoreExecPageInfo");
  const leftScroll = document.getElementById("scoreExecCanvasLeftScroll");
  const rightScroll = document.getElementById("scoreExecCanvasRightScroll");
  const canvasLeft = document.getElementById("scoreExecCanvasLeft");
  const canvasRight = document.getElementById("scoreExecCanvasRight");
  if (!viewer || !stream || !overlay || !message || !pageInfo || !leftScroll || !rightScroll) {
    return;
  }
  const pagesExpanded = syncScoreExecPagesPanelState();

  if (!shouldShowScoreExecutionViewer()) {
    setWebEditorStreamEnabled(true);
    viewer.hidden = true;
    stream.hidden = false;
    overlay.hidden = false;
    updateSceneOverlayCanvasVisibility();
    scoreExecManualUntil = 0;
    scoreExecLastRightPageIndex = null;
    resetScoreExecAutoScrollState();
    setScoreExecPagesExpanded(true, { requestRender: false });
    resetScoreExecImmersiveMode();
    syncScoreExecFullscreenToggleUi();
    requestScoreExecTransportHeightUpdate();
    return;
  }

  setWebEditorStreamEnabled(false);
  viewer.hidden = false;
  stream.hidden = true;
  overlay.hidden = true;
  if (overlay && overlay.style) {
    overlay.style.display = "none";
  }
  applyScoreExecImmersiveMode();
  syncScoreExecFullscreenToggleUi();

  if (!scoreExecScore) {
    scoreExecLastRightPageIndex = null;
    resetScoreExecAutoScrollState();
    pageInfo.textContent = "Páginas -";
    if (scoreExecLoadError) {
      message.textContent = "Error cargando partitura activa: " + scoreExecLoadError;
    } else {
      message.textContent = scoreExecLoading
        ? "Cargando partitura activa..."
        : "No hay partitura activa para mostrar.";
    }
    if (!scoreExecLoading) {
      scheduleScoreExecCatalogLoad();
    }
    requestScoreExecTransportHeightUpdate();
    return;
  }

  const executionLayout = scoreExecutionPageLayout(scoreExecScore, canvasRight || canvasLeft);
  scoreExecLastPageLayout = executionLayout;
  const pageLayouts = (executionLayout && executionLayout.pages) || [];
  const totalPages = Math.max(1, pageLayouts.length || scorePageCount(scoreExecScore));
  const singlePageLayout = shouldUseSinglePageScoreExecutionLayout(totalPages);
  const visiblePages = singlePageLayout ? 1 : 2;
  const maxStart = Math.max(0, totalPages - visiblePages);
  const syncStart = scoreSynchronizedStartPage(scoreExecScore, executionLayout, visiblePages);
  const beat = scoreCurrentBeat(scoreExecScore);
  const typeMap = scoreTypeMap();
  const highlightColors = getScoreHighlightColors();
  const highlightMap = buildScoreHighlightMap(scoreExecScore, typeMap, beat);
  const layoutSignature = pageLayouts.map((item) => `${item.startSystem}:${item.count}`).join("|");
  const renderOptions = {
    currentBeat: beat,
    typeMap,
    highlightColors,
    highlightMap,
    pageLayouts,
    layoutSignature,
    symbolScale: scoreSymbolSizeScaleFactor(),
    showDurationLines: shouldShowScoreNoteDurationLine(),
    durationLineMode: "active"
  };
  const now = Date.now();
  let startPage = syncStart;
  let previewActive = false;
  const isPlaying = Boolean(pianoState && pianoState.playing);

  if (isPlaying && scoreExecManualUntil > now) {
    scoreExecManualUntil = 0;
  }

  if (scoreExecManualUntil > now) {
    if (syncStart !== scoreExecManualSyncPage) {
      scoreExecManualUntil = 0;
    } else {
      startPage = Math.max(0, Math.min(maxStart, scoreExecManualStartPage));
      previewActive = true;
    }
  }

  const currentSystemIndex = scoreExecutionCurrentSystemIndex(scoreExecScore, pageLayouts);
  const currentPageIndex = pageLayouts.length > 0
    ? scorePageForSystemIndex(pageLayouts, currentSystemIndex)
    : Math.max(0, Math.min(totalPages - 1, startPage));

  let leftPage = startPage;
  let rightPage = singlePageLayout
    ? Math.max(0, Math.min(totalPages - 1, leftPage))
    : Math.min(totalPages - 1, startPage + 1);
  if (!singlePageLayout && !previewActive && currentPageIndex >= totalPages - 1) {
    leftPage = totalPages - 1;
    rightPage = null;
  }
  const hasRightPage = !singlePageLayout && Number.isInteger(rightPage);
  const drawInfoByPage = new Map();
  if (pagesExpanded) {
    if (singlePageLayout) {
      leftScroll.hidden = true;
      rightScroll.hidden = false;
      if (rightScroll.style) {
        rightScroll.style.gridColumn = "1 / -1";
      }
      if (canvasLeft) {
        canvasLeft.hidden = true;
      }
      if (canvasRight) {
        canvasRight.hidden = false;
      }
      scoreExecLastRightPageIndex = null;
    } else {
      leftScroll.hidden = false;
      rightScroll.hidden = false;
      if (rightScroll.style) {
        rightScroll.style.gridColumn = "";
      }
      if (canvasLeft) {
        canvasLeft.hidden = false;
      }
      if (canvasRight) {
        canvasRight.hidden = !hasRightPage;
      }
      if (hasRightPage && scoreExecLastRightPageIndex !== rightPage) {
        rightScroll.scrollTop = 0;
        scoreExecLastRightPageIndex = rightPage;
      } else if (!hasRightPage) {
        rightScroll.scrollTop = 0;
        scoreExecLastRightPageIndex = null;
      }
    }
    if (!singlePageLayout) {
      const leftInfo = drawScoreExecutionCanvas(canvasLeft, scoreExecScore, leftPage, renderOptions);
      if (leftInfo) {
        drawInfoByPage.set(leftPage, leftInfo);
      }
    }
    if (singlePageLayout || hasRightPage) {
      const rightInfo = drawScoreExecutionCanvas(canvasRight, scoreExecScore, rightPage, renderOptions);
      if (rightInfo) {
        drawInfoByPage.set(rightPage, rightInfo);
      }
    }
  }
  if (pagesExpanded) {
    if (singlePageLayout) {
      autoScrollScoreExecutionPage(
        rightScroll,
        drawInfoByPage.get(rightPage) || null,
        currentSystemIndex,
        isPlaying,
        "right"
      );
      resetScoreExecAutoScrollState("left");
    } else {
      autoScrollScoreExecutionPage(
        leftScroll,
        drawInfoByPage.get(leftPage) || null,
        currentSystemIndex,
        isPlaying,
        "left"
      );
      resetScoreExecAutoScrollState("right");
    }
  }
  pageInfo.textContent = singlePageLayout
    ? `Página ${rightPage + 1} / ${totalPages}`
    : (hasRightPage
      ? `Páginas ${leftPage + 1}-${rightPage + 1} / ${totalPages}`
      : `Página ${leftPage + 1} / ${totalPages}`);
  message.textContent = previewActive
    ? "Vista previa manual temporal (2s)."
    : "Sincronizado con la reproducción actual.";
  requestScoreExecTransportHeightUpdate();
}

function updateScoreExecutionViewer(options = {}) {
  let cacheNeedsReset = false;
  const forceRender = options && options.force === true;
  const previousScoreId = scoreExecScore && scoreExecScore.id ? scoreExecScore.id : "";
  const activeId = currentActiveScoreId();
  if (!activeId || (scoreExecScore && scoreExecScore.id !== activeId)) {
    scoreExecScore = getActiveScoreFromCatalog();
    cacheNeedsReset = true;
  }
  const nextScoreId = scoreExecScore && scoreExecScore.id ? scoreExecScore.id : "";
  if (previousScoreId !== nextScoreId) {
    cacheNeedsReset = true;
  }
  if (cacheNeedsReset) {
    resetScoreExecutionRenderCache();
  }
  requestScoreExecutionViewerRender(forceRender);
  if (shouldShowScoreExecutionViewer() && !scoreExecScore && !scoreExecLoading) {
    scheduleScoreExecCatalogLoad();
  }
}

function previewScorePages(deltaPages) {
  if (!scoreExecScore) {
    showBanner("No hay partitura activa para previsualizar.", "warning");
    return;
  }
  const canvasLeft = document.getElementById("scoreExecCanvasLeft");
  const canvasRight = document.getElementById("scoreExecCanvasRight");
  const executionLayout = scoreExecutionPageLayout(scoreExecScore, canvasRight || canvasLeft);
  scoreExecLastPageLayout = executionLayout;
  const pageLayouts = (executionLayout && executionLayout.pages) || [];
  const totalPages = Math.max(1, pageLayouts.length || scorePageCount(scoreExecScore));
  const singlePageLayout = shouldUseSinglePageScoreExecutionLayout(totalPages);
  const visiblePages = singlePageLayout ? 1 : 2;
  const maxStart = Math.max(0, totalPages - visiblePages);
  const syncStart = scoreSynchronizedStartPage(scoreExecScore, executionLayout, visiblePages);
  const now = Date.now();
  const base = scoreExecManualUntil > now ? scoreExecManualStartPage : syncStart;
  scoreExecManualStartPage = Math.max(0, Math.min(maxStart, base + deltaPages));
  scoreExecManualSyncPage = syncStart;
  scoreExecManualUntil = now + SCORE_PREVIEW_HOLD_MS;
  requestScoreExecutionViewerRender(true);
}

function adjustScoreExecZoom(delta) {
  scoreExecZoom = Math.max(0.6, Math.min(2.4, Number((scoreExecZoom + delta).toFixed(2))));
  requestScoreExecutionViewerRender(true);
}

function panScoreExec(dx, dy) {
  scoreExecOffsetX += Number(dx) || 0;
  scoreExecOffsetY += Number(dy) || 0;
  requestScoreExecutionViewerRender(true);
}

function resetScoreExecView() {
  scoreExecZoom = 1;
  scoreExecOffsetX = 0;
  scoreExecOffsetY = 0;
  requestScoreExecutionViewerRender(true);
}

async function saveScoreEditor() {
  if (!scoreEditing) return;
  applyScoreHeader();
  const response = await fetch("/api/scores/" + encodeURIComponent(scoreEditing.id), {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(scoreEditing)
  });
  const data = await readJsonBody(response);
  if (!response.ok) {
    showBanner(data.error || "No se pudo guardar la partitura.", "error");
    return;
  }
  scoreEditorLocalDirty = false;
  if (scoreEditorModal) scoreEditorModal.hide();
  await loadScoreCatalog();
  renderScoreList();
  await loadState();
}

const scorePageInput = document.getElementById("scorePage");
if (scorePageInput) {
  scorePageInput.addEventListener("change", () => {
    if (!scoreEditing) return;
    const pages = Math.max(1, Number(scorePageInput.max) || 1);
    const current = Math.max(1, Math.min(pages, Number(scorePageInput.value) || 1));
    scorePageInput.value = current;
    drawScoreCanvas();
  });
}

const scoreStaffNoteTypeInput = document.getElementById("scoreStaffNoteType");
if (scoreStaffNoteTypeInput) {
  scoreStaffNoteTypeInput.addEventListener("change", () => {
    refreshScoreStaffAccidentalControl();
    if (scoreStaffEditing) {
      drawScoreStaffEditorCanvas();
      updateScoreStaffMappingPreviewFromGuide();
    }
  });
}

const scoreStaffAccidentalInput = document.getElementById("scoreStaffAccidental");
if (scoreStaffAccidentalInput) {
  scoreStaffAccidentalInput.addEventListener("change", () => {
    if (scoreStaffEditing) {
      drawScoreStaffEditorCanvas();
      updateScoreStaffMappingPreviewFromGuide();
    }
  });
}

window.addEventListener("resize", () => {
  if (scoreEditing) {
    drawScoreCanvas();
  }
  if (scoreStaffEditing) {
    drawScoreStaffEditorCanvas();
  }
  updateScoreExecutionViewer();
  requestScoreExecTransportHeightUpdate();
});

if (typeof document !== "undefined" && document && typeof document.addEventListener === "function") {
  document.addEventListener("fullscreenchange", handleScoreExecFullscreenChange);
  document.addEventListener("webkitfullscreenchange", handleScoreExecFullscreenChange);
  document.addEventListener("visibilitychange", handleScoreExecVisibilityChange);
}
