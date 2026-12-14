let state = null;
let selectedFace = -1;
let dragging = -1;
let menuFace = -1;
let projectsModal = null;
let galleryModal = null;
let galleryMode = "add";
let galleryShape = "rectangle";
let gallerySelection = null;
let dragSyncInFlight = false;
let dragSyncPending = false;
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
let scoreLibraryModal = null;
let scoreEditorModal = null;
let scoreCatalog = null;
let scoreSelectedId = null;
let scoreEditing = null;
let scoreGeometry = [];

const LONG_PRESS_MS = 520;
const LONG_PRESS_MOVE_THRESHOLD = 12;

const canvas = document.getElementById("overlay");
const ctx = canvas.getContext("2d");
const menu = document.getElementById("menu");

function api(url, opts = {}) {
  return fetch(url, opts).then((r) => r.json());
}

async function apiWithProjectGuard(url, opts = {}) {
  const response = await fetch(url, opts);
  const data = await response.json().catch(() => ({}));

  if (!response.ok && data.project_required) {
    openProjectsModal();
    alert(data.error || "Debes abrir o crear un proyecto.");
    throw new Error("project_required");
  }

  if (!response.ok) {
    throw new Error(data.error || "Error en solicitud.");
  }

  return data;
}

async function loadState() {
  state = await api("/api/state");
  syncControls();
  draw();
}

function currentScene() {
  return state.scenes[state.current_scene_index] || null;
}

function syncControls() {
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
    alert("No hay URL LAN disponible.");
    return;
  }

  try {
    await navigator.clipboard.writeText(lanUrl);
    alert("URL copiada: " + lanUrl);
  } catch {
    alert("No se pudo copiar automaticamente. URL: " + lanUrl);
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
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (state && state.execution_mode) {
    return;
  }

  const scene = currentScene();
  if (!scene) {
    return;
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
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 2;
    ctx.stroke();

    ctx.strokeStyle = "#ffffff";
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
      ctx.fillStyle = "#ff0000";
      ctx.fill();
      ctx.strokeStyle = "#ffffff";
      ctx.stroke();
    });
  });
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

  if (selectedFace >= 0) {
    const face = scene.faces[selectedFace];
    for (let i = 0; i < 4; i += 1) {
      const p = toScreen(face.points[i]);
      if (Math.hypot(x - p[0], y - p[1]) < 18) {
        dragging = i;
        return;
      }
    }
  }

  selectedFace = faceAt(x, y);
  draw();
}

function movePointerInteraction(clientX, clientY) {
  if (dragging < 0 || selectedFace < 0 || state.execution_mode) {
    return;
  }

  const rect = canvas.getBoundingClientRect();
  const worldPoint = toWorld(clientX - rect.left, clientY - rect.top);
  currentScene().faces[selectedFace].points[dragging] = worldPoint;
  draw();
  syncDraggedFacePoints(false);
}

async function endPointerInteraction() {
  if (dragging < 0 || selectedFace < 0) {
    return;
  }

  dragging = -1;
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

  if (e.pointerType === "touch" && dragging < 0) {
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
    dragging = -1;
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
  dragging = -1;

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

  const now = Date.now();
  if (!force && now - lastDragSyncAt < 60) {
    return;
  }

  if (dragSyncInFlight) {
    dragSyncPending = true;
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
        body: JSON.stringify({ points: currentScene().faces[selectedFace].points })
      }
    );
  } finally {
    dragSyncInFlight = false;
    if (dragSyncPending) {
      dragSyncPending = false;
      await syncDraggedFacePoints(true);
    }
  }
}

canvas.addEventListener("contextmenu", (e) => {
  e.preventDefault();
  openFaceMenuAt(e.clientX, e.clientY);
});

async function selectScene() {
  await api("/api/scenes/" + document.getElementById("sceneSelect").value + "/select", { method: "POST" });
  selectedFace = -1;
  await loadState();
}

async function newScene() {
  const name = prompt("Nombre de escena", "Escena " + (state.scenes.length + 1));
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

  galleryMode = mode;
  galleryShape = shape;
  gallerySelection = null;
  document.getElementById("galleryUseButton").textContent = mode === "add"
    ? (shape === "circle" ? "+ Círculo" : "+ Cara")
    : "Usar";
  document.getElementById("galleryUploadButton").hidden = mode === "replace";
  document.getElementById("galleryDeleteButton").hidden = mode === "replace";
  await loadGallery();
  if (!galleryModal) {
    galleryModal = new bootstrap.Modal(document.getElementById("galleryModal"));
  }
  galleryModal.show();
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
  await api("/api/gallery", { method: "POST", body: formData });
  input.value = "";
  await loadGallery();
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
  setTimeout(loadState, 300);
}

async function releaseControl() {
  await api("/api/control/release", { method: "POST" });
  setTimeout(loadState, 300);
}

async function executeAll() {
  try {
    await apiWithProjectGuard("/api/control/execute", { method: "POST" });
  } catch (error) {
    if (error.message !== "project_required") alert(error.message);
    return;
  }
  setTimeout(loadState, 300);
}

async function exitExecution() {
  await api("/api/control/exit", { method: "POST" });
  setTimeout(loadState, 300);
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
    alert("Ingresa nombre de proyecto.");
    return;
  }

  await api("/api/projects", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name })
  });

  document.getElementById("projectNameInput").value = "";
  await loadState();
  if (projectsModal) {
    projectsModal.hide();
  }
}

async function openSelectedProject() {
  const projectName = document.getElementById("projectSelect").value;
  if (!projectName) {
    alert("Selecciona un proyecto.");
    return;
  }

  await api("/api/projects/open", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: projectName })
  });

  await loadState();
  if (projectsModal) {
    projectsModal.hide();
  }
}

window.addEventListener("resize", draw);
setInterval(() => {
  loadState().catch((error) => console.error("Error actualizando estado:", error));
}, 1500);
loadState();

function pianoTime(seconds) {
  const ticks = Math.max(0, Math.round(seconds * 100));
  const minutes = Math.floor(ticks / 6000);
  return String(minutes).padStart(2, "0") + ":" + ((ticks % 6000) / 100).toFixed(2).padStart(5, "0");
}

function syncPianoControls(data) {
  if (!data) return;
  pianoState = data;
  document.getElementById("pianoCommands").hidden = false;
  const sourceTag = document.getElementById("pianoSource");
  const sourceName = data.source_name ? data.source_name : "Sin fuente";
  sourceTag.textContent = (data.source_mode === "score" ? "Partitura: " : "MIDI: ") + sourceName;
  const slider = document.getElementById("pianoPosition");
  slider.max = Math.max(data.duration, 0.01);
  if (!pianoSeeking && !pianoSeekInFlight && pianoSeekPending === null) {
    slider.value = data.position;
  }
  const speed = document.getElementById("pianoSpeed");
  if (document.activeElement !== speed) speed.value = data.speed;
  document.getElementById("pianoSound").checked = data.sound_enabled;
  document.getElementById("pianoTime").textContent =
    (data.playing ? "Play" : "Pausa") + " | " + pianoTime(data.position) + " / " + pianoTime(data.duration);
  document.getElementById("pianoError").textContent = data.error || pianoCommandError;
}

async function pianoCommand(action, value) {
  try {
    const response = await fetch("/api/piano", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action, value })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Error en comando MIDI.");
    pianoCommandError = "";
    syncPianoControls(data);
    if (action === "play" || action === "restart") {
      await loadState();
    }
    return data;
  } catch (error) {
    pianoCommandError = error.message;
    document.getElementById("pianoError").textContent = error.message;
    console.error("Error en comando MIDI:", error);
    return null;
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
setInterval(async () => {
  if (!pianoState || !pianoState.loaded || pianoPolling) return;
  pianoPolling = true;
  try {
    const response = await fetch("/api/piano");
    if (!response.ok) throw new Error("No se pudo actualizar el transporte MIDI.");
    syncPianoControls(await response.json());
  } catch (error) {
    document.getElementById("pianoError").textContent = error.message;
  } finally {
    pianoPolling = false;
  }
}, 200);

function scorePageCount(score) {
  const events = (score && score.events) || [];
  let pages = 1;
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

async function loadScoreCatalog() {
  const response = await fetch("/api/scores");
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "No se pudo cargar partituras.");
  scoreCatalog = data;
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
  try {
    await loadScoreCatalog();
    if (!scoreLibraryModal) {
      scoreLibraryModal = new bootstrap.Modal(document.getElementById("scoreLibraryModal"));
      document.getElementById("scoreList").addEventListener("change", (event) => {
        scoreSelectedId = event.target.value || null;
      });
    }
    renderScoreList();
    scoreLibraryModal.show();
  } catch (error) {
    alert(error.message);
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
  const data = await response.json();
  if (!response.ok) {
    alert(data.error || "No se pudo crear la partitura.");
    return;
  }
  scoreSelectedId = data.id;
  await loadScoreCatalog();
  renderScoreList();
}

async function useSelectedScore() {
  const selected = document.getElementById("scoreList").value;
  if (!selected) return;
  const response = await fetch("/api/scores/use", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: selected })
  });
  const data = await response.json();
  if (!response.ok) {
    alert(data.error || "No se pudo activar la partitura.");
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
  const data = await response.json();
  if (!response.ok) {
    alert(data.error || "No se pudo eliminar.");
    return;
  }
  await loadScoreCatalog();
  renderScoreList();
  await loadState();
}

async function editSelectedScore() {
  const selected = document.getElementById("scoreList").value;
  if (!selected) return;
  const response = await fetch("/api/scores/" + encodeURIComponent(selected));
  const data = await response.json();
  if (!response.ok) {
    alert(data.error || "No se pudo cargar la partitura.");
    return;
  }
  scoreEditing = data;
  fillScoreEditor();
  if (!scoreEditorModal) {
    scoreEditorModal = new bootstrap.Modal(document.getElementById("scoreEditorModal"));
  }
  scoreEditorModal.show();
}

function fillScoreEditor() {
  document.getElementById("scoreName").value = scoreEditing.name || "Partitura";
  document.getElementById("scoreTempo").value = scoreEditing.tempo || 120;
  document.getElementById("scoreNumerator").value = (scoreEditing.time_signature && scoreEditing.time_signature[0]) || 4;
  document.getElementById("scoreDenominator").value = (scoreEditing.time_signature && scoreEditing.time_signature[1]) || 4;
  const pageInput = document.getElementById("scorePage");
  pageInput.min = 1;
  pageInput.max = scorePageCount(scoreEditing);
  if (Number(pageInput.value) < 1 || Number(pageInput.value) > Number(pageInput.max)) {
    pageInput.value = 1;
  }
  const noteType = document.getElementById("scoreNoteType");
  noteType.innerHTML = "";
  const types = (scoreCatalog && scoreCatalog.note_types) || [];
  types.forEach((item) => noteType.add(new Option(item.label, item.key)));
  if (!noteType.value && types.length > 0) noteType.value = types[2].key;
  drawScoreCanvas();
}

function applyScoreHeader() {
  if (!scoreEditing) return;
  scoreEditing.name = document.getElementById("scoreName").value.trim() || "Partitura";
  scoreEditing.tempo = Number(document.getElementById("scoreTempo").value) || 120;
  scoreEditing.time_signature = [
    Number(document.getElementById("scoreNumerator").value) || 4,
    Number(document.getElementById("scoreDenominator").value) || 4
  ];
  drawScoreCanvas();
}

function scoreNaturalPitch(basePitch, steps) {
  const naturals = [];
  for (let pitch = 0; pitch < 128; pitch += 1) {
    if ([0, 2, 4, 5, 7, 9, 11].includes(pitch % 12)) naturals.push(pitch);
  }
  const base = Math.max(0, naturals.indexOf(basePitch));
  return naturals[Math.max(0, Math.min(naturals.length - 1, base + steps))];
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

function drawScoreCanvas() {
  if (!scoreEditing) return;
  const canvasScore = document.getElementById("scoreCanvas");
  const context = canvasScore.getContext("2d");
  const width = canvasScore.clientWidth || 900;
  const height = canvasScore.clientHeight || 520;
  canvasScore.width = width;
  canvasScore.height = height;
  context.clearRect(0, 0, width, height);
  context.fillStyle = "#ffffff";
  context.fillRect(0, 0, width, height);
  context.fillStyle = "#333333";
  context.font = "bold 12px Segoe UI";
  const ts = scoreEditing.time_signature || [4, 4];
  context.fillText(
    (scoreEditing.name || "Partitura") + " - " + (scoreEditing.tempo || 120) + " BPM - " + ts[0] + "/" + ts[1],
    width / 2 - 200,
    18
  );
  const systems = (scoreCatalog && scoreCatalog.defaults && scoreCatalog.defaults.systems_per_page) || 6;
  const measuresPerSystem = (scoreCatalog && scoreCatalog.defaults && scoreCatalog.defaults.measures_per_system) || 4;
  const usableTop = 34;
  const usableBottom = height - 12;
  const block = (usableBottom - usableTop) / systems;
  const numerator = Math.max(1, Number(ts[0]) || 4);
  const denominator = [1, 2, 4, 8, 16, 32, 64].includes(Number(ts[1])) ? Number(ts[1]) : 4;
  const beatsPerMeasure = numerator * (4 / denominator);
  const beatsInSystem = beatsPerMeasure * measuresPerSystem;
  scoreGeometry = [];

  for (let systemIndex = 0; systemIndex < systems; systemIndex += 1) {
    const y0 = usableTop + systemIndex * block;
    const y1 = y0 + block - 4;
    const spacing = Math.max(8, Math.min(12, (y1 - y0) / 16));
    const xLeft = 80;
    const xRight = width - 26;
    const trebleTop = y0 + spacing;
    const trebleBottom = trebleTop + 4 * spacing;
    const bassTop = trebleBottom + 3 * spacing;
    const bassBottom = bassTop + 4 * spacing;
    const divider = (trebleBottom + bassTop) / 2;
    context.strokeStyle = "#505050";
    for (let line = 0; line < 5; line += 1) {
      let y = trebleTop + line * spacing;
      context.beginPath(); context.moveTo(xLeft, y); context.lineTo(xRight, y); context.stroke();
      y = bassTop + line * spacing;
      context.beginPath(); context.moveTo(xLeft, y); context.lineTo(xRight, y); context.stroke();
    }
    const totalBeats = Math.max(1, Math.round(beatsInSystem));
    for (let beat = 0; beat <= totalBeats; beat += 1) {
      const ratio = beat / totalBeats;
      const x = xLeft + ratio * (xRight - xLeft);
      context.strokeStyle = beat % Math.max(1, Math.round(beatsPerMeasure)) === 0 ? "#7a7a7a" : "#cfcfcf";
      if (context.strokeStyle === "#cfcfcf") context.setLineDash([2, 3]); else context.setLineDash([]);
      context.beginPath();
      context.moveTo(x, trebleTop);
      context.lineTo(x, bassBottom);
      context.stroke();
    }
    context.setLineDash([]);
    scoreGeometry.push({
      top: y0, bottom: y1, xLeft, xRight, spacing, trebleBottom, bassBottom, divider, beatsInSystem
    });
  }

  const page = Math.max(0, Number(document.getElementById("scorePage").value || 1) - 1);
  const typeMap = scoreTypeMap();
  (scoreEditing.events || []).forEach((event) => {
    if (Number(event.page || 0) !== page) return;
    const systemIndex = Math.floor(Number(event.start_beat || 0) / beatsInSystem);
    if (systemIndex < 0 || systemIndex >= scoreGeometry.length) return;
    const geometry = scoreGeometry[systemIndex];
    const beat = Number(event.start_beat || 0) - systemIndex * beatsInSystem;
    const ratio = beat / Math.max(0.001, beatsInSystem);
    const x = geometry.xLeft + ratio * (geometry.xRight - geometry.xLeft);
    const noteType = typeMap[event.note_type] || { is_rest: false };
    if (noteType.is_rest) {
      context.fillStyle = "#6d2fb8";
      context.font = "bold 11px Segoe UI";
      context.fillText("R", x - 3, geometry.divider + 3);
      return;
    }
    let y = geometry.trebleBottom;
    if (event.staff === "bass") {
      y = geometry.bassBottom - scoreStepsFromPitch(43, Number(event.pitch || 50)) * (geometry.spacing / 2);
    } else {
      y = geometry.trebleBottom - scoreStepsFromPitch(64, Number(event.pitch || 64)) * (geometry.spacing / 2);
    }
    context.fillStyle = "#111111";
    context.beginPath();
    context.ellipse(x, y, 5, 4, 0, 0, Math.PI * 2);
    context.fill();
  });
}

function scoreGeometryFromPoint(x, y) {
  for (const geometry of scoreGeometry) {
    if (y >= geometry.top && y <= geometry.bottom) return geometry;
  }
  return null;
}

function addScoreEventFromCanvas(clientX, clientY) {
  if (!scoreEditing) return;
  const canvasScore = document.getElementById("scoreCanvas");
  const rect = canvasScore.getBoundingClientRect();
  const x = clientX - rect.left;
  const y = clientY - rect.top;
  const geometry = scoreGeometryFromPoint(x, y);
  if (!geometry) return;
  const noteType = document.getElementById("scoreNoteType").value || "quarter";
  const types = scoreTypeMap();
  const info = types[noteType] || { beats: 1, is_rest: false };
  const ratio = Math.max(0, Math.min(1, (x - geometry.xLeft) / Math.max(1, geometry.xRight - geometry.xLeft)));
  const rawBeat = ratio * geometry.beatsInSystem;
  const snap = Number(info.beats) || 1;
  const snapped = Math.round(rawBeat / snap) * snap;
  const systemIndex = scoreGeometry.indexOf(geometry);
  const startBeat = systemIndex * geometry.beatsInSystem + snapped;
  let staff = "treble";
  let pitch = 64;
  if (!info.is_rest) {
    if (y > geometry.divider) {
      staff = "bass";
      const steps = Math.round((geometry.bassBottom - y) / (geometry.spacing / 2));
      pitch = scoreNaturalPitch(43, steps);
    } else {
      const steps = Math.round((geometry.trebleBottom - y) / (geometry.spacing / 2));
      pitch = scoreNaturalPitch(64, steps);
    }
  } else {
    pitch = null;
  }
  const page = Math.max(0, Number(document.getElementById("scorePage").value || 1) - 1);
  scoreEditing.events = scoreEditing.events || [];
  scoreEditing.events.push({
    id: scoreEditing.id + "-evt-" + (scoreEditing.events.length + 1),
    page,
    start_beat: Number(startBeat.toFixed(4)),
    duration_beats: Number((info.beats || 1).toFixed(4)),
    note_type: noteType,
    staff,
    pitch,
    velocity: 84
  });
  scoreEditing.events.sort((a, b) => (a.page - b.page) || (a.start_beat - b.start_beat) || a.id.localeCompare(b.id));
  drawScoreCanvas();
}

function deleteScoreEventFromCanvas(clientX, clientY) {
  if (!scoreEditing || !scoreEditing.events || scoreEditing.events.length === 0) return;
  const canvasScore = document.getElementById("scoreCanvas");
  const rect = canvasScore.getBoundingClientRect();
  const x = clientX - rect.left;
  const y = clientY - rect.top;
  const page = Math.max(0, Number(document.getElementById("scorePage").value || 1) - 1);
  const types = scoreTypeMap();
  let closest = -1;
  let minDistance = 18;
  for (let index = 0; index < scoreEditing.events.length; index += 1) {
    const event = scoreEditing.events[index];
    if (Number(event.page || 0) !== page) continue;
    const numerator = Math.max(1, Number(scoreEditing.time_signature[0]) || 4);
    const denominator = [1, 2, 4, 8, 16, 32, 64].includes(Number(scoreEditing.time_signature[1])) ? Number(scoreEditing.time_signature[1]) : 4;
    const beatsPerMeasure = numerator * (4 / denominator);
    const beatsInSystem = beatsPerMeasure * ((scoreCatalog && scoreCatalog.defaults && scoreCatalog.defaults.measures_per_system) || 4);
    const systemIndex = Math.floor(Number(event.start_beat || 0) / beatsInSystem);
    if (systemIndex < 0 || systemIndex >= scoreGeometry.length) continue;
    const geometry = scoreGeometry[systemIndex];
    const beat = Number(event.start_beat || 0) - systemIndex * beatsInSystem;
    const sx = geometry.xLeft + (beat / Math.max(0.001, beatsInSystem)) * (geometry.xRight - geometry.xLeft);
    let sy = geometry.divider;
    const noteType = types[event.note_type] || { is_rest: false };
    if (!noteType.is_rest) {
      sy = event.staff === "bass"
        ? geometry.bassBottom - scoreStepsFromPitch(43, Number(event.pitch || 50)) * (geometry.spacing / 2)
        : geometry.trebleBottom - scoreStepsFromPitch(64, Number(event.pitch || 64)) * (geometry.spacing / 2);
    }
    const distance = Math.hypot(sx - x, sy - y);
    if (distance < minDistance) {
      minDistance = distance;
      closest = index;
    }
  }
  if (closest >= 0) {
    scoreEditing.events.splice(closest, 1);
    drawScoreCanvas();
  }
}

async function saveScoreEditor() {
  if (!scoreEditing) return;
  applyScoreHeader();
  const response = await fetch("/api/scores/" + encodeURIComponent(scoreEditing.id), {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(scoreEditing)
  });
  const data = await response.json();
  if (!response.ok) {
    alert(data.error || "No se pudo guardar la partitura.");
    return;
  }
  if (scoreEditorModal) scoreEditorModal.hide();
  await loadScoreCatalog();
  renderScoreList();
  await loadState();
}

const scoreCanvasElement = document.getElementById("scoreCanvas");
if (scoreCanvasElement) {
  scoreCanvasElement.addEventListener("pointerdown", (event) => {
    if (event.button === 0) {
      addScoreEventFromCanvas(event.clientX, event.clientY);
    }
  });
  scoreCanvasElement.addEventListener("contextmenu", (event) => {
    event.preventDefault();
    deleteScoreEventFromCanvas(event.clientX, event.clientY);
  });
}

const scorePageInput = document.getElementById("scorePage");
if (scorePageInput) {
  scorePageInput.addEventListener("change", () => {
    if (!scoreEditing) return;
    const pages = scorePageCount(scoreEditing);
    const current = Math.max(1, Math.min(pages, Number(scorePageInput.value) || 1));
    scorePageInput.value = current;
    drawScoreCanvas();
  });
}

window.addEventListener("resize", () => {
  if (scoreEditing) {
    drawScoreCanvas();
  }
});
