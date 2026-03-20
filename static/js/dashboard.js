// ── Audio Alarm Engine ─────────────────────────────────────────────────────
let audioCtx = null;
let alarmInterval = null;
let alarmMuted = false;
let alarmVolume = 0.8;
let soundEnabled = true;
let currentDensity = 'Low';
let alarmDismissed = false;

function getAudioCtx() {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    if (audioCtx.state === 'suspended') audioCtx.resume();
    return audioCtx;
}

/**
 * Play a single beep tone.
 * @param {number} freq      - Hz
 * @param {number} duration  - seconds
 * @param {number} vol       - 0..1
 * @param {string} type      - oscillator type
 * @param {number} startAt   - audioCtx.currentTime offset
 */
function beep(freq, duration, vol, type = 'square', startAt = 0) {
    const ctx = getAudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);

    osc.type = type;
    osc.frequency.setValueAtTime(freq, ctx.currentTime + startAt);

    gain.gain.setValueAtTime(0, ctx.currentTime + startAt);
    gain.gain.linearRampToValueAtTime(vol, ctx.currentTime + startAt + 0.01);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + startAt + duration);

    osc.start(ctx.currentTime + startAt);
    osc.stop(ctx.currentTime + startAt + duration + 0.05);
}

/**
 * Play the alarm pattern matching the current density level.
 * High   → double beep, medium pitch
 * Danger → rapid triple beep, high pitch, louder
 */
function playAlarm(density) {
    if (!soundEnabled || alarmMuted) return;
    const vol = alarmVolume;

    if (density === 'Danger') {
        // Rapid urgent triple beep — 880 Hz
        beep(880, 0.18, vol, 'square', 0.00);
        beep(880, 0.18, vol, 'square', 0.22);
        beep(1100, 0.25, vol, 'square', 0.44);
    } else if (density === 'High') {
        // Double beep — 660 Hz
        beep(660, 0.22, vol * 0.85, 'sawtooth', 0.00);
        beep(660, 0.22, vol * 0.85, 'sawtooth', 0.30);
    }
}

/** Start repeating alarm loop based on density. */
function startAlarm(density) {
    stopAlarm();
    if (!soundEnabled || alarmMuted) return;

    // Play immediately
    playAlarm(density);

    // Repeat interval: Danger = 1.2s, High = 2.5s
    const interval = density === 'Danger' ? 1200 : 2500;
    alarmInterval = setInterval(() => {
        if (!alarmMuted && soundEnabled) playAlarm(density);
    }, interval);
}

function stopAlarm() {
    if (alarmInterval) { clearInterval(alarmInterval); alarmInterval = null; }
}

function toggleAlarmMute() {
    alarmMuted = !alarmMuted;
    const btn = document.getElementById('muteBtn');
    if (btn) btn.textContent = alarmMuted ? '🔔 Unmute' : '🔇 Mute';
    if (alarmMuted) stopAlarm();
    else if (currentDensity === 'High' || currentDensity === 'Danger') startAlarm(currentDensity);
}

function onSoundToggle() {
    soundEnabled = document.getElementById('soundToggle').checked;
    if (!soundEnabled) stopAlarm();
    else if (currentDensity === 'High' || currentDensity === 'Danger') startAlarm(currentDensity);
}

function onVolumeChange() {
    const slider = document.getElementById('volumeSlider');
    alarmVolume = parseInt(slider.value) / 100;
    document.getElementById('volumeLabel').textContent = slider.value + '%';
}

// ── WebSocket ──────────────────────────────────────────────────────────────
const socket = io();
let heatmapEnabled = false;
let prevCount = 0;

socket.on('connect', () => setIndicator('wsIndicator', '● Connected', 'connected'));
socket.on('disconnect', () => setIndicator('wsIndicator', '● Disconnected', 'disconnected'));
socket.on('alert_triggered', data => {
    showNotification(`⚠️ ALERT: ${data.count} people detected!`, 'error');
    if (!alarmDismissed) startAlarm(data.density || 'High');
});

function setIndicator(id, text, cls) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = text;
    el.className = 'status-pill ' + cls;
}

// ── Chart ──────────────────────────────────────────────────────────────────
const ctx = document.getElementById('crowdChart').getContext('2d');
const crowdChart = new Chart(ctx, {
    type: 'line',
    data: {
        labels: [],
        datasets: [{
            label: 'People Count',
            data: [],
            borderColor: '#2563eb',
            backgroundColor: 'rgba(37,99,235,0.08)',
            borderWidth: 2.5,
            tension: 0.4,
            fill: true,
            pointRadius: 3,
            pointHoverRadius: 6,
        }]
    },
    options: {
        responsive: true,
        maintainAspectRatio: true,
        animation: { duration: 300 },
        scales: {
            y: { beginAtZero: true, ticks: { stepSize: 5 } },
            x: { ticks: { maxTicksLimit: 10 } }
        },
        plugins: { legend: { display: true, position: 'top' } }
    }
});

function updateChart(timestamp, count) {
    if (crowdChart.data.labels.length > 30) {
        crowdChart.data.labels.shift();
        crowdChart.data.datasets[0].data.shift();
    }
    crowdChart.data.labels.push(timestamp);
    crowdChart.data.datasets[0].data.push(count);
    crowdChart.update('none');
}

function clearChart() {
    crowdChart.data.labels = [];
    crowdChart.data.datasets[0].data = [];
    crowdChart.update();
}

// ── Stats polling (fallback only — primary path is WebSocket) ─────────────
let _wsReceived = false;
socket.on('stats_update', data => { _wsReceived = true; applyStats(data); });

function updateStats() {
    // Only poll HTTP if WebSocket hasn't delivered data yet
    if (_wsReceived) return;
    fetch('/get_stats')
        .then(r => r.json())
        .then(data => {
            applyStats(data);
            const camEl = document.getElementById('cameraIndicator');
            if (camEl) {
                camEl.textContent = data.camera_ok ? '📷 Camera OK' : '📷 No Camera';
                camEl.className = 'status-pill ' + (data.camera_ok ? 'connected' : 'disconnected');
            }
        })
        .catch(() => {});
}

function applyStats(data) {
    document.getElementById('peopleCount').textContent = data.count;

    const densityEl = document.getElementById('densityLevel');
    densityEl.textContent = data.density;
    densityEl.className = 'stat-value density-' + data.density.toLowerCase();

    // Density bar
    const bar = document.getElementById('densityBar');
    if (bar) {
        const pct = { Low: 25, Medium: 50, High: 75, Danger: 100 }[data.density] || 0;
        bar.style.width = pct + '%';
        bar.className = 'density-bar density-bar-' + data.density.toLowerCase();
    }

    // Trend arrow
    const trendEl = document.getElementById('countTrend');
    if (trendEl) {
        const diff = data.count - prevCount;
        trendEl.textContent = diff > 0 ? '▲ +' + diff : diff < 0 ? '▼ ' + diff : '— stable';
        trendEl.style.color = diff > 0 ? '#ef4444' : diff < 0 ? '#10b981' : '#64748b';
    }
    prevCount = data.count;

    // FPS badge
    if (data.fps !== undefined) {
        const fpsBadge = document.getElementById('fpsBadge');
        if (fpsBadge) fpsBadge.textContent = data.fps + ' FPS';
    }

    // ── Alarm logic ──────────────────────────────────────────────────────
    const prevDensity = currentDensity;
    currentDensity = data.density;

    const alertCard = document.getElementById('alertCard');
    const statusEl = document.getElementById('status');

    if (data.density === 'Danger') {
        // Danger — full red screen flash + heavy alarm
        statusEl.textContent = 'DANGER';
        statusEl.style.color = '#ef4444';
        alertCard.style.display = 'block';
        document.getElementById('alertMsg').textContent = '🚨 DANGER — CROWD LIMIT EXCEEDED';
        alertCard.style.background = 'linear-gradient(135deg,#7f1d1d,#dc2626)';
        document.body.classList.add('screen-flash');

        if (!alarmDismissed && prevDensity !== 'Danger') {
            startAlarm('Danger');
        }

    } else if (data.density === 'High') {
        // High — orange alert + double beep
        statusEl.textContent = 'HIGH';
        statusEl.style.color = '#f97316';
        alertCard.style.display = 'block';
        document.getElementById('alertMsg').textContent = '⚠️ HIGH CROWD — Approaching limit';
        alertCard.style.background = 'linear-gradient(135deg,#7c2d12,#ea580c)';
        document.body.classList.remove('screen-flash');

        if (!alarmDismissed && prevDensity !== 'High' && prevDensity !== 'Danger') {
            startAlarm('High');
        }

    } else {
        // Safe / Low / Medium — stop alarm
        statusEl.textContent = data.density === 'Medium' ? 'Moderate' : 'Safe';
        statusEl.style.color = data.density === 'Medium' ? '#f59e0b' : '#10b981';
        alertCard.style.display = 'none';
        document.body.classList.remove('screen-flash');
        stopAlarm();
        alarmDismissed = false; // reset dismiss when crowd clears
    }

    const lastEl = document.getElementById('lastUpdate');
    if (lastEl) lastEl.textContent = 'Updated ' + data.timestamp;

    updateChart(data.timestamp, data.count);
}

// ── Controls ───────────────────────────────────────────────────────────────
function captureSnapshot() {
    fetch('/capture_snapshot', { method: 'POST' })
        .then(r => r.json())
        .then(d => showNotification(d.success ? 'Snapshot captured' : 'Failed: ' + d.error,
                                    d.success ? 'success' : 'error'))
        .catch(() => showNotification('Error capturing snapshot', 'error'));
}

function dismissAlert() {
    alarmDismissed = true;
    stopAlarm();
    document.getElementById('alertCard').style.display = 'none';
    document.body.classList.remove('screen-flash');
}

function toggleHeatmap() {
    heatmapEnabled = !heatmapEnabled;
    fetch('/toggle_heatmap', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: heatmapEnabled }),
    }).then(() => {
        const btn = document.getElementById('heatmapBtn');
        if (btn) btn.textContent = heatmapEnabled ? '🌡️ Heatmap On' : '🌡️ Heatmap Off';
        showNotification('Heatmap ' + (heatmapEnabled ? 'enabled' : 'disabled'), 'info');
    });
}

function setPrivacy() {
    const val = document.getElementById('privacySelect').value;
    fetch('/toggle_privacy', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filter_type: val }),
    }).then(() => showNotification('Privacy filter: ' + val, 'info'));
}

// ── Notification toast ─────────────────────────────────────────────────────
function showNotification(message, type) {
    const el = document.createElement('div');
    el.className = 'notification notification-' + type;
    el.textContent = message;
    document.body.appendChild(el);
    setTimeout(() => el.classList.add('show'), 50);
    setTimeout(() => { el.classList.remove('show'); setTimeout(() => el.remove(), 300); }, 3500);
}

// ── Zone counts polling ────────────────────────────────────────────────────
function updateZoneCounts() {
    fetch('/get_zone_counts')
        .then(r => r.json())
        .then(data => {
            const widget = document.getElementById('zoneCountsWidget');
            const body = document.getElementById('zoneCountsBody');
            if (!widget || !body) return;
            const zones = Object.entries(data);
            if (!zones.length) { widget.style.display = 'none'; return; }
            widget.style.display = 'block';
            body.innerHTML = zones.map(([name, count]) => `
                <div class="zone-count-card">
                    <div class="zone-count-name">${name}</div>
                    <div class="zone-count-val">${count}</div>
                </div>`).join('');
        })
        .catch(() => {});
}

// ── Init ───────────────────────────────────────────────────────────────────
document.addEventListener('click', () => getAudioCtx(), { once: true });
document.addEventListener('keydown', () => getAudioCtx(), { once: true });

// HTTP fallback poll — only fires when WS hasn't delivered data
setInterval(updateStats, 3000);
setInterval(updateZoneCounts, 8000);
updateStats();
updateZoneCounts();
