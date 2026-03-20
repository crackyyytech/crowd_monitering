// ── Per-Camera Sound Engine ────────────────────────────────────────────────
const CAM_FREQS = [220, 277, 330, 370, 440, 523, 587, 659];
let audioCtx = null;
let mcSoundEnabled = true;
let mcVolume = 0.75;
const cameraAlarms = {};

function getMcAudioCtx() {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    if (audioCtx.state === 'suspended') audioCtx.resume();
    return audioCtx;
}

function mcBeep(freq, duration, vol, type = 'square', offset = 0) {
    const ctx = getMcAudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain); gain.connect(ctx.destination);
    osc.type = type;
    osc.frequency.setValueAtTime(freq, ctx.currentTime + offset);
    gain.gain.setValueAtTime(0, ctx.currentTime + offset);
    gain.gain.linearRampToValueAtTime(vol, ctx.currentTime + offset + 0.01);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + offset + duration);
    osc.start(ctx.currentTime + offset);
    osc.stop(ctx.currentTime + offset + duration + 0.05);
}

function playCameraAlarm(cameraId, density) {
    if (!mcSoundEnabled) return;
    const f = CAM_FREQS[cameraId % CAM_FREQS.length];
    const v = mcVolume;
    if (density === 'Danger') {
        mcBeep(f*2, 0.15, v, 'square', 0.00);
        mcBeep(f*2, 0.15, v, 'square', 0.18);
        mcBeep(f*2.5, 0.22, v, 'square', 0.36);
    } else if (density === 'High') {
        mcBeep(f, 0.20, v*0.85, 'sawtooth', 0.00);
        mcBeep(f, 0.20, v*0.85, 'sawtooth', 0.28);
    }
}

function startCameraAlarm(cameraId, density) {
    stopCameraAlarm(cameraId);
    if (!mcSoundEnabled) return;
    playCameraAlarm(cameraId, density);
    const ms = density === 'Danger' ? 1200 : 2500;
    cameraAlarms[cameraId] = {
        interval: setInterval(() => { if (mcSoundEnabled) playCameraAlarm(cameraId, density); }, ms),
        density,
    };
}

function stopCameraAlarm(cameraId) {
    if (cameraAlarms[cameraId]) { clearInterval(cameraAlarms[cameraId].interval); delete cameraAlarms[cameraId]; }
}

function stopAllAlarms() {
    Object.keys(cameraAlarms).forEach(id => stopCameraAlarm(parseInt(id)));
}

function onMcSoundToggle() {
    mcSoundEnabled = document.getElementById('mcSoundToggle').checked;
    if (!mcSoundEnabled) stopAllAlarms();
    else activeCameras.forEach(cam => {
        if (cam.density === 'High' || cam.density === 'Danger') startCameraAlarm(cam.camera_id, cam.density);
    });
}

function onMcVolumeChange() {
    const s = document.getElementById('mcVolumeSlider');
    mcVolume = parseInt(s.value) / 100;
    document.getElementById('mcVolumeLabel').textContent = s.value + '%';
}

function toggleCameraMute(cameraId) {
    if (mutedCameras.has(cameraId)) {
        mutedCameras.delete(cameraId);
        const cam = activeCameras.find(c => c.camera_id === cameraId);
        if (cam && (cam.density === 'High' || cam.density === 'Danger')) startCameraAlarm(cameraId, cam.density);
        const btn = document.getElementById('mute-' + cameraId);
        if (btn) { btn.textContent = '🔇'; btn.title = 'Mute'; }
    } else {
        mutedCameras.add(cameraId);
        stopCameraAlarm(cameraId);
        const btn = document.getElementById('mute-' + cameraId);
        if (btn) { btn.textContent = '🔔'; btn.title = 'Unmute'; }
    }
}

// ── State ──────────────────────────────────────────────────────────────────
let activeCameras = [];
let currentLayout = 1;
let statsInterval = null;
let fullscreenCamId = null;
let autoLayout = true;
const mutedCameras = new Set();
const prevDensities = {};

// ── Auto-scan on page load ─────────────────────────────────────────────────
const MAX_SCAN_ID = 9; // scan camera IDs 0..9

/**
 * Called once on DOMContentLoaded.
 * Shows the radar overlay, probes each camera ID via /test_camera/:id,
 * adds all working ones, then hides the overlay.
 */
async function autoScanAndAdd() {
    setScanState('scanning', 'Scanning cameras...');
    showOverlay(true);

    const found = [];

    for (let i = 0; i <= MAX_SCAN_ID; i++) {
        setOverlayDetail(`Checking camera ${i} of ${MAX_SCAN_ID}...`);
        setOverlayProgress(Math.round((i / (MAX_SCAN_ID + 1)) * 100));
        setScanBarProgress(Math.round((i / (MAX_SCAN_ID + 1)) * 100));

        try {
            const res = await fetch(`/test_camera/${i}`);
            const data = await res.json();
            if (data.success) {
                found.push(i);
                setOverlayDetail(`✓ Camera ${i} found — adding...`);
                await addCameraById(i, `Camera ${i}`);
            }
        } catch (_) { /* skip */ }

        // Small delay so the animation is visible
        await sleep(120);
    }

    setOverlayProgress(100);
    setScanBarProgress(100);

    if (found.length === 0) {
        setOverlayDetail('No cameras detected.');
        setScanState('none', 'No cameras found');
        await sleep(800);
        showOverlay(false);
        showEmptyState(true);
    } else {
        setOverlayDetail(`Found ${found.length} camera${found.length > 1 ? 's' : ''} — starting feeds...`);
        setScanState('done', `${found.length} camera${found.length > 1 ? 's' : ''} active`);
        await sleep(600);
        showOverlay(false);
        if (autoLayout) applyBestLayout(found.length);
    }

    document.getElementById('rescanBtn').style.display = 'block';
    refreshStats();
    statsInterval = setInterval(refreshStats, 3000);  // 3s is plenty
}

/** Re-scan: remove all current cameras then scan again */
async function rescanCameras() {
    clearInterval(statsInterval);
    statsInterval = null;

    // Remove all active cameras
    const ids = activeCameras.map(c => c.camera_id);
    for (const id of ids) {
        stopCameraAlarm(id);
        mutedCameras.delete(id);
        delete prevDensities[id];
        await fetch('/multi_camera_remove', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ camera_id: id }),
        });
        removeTile(id);
    }
    activeCameras = [];
    updateSidebar();
    updateTotals();
    showEmptyState(false);

    await autoScanAndAdd();
}

/** Add a single camera by ID, returns true if added */
async function addCameraById(id, name) {
    try {
        const res = await fetch('/multi_camera_add', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ camera_id: id, name }),
        });
        const d = await res.json();
        return d.success;
    } catch (_) { return false; }
}

/** Pick the best grid layout for N cameras */
function applyBestLayout(n) {
    if (!autoLayout) return;
    const best = n <= 1 ? 1 : n === 2 ? 2 : n <= 4 ? 4 : n <= 6 ? 6 : 9;
    setLayout(best);
}

// ── Overlay helpers ────────────────────────────────────────────────────────
function showOverlay(visible) {
    const el = document.getElementById('scanOverlay');
    if (el) el.style.display = visible ? 'flex' : 'none';
}

function setOverlayDetail(text) {
    const el = document.getElementById('overlayScanDetail');
    if (el) el.textContent = text;
}

function setOverlayProgress(pct) {
    const el = document.getElementById('overlayProgress');
    if (el) el.style.width = pct + '%';
}

function setScanBarProgress(pct) {
    const el = document.getElementById('scanBar');
    if (el) el.style.width = pct + '%';
}

function setScanState(state, label) {
    const dot = document.getElementById('scanDot');
    const lbl = document.getElementById('scanLabel');
    if (lbl) lbl.textContent = label;
    if (dot) dot.className = 'scan-dot ' + state;
}

function showEmptyState(visible) {
    const el = document.getElementById('emptyState');
    if (el) el.style.display = visible ? 'flex' : 'none';
}

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

// ── Manual camera add (sidebar form) ──────────────────────────────────────
function addCamera() {
    const id = parseInt(document.getElementById('addCamId').value);
    const name = document.getElementById('addCamName').value.trim() || `Camera ${id}`;
    if (isNaN(id)) return showToast('Enter a valid Camera ID', 'error');

    fetch('/multi_camera_add', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ camera_id: id, name }),
    })
    .then(r => r.json())
    .then(d => {
        if (d.success) {
            showToast(`Camera ${id} added`, 'success');
            document.getElementById('addCamName').value = '';
            showEmptyState(false);
            refreshStats();
            if (autoLayout) applyBestLayout(activeCameras.length + 1);
        } else {
            showToast(`Camera ${id} already active`, 'warning');
        }
    });
}

function removeCamera(cameraId) {
    stopCameraAlarm(cameraId);
    mutedCameras.delete(cameraId);
    delete prevDensities[cameraId];

    fetch('/multi_camera_remove', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ camera_id: cameraId }),
    })
    .then(r => r.json())
    .then(() => {
        removeTile(cameraId);
        refreshStats();
        showToast(`Camera ${cameraId} removed`, 'info');
        if (autoLayout) applyBestLayout(activeCameras.length);
    });
}

// ── Stats refresh + alarm logic ────────────────────────────────────────────
function refreshStats() {
    fetch('/multi_camera_stats')
        .then(r => r.json())
        .then(data => {
            const incoming = data.cameras || [];

            incoming.forEach(cam => {
                if (!activeCameras.find(c => c.camera_id === cam.camera_id)) {
                    activeCameras.push(cam);
                    addTile(cam);
                }
            });

            activeCameras.forEach(cam => {
                if (!incoming.find(c => c.camera_id === cam.camera_id)) removeTile(cam.camera_id);
            });

            activeCameras = incoming;

            activeCameras.forEach(cam => {
                const id = cam.camera_id;
                const curr = cam.density;
                prevDensities[id] = curr;

                if ((curr === 'High' || curr === 'Danger') && !mutedCameras.has(id)) {
                    const running = cameraAlarms[id];
                    if (!running || running.density !== curr) startCameraAlarm(id, curr);
                } else if (curr !== 'High' && curr !== 'Danger') {
                    stopCameraAlarm(id);
                    if (mutedCameras.has(id)) {
                        mutedCameras.delete(id);
                        const btn = document.getElementById('mute-' + id);
                        if (btn) { btn.textContent = '🔇'; btn.title = 'Mute'; }
                    }
                }
            });

            updateTileStats();
            updateSidebar();
            updateTotals();

            if (fullscreenCamId !== null) {
                const cam = activeCameras.find(c => c.camera_id === fullscreenCamId);
                if (cam) updateFsInfo(cam);
            }
        });
}

// ── Grid management ────────────────────────────────────────────────────────
function addTile(cam) {
    const grid = document.getElementById('cameraGrid');
    showEmptyState(false);

    const freqLabel = CAM_FREQS[cam.camera_id % CAM_FREQS.length] + ' Hz';
    const tile = document.createElement('div');
    tile.className = 'cam-tile';
    tile.id = 'tile-' + cam.camera_id;
    tile.dataset.camId = cam.camera_id;
    tile.onclick = e => { if (!e.target.closest('.cam-mute-btn')) openFullscreen(cam.camera_id); };

    tile.innerHTML = `
        <div class="cam-tile-overlay">
            <span class="cam-tile-name">${cam.name}</span>
            <div class="cam-tile-top-right">
                <span class="cam-sound-tag" title="Alert tone: ${freqLabel}">🔊 ${freqLabel}</span>
                <span class="cam-tile-live">● LIVE</span>
            </div>
        </div>
        <img src="/multi_camera_feed/${cam.camera_id}" alt="${cam.name}" onerror="this.src=''">
        <div class="cam-tile-stats">
            <span class="cam-tile-count" id="count-${cam.camera_id}">${cam.count} people</span>
            <span class="cam-tile-density density-${cam.density.toLowerCase()}" id="density-${cam.camera_id}">${cam.density}</span>
            <button class="cam-mute-btn" id="mute-${cam.camera_id}"
                    onclick="toggleCameraMute(${cam.camera_id})" title="Mute alarm">🔇</button>
        </div>
        <div class="cam-tile-alert-badge" id="alert-${cam.camera_id}">⚠ ALERT</div>`;

    grid.appendChild(tile);
    applyLayout(currentLayout);
}

function removeTile(cameraId) {
    document.getElementById('tile-' + cameraId)?.remove();
    activeCameras = activeCameras.filter(c => c.camera_id !== cameraId);
    if (!document.getElementById('cameraGrid').querySelectorAll('.cam-tile').length) showEmptyState(true);
    applyLayout(currentLayout);
}

function updateTileStats() {
    activeCameras.forEach(cam => {
        const countEl   = document.getElementById('count-'   + cam.camera_id);
        const densityEl = document.getElementById('density-' + cam.camera_id);
        const tile      = document.getElementById('tile-'    + cam.camera_id);
        if (countEl)   countEl.textContent = cam.count + ' people';
        if (densityEl) { densityEl.textContent = cam.density; densityEl.className = 'cam-tile-density density-' + cam.density.toLowerCase(); }
        if (tile)      tile.classList.toggle('alert-tile', cam.alert);
    });
}

// ── Sidebar ────────────────────────────────────────────────────────────────
function updateSidebar() {
    const list  = document.getElementById('activeCameraList');
    const badge = document.getElementById('activeBadge');
    badge.textContent = activeCameras.length;

    if (!activeCameras.length) {
        list.innerHTML = '<p style="color:#475569;font-size:.8rem;">No cameras active</p>';
        return;
    }

    list.innerHTML = activeCameras.map(cam => {
        const freq  = CAM_FREQS[cam.camera_id % CAM_FREQS.length];
        const muted = mutedCameras.has(cam.camera_id);
        return `
        <div class="cam-list-item ${cam.alert ? 'alert-active' : ''}">
            <div class="cam-list-info">
                <div class="cam-list-name">${cam.name}
                    <span class="cam-freq-badge">🔊 ${freq}Hz</span>
                </div>
                <div class="cam-list-count">${cam.count} people · ${cam.density}${cam.alert ? ' ⚠' : ''}</div>
            </div>
            <div style="display:flex;gap:.25rem;align-items:center;">
                <button class="cam-list-mute ${muted ? 'muted' : ''}"
                        onclick="toggleCameraMute(${cam.camera_id})"
                        title="${muted ? 'Unmute' : 'Mute'}">${muted ? '🔔' : '🔇'}</button>
                <button class="cam-list-remove" onclick="removeCamera(${cam.camera_id})" title="Remove">✕</button>
            </div>
        </div>`;
    }).join('');
}

function updateTotals() {
    document.getElementById('totalPeople').textContent  = activeCameras.reduce((s, c) => s + c.count, 0);
    document.getElementById('totalCameras').textContent = activeCameras.length;
    document.getElementById('totalAlerts').textContent  = activeCameras.filter(c => c.alert).length;
}

// ── Layout ─────────────────────────────────────────────────────────────────
function setLayout(n) {
    currentLayout = n;
    document.querySelectorAll('.layout-btn').forEach(b => b.classList.remove('active'));
    document.getElementById('layout-' + n)?.classList.add('active');
    applyLayout(n);
}

function applyLayout(n) {
    document.getElementById('cameraGrid').className = 'mc-grid' + (n > 1 ? ' layout-' + n : '');
}

// ── Fullscreen ─────────────────────────────────────────────────────────────
function openFullscreen(cameraId) {
    const cam = activeCameras.find(c => c.camera_id === cameraId);
    if (!cam) return;
    fullscreenCamId = cameraId;
    document.getElementById('fsImage').src = '/multi_camera_feed/' + cameraId;
    updateFsInfo(cam);
    document.getElementById('fullscreenOverlay').classList.add('open');
}

function updateFsInfo(cam) {
    const freq = CAM_FREQS[cam.camera_id % CAM_FREQS.length];
    document.getElementById('fsInfo').innerHTML =
        `<strong>${cam.name}</strong> &nbsp;|&nbsp; ${cam.count} people &nbsp;|&nbsp;
         Density: ${cam.density} &nbsp;|&nbsp; 🔊 ${freq} Hz
         ${cam.alert ? ' &nbsp;<span style="color:#ef4444;">⚠ ALERT</span>' : ''}`;
}

function closeFullscreen() {
    fullscreenCamId = null;
    document.getElementById('fullscreenOverlay').classList.remove('open');
    document.getElementById('fsImage').src = '';
}

document.addEventListener('keydown', e => { if (e.key === 'Escape') closeFullscreen(); });

// ── Toast ──────────────────────────────────────────────────────────────────
function showToast(message, type) {
    const el = document.createElement('div');
    el.className = 'notification notification-' + type;
    el.textContent = message;
    el.style.cssText = 'position:fixed;top:1rem;right:1rem;z-index:9999;';
    document.body.appendChild(el);
    setTimeout(() => el.classList.add('show'), 50);
    setTimeout(() => { el.classList.remove('show'); setTimeout(() => el.remove(), 300); }, 3000);
}

// ── Init ───────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    document.addEventListener('click',   () => getMcAudioCtx(), { once: true });
    document.addEventListener('keydown', () => getMcAudioCtx(), { once: true });

    document.getElementById('autoLayoutToggle').addEventListener('change', e => {
        autoLayout = e.target.checked;
        if (autoLayout) applyBestLayout(activeCameras.length);
    });

    // Kick off auto-scan immediately on page load
    autoScanAndAdd();
});
