/**
 * NightGuard — Simple Surveillance & Threat Assessment
 * Lightweight Client Application
 */

const API_BASE = '';
const STREAM_URL = '/api/camera/stream';
const TARGET_EMAIL = 'xx@gmail.com';

const state = {
    currentPage: 'dashboard',
    cameraSource: 0,
    showBoxes: true,
    nightMode: 'auto',
    notifications: [],
    eventSource: null,
    liveAnalysisTimer: null
};

const $ = (s) => document.querySelector(s);
const $$ = (s) => document.querySelectorAll(s);

async function api(endpoint, options = {}) {
    try {
        const config = {
            headers: {
                'Accept': 'application/json',
                ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
                ...options.headers
            },
            ...options
        };
        const res = await fetch(`${API_BASE}${endpoint}`, config);
        if (!res.ok) {
            const errData = await res.json().catch(() => ({ detail: res.statusText }));
            throw new Error(errData.detail || `HTTP Error ${res.status}`);
        }
        return await res.json();
    } catch (err) {
        console.error(`API Error on [${endpoint}]:`, err);
        return null;
    }
}

function showToast(title, message, type = 'info') {
    const container = $('#toastContainer');
    if (!container) return;
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <div class="toast-title">${title}</div>
        <div class="toast-msg">${message}</div>
    `;
    container.appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transition = 'opacity 0.3s ease';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

function openModal(title, bodyHtml, footerHtml = '') {
    const backdrop = $('#modalBackdrop');
    $('#modalTitle').textContent = title;
    $('#modalBody').innerHTML = bodyHtml;
    $('#modalFooter').innerHTML = footerHtml || `<button class="btn btn-secondary" onclick="closeModal()">Close</button>`;
    backdrop.style.display = 'flex';
}

function closeModal() {
    const backdrop = $('#modalBackdrop');
    if (backdrop) backdrop.style.display = 'none';
}

// Router
function navigateTo(pageId) {
    if (state.liveAnalysisTimer) {
        clearInterval(state.liveAnalysisTimer);
        state.liveAnalysisTimer = null;
    }
    state.currentPage = pageId;
    $$('.nav-item').forEach(el => {
        if (el.getAttribute('data-page') === pageId) el.classList.add('active');
        else el.classList.remove('active');
    });

    const main = $('#mainContent');
    switch (pageId) {
        case 'dashboard':
            renderDashboard(main);
            break;
        case 'monitoring':
            renderMonitoring(main);
            break;
        case 'motion':
            renderMotion(main);
            break;
        case 'alerts':
            renderAlerts(main);
            break;
        case 'reports':
            renderReports(main);
            break;
        case 'media':
            renderMedia(main);
            break;
        case 'settings':
            renderSettings(main);
            break;
        default:
            renderDashboard(main);
    }
}

// --------------------------------------------------------------------------
// 1. DASHBOARD VIEW
// --------------------------------------------------------------------------
async function renderDashboard(container) {
    container.innerHTML = `
        <div class="page-header">
            <div>
                <h1 class="page-title">Surveillance Dashboard</h1>
                <div class="page-desc">Overview of active camera feeds, detections, and automated Gmail alerts for ${TARGET_EMAIL}.</div>
            </div>
            <div class="page-actions">
                <button class="btn btn-primary btn-sm" onclick="navigateTo('monitoring')">Open Camera Feed</button>
            </div>
        </div>

        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-card-title">Total Cameras</div>
                <div class="stat-card-val" id="statCameras">1</div>
                <div class="stat-card-sub">Connected Sensors</div>
            </div>
            <div class="stat-card">
                <div class="stat-card-title">Humans Detected</div>
                <div class="stat-card-val" id="statHumans" style="color:var(--green-human);">0</div>
                <div class="stat-card-sub">Triggers Chrome &amp; Email</div>
            </div>
            <div class="stat-card">
                <div class="stat-card-title">Other Objects</div>
                <div class="stat-card-val" id="statObjects" style="color:var(--orange-obj);">0</div>
                <div class="stat-card-sub">Vehicles, Animals, Assets</div>
            </div>
            <div class="stat-card">
                <div class="stat-card-title">Alert Incidents</div>
                <div class="stat-card-val" id="statAlerts" style="color:var(--red-alert);">0</div>
                <div class="stat-card-sub">Recorded &amp; Dispatched</div>
            </div>
        </div>

        <div style="display:grid; grid-template-columns: 2fr 1fr; gap: 16px;">
            <div class="panel">
                <div class="panel-header">
                    <span class="panel-title">Active Surveillance Channel</span>
                </div>
                <div class="video-wrapper" style="cursor:pointer;" onclick="navigateTo('monitoring')">
                    <img src="${STREAM_URL}?t=${Date.now()}" alt="Camera Feed" onerror="this.src='/static/assets/placeholder.jpg'">
                </div>
            </div>

            <div class="panel">
                <div class="panel-header">
                    <span class="panel-title">Incident Activity Log</span>
                    <button class="btn btn-secondary btn-sm" onclick="loadDashboardTimeline()">Refresh</button>
                </div>
                <div id="timelineList" style="max-height:360px; overflow-y:auto; display:flex; flex-direction:column; gap:8px;">
                    <div class="empty-state-small">Loading activity log...</div>
                </div>
            </div>
        </div>
    `;

    updateDashboardStats();
    loadDashboardTimeline();
}

async function updateDashboardStats() {
    const summary = await api('/api/reports/summary');
    const alertStats = await api('/api/alerts/stats');

    if (summary) {
        const s = summary.summary || summary;
        if ($('#statHumans')) $('#statHumans').textContent = s.humans || 0;
        if ($('#statObjects')) $('#statObjects').textContent = ((s.vehicles || 0) + (s.animals || 0) + (s.objects || 0)) || 0;
    }

    if (alertStats) {
        if ($('#statAlerts')) $('#statAlerts').textContent = alertStats.total_alerts || 0;
        const nav = $('#navAlertCount');
        if (nav) nav.textContent = alertStats.new_count || alertStats.total_alerts || 0;
    }
}

async function loadDashboardTimeline() {
    const data = await api('/api/reports/timeline?limit=10');
    const list = $('#timelineList');
    if (!list) return;

    if (!data || !data.timeline || data.timeline.length === 0) {
        list.innerHTML = `<div class="empty-state-small">System monitoring active. No incidents.</div>`;
        return;
    }

    list.innerHTML = data.timeline.map(item => {
        const time = new Date(item.timestamp).toLocaleTimeString();
        return `
            <div style="background:var(--bg-card-hover); padding:8px 10px; border-radius:var(--radius-sm); border-left:2px solid var(--blue-accent);">
                <div style="font-size:11px; font-family:var(--font-mono); color:var(--text-dim);">${time} - ${item.type.toUpperCase()}</div>
                <div style="font-size:12px; margin-top:2px;">${item.summary}</div>
            </div>
        `;
    }).join('');
}

// --------------------------------------------------------------------------
// 2. LIVE CAMERA VIEW
// --------------------------------------------------------------------------
async function renderMonitoring(container) {
    container.innerHTML = `
        <div class="page-header">
            <div>
                <h1 class="page-title">Live Camera Monitoring</h1>
                <div class="page-desc">Real-time video feed. A detected human captures an incident record and sends its details to ${TARGET_EMAIL}.</div>
            </div>
            <div class="page-actions">
                <button class="btn btn-outline btn-sm" onclick="testAutomationTrigger()">
                    Test Chrome &amp; Email Automation
                </button>
            </div>
        </div>

        <div>
            <div class="video-wrapper">
                <img id="liveVideoPlayer" src="${STREAM_URL}?t=${Date.now()}" alt="Live Camera Feed">
            </div>

            <div class="control-bar">
                <div class="control-group">
                    <button class="btn btn-primary btn-sm" id="btnRestartFeed">Restart Feed</button>
                    <button class="btn btn-secondary btn-sm" id="btnSnapshot">Capture Snapshot</button>
                </div>

                <div class="control-group">
                    <span style="font-size:11px; color:var(--text-muted);">Vision Mode:</span>
                    <select class="select-field" id="selectNightMode">
                        <option value="auto" ${state.nightMode === 'auto' ? 'selected' : ''}>Auto Enhancement</option>
                        <option value="night" ${state.nightMode === 'night' ? 'selected' : ''}>Night Vision (CLAHE)</option>
                        <option value="day" ${state.nightMode === 'day' ? 'selected' : ''}>Day Mode</option>
                    </select>
                </div>

                <div class="control-group">
                    <label style="display:flex; align-items:center; gap:6px; font-size:12px; cursor:pointer;">
                        <input type="checkbox" id="chkBoxes" ${state.showBoxes ? 'checked' : ''}>
                        <span>Show Detection Boxes</span>
                    </label>
                </div>
            </div>

            <div class="panel" style="margin-top:16px;">
                <div class="panel-header"><span class="panel-title">Live Analysis</span></div>
                <div id="liveAnalysisStatus" class="empty-state-small">Starting AI analysis...</div>
            </div>
        </div>
    `;

    $('#btnRestartFeed').onclick = () => {
        const player = $('#liveVideoPlayer');
        if (player) {
            player.src = `${STREAM_URL}?t=${Date.now()}`;
            showToast('Feed Restarted', 'Reconnected to surveillance camera stream.', 'info');
        }
    };

    $('#btnSnapshot').onclick = async () => {
        const res = await api('/api/camera/screenshot');
        if (res && res.status === 'success') {
            showToast('Snapshot Saved', `Saved to ${res.filename}`, 'success');
        }
    };

    $('#selectNightMode').onchange = async (e) => {
        state.nightMode = e.target.value;
        await api('/api/settings', { method: 'PUT', body: JSON.stringify({ night_mode: state.nightMode }) });
        showToast('Mode Changed', `Set vision mode to ${state.nightMode.toUpperCase()}`, 'info');
    };

    $('#chkBoxes').onchange = async (e) => {
        state.showBoxes = e.target.checked;
        await api('/api/settings', { method: 'PUT', body: JSON.stringify({ show_boxes: state.showBoxes }) });
    };

    loadLiveAnalysis();
    state.liveAnalysisTimer = setInterval(loadLiveAnalysis, 1500);
}

async function loadLiveAnalysis() {
    const data = await api('/api/camera/analysis');
    const target = $('#liveAnalysisStatus');
    if (!target || !data) return;

    const cameraState = data.camera && data.camera.is_opened ? 'Hardware camera connected' : 'Simulation feed active (no hardware camera found)';
    const details = data.detections && data.detections.length
        ? data.detections.map(d => `${d.class_name} ${Math.round(d.confidence * 100)}%`).join(', ')
        : 'No people or objects in the latest frame.';
    const color = data.human_count ? 'var(--red-alert)' : 'var(--green-human)';
    target.innerHTML = `
        <div style="font-weight:700; color:${color};">${data.state || 'Waiting for analysis'}</div>
        <div style="margin-top:6px; font-size:12px;">Humans: ${data.human_count || 0} &bull; Objects: ${data.object_count || 0} &bull; ${details}</div>
        <div style="margin-top:6px; font-size:11px; color:var(--text-dim);">${cameraState}${data.timestamp ? ` &bull; Updated ${new Date(data.timestamp).toLocaleTimeString()}` : ''}</div>`;
}

// --------------------------------------------------------------------------
// 3. MOTION DETECTION
// --------------------------------------------------------------------------
async function renderMotion(container) {
    container.innerHTML = `
        <div class="page-header">
            <div>
                <h1 class="page-title">Motion Detection</h1>
                <div class="page-desc">Background subtraction tracking scene movement.</div>
            </div>
            <div class="page-actions">
                <button class="btn btn-secondary btn-sm" id="btnResetMotion">Reset Model</button>
            </div>
        </div>

        <div class="panel">
            <div class="panel-header">
                <span class="panel-title">Recent Motion Events</span>
            </div>
            <div id="motionEventList" style="max-height:400px; overflow-y:auto; display:flex; flex-direction:column; gap:8px;">
                <div class="empty-state-small">Listening for motion...</div>
            </div>
        </div>
    `;

    $('#btnResetMotion').onclick = async () => {
        await api('/api/motion/reset', { method: 'POST' });
        showToast('Motion Model', 'Background model reset successfully.', 'info');
        loadMotionHistory();
    };

    loadMotionHistory();
}

async function loadMotionHistory() {
    const data = await api('/api/motion/history?limit=20');
    const container = $('#motionEventList');
    if (!container) return;

    if (!data || !data.events || data.events.length === 0) {
        container.innerHTML = `<div class="empty-state-small">No motion events recorded.</div>`;
        return;
    }

    container.innerHTML = data.events.map(ev => {
        const time = new Date(ev.timestamp).toLocaleTimeString();
        return `
            <div style="background:var(--bg-card-hover); padding:8px 12px; border-radius:var(--radius-sm);">
                <div style="font-size:11px; font-family:var(--font-mono); color:var(--text-dim);">${time}</div>
                <div style="font-size:12px; margin-top:2px;">Motion registered across ${ev.region_count} zone(s) &bull; Area: ${ev.total_motion_area} px²</div>
            </div>
        `;
    }).join('');
}

// --------------------------------------------------------------------------
// 4. ALERTS & INCIDENTS VIEW
// --------------------------------------------------------------------------
async function renderAlerts(container) {
    container.innerHTML = `
        <div class="page-header">
            <div>
                <h1 class="page-title">Alerts &amp; Incident Records</h1>
                <div class="page-desc">Security events generated on human detection and automatically sent to ${TARGET_EMAIL}.</div>
            </div>
            <div class="page-actions">
                <select class="select-field" id="alertFilter">
                    <option value="">All Statuses</option>
                    <option value="new">New</option>
                    <option value="reviewed">Reviewed</option>
                    <option value="dismissed">Dismissed</option>
                </select>
            </div>
        </div>

        <div class="alerts-list" id="alertsContainer">
            <div class="empty-state-small">Loading incident records...</div>
        </div>
    `;

    $('#alertFilter').onchange = (e) => loadAlerts(e.target.value);
    loadAlerts();
}

async function loadAlerts(statusFilter = '') {
    const endpoint = statusFilter ? `/api/alerts?status=${statusFilter}` : '/api/alerts';
    const data = await api(endpoint);
    const container = $('#alertsContainer');
    if (!container) return;

    if (!data || !data.alerts || data.alerts.length === 0) {
        container.innerHTML = `<div class="empty-state-small">No incidents recorded. Perimeter clear.</div>`;
        return;
    }

    container.innerHTML = data.alerts.map(a => {
        const timeStr = new Date(a.timestamp).toLocaleString();
        const snapshotUrl = `/api/alerts/${a.id}/snapshot`;
        return `
            <div class="alert-card ${a.severity || 'medium'}">
                <div class="alert-thumb" onclick="openModal('Snapshot: ${a.id}', '<img src=\\'${snapshotUrl}\\' style=\\'width:100%; height:auto;\\'>')">
                    <img src="${snapshotUrl}" alt="Snapshot" onerror="this.src='/static/assets/placeholder.jpg'">
                </div>
                <div class="alert-info">
                    <div class="alert-title-row">
                        <span class="alert-id">${a.id}</span>
                        <span class="badge ${a.severity === 'high' ? 'badge-alert' : ''}">${(a.severity || 'MEDIUM').toUpperCase()}</span>
                        <span class="badge">${a.status.toUpperCase()}</span>
                    </div>
                    <div class="alert-details">
                        Detected <strong>${a.human_count} human(s)</strong> on ${a.camera_source}. Gmail alert sent to ${TARGET_EMAIL}.
                    </div>
                    <div class="alert-time">${timeStr}</div>
                </div>
                <div style="display:flex; flex-direction:column; gap:4px;">
                    <button class="btn btn-secondary btn-sm" onclick="setAlertStatus('${a.id}', 'reviewed')">Mark Reviewed</button>
                    <button class="btn btn-secondary btn-sm" onclick="setAlertStatus('${a.id}', 'dismissed')">Dismiss</button>
                </div>
            </div>
        `;
    }).join('');
}

async function setAlertStatus(alertId, status) {
    await api(`/api/alerts/${alertId}/status`, { method: 'PUT', body: JSON.stringify({ status }) });
    showToast('Updated', `Alert ${alertId} updated to ${status}`, 'info');
    loadAlerts($('#alertFilter') ? $('#alertFilter').value : '');
}

// --------------------------------------------------------------------------
// 5. REPORTS & LOGS VIEW
// --------------------------------------------------------------------------
async function renderReports(container) {
    container.innerHTML = `
        <div class="page-header">
            <div>
                <h1 class="page-title">Surveillance Reports &amp; Audit Logs</h1>
                <div class="page-desc">Complete audit log of classifications and automated dispatches.</div>
            </div>
            <div class="page-actions">
                <button class="btn btn-secondary btn-sm" onclick="exportReportJSON()">Download Log JSON</button>
            </div>
        </div>

        <div class="panel" style="padding:0; overflow:hidden;">
            <table class="data-table">
                <thead>
                    <tr>
                        <th>Time</th>
                        <th>Classification State</th>
                        <th>Entity</th>
                        <th>Category</th>
                        <th>Confidence</th>
                        <th>Automation Action</th>
                    </tr>
                </thead>
                <tbody id="reportsTableBody">
                    <tr><td colspan="6" style="text-align:center;">Loading logs...</td></tr>
                </tbody>
            </table>
        </div>
    `;

    loadReportsTable();
}

async function loadReportsTable() {
    const data = await api('/api/reports/detection-log?limit=50');
    const tbody = $('#reportsTableBody');
    if (!tbody) return;

    if (!data || !data.items || data.items.length === 0) {
        tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:20px; color:var(--text-dim);">No detections logged yet.</td></tr>`;
        return;
    }

    tbody.innerHTML = data.items.map(item => {
        const time = new Date(item.timestamp).toLocaleTimeString();
        const isHuman = item.category === 'human';
        return `
            <tr>
                <td style="font-family:var(--font-mono);">${time}</td>
                <td><span class="badge ${isHuman ? 'badge-alert' : ''}">${isHuman ? 'State 1: Human' : 'State 2: Object'}</span></td>
                <td><strong>${item.class_name.toUpperCase()}</strong></td>
                <td>${item.category}</td>
                <td style="font-family:var(--font-mono);">${Math.round(item.confidence * 100)}%</td>
                <td style="color:${isHuman ? 'var(--red-alert)' : 'var(--text-dim)'};">${isHuman ? `Daemon Thread &bull; Gmail alert to ${TARGET_EMAIL}` : 'Logged'}</td>
            </tr>
        `;
    }).join('');
}

async function exportReportJSON() {
    const data = await api('/api/reports/detection-log?limit=500');
    if (!data) return;
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `nightguard_audit_${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    showToast('Exported', 'Saved report to JSON.', 'success');
}

// --------------------------------------------------------------------------
// 6. MEDIA LIBRARY
// --------------------------------------------------------------------------
async function renderMedia(container) {
    container.innerHTML = `
        <div class="page-header">
            <div>
                <h1 class="page-title">Image Analysis</h1>
                <div class="page-desc">Upload an image to identify people and objects, then review a detailed detection summary.</div>
            </div>
            <div class="page-actions">
                <input type="file" id="mediaUploadInput" accept="image/*" style="display:none;">
                <button class="btn btn-primary btn-sm" onclick="$('#mediaUploadInput').click()">Upload &amp; Analyze Frame</button>
            </div>
        </div>

        <div class="panel" id="uploadResult" style="display:none; margin-bottom:16px;"></div>

        <div class="panel">
            <div class="panel-header">
                <span class="panel-title">Stored Media Files</span>
            </div>
            <div id="mediaGrid" style="display:grid; grid-template-columns:repeat(auto-fill, minmax(180px, 1fr)); gap:12px;">
                <div class="empty-state-small">Loading library...</div>
            </div>
        </div>
    `;

    $('#mediaUploadInput').onchange = async (e) => {
        if (e.target.files.length) {
            const formData = new FormData();
            formData.append('file', e.target.files[0]);
            showToast('Uploading', 'Processing image...', 'info');
            const res = await api('/api/upload/image', { method: 'POST', body: formData });
            if (res && res.status === 'success') {
                renderUploadResult(res);
                const emailStatus = res.human_count > 0
                    ? (res.automation_started ? ' Gmail alert is being sent.' : ' Gmail alert is cooling down.')
                    : '';
                showToast('Complete', `${res.summary}${emailStatus}`, 'success');
                loadMediaGrid();
            }
        }
    };

    loadMediaGrid();
}

function renderUploadResult(result) {
    const panel = $('#uploadResult');
    if (!panel) return;
    const details = result.detections.length
        ? result.detections.map(d => `<li><strong>${d.class_name}</strong> — ${d.category}, ${Math.round(d.confidence * 100)}% confidence</li>`).join('')
        : '<li>No people or objects detected.</li>';
    panel.style.display = 'block';
    panel.innerHTML = `
        <div class="panel-header"><span class="panel-title">Analysis Summary</span></div>
        <div style="display:grid; grid-template-columns:minmax(220px, 1fr) 1fr; gap:16px; align-items:start;">
            <img src="${result.download_url}" alt="Annotated analysis" style="width:100%; max-height:340px; object-fit:contain; background:#000; border-radius:var(--radius-sm);">
            <div>
                <div style="font-weight:700; color:${result.human_count ? 'var(--red-alert)' : 'var(--green-human)'};">${result.detection_state}</div>
                <p style="margin:8px 0;">${result.summary}</p>
                <div style="display:flex; gap:14px; margin-bottom:10px; font-family:var(--font-mono); font-size:12px;">
                    <span>Humans: ${result.human_count}</span><span>Objects: ${result.object_count}</span><span>Total: ${result.total_count}</span>
                </div>
                <ul style="margin:0; padding-left:18px; font-size:12px; line-height:1.7;">${details}</ul>
            </div>
        </div>`;
}

async function loadMediaGrid() {
    const data = await api('/api/upload/processed');
    const grid = $('#mediaGrid');
    if (!grid) return;

    if (!data || !data.files || data.files.length === 0) {
        grid.innerHTML = `<div class="empty-state-small" style="grid-column:1/-1;">No stored media files yet.</div>`;
        return;
    }

    grid.innerHTML = data.files.map(f => `
        <div style="background:var(--bg-card); border:1px solid var(--border-color); border-radius:var(--radius-sm); overflow:hidden;">
            <div style="aspect-ratio:16/9; background:#000;">
                <img src="${f.download_url}" style="width:100%; height:100%; object-fit:cover;" alt="${f.name}">
            </div>
            <div style="padding:8px;">
                <div style="font-size:11px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${f.name}</div>
                <div style="font-size:10px; color:var(--text-dim);">${f.size}</div>
                <a href="${f.download_url}" download="${f.name}" class="btn btn-secondary btn-sm" style="width:100%; margin-top:6px;">Download</a>
            </div>
        </div>
    `).join('');
}

// --------------------------------------------------------------------------
// 7. SETTINGS VIEW
// --------------------------------------------------------------------------
async function renderSettings(container) {
    const s = await api('/api/settings') || {};

    container.innerHTML = `
        <div class="page-header">
            <div>
                <h1 class="page-title">Settings &amp; Dispatch Configuration</h1>
                <div class="page-desc">Configure detection sensitivity, automated notification email, and desktop automation.</div>
            </div>
            <div class="page-actions">
                <button class="btn btn-primary btn-sm" id="btnSaveConfig">Save Settings</button>
            </div>
        </div>

        <div class="panel">
            <div class="panel-header">
                <span class="panel-title">Automated Incident Email Dispatch</span>
            </div>
            <div style="display:flex; flex-direction:column; gap:12px;">
                <div>
                    <label style="font-weight:600; font-size:12px; display:block; margin-bottom:4px;">Target Notification Email Address</label>
                    <input type="email" class="input-field" id="cfgEmail" value="${TARGET_EMAIL}" style="width:100%; max-width:360px;" readonly>
                    <div style="font-size:11px; color:var(--text-dim); margin-top:4px;">Automated daemon thread dispatches incident records and opens Google Chrome compose to this recipient.</div>
                </div>
                <div>
                    <label style="font-weight:600; font-size:12px; display:block; margin-bottom:4px;">Detection Confidence Threshold</label>
                    <input type="range" id="cfgConf" min="0.10" max="0.95" step="0.05" value="${s.detection_confidence || 0.45}">
                    <span id="cfgConfVal" style="font-family:var(--font-mono); margin-left:8px;">${Math.round((s.detection_confidence || 0.45) * 100)}%</span>
                </div>
            </div>
        </div>
    `;

    $('#cfgConf').oninput = (e) => $('#cfgConfVal').textContent = `${Math.round(e.target.value * 100)}%`;

    $('#btnSaveConfig').onclick = async () => {
        const payload = {
            detection_confidence: parseFloat($('#cfgConf').value)
        };
        await api('/api/settings', { method: 'PUT', body: JSON.stringify(payload) });
        showToast('Settings Saved', 'Configuration updated successfully.', 'success');
    };
}

// --------------------------------------------------------------------------
// TEST AUTOMATION TRIGGER (Send a Gmail alert via PyAutoGUI)
// --------------------------------------------------------------------------
async function testAutomationTrigger() {
    showToast('Automation Triggered', `Daemon thread launched: opening Gmail, pasting activity, and sending the alert to ${TARGET_EMAIL}.`, 'info');
    const res = await api('/api/camera/test-automation', { method: 'POST' });
    if (res) {
        showToast('Automation Status', res.message, res.status === 'success' ? 'success' : 'warning');
    }
}

// --------------------------------------------------------------------------
// REAL-TIME NOTIFICATIONS & SSE
// --------------------------------------------------------------------------
function setupAlertStream() {
    try {
        if (state.eventSource) state.eventSource.close();
        state.eventSource = new EventSource('/api/alerts/stream');
        state.eventSource.onmessage = (event) => {
            if (!event.data || event.data.startsWith(':')) return;
            try {
                const alert = JSON.parse(event.data);
                onNewAlert(alert);
            } catch (e) {
                console.error(e);
            }
        };
        state.eventSource.onerror = () => {
            setTimeout(setupAlertStream, 5000);
        };
    } catch (e) {
        console.warn(e);
    }
}

function onNewAlert(alert) {
    state.notifications.unshift(alert);

    const badge = $('#notifBadge');
    if (badge) {
        badge.style.display = 'inline-block';
        badge.textContent = state.notifications.length;
    }

    const list = $('#notifList');
    if (list) {
        const item = document.createElement('div');
        item.className = 'notif-item';
        item.innerHTML = `
            <div class="notif-time">${new Date(alert.timestamp).toLocaleTimeString()} - ${alert.id}</div>
            <div class="notif-msg">Human detected &bull; Gmail alert sent to ${TARGET_EMAIL}</div>
        `;
        list.prepend(item);
    }

    // Update counters and notifications silently without intrusive popups
    updateDashboardStats();
}

// --------------------------------------------------------------------------
// INITIALIZATION
// --------------------------------------------------------------------------
document.addEventListener('DOMContentLoaded', () => {
    $$('.nav-item').forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            navigateTo(item.getAttribute('data-page'));
        });
    });

    $('#btnTestAutomation').onclick = testAutomationTrigger;

    $('#notificationBtn').onclick = () => {
        const panel = $('#notificationPanel');
        if (panel) panel.classList.toggle('open');
    };

    $('#closeNotifBtn').onclick = () => {
        const panel = $('#notificationPanel');
        if (panel) panel.classList.remove('open');
    };

    $('#modalCloseBtn').onclick = closeModal;

    // Clock
    setInterval(() => {
        const el = $('#currentDateTime');
        if (el) el.textContent = new Date().toISOString().replace('T', ' ').slice(0, 19);
    }, 1000);

    // Alerts SSE
    setupAlertStream();

    // Start with the first of the three analysis options.
    navigateTo('media');
});
