// ── Tab switching ──────────────────────────────────────────────────────────
function switchTab(name) {
    document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.atab').forEach(el => el.classList.remove('active'));
    document.getElementById('tab-' + name)?.classList.add('active');
    document.querySelectorAll('.atab').forEach(el => {
        if (el.textContent.toLowerCase().includes(name.split('')[0])) el.classList.add('active');
    });
    // Lazy-load tab data
    if (name === 'predictions') loadPredictions();
    if (name === 'anomalies')   loadAnomalies();
    if (name === 'alerts')      { loadAlertHistory(); loadAlertStats(); }
    if (name === 'media')       { loadSnapshots(); loadHeatmaps(); }
    if (name === 'zones')       { loadZoneCounts(); }
    if (name === 'audit')       loadAuditLog();
}

// Fix tab button active state
document.querySelectorAll('.atab').forEach((btn, i) => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.atab').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
    });
});

// ── Charts ─────────────────────────────────────────────────────────────────
let densityChart, trendChart, dailyChart, hourlyChart;

function initCharts() {
    densityChart = new Chart(document.getElementById('densityChart').getContext('2d'), {
        type: 'doughnut',
        data: {
            labels: ['Low', 'Medium', 'High', 'Danger'],
            datasets: [{ data: [0,0,0,0], backgroundColor: ['#10b981','#f59e0b','#f97316','#ef4444'],
                         borderWidth: 2, borderColor: '#fff' }]
        },
        options: { responsive: true, plugins: { legend: { position: 'bottom' } } }
    });

    trendChart = new Chart(document.getElementById('trendChart').getContext('2d'), {
        type: 'line',
        data: { labels: [], datasets: [{
            label: 'People Count', data: [],
            borderColor: '#2563eb', backgroundColor: 'rgba(37,99,235,0.08)',
            tension: 0.4, fill: true, pointRadius: 2, pointHoverRadius: 5,
        }]},
        options: { responsive: true, animation: { duration: 200 },
                   scales: { y: { beginAtZero: true } },
                   plugins: { legend: { display: false } } }
    });

    dailyChart = new Chart(document.getElementById('dailyChart').getContext('2d'), {
        type: 'bar',
        data: { labels: [], datasets: [
            { label: 'Avg', data: [], backgroundColor: 'rgba(37,99,235,0.65)', borderRadius: 4 },
            { label: 'Max', data: [], backgroundColor: 'rgba(239,68,68,0.5)',  borderRadius: 4 },
        ]},
        options: { responsive: true, scales: { y: { beginAtZero: true } } }
    });

    hourlyChart = new Chart(document.getElementById('hourlyChart').getContext('2d'), {
        type: 'bar',
        data: { labels: [], datasets: [{
            label: 'Avg Count', data: [],
            backgroundColor: 'rgba(6,182,212,0.65)', borderRadius: 4,
        }]},
        options: { responsive: true, scales: { y: { beginAtZero: true } },
                   plugins: { legend: { display: false } } }
    });
}

// ── Data loaders ───────────────────────────────────────────────────────────
function loadAll() {
    loadStatistics();
    loadTrend(50);
    loadDailySummary();
    loadHourlyAverages();
    loadDbStats();
    loadAlertStats();
    document.getElementById('lastRefresh').textContent =
        '🔄 ' + new Date().toLocaleTimeString();
}

function loadStatistics() {
    fetch('/get_full_statistics')
        .then(r => r.json())
        .then(s => {
            if (!s || !s.total_records) return;
            setText('totalRecords', s.total_records);
            setText('avgCount',     s.average_count);
            setText('maxCount',     s.max_count);
            setText('minCount',     s.min_count);
            const d = s.density_distribution || {};
            densityChart.data.datasets[0].data = [d.Low||0, d.Medium||0, d.High||0, d.Danger||0];
            densityChart.update();
        }).catch(console.error);
}

function loadTrend(n = 50) {
    document.querySelectorAll('.trend-btn').forEach(b => {
        b.classList.toggle('active', parseInt(b.dataset.n) === n);
    });
    fetch('/get_history?limit=' + n)
        .then(r => r.json())
        .then(records => {
            trendChart.data.labels = records.map(r => r.timestamp.split(' ')[1] || r.timestamp);
            trendChart.data.datasets[0].data = records.map(r => r.count);
            trendChart.update();
        }).catch(console.error);
}

function loadDailySummary() {
    const days = document.getElementById('dailyDays')?.value || 7;
    fetch('/get_daily_summary?days=' + days)
        .then(r => r.json())
        .then(data => {
            dailyChart.data.labels = data.map(d => d.day);
            dailyChart.data.datasets[0].data = data.map(d => d.avg_count);
            dailyChart.data.datasets[1].data = data.map(d => d.max_count);
            dailyChart.update();
        }).catch(console.error);
}

function loadHourlyAverages() {
    fetch('/get_history?limit=500')
        .then(r => r.json())
        .then(records => {
            const hourly = {};
            records.forEach(r => {
                const h = (r.timestamp || '').split(' ')[1]?.split(':')[0] || '00';
                if (!hourly[h]) hourly[h] = [];
                hourly[h].push(r.count);
            });
            const hours = Object.keys(hourly).sort();
            hourlyChart.data.labels = hours.map(h => h + ':00');
            hourlyChart.data.datasets[0].data = hours.map(h =>
                Math.round(hourly[h].reduce((a,b) => a+b, 0) / hourly[h].length));
            hourlyChart.update();
        }).catch(console.error);
}

function loadPredictions() {
    fetch('/get_predictions')
        .then(r => r.json())
        .then(data => {
            const p = data.prediction;
            if (p) {
                setText('predictedCount', p.predicted_count);
                setText('trendDirection', p.trend);
                setText('confidence',     Math.round(p.confidence * 100) + '%');
                setText('avgTrend',       p.current_count);
            }
            const t = data.trend;
            if (t) {
                setText('volatility',   t.volatility);
                setText('recentChange', (t.recent_change > 0 ? '+' : '') + t.recent_change);
            }
            const ph = data.peak_hours;
            if (ph) {
                document.getElementById('peakHoursList').innerHTML =
                    (ph.peak_hours || []).map(h =>
                        `<div class="hour-item">🕐 ${h.hour} — avg ${h.avg_count} people</div>`
                    ).join('');
                document.getElementById('quietHoursList').innerHTML =
                    (ph.quietest_hours || []).map(h =>
                        `<div class="hour-item">🕐 ${h.hour} — avg ${h.avg_count} people</div>`
                    ).join('');
            }
        }).catch(console.error);
}

function loadAnomalies() {
    fetch('/get_predictions')
        .then(r => r.json())
        .then(data => {
            const anomalies = data.anomalies || [];
            const el = document.getElementById('anomalyList');
            if (!el) return;
            if (!anomalies.length) {
                el.innerHTML = '<p style="color:var(--text-secondary);">No anomalies detected in recent data.</p>';
                return;
            }
            el.innerHTML = anomalies.map(a => `
                <div class="anomaly-item">
                    <div>
                        <span class="anomaly-ts">${a.timestamp}</span>
                        <strong style="margin-left:.5rem;">${a.count} people</strong>
                        <span style="color:var(--text-secondary);font-size:.8rem;margin-left:.5rem;">
                            (avg: ${a.mean})
                        </span>
                    </div>
                    <div>
                        <span class="z-score">Z: ${a.z_score}</span>
                        <span style="color:${a.deviation > 0 ? '#ef4444' : '#10b981'};margin-left:.5rem;font-size:.85rem;">
                            ${a.deviation > 0 ? '+' : ''}${a.deviation}
                        </span>
                    </div>
                </div>`).join('');
        }).catch(console.error);
}

function loadAlertHistory() {
    fetch('/get_alert_history')
        .then(r => r.json())
        .then(alerts => {
            const el = document.getElementById('alertHistory');
            if (!alerts.length) { el.innerHTML = '<p style="color:#64748b;">No alerts recorded.</p>'; return; }
            el.innerHTML = alerts.map(a => `
                <div class="alert-item ${a.density === 'Danger' ? 'danger' : ''}">
                    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:.5rem;">
                        <div>
                            <strong>${a.timestamp}</strong> — ${a.count} people
                            <span class="badge-type badge-${a.density.toLowerCase()}" style="margin-left:.5rem;">${a.density}</span>
                            ${a.acknowledged ? '<span style="color:#10b981;font-size:.75rem;margin-left:.5rem;">✓ Acked</span>' : ''}
                        </div>
                        ${!a.acknowledged ? `<button onclick="ackAlert('${a.timestamp}')" class="btn btn-sm btn-secondary">✓ Acknowledge</button>` : ''}
                    </div>
                </div>`).join('');
        }).catch(console.error);
}

function loadAlertStats() {
    fetch('/get_alert_stats')
        .then(r => r.json())
        .then(s => {
            setText('totalAlerts',  s.total || 0);
            setText('unackedAlerts', s.unacked || 0);
            setText('alertTotal',   s.total || 0);
            setText('alertUnacked', s.unacked || 0);
            setText('alertDanger',  s.danger_count || 0);
        }).catch(console.error);
}

function ackAlert(timestamp) {
    fetch('/acknowledge_alert', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ timestamp }),
    }).then(() => { loadAlertHistory(); loadAlertStats(); });
}

function loadSnapshots() {
    fetch('/get_snapshots')
        .then(r => r.json())
        .then(snaps => {
            const el = document.getElementById('snapshotGallery');
            if (!snaps.length) { el.innerHTML = '<p style="color:#64748b;">No snapshots.</p>'; return; }
            el.innerHTML = snaps.map(s => `
                <div class="snapshot-item">
                    <img src="/snapshot/${s.filename}" alt="${s.filename}" loading="lazy">
                    <div class="snapshot-actions">
                        <button onclick="deleteSnapshot('${s.filename}')" class="btn btn-sm btn-danger">🗑</button>
                    </div>
                </div>`).join('');
        }).catch(console.error);
}

function deleteSnapshot(filename) {
    if (!confirm('Delete snapshot?')) return;
    fetch('/delete_snapshot/' + filename, { method: 'POST' })
        .then(() => { showNotification('Snapshot deleted', 'success'); loadSnapshots(); });
}

function deleteAllSnapshots() {
    if (!confirm('Delete ALL snapshots?')) return;
    fetch('/delete_all_snapshots', { method: 'POST' })
        .then(r => r.json())
        .then(d => { showNotification(`Deleted ${d.count} snapshots`, 'success'); loadSnapshots(); });
}

function loadHeatmaps() {
    fetch('/get_heatmaps')
        .then(r => r.json())
        .then(maps => {
            const el = document.getElementById('heatmapGallery');
            if (!maps.length) { el.innerHTML = '<p style="color:#64748b;">No heatmaps saved.</p>'; return; }
            el.innerHTML = maps.map(h => `
                <div class="snapshot-item">
                    <img src="/heatmap/${h.filename}" alt="${h.filename}" loading="lazy">
                    <div class="snapshot-actions">
                        <button onclick="deleteHeatmap('${h.filename}')" class="btn btn-sm btn-danger">🗑</button>
                    </div>
                </div>`).join('');
        }).catch(console.error);
}

function saveHeatmap() {
    fetch('/save_heatmap', { method: 'POST' })
        .then(r => r.json())
        .then(d => { showNotification(d.success ? 'Heatmap saved' : 'No heatmap data', d.success ? 'success' : 'warning'); loadHeatmaps(); });
}

function resetHeatmap() {
    fetch('/reset_heatmap', { method: 'POST' })
        .then(() => showNotification('Heatmap reset', 'info'));
}

function deleteHeatmap(filename) {
    fetch('/delete_heatmap/' + filename, { method: 'POST' })
        .then(() => { showNotification('Heatmap deleted', 'success'); loadHeatmaps(); });
}

function togglePrivacy() {
    const val = document.getElementById('privacyFilter').value;
    fetch('/toggle_privacy', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filter_type: val }),
    }).then(() => showNotification('Privacy filter: ' + val, 'info'));
}

function toggleHeatmap() {
    const enabled = document.getElementById('heatmapEnabled').checked;
    fetch('/toggle_heatmap', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled }),
    }).then(() => showNotification('Heatmap ' + (enabled ? 'enabled' : 'disabled'), 'info'));
}

// ── Zone management ────────────────────────────────────────────────────────
let zones = [];

function loadZoneCounts() {
    fetch('/get_zones')
        .then(r => r.json())
        .then(z => { zones = z || []; renderZoneList(); });
    fetch('/get_zone_counts')
        .then(r => r.json())
        .then(counts => {
            const el = document.getElementById('zoneCounts');
            if (!Object.keys(counts).length) { el.innerHTML = '<p style="color:#64748b;">No zones defined.</p>'; return; }
            el.innerHTML = Object.values(counts).map(z => `
                <div class="zone-count-card">
                    <div class="zone-count-name">${z.name}</div>
                    <div class="zone-count-value">${z.count}</div>
                    <div class="zone-count-label">people</div>
                </div>`).join('');
        }).catch(console.error);
}

function renderZoneList() {
    const el = document.getElementById('zoneList');
    if (!zones.length) { el.innerHTML = '<p style="color:#64748b;">No zones defined. Click Add Zone to create one.</p>'; return; }
    el.innerHTML = zones.map((z, i) => `
        <div class="zone-item">
            <span class="zone-color-dot" style="background:${z.color || '#2563eb'};"></span>
            <span class="zone-item-name">${z.name}</span>
            <span style="color:#64748b;font-size:.8rem;">${(z.points||[]).length} points</span>
            <button onclick="removeZone(${i})" class="btn btn-sm btn-danger" style="margin-left:auto;">✕</button>
        </div>`).join('');
}

function addZone() {
    const name  = prompt('Zone name:', `Zone ${zones.length + 1}`);
    if (!name) return;
    const color = '#' + Math.floor(Math.random()*0xffffff).toString(16).padStart(6,'0');
    zones.push({ id: Date.now(), name, color, points: [[100,100],[300,100],[300,300],[100,300]] });
    renderZoneList();
    showNotification(`Zone "${name}" added — save to apply`, 'info');
}

function removeZone(index) {
    zones.splice(index, 1);
    renderZoneList();
}

function clearZones() {
    if (!confirm('Clear all zones?')) return;
    zones = [];
    renderZoneList();
}

function saveZones() {
    fetch('/save_zone_drawing', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ zones }),
    }).then(r => r.json())
      .then(d => showNotification(d.success ? `${d.zones_count} zone(s) saved` : 'Save failed', d.success ? 'success' : 'error'));
}

// ── Audit log ──────────────────────────────────────────────────────────────
function loadAuditLog() {
    fetch('/get_audit_log?limit=100')
        .then(r => r.json())
        .then(rows => {
            const el = document.getElementById('auditLog');
            if (!rows.length) { el.innerHTML = '<p style="color:#64748b;">No audit entries.</p>'; return; }
            el.innerHTML = rows.map(r => `
                <div class="audit-item">
                    <span class="audit-ts">${r.timestamp}</span>
                    <span class="audit-action">${r.action}</span>
                    <span class="audit-details">${r.details ? JSON.stringify(JSON.parse(r.details)) : ''}</span>
                </div>`).join('');
        }).catch(console.error);
}

// ── DB stats ───────────────────────────────────────────────────────────────
function loadDbStats() {
    fetch('/get_db_stats')
        .then(r => r.json())
        .then(s => {
            const el = document.getElementById('dbStatsPanel');
            el.innerHTML = Object.entries(s).map(([k, v]) => `
                <div class="info-item">
                    <span class="info-label">${k.replace(/_/g,' ')}</span>
                    <span class="info-value">${v.toLocaleString()} rows</span>
                </div>`).join('');
        }).catch(console.error);
}

function purgeData() {
    const days = prompt('Keep data from last N days:', '30');
    if (!days || isNaN(days)) return;
    fetch('/purge_data', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ keep_days: parseInt(days) }),
    }).then(r => r.json())
      .then(d => { showNotification(`Purged — kept last ${d.keep_days} days`, 'success'); loadDbStats(); loadStatistics(); });
}

// ── Exports ────────────────────────────────────────────────────────────────
function exportCSV()    { window.location.href = '/export_csv'; }
function exportReport() { window.location.href = '/export_report'; }
function exportPDF()    { window.location.href = '/export_pdf'; }

// ── Helpers ────────────────────────────────────────────────────────────────
function setText(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val ?? '—';
}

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
    initCharts();
    loadAll();
    setInterval(loadAll, 15000);
});
