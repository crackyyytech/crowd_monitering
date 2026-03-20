// ── WebSocket ──────────────────────────────────────────────────────────────
const socket = io();

socket.on('connect', () => {
    setWsStatus('Connected', 'connected');
});
socket.on('disconnect', () => {
    setWsStatus('Disconnected', 'disconnected');
});
socket.on('recording_status', data => updateRecordingStatus(data.recording));

function setWsStatus(text, cls) {
    ['wsStatus', 'wsStatusDetail'].forEach(id => {
        const el = document.getElementById(id);
        if (!el) return;
        el.textContent = id === 'wsStatus' ? '● ' + text : text;
        el.className = (id === 'wsStatus' ? 'status-pill ' : 'status-indicator ') + cls;
    });
}

// ── Metrics Chart ──────────────────────────────────────────────────────────
let metricsChart;
function initMetricsChart() {
    const ctx = document.getElementById('metricsChart');
    if (!ctx) return;
    metricsChart = new Chart(ctx.getContext('2d'), {
        type: 'line',
        data: {
            labels: [],
            datasets: [
                { label: 'CPU %', data: [], borderColor: '#ef4444', backgroundColor: 'rgba(239,68,68,0.05)', tension: 0.4, fill: true },
                { label: 'Memory %', data: [], borderColor: '#3b82f6', backgroundColor: 'rgba(59,130,246,0.05)', tension: 0.4, fill: true },
            ]
        },
        options: {
            responsive: true,
            animation: { duration: 200 },
            scales: { y: { beginAtZero: true, max: 100 }, x: { ticks: { maxTicksLimit: 8 } } },
            plugins: { legend: { position: 'top' } }
        }
    });
}

function updateMetricsChart(ts, cpu, mem) {
    if (!metricsChart) return;
    if (metricsChart.data.labels.length > 30) {
        metricsChart.data.labels.shift();
        metricsChart.data.datasets.forEach(d => d.data.shift());
    }
    metricsChart.data.labels.push(ts);
    metricsChart.data.datasets[0].data.push(cpu);
    metricsChart.data.datasets[1].data.push(mem);
    metricsChart.update('none');
}

// ── System Metrics ─────────────────────────────────────────────────────────
function loadSystemMetrics() {
    fetch('/get_system_metrics')
        .then(r => r.json())
        .then(data => {
            const s = data.system;
            const p = data.process;

            setText('cpuUsage', s.cpu_percent + '%');
            setProgress('cpuProgress', s.cpu_percent);
            setText('memoryUsage', s.memory_percent + '%');
            setProgress('memoryProgress', s.memory_percent);
            setText('diskUsage', s.disk_percent + '%');
            setProgress('diskProgress', s.disk_percent);

            setText('fps', s.fps);
            const h = Math.floor(s.uptime_seconds / 3600);
            const m = Math.floor((s.uptime_seconds % 3600) / 60);
            setText('uptime', h + 'h ' + m + 'm');
            setText('processCpu', p.cpu_percent + '%');
            setText('processMemory', p.memory_mb + ' MB');
            setText('threads', p.threads);
            setText('procStatus', p.status);

            updateMetricsChart(s.timestamp, s.cpu_percent, s.memory_percent);

            // Health indicator
            const healthEl = document.getElementById('healthStatus');
            const sysHealthEl = document.getElementById('sysHealth');
            const h_cls = { ok: 'connected', warning: 'warning', critical: 'disconnected' }[data.health] || '';
            const h_txt = { ok: '✓ Healthy', warning: '⚠ Warning', critical: '✗ Critical' }[data.health] || data.health;
            if (healthEl) { healthEl.textContent = h_txt; healthEl.className = 'status-pill ' + h_cls; }
            if (sysHealthEl) { sysHealthEl.textContent = h_txt; sysHealthEl.className = 'status-indicator ' + h_cls; }
        })
        .catch(console.error);
}

function setText(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
}

function setProgress(id, pct) {
    const el = document.getElementById(id);
    if (!el) return;
    el.style.width = pct + '%';
    el.style.background = pct > 80
        ? 'linear-gradient(90deg,#dc2626,#b91c1c)'
        : pct > 60
        ? 'linear-gradient(90deg,#f59e0b,#d97706)'
        : 'linear-gradient(90deg,#10b981,#059669)';
}

// ── Recording ──────────────────────────────────────────────────────────────
let recTimer = null;
let recSeconds = 0;

function startRecording() {
    fetch('/start_recording', { method: 'POST' })
        .then(r => r.json())
        .then(d => {
            if (d.success) {
                updateRecordingStatus(true);
                showNotification('Recording started', 'success');
            } else {
                showNotification(d.error || 'Cannot start recording', 'error');
            }
        });
}

function stopRecording() {
    fetch('/stop_recording', { method: 'POST' })
        .then(r => r.json())
        .then(d => {
            if (d.success) {
                updateRecordingStatus(false);
                showNotification('Recording saved', 'success');
                loadRecordings();
            }
        });
}

function updateRecordingStatus(recording) {
    const startBtn = document.getElementById('startRecBtn');
    const stopBtn = document.getElementById('stopRecBtn');
    const dot = document.getElementById('statusDot');
    const text = document.getElementById('statusText');
    const dur = document.getElementById('recDuration');

    if (recording) {
        if (startBtn) startBtn.disabled = true;
        if (stopBtn) stopBtn.disabled = false;
        if (dot) dot.classList.add('recording');
        if (text) text.textContent = 'Recording...';
        recSeconds = 0;
        if (recTimer) clearInterval(recTimer);
        recTimer = setInterval(() => {
            recSeconds++;
            const m = Math.floor(recSeconds / 60).toString().padStart(2, '0');
            const s = (recSeconds % 60).toString().padStart(2, '0');
            if (dur) dur.textContent = m + ':' + s;
        }, 1000);
    } else {
        if (startBtn) startBtn.disabled = false;
        if (stopBtn) stopBtn.disabled = true;
        if (dot) dot.classList.remove('recording');
        if (text) text.textContent = 'Not Recording';
        if (dur) dur.textContent = '';
        if (recTimer) { clearInterval(recTimer); recTimer = null; }
    }
}

function loadRecordings() {
    fetch('/get_recordings')
        .then(r => r.json())
        .then(data => {
            const container = document.getElementById('recordingsList');
            if (!data.length) { container.innerHTML = '<p style="color:#666;">No recordings</p>'; return; }
            container.innerHTML = data.map(rec => `
                <div class="recording-item" style="display:flex;justify-content:space-between;align-items:center;">
                    <span>${rec.filename} (${rec.size_mb} MB)</span>
                    <button onclick="deleteRecording('${rec.filename}')" class="btn btn-sm btn-danger">🗑</button>
                </div>`).join('');
        });
}

function deleteRecording(filename) {
    if (!confirm('Delete ' + filename + '?')) return;
    fetch('/delete_recording/' + filename, { method: 'POST' })
        .then(() => { showNotification('Recording deleted', 'success'); loadRecordings(); });
}

// ── Notifications ──────────────────────────────────────────────────────────
function loadNotifications() {
    fetch('/get_notifications')
        .then(r => r.json())
        .then(data => {
            const badge = document.getElementById('notifBadge');
            if (badge) {
                badge.textContent = data.unread_count;
                badge.style.display = data.unread_count > 0 ? 'inline' : 'none';
            }
            const container = document.getElementById('notificationsList');
            if (!data.notifications.length) { container.innerHTML = '<p style="color:#666;">No notifications</p>'; return; }
            container.innerHTML = data.notifications.map(n => `
                <div class="notification-item ${n.read ? '' : 'unread'} ${n.type}" onclick="markAsRead(${n.id})">
                    <div>${n.message}</div>
                    <small>${n.timestamp}</small>
                </div>`).join('');
        });
}

function markAsRead(id) {
    fetch('/mark_notification_read/' + id, { method: 'POST' }).then(loadNotifications);
}

function markAllRead() {
    fetch('/mark_all_notifications_read', { method: 'POST' }).then(loadNotifications);
}

function clearNotifications() {
    fetch('/clear_notifications', { method: 'POST' }).then(loadNotifications);
}

// ── Search ─────────────────────────────────────────────────────────────────
function searchRecords() {
    const filters = {
        start_date: document.getElementById('startDate').value || null,
        end_date: document.getElementById('endDate').value || null,
        min_count: document.getElementById('minCount').value ? parseInt(document.getElementById('minCount').value) : null,
        max_count: document.getElementById('maxCount').value ? parseInt(document.getElementById('maxCount').value) : null,
        density: Array.from(document.getElementById('densityFilter').selectedOptions).map(o => o.value),
        sort_by: document.getElementById('sortBy').value,
        limit: parseInt(document.getElementById('searchLimit').value) || 100,
    };

    fetch('/search_records', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(filters),
    })
    .then(r => r.json())
    .then(data => {
        const container = document.getElementById('searchResults');
        if (!data.records.length) { container.innerHTML = '<p>No records found</p>'; return; }
        const s = data.statistics;
        container.innerHTML = `
            <h4>Found ${data.records.length} records</h4>
            ${s ? `<p>Avg: ${s.average_count} | Max: ${s.max_count} | Min: ${s.min_count}</p>
            <p>Low: ${s.density_distribution.Low} | Med: ${s.density_distribution.Medium} | High: ${s.density_distribution.High} | Danger: ${s.density_distribution.Danger}</p>` : ''}
            <div style="max-height:200px;overflow-y:auto;margin-top:.5rem;">
                ${data.records.slice(0, 50).map(r => `<div style="font-size:.8rem;padding:.25rem 0;border-bottom:1px solid #e2e8f0;">${r.timestamp} — ${r.count} people (${r.density})</div>`).join('')}
                ${data.records.length > 50 ? `<p style="color:#64748b;font-size:.8rem;">...and ${data.records.length - 50} more</p>` : ''}
            </div>`;
    });
}

// ── Camera Management ──────────────────────────────────────────────────────
function detectCameras() {
    showNotification('Detecting cameras...', 'info');
    fetch('/detect_cameras')
        .then(r => r.json())
        .then(data => {
            displaySystemInfo(data.system_info);
            displayCameraList(data.cameras);
            showNotification('Found ' + data.cameras.length + ' camera(s)', 'success');
        })
        .catch(() => showNotification('Failed to detect cameras', 'error'));
}

function displaySystemInfo(info) {
    const container = document.getElementById('systemInfo');
    container.innerHTML = `
        <div class="system-info-item"><strong>Platform:</strong><span>${info.platform}</span></div>
        <div class="system-info-item"><strong>OpenCV:</strong><span>${info.opencv_version}</span></div>
        <div class="system-info-item"><strong>Available:</strong><span>${info.available_cameras}</span></div>
        <div class="system-info-item"><strong>Current:</strong><span>Camera ${info.current_camera}</span></div>`;
}

function displayCameraList(cameras) {
    const container = document.getElementById('cameraList');
    if (!cameras.length) { container.innerHTML = '<p style="color:#666;">No cameras detected</p>'; return; }
    container.innerHTML = cameras.map(cam => `
        <div class="camera-item ${cam.id === 0 ? 'active' : ''}">
            <div class="camera-info">
                <div class="camera-name">${cam.name}
                    <span class="badge-type badge-${cam.type.toLowerCase()}">${cam.type}</span>
                    <span class="badge-type badge-active">${cam.status}</span>
                </div>
                <div class="camera-details">ID: ${cam.id} | ${cam.resolution} | ${cam.fps} FPS</div>
            </div>
            <div class="camera-actions">
                <button onclick="switchToCamera(${cam.id})" class="btn btn-primary btn-sm">Switch</button>
                <button onclick="testCameraById(${cam.id})" class="btn btn-secondary btn-sm">Test</button>
            </div>
        </div>`).join('');
}

function loadConfiguredCameras() {
    fetch('/get_all_cameras')
        .then(r => r.json())
        .then(data => displayConfiguredCameras(data.cameras, data.current_camera));
}

function displayConfiguredCameras(cameras, currentId) {
    const container = document.getElementById('configuredCameras');
    if (!cameras.length) { container.innerHTML = '<p style="color:#666;">No cameras configured</p>'; return; }
    container.innerHTML = cameras.map(cam => `
        <div class="camera-item ${cam.id === currentId ? 'active' : ''}">
            <div class="camera-info">
                <div class="camera-name">${cam.name}
                    ${cam.id === currentId ? '<span class="badge-type badge-active">Current</span>' : ''}
                </div>
                <div class="camera-details">ID: ${cam.id} | ${cam.location || 'No location'}</div>
            </div>
            <div class="camera-actions">
                <button onclick="setDefaultCamera(${cam.id})" class="btn btn-primary btn-sm">Default</button>
                <button onclick="switchToCamera(${cam.id})" class="btn btn-secondary btn-sm">Switch</button>
                <button onclick="removeCameraById(${cam.id})" class="btn btn-danger btn-sm">Remove</button>
            </div>
        </div>`).join('');
}

function switchToCamera(id) {
    fetch('/switch_camera', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ camera_id: id }),
    }).then(r => r.json()).then(d => {
        if (d.success) {
            showNotification('Switched to Camera ' + id, 'success');
            loadConfiguredCameras();
            const el = document.getElementById('cameraStatus');
            if (el) { el.textContent = 'Connected'; el.className = 'status-indicator connected'; }
        }
    });
}

function testCameraById(id) {
    showNotification('Testing camera ' + id + '...', 'info');
    fetch('/test_camera/' + id)
        .then(r => r.json())
        .then(d => showNotification(d.success ? 'Camera ' + id + ': OK' : 'Camera ' + id + ': ' + d.error,
                                    d.success ? 'success' : 'error'));
}

function setDefaultCamera(id) {
    fetch('/set_default_camera/' + id, { method: 'POST' })
        .then(r => r.json())
        .then(d => { if (d.success) { showNotification('Default camera set', 'success'); loadConfiguredCameras(); } });
}

function removeCameraById(id) {
    if (!confirm('Remove Camera ' + id + '?')) return;
    fetch('/remove_camera/' + id, { method: 'POST' })
        .then(() => { showNotification('Camera removed', 'success'); loadConfiguredCameras(); });
}

function showAddCameraModal() { document.getElementById('addCameraModal').style.display = 'block'; }
function closeAddCameraModal() {
    document.getElementById('addCameraModal').style.display = 'none';
    const tr = document.getElementById('testResult');
    if (tr) { tr.style.display = 'none'; tr.className = ''; }
}

function testNewCamera() {
    const id = parseInt(document.getElementById('newCameraId').value);
    const res = document.getElementById('testResult');
    res.textContent = 'Testing...'; res.className = ''; res.style.display = 'block';
    fetch('/test_camera/' + id)
        .then(r => r.json())
        .then(d => { res.textContent = d.success ? '✓ ' + d.message : '✗ ' + d.error; res.className = d.success ? 'success' : 'error'; });
}

function addCamera() {
    const id = parseInt(document.getElementById('newCameraId').value);
    const name = document.getElementById('newCameraName').value || 'Camera ' + id;
    const location = document.getElementById('newCameraLocation').value;
    fetch('/add_camera', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ camera_id: id, name, location }),
    }).then(r => r.json()).then(d => {
        if (d.success) {
            showNotification('Camera added', 'success');
            closeAddCameraModal();
            loadConfiguredCameras();
            document.getElementById('newCameraName').value = '';
            document.getElementById('newCameraLocation').value = '';
        } else {
            showNotification('Failed to add camera', 'error');
        }
    });
}

window.onclick = e => {
    if (e.target === document.getElementById('addCameraModal')) closeAddCameraModal();
};

// ── Notification toast ─────────────────────────────────────────────────────
function showNotification(message, type) {
    const el = document.createElement('div');
    el.className = 'notification notification-' + type;
    el.textContent = message;
    document.body.appendChild(el);
    setTimeout(() => el.classList.add('show'), 50);
    setTimeout(() => { el.classList.remove('show'); setTimeout(() => el.remove(), 300); }, 3500);
}

// ── Init ───────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    initMetricsChart();
    loadSystemMetrics();
    loadNotifications();
    loadRecordings();
    loadConfiguredCameras();

    // Check recording status
    fetch('/get_recording_status').then(r => r.json()).then(d => updateRecordingStatus(d.recording));

    setInterval(() => {
        loadSystemMetrics();
        loadNotifications();
        loadAlertStats();
        loadDbStats();
    }, 3000);
});

// ── System Configuration ───────────────────────────────────────────────────
let _loadedConfig = {};

function loadConfig() {
    fetch('/get_config')
        .then(r => r.json())
        .then(cfg => {
            _loadedConfig = cfg;
            populateConfigForm(cfg);
        })
        .catch(() => showNotification('Failed to load config', 'error'));
}

function populateConfigForm(cfg) {
    const s = cfg.system || {};
    const t = cfg.crowd_thresholds || {};
    const a = cfg.alert_settings || {};
    const r = cfg.recording_settings || {};
    const p = cfg.privacy_settings || {};
    const h = cfg.heatmap_settings || {};
    const pr = cfg.predictive_settings || {};
    const sn = cfg.snapshot_settings || {};

    setVal('cfg_threshold_low',      t.low);
    setVal('cfg_threshold_medium',   t.medium);
    setVal('cfg_threshold_high',     t.high);

    setVal('cfg_confidence',         s.confidence_threshold);
    setVal('cfg_frame_skip',         s.frame_skip_interval);
    setVal('cfg_update_interval',    s.update_interval_ms);
    setVal('cfg_chart_history',      s.chart_history_limit);
    setVal('cfg_retention_days',     s.data_retention_days);

    setCheck('cfg_alert_enabled',    a.enabled);
    setVal('cfg_alert_cooldown',     a.alert_cooldown_seconds);
    setCheck('cfg_email_enabled',    a.email_enabled);
    setVal('cfg_smtp_server',        a.smtp_server);
    setVal('cfg_smtp_port',          a.smtp_port);
    setCheck('cfg_auto_snapshot',    sn.auto_capture_on_alert);
    setVal('cfg_webhook_url',        a.webhook_url);

    setCheck('cfg_rec_enabled',      r.enabled);
    setVal('cfg_rec_fps',            r.fps);

    setSelectVal('cfg_privacy_type', p.filter_type);
    setVal('cfg_blur_strength',      p.blur_strength);
    setVal('cfg_pixel_size',         p.pixel_size);

    setCheck('cfg_heatmap_enabled',  h.enabled);
    setVal('cfg_heatmap_alpha',      h.blend_alpha);
    setVal('cfg_heatmap_interval',   h.update_interval);

    setCheck('cfg_predictive_enabled', pr.enabled);
    setVal('cfg_forecast_hours',     pr.forecast_hours);
}

function setVal(id, val) {
    const el = document.getElementById(id);
    if (el && val !== undefined && val !== null) el.value = val;
}
function setCheck(id, val) {
    const el = document.getElementById(id);
    if (el) el.checked = !!val;
}
function setSelectVal(id, val) {
    const el = document.getElementById(id);
    if (el && val !== undefined) el.value = val;
}

function buildConfigFromForm() {
    const cfg = JSON.parse(JSON.stringify(_loadedConfig)); // deep clone

    cfg.crowd_thresholds = {
        low:    parseInt(document.getElementById('cfg_threshold_low').value),
        medium: parseInt(document.getElementById('cfg_threshold_medium').value),
        high:   parseInt(document.getElementById('cfg_threshold_high').value),
    };

    cfg.system = Object.assign(cfg.system || {}, {
        confidence_threshold: parseFloat(document.getElementById('cfg_confidence').value),
        frame_skip_interval:  parseInt(document.getElementById('cfg_frame_skip').value),
        update_interval_ms:   parseInt(document.getElementById('cfg_update_interval').value),
        chart_history_limit:  parseInt(document.getElementById('cfg_chart_history').value),
        data_retention_days:  parseInt(document.getElementById('cfg_retention_days').value),
    });

    cfg.alert_settings = Object.assign(cfg.alert_settings || {}, {
        enabled:               document.getElementById('cfg_alert_enabled').checked,
        alert_cooldown_seconds: parseInt(document.getElementById('cfg_alert_cooldown').value),
        email_enabled:         document.getElementById('cfg_email_enabled').checked,
        smtp_server:           document.getElementById('cfg_smtp_server').value,
        smtp_port:             parseInt(document.getElementById('cfg_smtp_port').value),
        webhook_url:           document.getElementById('cfg_webhook_url')?.value || '',
    });

    cfg.snapshot_settings = Object.assign(cfg.snapshot_settings || {}, {
        auto_capture_on_alert: document.getElementById('cfg_auto_snapshot').checked,
    });

    cfg.recording_settings = Object.assign(cfg.recording_settings || {}, {
        enabled: document.getElementById('cfg_rec_enabled').checked,
        fps:     parseInt(document.getElementById('cfg_rec_fps').value),
    });

    cfg.privacy_settings = Object.assign(cfg.privacy_settings || {}, {
        filter_type:   document.getElementById('cfg_privacy_type').value,
        blur_strength: parseInt(document.getElementById('cfg_blur_strength').value),
        pixel_size:    parseInt(document.getElementById('cfg_pixel_size').value),
    });

    cfg.heatmap_settings = Object.assign(cfg.heatmap_settings || {}, {
        enabled:         document.getElementById('cfg_heatmap_enabled').checked,
        blend_alpha:     parseFloat(document.getElementById('cfg_heatmap_alpha').value),
        update_interval: parseInt(document.getElementById('cfg_heatmap_interval').value),
    });

    cfg.predictive_settings = Object.assign(cfg.predictive_settings || {}, {
        enabled:        document.getElementById('cfg_predictive_enabled').checked,
        forecast_hours: parseInt(document.getElementById('cfg_forecast_hours').value),
    });

    return cfg;
}

function saveConfig() {
    const cfg = buildConfigFromForm();
    const btn = document.getElementById('saveConfigBtn');
    const status = document.getElementById('configSaveStatus');
    btn.disabled = true;
    btn.textContent = '⏳ Saving...';

    fetch('/update_config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(cfg),
    })
    .then(r => r.json())
    .then(d => {
        if (d.success) {
            _loadedConfig = cfg;
            status.textContent = '✓ Configuration saved successfully';
            status.style.display = 'block';
            status.style.background = '#dcfce7';
            status.style.color = '#166534';
            showNotification('Configuration saved', 'success');
        } else {
            status.textContent = '✗ Save failed: ' + (d.error || 'Unknown error');
            status.style.display = 'block';
            status.style.background = '#fee2e2';
            status.style.color = '#991b1b';
        }
        setTimeout(() => { status.style.display = 'none'; }, 4000);
    })
    .catch(() => showNotification('Failed to save config', 'error'))
    .finally(() => {
        btn.disabled = false;
        btn.textContent = '💾 Save Changes';
    });
}

function resetConfig() {
    if (!confirm('Reset form to last saved values?')) return;
    populateConfigForm(_loadedConfig);
    showNotification('Form reset to saved values', 'info');
}

// Load config on page init (append to existing DOMContentLoaded)
document.addEventListener('DOMContentLoaded', () => {
    loadConfig();
    loadAlertStats();
    loadDbStats();
    loadAuditLog();
});

// ── Alert Stats ────────────────────────────────────────────────────────────
function loadAlertStats() {
    fetch('/get_alert_stats')
        .then(r => r.json())
        .then(d => {
            setText('alertTotal',   d.total      ?? '—');
            setText('alertUnacked', d.unacked    ?? '—');
            setText('alertDanger',  d.danger_count ?? '—');
        })
        .catch(console.error);
}

// ── DB Stats ───────────────────────────────────────────────────────────────
function loadDbStats() {
    fetch('/get_db_stats')
        .then(r => r.json())
        .then(d => {
            setText('dbStatCrowd',  d.crowd_records  ?? '—');
            setText('dbStatAlerts', d.alert_history  ?? '—');
            setText('dbStatNotifs', d.notifications  ?? '—');
            setText('dbStatAudit',  d.audit_log      ?? '—');
            setText('dbCrowdRecords', d.crowd_records ?? '—');
        })
        .catch(console.error);
}

// ── Purge Data ─────────────────────────────────────────────────────────────
function purgeData() {
    const days = parseInt(document.getElementById('purgeKeepDays').value) || 30;
    if (!confirm(`Delete all data older than ${days} days?`)) return;
    const status = document.getElementById('purgeStatus');
    fetch('/purge_data', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ keep_days: days }),
    })
    .then(r => r.json())
    .then(d => {
        if (d.success) {
            status.textContent = `✓ Purged — kept last ${days} days`;
            status.style.background = '#dcfce7';
            status.style.color = '#166534';
            status.style.display = 'block';
            showNotification('Data purged', 'success');
            loadDbStats();
        }
        setTimeout(() => { status.style.display = 'none'; }, 4000);
    })
    .catch(() => showNotification('Purge failed', 'error'));
}

// ── Audit Log ──────────────────────────────────────────────────────────────
function loadAuditLog() {
    const limit = document.getElementById('auditLimitSel')?.value || 100;
    fetch('/get_audit_log?limit=' + limit)
        .then(r => r.json())
        .then(entries => {
            const container = document.getElementById('auditLogList');
            if (!container) return;
            if (!entries.length) {
                container.innerHTML = '<p style="color:#64748b;font-size:.85rem;">No audit entries yet.</p>';
                return;
            }
            container.innerHTML = entries.map(e => {
                let details = '';
                try { details = e.details ? JSON.stringify(JSON.parse(e.details)) : ''; } catch { details = e.details || ''; }
                return `<div class="audit-item">
                    <span class="audit-ts">${e.timestamp}</span>
                    <span class="audit-action">${e.action}</span>
                    ${details ? `<span class="audit-details">${details}</span>` : ''}
                </div>`;
            }).join('');
        })
        .catch(console.error);
}

