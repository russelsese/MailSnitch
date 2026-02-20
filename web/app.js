/* SnitchMail – frontend application */

const PAGE_SIZE = 25;

let state = {
  messages: [],
  total: 0,
  page: 0,
  selectedId: null,
  activeTab: 'html',
  searchKind: '',
  searchQuery: '',
};

// ──────────────────────────────────────────────
//  API helpers
// ──────────────────────────────────────────────

async function apiFetch(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

async function loadMessages() {
  const start = state.page * PAGE_SIZE;
  let url;
  if (state.searchQuery) {
    url = `/api/v2/search?kind=${encodeURIComponent(state.searchKind)}&query=${encodeURIComponent(state.searchQuery)}&start=${start}&limit=${PAGE_SIZE}`;
  } else {
    url = `/api/v2/messages?start=${start}&limit=${PAGE_SIZE}`;
  }
  try {
    const data = await apiFetch(url);
    state.messages = data.items || [];
    state.total = data.total || 0;
    renderList();
    renderPagination();
    updateBadge();
  } catch (e) {
    console.error('Failed to load messages', e);
  }
}

async function deleteAll() {
  if (!confirm('Delete all messages?')) return;
  await fetch('/api/v2/messages', { method: 'DELETE' });
  state.page = 0;
  state.selectedId = null;
  state.messages = [];
  state.total = 0;
  renderList();
  renderPagination();
  renderDetail(null);
  updateBadge();
}

async function deleteMessage(id, e) {
  e.stopPropagation();
  await fetch(`/api/v2/messages/${id}`, { method: 'DELETE' });
  if (state.selectedId === id) {
    state.selectedId = null;
    renderDetail(null);
  }
  loadMessages();
}

// ──────────────────────────────────────────────
//  Rendering
// ──────────────────────────────────────────────

function renderList() {
  const container = document.getElementById('message-list');
  const label = document.getElementById('count-label');

  if (!state.messages.length) {
    container.innerHTML = `
      <div class="empty-state">
        <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
          <path d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z"/>
        </svg>
        <span>No messages</span>
      </div>`;
    label.textContent = 'No messages';
    return;
  }

  label.textContent = `${state.total} message${state.total !== 1 ? 's' : ''}`;
  container.innerHTML = state.messages.map(m => {
    const from = m.From ? `${m.From.Mailbox}@${m.From.Domain}` : '(unknown)';
    const subject = (m.Content.Headers['Subject'] || ['(no subject)'])[0];
    const to = (m.To || []).map(t => `${t.Mailbox}@${t.Domain}`).join(', ');
    const date = new Date(m.Created).toLocaleString();
    const active = m.ID === state.selectedId ? 'active' : '';
    return `
      <div class="message-item ${active}" onclick="selectMessage('${m.ID}')">
        <button class="msg-delete" title="Delete" onclick="deleteMessage('${m.ID}', event)">&#10005;</button>
        <div class="from">${esc(from)}</div>
        <div class="subject">${esc(subject)}</div>
        <div class="meta"><span>${esc(to)}</span><span>${esc(date)}</span></div>
      </div>`;
  }).join('');
}

function renderPagination() {
  const pages = Math.ceil(state.total / PAGE_SIZE);
  const el = document.getElementById('pagination');
  if (pages <= 1) { el.innerHTML = ''; return; }
  let html = '';
  for (let i = 0; i < pages; i++) {
    const active = i === state.page ? 'active' : '';
    html += `<button class="page-btn ${active}" onclick="gotoPage(${i})">${i + 1}</button>`;
  }
  el.innerHTML = html;
}

function updateBadge() {
  document.getElementById('total-badge').textContent = state.total;
}

async function selectMessage(id) {
  state.selectedId = id;
  state.activeTab = 'html';
  renderList(); // re-highlight active item
  const msg = await apiFetch(`/api/v2/messages/${id}`);
  renderDetail(msg);
}

function renderDetail(msg) {
  const pane = document.getElementById('detail-pane');
  if (!msg) {
    pane.innerHTML = '<div class="detail-placeholder">Select a message to preview it</div>';
    return;
  }

  const from = msg.From ? `${msg.From.Mailbox}@${msg.From.Domain}` : '(unknown)';
  const to = (msg.To || []).map(t => `${t.Mailbox}@${t.Domain}`).join(', ');
  const subject = (msg.Content.Headers['Subject'] || ['(no subject)'])[0];
  const date = new Date(msg.Created).toLocaleString();

  // Detect HTML body from MIME parts or fall back to raw body
  const htmlBody = findMimePart(msg.Content.MIME, 'text/html');
  const plainBody = findMimePart(msg.Content.MIME, 'text/plain') || msg.Content.Body;
  const hasHTML = !!htmlBody;

  pane.innerHTML = `
    <div class="detail-content">
      <div class="detail-header">
        <h2>${esc(subject)}</h2>
        <div class="field"><strong>From:</strong> ${esc(from)}</div>
        <div class="field"><strong>To:</strong> ${esc(to)}</div>
        <div class="field"><strong>Date:</strong> ${esc(date)}</div>
      </div>
      <div class="detail-tabs">
        ${hasHTML ? `<div class="tab ${state.activeTab==='html'?'active':''}" onclick="switchTab('html','${msg.ID}')">HTML</div>` : ''}
        <div class="tab ${state.activeTab==='plain'?'active':''}" onclick="switchTab('plain','${msg.ID}')">Plain Text</div>
        <div class="tab ${state.activeTab==='raw'?'active':''}" onclick="switchTab('raw','${msg.ID}')">Raw</div>
        <div class="tab ${state.activeTab==='headers'?'active':''}" onclick="switchTab('headers','${msg.ID}')">Headers</div>
      </div>
      <div class="detail-body" id="detail-body">
        ${renderTabContent(state.activeTab, htmlBody, plainBody, msg)}
      </div>
    </div>`;

  // Store message on window for tab switching without re-fetching
  window._currentMsg = msg;
  window._currentHTMLBody = htmlBody;
  window._currentPlainBody = plainBody;
}

function renderTabContent(tab, htmlBody, plainBody, msg) {
  switch (tab) {
    case 'html':
      if (htmlBody) {
        const encoded = btoa(unescape(encodeURIComponent(htmlBody)));
        return `<iframe sandbox="allow-same-origin" src="data:text/html;base64,${encoded}"></iframe>`;
      }
      return `<pre>${esc(plainBody || '')}</pre>`;
    case 'plain':
      return `<pre>${esc(plainBody || '')}</pre>`;
    case 'raw':
      return `<pre>${esc(msg.Raw ? msg.Raw.Data : '')}</pre>`;
    case 'headers': {
      const rows = Object.entries(msg.Content.Headers || {})
        .map(([k, vs]) => vs.map(v => `<tr><td><strong>${esc(k)}</strong></td><td>${esc(v)}</td></tr>`).join(''))
        .join('');
      return `<table style="border-collapse:collapse;width:100%;font-size:0.83rem">${rows}</table>`;
    }
    default:
      return '';
  }
}

function switchTab(tab, id) {
  if (!window._currentMsg || window._currentMsg.ID !== id) return;
  state.activeTab = tab;
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  event.target.classList.add('active');
  document.getElementById('detail-body').innerHTML =
    renderTabContent(tab, window._currentHTMLBody, window._currentPlainBody, window._currentMsg);
}

// ──────────────────────────────────────────────
//  Search
// ──────────────────────────────────────────────

function doSearch() {
  const q = document.getElementById('search-input').value.trim();
  if (!q) { clearSearch(); return; }
  state.searchQuery = q;
  state.searchKind = document.getElementById('search-kind').value;
  state.page = 0;
  loadMessages();
}

function clearSearch() {
  document.getElementById('search-input').value = '';
  state.searchQuery = '';
  state.searchKind = '';
  state.page = 0;
  loadMessages();
}

// ──────────────────────────────────────────────
//  Navigation
// ──────────────────────────────────────────────

function gotoPage(p) {
  state.page = p;
  loadMessages();
}

// ──────────────────────────────────────────────
//  Utilities
// ──────────────────────────────────────────────

function esc(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function findMimePart(mime, contentType) {
  if (!mime || !mime.Parts) return null;
  for (const p of mime.Parts) {
    const ct = (p.Headers['Content-Type'] || [''])[0];
    if (ct.startsWith(contentType)) return p.Body;
    const nested = findMimePart(p.MIME, contentType);
    if (nested) return nested;
  }
  return null;
}

// ──────────────────────────────────────────────
//  Bootstrap & polling
// ──────────────────────────────────────────────

// Enter key in search box
document.getElementById('search-input').addEventListener('keydown', e => {
  if (e.key === 'Enter') doSearch();
});

loadMessages();
setInterval(loadMessages, 2000); // poll every 2 s for new mail
