/* Anthos Intelligence Platform — main app */

const API = 'http://localhost:8000';

const state = {
  model: null,
  convId: null,
  messages: [],
  tools: new Set(),
  streaming: false,
  pendingFile: null,
};

// ── Helpers ──────────────────────────────────────────────────────────────────

function esc(text) {
  const d = document.createElement('div');
  d.textContent = text;
  return d.innerHTML;
}

function toast(msg, ms = 2500) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), ms);
}

function autoResize(ta) {
  ta.style.height = 'auto';
  ta.style.height = Math.min(ta.scrollHeight, 200) + 'px';
}

// ── Model loading ─────────────────────────────────────────────────────────────

async function loadModels() {
  try {
    const res = await fetch(`${API}/api/models`);
    if (!res.ok) return;
    const models = await res.json();
    const list = document.getElementById('model-list');
    list.innerHTML = models.map(m => `
      <button class="model-btn" data-id="${esc(m.id)}" title="${esc(m.description)}">
        <div class="model-avatar">${modelEmoji(m.id)}</div>
        <span>${esc(m.name)}</span>
      </button>
    `).join('');
    list.querySelectorAll('.model-btn').forEach(btn => {
      btn.addEventListener('click', () => selectModel(btn.dataset.id, btn.querySelector('span').textContent));
    });
    // Auto-select first
    if (models.length) selectModel(models[0].id, models[0].name);
  } catch (_) {
    // Backend not running — show offline state gracefully
    document.getElementById('model-list').innerHTML =
      '<div style="padding:8px 10px;font-size:12px;color:var(--text-muted)">Backend offline</div>';
  }
}

function modelEmoji(id) {
  return { amy: '🤍', anthos: '🌿', nia: '✊' }[id] || '🤖';
}

function selectModel(id, name) {
  state.model = id;
  state.convId = null;
  state.messages = [];

  document.getElementById('model-name').textContent = name;
  document.querySelectorAll('.model-btn').forEach(b => b.classList.toggle('active', b.dataset.id === id));

  document.getElementById('msg-input').placeholder = `Message ${name}…`;
  renderMessages();
  loadConversations();
}

// ── Conversations ─────────────────────────────────────────────────────────────

async function loadConversations() {
  if (!state.model) return;
  try {
    const res = await fetch(`${API}/api/conversations/${state.model}`);
    if (!res.ok) return;
    const convs = await res.json();
    const list = document.getElementById('conv-list');
    if (!convs.length) { list.innerHTML = ''; return; }
    list.innerHTML = convs.map(c => `
      <div class="conv-item${c.id === state.convId ? ' active' : ''}" data-id="${esc(c.id)}">
        <div>${esc(c.title || 'Chat')}</div>
        <div class="conv-date">${formatDate(c.updated_at)}</div>
      </div>
    `).join('');
    list.querySelectorAll('.conv-item').forEach(el => {
      el.addEventListener('click', () => openConversation(el.dataset.id));
    });
  } catch (_) {}
}

async function openConversation(convId) {
  if (!state.model) return;
  try {
    const res = await fetch(`${API}/api/conversations/${state.model}/${convId}`);
    if (!res.ok) return;
    const msgs = await res.json();
    state.convId = convId;
    state.messages = msgs;
    renderMessages();
    loadConversations();
  } catch (_) {}
}

function formatDate(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  const now = new Date();
  const diff = now - d;
  if (diff < 60000) return 'just now';
  if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`;
  if (diff < 86400000) return `${Math.floor(diff / 3600000)}h ago`;
  return d.toLocaleDateString();
}

// ── Render ────────────────────────────────────────────────────────────────────

function renderMessages() {
  const container = document.getElementById('messages');
  if (!state.messages.length) {
    container.innerHTML = `
      <div id="welcome">
        <div class="wl-logo">
          <svg viewBox="0 0 100 120" fill="none" xmlns="http://www.w3.org/2000/svg" width="56" height="56">
            <defs><linearGradient id="lg3" x1="50" y1="0" x2="50" y2="120" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stop-color="#5BB8F5"/><stop offset="100%" stop-color="#1A4F8A"/>
            </linearGradient></defs>
            <path d="M50 5 C50 5 20 30 20 55 C20 72 34 85 50 85 C66 85 80 72 80 55 C80 30 50 5 50 5Z" stroke="url(#lg3)" stroke-width="5" fill="none"/>
            <path d="M50 85 L50 115" stroke="url(#lg3)" stroke-width="5" stroke-linecap="round"/>
            <path d="M50 40 L50 75" stroke="url(#lg3)" stroke-width="4" stroke-linecap="round"/>
            <path d="M35 52 C35 52 42 48 50 52 C58 56 65 52 65 52" stroke="url(#lg3)" stroke-width="3.5" stroke-linecap="round" fill="none"/>
          </svg>
        </div>
        <h1>Anthos Intelligence</h1>
        <p>Your private AI platform. All models run locally — nothing leaves your machine.</p>
      </div>`;
    return;
  }
  container.innerHTML = state.messages
    .filter(m => m.role !== 'system')
    .map(m => renderMsg(m.role, m.content))
    .join('');
  container.scrollTop = container.scrollHeight;
}

function renderMsg(role, content, streaming = false) {
  const isUser = role === 'user';
  const sender = isUser ? 'You' : (state.model ? state.model.charAt(0).toUpperCase() + state.model.slice(1) : 'AI');
  const av = isUser ? '👤' : modelEmoji(state.model);
  return `
    <div class="msg-row ${role}">
      <div class="model-avatar ${isUser ? 'user-av' : ''}">${av}</div>
      <div class="msg-body">
        <div class="msg-sender">${esc(sender)}</div>
        <div class="msg-content${streaming ? ' streaming' : ''}">${esc(content)}</div>
      </div>
    </div>`;
}

function appendStreamingMsg() {
  const container = document.getElementById('messages');
  const id = 'streaming-msg';
  const div = document.createElement('div');
  div.id = id;
  div.innerHTML = renderMsg('assistant', '', true);
  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
  return div.querySelector('.msg-content');
}

// ── Send ──────────────────────────────────────────────────────────────────────

async function send() {
  if (state.streaming || !state.model) return;
  const input = document.getElementById('msg-input');
  let text = input.value.trim();
  if (!text && !state.pendingFile) return;

  // Prepend file content if attached
  if (state.pendingFile) {
    text = `[File: ${state.pendingFile.name}]\n\n${state.pendingFile.content}\n\n${text}`.trim();
    state.pendingFile = null;
    document.querySelector('.attach-status')?.remove();
  }

  input.value = '';
  autoResize(input);
  document.getElementById('send-btn').disabled = true;
  state.streaming = true;

  // Add user message to state and DOM
  state.messages.push({ role: 'user', content: text });
  const container = document.getElementById('messages');
  // Remove welcome screen if present
  const welcome = document.getElementById('welcome');
  if (welcome) welcome.remove();
  container.insertAdjacentHTML('beforeend', renderMsg('user', text));
  container.scrollTop = container.scrollHeight;

  // Streaming placeholder
  const streamEl = appendStreamingMsg();
  let full = '';

  try {
    const body = {
      model: state.model,
      messages: [{ role: 'user', content: text }],
      tools: [...state.tools],
      stream: true,
      conversation_id: state.convId || undefined,
    };

    const res = await fetch(`${API}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept': 'text/event-stream' },
      body: JSON.stringify(body),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }

    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      const parts = buf.split('\n\n');
      buf = parts.pop() || '';
      for (const part of parts) {
        if (!part.startsWith('data: ')) continue;
        const raw = part.slice(6).trim();
        if (raw === '[DONE]') continue;
        try {
          const d = JSON.parse(raw);
          if (d.error) { streamEl.textContent = 'Error: ' + d.error; return; }
          if (d.conv_id && !state.convId) { state.convId = d.conv_id; }
          const token = d.choices?.[0]?.delta?.content || '';
          full += token;
          // textContent — XSS safe, no HTML injection possible
          streamEl.textContent = full;
          streamEl.classList.add('streaming');
          container.scrollTop = container.scrollHeight;
        } catch (_) {}
      }
    }
  } catch (err) {
    streamEl.textContent = 'Error: ' + err.message;
  } finally {
    streamEl.classList.remove('streaming');
    if (full) state.messages.push({ role: 'assistant', content: full });
    document.getElementById('send-btn').disabled = false;
    state.streaming = false;
    document.getElementById('streaming-msg')?.removeAttribute('id');
    await loadConversations();
  }
}

// ── Tools ─────────────────────────────────────────────────────────────────────

function setupTools() {
  document.querySelectorAll('.tool-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const tool = btn.dataset.tool;
      if (state.tools.has(tool)) { state.tools.delete(tool); btn.classList.remove('active'); }
      else { state.tools.add(tool); btn.classList.add('active'); }
    });
  });

  document.getElementById('search-toggle').addEventListener('click', () => {
    const btn = document.querySelector('[data-tool="web_search"]');
    btn?.click();
    document.getElementById('search-toggle').classList.toggle('active', state.tools.has('web_search'));
  });
}

// ── File upload ───────────────────────────────────────────────────────────────

function setupUpload() {
  const modal = document.getElementById('upload-modal');
  const dropZone = document.getElementById('drop-zone');
  const fileInput = document.getElementById('file-input');

  [document.getElementById('upload-toggle'), document.getElementById('attach-btn')].forEach(btn => {
    btn?.addEventListener('click', () => modal.classList.add('open'));
  });
  document.getElementById('modal-close').addEventListener('click', () => modal.classList.remove('open'));
  modal.addEventListener('click', e => { if (e.target === modal) modal.classList.remove('open'); });

  dropZone.addEventListener('click', () => fileInput.click());
  dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('drag-over'); });
  dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag-over'));
  dropZone.addEventListener('drop', e => {
    e.preventDefault(); dropZone.classList.remove('drag-over');
    if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]);
  });
  fileInput.addEventListener('change', () => { if (fileInput.files[0]) handleFile(fileInput.files[0]); });

  document.getElementById('upload-btn').addEventListener('click', () => {
    if (fileInput.files[0]) handleFile(fileInput.files[0]);
  });
}

async function handleFile(file) {
  if (file.size > 10 * 1024 * 1024) { toast('File too large (max 10 MB)'); return; }
  document.getElementById('upload-modal').classList.remove('open');
  toast('Uploading…');

  const form = new FormData();
  form.append('file', file);

  try {
    const res = await fetch(`${API}/api/upload`, { method: 'POST', body: form });
    if (!res.ok) { const e = await res.json(); throw new Error(e.detail || 'Upload failed'); }
    const data = await res.json();
    state.pendingFile = { name: file.name, content: data.content };
    toast(`✓ ${file.name} ready`);

    // Show attach indicator near input
    document.querySelector('.attach-status')?.remove();
    const bar = document.createElement('div');
    bar.className = 'attach-status';
    bar.style.cssText = 'font-size:12px;color:var(--blue-light);padding:4px 0 0;';
    bar.textContent = `📎 ${file.name}`;
    document.getElementById('input-area').prepend(bar);
  } catch (err) {
    toast('Upload error: ' + err.message);
  }
}

// ── Init ──────────────────────────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
  // New chat
  document.getElementById('new-chat').addEventListener('click', () => {
    state.convId = null;
    state.messages = [];
    renderMessages();
  });

  // Send
  document.getElementById('send-btn').addEventListener('click', send);
  const input = document.getElementById('msg-input');
  input.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); }
  });
  input.addEventListener('input', () => autoResize(input));

  setupTools();
  setupUpload();
  loadModels();
});
