/**
 * pages/mocktest.js — VocabFlow TOEIC Mock Test Engine
 * Handles: setup, exam (timer, navigator, auto-save), scoring, results review
 */

// ── Constants ─────────────────────────────────────────────────────────────────
const TYPE_LABEL = { mini: '⚡ Mini', full: '📋 Full', listening: '🎧 Listening', reading: '📖 Reading' };
const TYPE_LABEL_LONG = { mini: '⚡ Mini Test', full: '📋 Full Test', listening: '🎧 Listening', reading: '📖 Reading' };

// ── State ──────────────────────────────────────────────────────────────────────
const MTState = {
  // Setup
  selectedType: null,

  // Active exam
  sessionId:    null,
  questions:    [],      // flat list (no correct_index)
  groups:       [],      // group metadata {group_id, part, qnums, audio_url, texts, transcript}
  answers:      {},      // {qnum: selected_index}
  flagged:      new Set(),
  currentQnum:  1,
  totalQ:       0,
  timeLimitSecs:0,
  elapsedSecs:  0,
  timerHandle:  null,
  autoSaveHandle: null,
  examPlayer:   null,    // current ToeicAudioPlayer for listening parts
  lastGroupId:      null,  // track which group's audio is currently loaded
  lastBuiltGroupId: null,  // track which group's player was last built
  isDirty:          false, // answers changed since last save

  // Result
  resultData:   null,
  reviewVisible: false,
};

// ── Helpers ────────────────────────────────────────────────────────────────────
function _mtApi(path, method = 'GET', body = null) {
  const API = (typeof BACKEND_API_URL !== 'undefined') ? BACKEND_API_URL : 'http://127.0.0.1:5000/api';
  const token = localStorage.getItem('vocabflow_authToken');
  const opts = {
    method,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: 'Bearer ' + token } : {}) },
  };
  if (body) opts.body = JSON.stringify(body);
  return fetch(API + path, opts);
}

function _esc(s) {
  return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function _fmtSecs(s) {
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  if (h > 0) return h + ':' + String(m).padStart(2, '0') + ':' + String(sec).padStart(2, '0');
  return String(m).padStart(2, '0') + ':' + String(sec).padStart(2, '0');
}

function _toast(msg, type = '') {
  if (typeof toast === 'function') { toast(msg, type); return; }
  const el = document.createElement('div');
  el.textContent = msg;
  el.style.cssText = 'position:fixed;bottom:1.5rem;right:1.5rem;z-index:9999;background:'
    + (type === 'ok' ? '#38a169' : type === 'err' ? '#e53e3e' : '#1a202c')
    + ';color:#fff;padding:.65rem 1.1rem;border-radius:10px;font-size:.85rem;font-weight:600';
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 3000);
}

// ── Setup screen ───────────────────────────────────────────────────────────────
function selectMTType(el, type) {
  document.querySelectorAll('.mt-type-card').forEach(c => c.classList.remove('selected'));
  el.classList.add('selected');
  MTState.selectedType = type;
  const btn = document.getElementById('mt-start-btn');
  if (btn) btn.disabled = false;
}

async function loadMTHistory() {
  const container = document.getElementById('mt-history-list');
  if (!container) return;
  try {
    const r = await _mtApi('/tests?per_page=5');
    const d = await r.json();
    const items = d.items || [];
    if (!items.length) {
      container.innerHTML = '<div style="text-align:center;padding:1.5rem;color:hsl(var(--muted-foreground));font-size:.85rem">Chưa có lịch sử thi</div>';
      return;
    }
    container.innerHTML = items.map(s => {
      const statusColor = s.status === 'completed' ? '#38a169' : '#e6a817';
      const timeStr = s.time_spent_secs ? _fmtSecs(s.time_spent_secs) : '—';
      const scoreStr = s.status === 'completed'
        ? `<span style="font-weight:800;color:hsl(var(--primary))">${s.score_total}</span> <span style="color:hsl(var(--muted-foreground));font-size:.78rem">/990</span>`
        : '<span style="color:#e6a817;font-size:.8rem">Đang làm</span>';
      return `<div style="display:flex;align-items:center;justify-content:space-between;padding:.65rem 0;border-bottom:1px solid hsl(var(--border)/.5)">
        <div>
          <div style="font-weight:700;font-size:.88rem">${TYPE_LABEL[s.type] || s.type}</div>
          <div style="font-size:.75rem;color:hsl(var(--muted-foreground))">${s.started_at ? s.started_at.slice(0,16).replace('T',' ') : ''} · ${timeStr}</div>
        </div>
        <div style="text-align:right">
          <div>${scoreStr}</div>
          ${s.status === 'completed' ? `<button class="mt-btn mt-btn-outline" style="margin-top:.3rem;padding:.25rem .65rem;font-size:.72rem" onclick="viewResult('${s.id}')">Xem lại</button>` : `<button class="mt-btn mt-btn-outline" style="margin-top:.3rem;padding:.25rem .65rem;font-size:.72rem" onclick="resumeTest('${s.id}')">Tiếp tục</button>`}
        </div>
      </div>`;
    }).join('');
  } catch {
    if (container) container.innerHTML = '<div style="text-align:center;padding:1rem;color:hsl(var(--muted-foreground));font-size:.85rem">Không tải được lịch sử</div>';
  }
}

// ── Start test ─────────────────────────────────────────────────────────────────
async function startMockTest() {
  const type = MTState.selectedType;
  if (!type) { _toast('Chọn dạng đề trước!', 'err'); return; }

  const btn = document.getElementById('mt-start-btn');
  if (btn) { btn.disabled = true; btn.textContent = 'Đang tạo đề...'; }

  try {
    const r = await _mtApi('/tests/start', 'POST', { type });
    const d = await r.json();
    if (!r.ok) {
      _toast(d.msg || 'Lỗi tạo đề thi', 'err');
      if (btn) { btn.disabled = false; btn.textContent = 'Bắt đầu làm bài →'; }
      return;
    }
    _enterExam(d);
  } catch {
    _toast('Lỗi kết nối', 'err');
    if (btn) { btn.disabled = false; btn.textContent = 'Bắt đầu làm bài →'; }
  }
}

async function resumeTest(sid) {
  try {
    const r = await _mtApi('/tests/' + sid);
    const d = await r.json();
    if (!r.ok) { _toast(d.msg || 'Lỗi', 'err'); return; }
    // Restore answers from session
    MTState.answers = Object.fromEntries(
      Object.entries(d.answers || {}).map(([k, v]) => [parseInt(k), v])
    );
    MTState.flagged = new Set((d.flagged || []).map(Number));
    _enterExam({ ...d, session_id: sid });
  } catch { _toast('Lỗi kết nối', 'err'); }
}

function _enterExam(d) {
  MTState.sessionId     = d.session_id;
  MTState.questions     = d.questions || [];
  MTState.groups        = d.groups    || [];
  MTState.totalQ        = d.total || MTState.questions.length;
  MTState.timeLimitSecs = d.time_limit_secs || 3600;
  MTState.elapsedSecs   = d.time_spent_secs || 0;
  MTState.currentQnum   = 1;
  MTState.isDirty       = false;
  MTState.lastGroupId   = null;

  if (!Object.keys(MTState.answers).length && d.answers) {
    MTState.answers = Object.fromEntries(
      Object.entries(d.answers).map(([k, v]) => [parseInt(k), v])
    );
  }

  // Show exam screen
  document.getElementById('mt-setup').style.display  = 'none';
  document.getElementById('mt-exam').style.display   = '';
  document.getElementById('mt-result').style.display = 'none';

  const badge = document.getElementById('mt-exam-type-badge');
  if (badge) badge.textContent = TYPE_LABEL_LONG[d.type] || d.type;

  _startTimer();
  _startAutoSave();
  _renderNav();
  _renderQuestion(MTState.currentQnum);
}

// ── Timer ──────────────────────────────────────────────────────────────────────
function _startTimer() {
  if (MTState.timerHandle) clearInterval(MTState.timerHandle);
  const timerEl = document.getElementById('mt-timer');
  const _tick = () => {
    MTState.elapsedSecs++;
    const remaining = Math.max(0, MTState.timeLimitSecs - MTState.elapsedSecs);
    if (timerEl) {
      timerEl.textContent = _fmtSecs(remaining);
      timerEl.style.color = remaining < 300 ? '#e53e3e' : 'hsl(var(--primary))';
      timerEl.style.background = remaining < 300 ? 'hsl(0 84% 60% / .1)' : 'hsl(var(--primary)/.08)';
    }
    if (remaining === 0) {
      clearInterval(MTState.timerHandle);
      _toast('Hết giờ! Đang nộp bài...', 'err');
      setTimeout(doSubmit, 1500);
    }
  };
  MTState.timerHandle = setInterval(_tick, 1000);
}

function _stopTimer() {
  if (MTState.timerHandle) { clearInterval(MTState.timerHandle); MTState.timerHandle = null; }
}

// ── Auto-save ──────────────────────────────────────────────────────────────────
function _startAutoSave() {
  if (MTState.autoSaveHandle) clearInterval(MTState.autoSaveHandle);
  MTState.autoSaveHandle = setInterval(() => {
    if (MTState.isDirty && MTState.sessionId) {
      _saveAnswers();
    }
  }, 30000);  // every 30s
}

function _stopAutoSave() {
  if (MTState.autoSaveHandle) { clearInterval(MTState.autoSaveHandle); MTState.autoSaveHandle = null; }
}

async function _saveAnswers() {
  if (!MTState.sessionId) return;
  try {
    await _mtApi('/tests/' + MTState.sessionId + '/answers', 'PUT', {
      answers:     MTState.answers,
      flagged:     [...MTState.flagged],
      time_spent:  MTState.elapsedSecs,
    });
    MTState.isDirty = false;
  } catch { /* silent */ }
}

// ── Navigator ──────────────────────────────────────────────────────────────────
function _renderNav() {
  const grid     = document.getElementById('mt-nav-grid');
  const cntEl    = document.getElementById('mt-answered-count');
  if (!grid) return;

  const answered = Object.keys(MTState.answers).length;
  if (cntEl) cntEl.textContent = answered + ' / ' + MTState.totalQ + ' câu đã làm';

  grid.innerHTML = MTState.questions.map(q => {
    const n       = q.qnum;
    const isAns   = MTState.answers[n] !== undefined;
    const isFlag  = MTState.flagged.has(n);
    const isCur   = n === MTState.currentQnum;
    let cls = 'mt-nav-btn';
    if (isFlag)     cls += ' flagged';
    else if (isAns) cls += ' answered';
    if (isCur)      cls += ' current';
    return `<button class="${cls}" onclick="jumpToQ(${n})" title="Câu ${n}">${n}</button>`;
  }).join('');
}

function jumpToQ(n) {
  MTState.currentQnum = n;
  _renderQuestion(n);
  _renderNav();
}

// ── Question Render ────────────────────────────────────────────────────────────
function _renderQuestion(qnum) {
  const q    = MTState.questions.find(x => x.qnum === qnum);
  const wrap = document.getElementById('mt-question-wrap');
  if (!q || !wrap) return;

  const n      = MTState.totalQ;
  const LABELS = q.part === 2 ? ['A', 'B', 'C'] : ['A', 'B', 'C', 'D'];
  const sel    = MTState.answers[qnum];
  const isFlagged = MTState.flagged.has(qnum);

  // Part badge colors
  const PART_COLORS = {
    1: '#9f7aea', 2: '#ed8936', 3: '#38b2ac', 4: '#4299e1',
    5: '#48bb78', 6: '#ed64a6', 7: '#667eea',
  };
  const PART_NAMES = {
    1: 'Part 1 — Photographs', 2: 'Part 2 — Question-Response',
    3: 'Part 3 — Conversations', 4: 'Part 4 — Talks',
    5: 'Part 5 — Grammar Cloze', 6: 'Part 6 — Text Completion',
    7: 'Part 7 — Reading Comprehension',
  };

  // Update header progress
  const progEl = document.getElementById('mt-exam-progress');
  if (progEl) progEl.textContent = 'Câu ' + qnum + '/' + n;

  // Find group if applicable
  const group = q.group_id ? MTState.groups.find(g => g.group_id === q.group_id) : null;

  // Build group context HTML (audio for L-parts, passage for R-parts)
  let groupHtml = '';
  if (group && group.group_id !== MTState.lastGroupId) {
    MTState.lastGroupId = group.group_id;
    if (group.audio_url) {
      // Audio player for Part 3/4
      groupHtml = `<div id="mt-grp-player-wrap" style="margin-bottom:.85rem"></div>
        ${group.transcript ? `<details style="font-size:.82rem;margin-bottom:.75rem">
          <summary style="cursor:pointer;font-weight:700;padding:.3rem 0;user-select:none">📝 Transcript</summary>
          <div style="margin-top:.4rem;padding:.75rem;background:hsl(var(--muted)/.3);border-radius:8px;white-space:pre-wrap;line-height:1.6;color:hsl(var(--muted-foreground))">${_esc(group.transcript)}</div>
        </details>` : ''}`;
    } else if (group.texts && group.texts.length) {
      // Passage texts for Part 6/7
      groupHtml = `<div style="margin-bottom:.85rem">
        ${group.title ? `<div style="font-weight:700;font-size:.95rem;margin-bottom:.5rem">${_esc(group.title)}</div>` : ''}
        ${group.texts.map(t => `<div class="mt-passage-box">${_esc(t)}</div>`).join('')}
      </div>`;
    }
  } else if (group && group.group_id === MTState.lastGroupId) {
    // Same group — keep existing player/passage, just re-render options
    // We'll inject only the question part
    const existingGroup = wrap.querySelector('#mt-grp-ctx');
    if (existingGroup) {
      // Preserve the group context, only re-render question card
      _renderQuestionCard(wrap.querySelector('#mt-question-card'), q, LABELS, PART_COLORS, PART_NAMES, isFlagged, qnum, n, sel);
      _renderNav();
      return;
    }
  }

  // Full render
  wrap.innerHTML = `
    ${group ? `<div id="mt-grp-ctx">${groupHtml}</div>` : ''}
    <div id="mt-question-card"></div>`;

  // If audio group, build the player
  if (group && group.audio_url && group.group_id !== (MTState.lastBuiltGroupId)) {
    MTState.lastBuiltGroupId = group.group_id;
    const pwrap = document.getElementById('mt-grp-player-wrap');
    if (pwrap && typeof ToeicAudioPlayer !== 'undefined') {
      if (MTState.examPlayer) MTState.examPlayer.destroy();
      const container = document.createElement('div');
      pwrap.appendChild(container);
      MTState.examPlayer = new ToeicAudioPlayer(container, {
        examMode: false, showSpeed: true, autoPlay: false,
      });
      MTState.examPlayer.load(group.audio_url);
    }
  }

  _renderQuestionCard(document.getElementById('mt-question-card'), q, LABELS, PART_COLORS, PART_NAMES, isFlagged, qnum, n, sel);
  _renderNav();
}

function _renderQuestionCard(cardEl, q, LABELS, PART_COLORS, PART_NAMES, isFlagged, qnum, n, sel) {
  if (!cardEl) return;
  const PART_COLORS_OBJ = {
    1: '#9f7aea', 2: '#ed8936', 3: '#38b2ac', 4: '#4299e1',
    5: '#48bb78', 6: '#ed64a6', 7: '#667eea',
  };
  const PART_NAMES_OBJ = {
    1: 'Part 1 — Photographs', 2: 'Part 2 — Question-Response',
    3: 'Part 3 — Conversations', 4: 'Part 4 — Talks',
    5: 'Part 5 — Grammar Cloze', 6: 'Part 6 — Text Completion',
    7: 'Part 7 — Reading Comprehension',
  };
  const color = PART_COLORS_OBJ[q.part] || 'hsl(var(--primary))';
  const idx   = MTState.questions.findIndex(x => x.qnum === qnum);
  const isFirst = idx === 0;
  const isLast  = idx === MTState.questions.length - 1;
  const nextQ   = isLast ? null : MTState.questions[idx + 1];
  const prevQ   = isFirst ? null : MTState.questions[idx - 1];

  cardEl.innerHTML = `
    <div style="background:hsl(var(--card));border:1px solid hsl(var(--border));border-radius:14px;padding:1.25rem">
      <!-- Part badge + flag button -->
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:.75rem">
        <div>
          <span class="mt-part-badge" style="background:${color}22;color:${color}">${PART_NAMES_OBJ[q.part] || 'Part ' + q.part}</span>
          <span style="font-size:.8rem;color:hsl(var(--muted-foreground));font-weight:700">Câu ${qnum}</span>
        </div>
        <button class="mt-btn mt-btn-outline" style="padding:.28rem .65rem;font-size:.75rem;${isFlagged ? 'background:#e6a81722;border-color:#e6a817;color:#e6a817' : ''}"
          onclick="toggleFlag(${qnum})">⚑ ${isFlagged ? 'Bỏ đánh dấu' : 'Đánh dấu'}</button>
      </div>

      <!-- Part 1: standalone audio + image -->
      ${q.part === 1 && q.audio_url ? `<div id="mt-p1-player-${qnum}" style="margin-bottom:.75rem"></div>` : ''}
      ${q.part === 1 && q.image_url ? `<div style="text-align:center;margin-bottom:.75rem"><img src="${q.image_url}" alt="photo" style="max-width:100%;max-height:250px;border-radius:10px;border:1px solid hsl(var(--border));object-fit:contain"></div>` : ''}
      <!-- Part 2: standalone audio -->
      ${q.part === 2 && q.audio_url ? `<div id="mt-p2-player-${qnum}" style="margin-bottom:.75rem"></div>` : ''}

      <!-- Stem (for Part 5/6/7/3/4 sub-questions) -->
      ${q.stem ? `<div style="font-size:.95rem;font-weight:600;line-height:1.6;margin-bottom:.85rem">${_esc(q.stem)}</div>` : ''}

      <!-- Options -->
      <div id="mt-opts-${qnum}">
        ${(q.options || []).map((opt, i) => `
          <div class="mt-option${sel === i ? ' selected' : ''}" onclick="selectMTOpt(${qnum},${i})">
            <span class="mt-option-label">${LABELS[i]}</span>
            <span>${_esc(opt)}</span>
          </div>`).join('')}
      </div>

      <!-- Navigation -->
      <div style="display:flex;justify-content:space-between;margin-top:1rem">
        <button class="mt-btn mt-btn-outline" onclick="jumpToQ(${prevQ ? prevQ.qnum : qnum})" ${isFirst ? 'disabled' : ''}>← Trước</button>
        ${isLast
          ? '<button class="mt-btn mt-btn-danger" onclick="confirmSubmit()">Nộp bài 🎯</button>'
          : `<button class="mt-btn mt-btn-primary" onclick="jumpToQ(${nextQ.qnum})">Tiếp →</button>`}
      </div>
    </div>`;

  // Build Part 1 player
  if (q.part === 1 && q.audio_url && typeof ToeicAudioPlayer !== 'undefined') {
    const pw = document.getElementById('mt-p1-player-' + qnum);
    if (pw) {
      if (MTState.examPlayer) MTState.examPlayer.destroy();
      const c = document.createElement('div');
      pw.appendChild(c);
      MTState.examPlayer = new ToeicAudioPlayer(c, { examMode: false, showSpeed: true });
      MTState.examPlayer.load(q.audio_url);
    }
  }
  // Build Part 2 player
  if (q.part === 2 && q.audio_url && typeof ToeicAudioPlayer !== 'undefined') {
    const pw = document.getElementById('mt-p2-player-' + qnum);
    if (pw) {
      if (MTState.examPlayer) MTState.examPlayer.destroy();
      const c = document.createElement('div');
      pw.appendChild(c);
      MTState.examPlayer = new ToeicAudioPlayer(c, { examMode: false, showSpeed: true });
      MTState.examPlayer.load(q.audio_url);
    }
  }
}

// ── Answer selection ───────────────────────────────────────────────────────────
function selectMTOpt(qnum, optIdx) {
  MTState.answers[qnum] = optIdx;
  MTState.isDirty = true;

  // Update option highlight in DOM (no full re-render for speed)
  const LABELS = ['A', 'B', 'C', 'D'];
  const opts = document.querySelectorAll(`#mt-opts-${qnum} .mt-option`);
  opts.forEach((el, i) => el.classList.toggle('selected', i === optIdx));
  _renderNav();
}

function toggleFlag(qnum) {
  if (MTState.flagged.has(qnum)) {
    MTState.flagged.delete(qnum);
  } else {
    MTState.flagged.add(qnum);
  }
  MTState.isDirty = true;
  // Re-render just the current question card
  _renderQuestion(MTState.currentQnum);
}

// ── Submit ─────────────────────────────────────────────────────────────────────
function confirmSubmit() {
  const unanswered = MTState.totalQ - Object.keys(MTState.answers).length;
  const cntEl = document.getElementById('mt-unanswered-count');
  if (cntEl) cntEl.textContent = unanswered;
  const modal = document.getElementById('mt-confirm-modal');
  if (modal) modal.style.display = 'flex';
}

function closeConfirm() {
  const modal = document.getElementById('mt-confirm-modal');
  if (modal) modal.style.display = 'none';
}

async function doSubmit() {
  closeConfirm();
  _stopTimer();
  _stopAutoSave();

  if (!MTState.sessionId) return;

  // Final save + submit
  try {
    const r = await _mtApi('/tests/' + MTState.sessionId + '/submit', 'POST', {
      answers:     MTState.answers,
      flagged:     [...MTState.flagged],
      time_spent:  MTState.elapsedSecs,
    });
    const d = await r.json();
    if (!r.ok) { _toast(d.msg || 'Lỗi nộp bài', 'err'); return; }

    // Load full result
    await _loadAndShowResult(MTState.sessionId);
  } catch { _toast('Lỗi kết nối khi nộp bài', 'err'); }
}

// ── Results ────────────────────────────────────────────────────────────────────
async function viewResult(sid) {
  await _loadAndShowResult(sid);
}

async function _loadAndShowResult(sid) {
  try {
    const r = await _mtApi('/tests/' + sid + '/result');
    const d = await r.json();
    if (!r.ok) { _toast(d.msg || 'Lỗi tải kết quả', 'err'); return; }
    MTState.resultData    = d;
    MTState.reviewVisible = false;
    _showResult(d);
  } catch { _toast('Lỗi tải kết quả', 'err'); }
}

function _showResult(d) {
  // Clean up exam state
  if (MTState.examPlayer) { MTState.examPlayer.destroy(); MTState.examPlayer = null; }

  document.getElementById('mt-setup').style.display  = 'none';
  document.getElementById('mt-exam').style.display   = 'none';
  document.getElementById('mt-result').style.display = '';

  const sc = d.score || {};
  const total  = sc.total || 0;
  const listen = sc.listening_scaled || 0;
  const read   = sc.reading_scaled   || 0;

  const emoji = total >= 700 ? '🏆' : total >= 500 ? '🎉' : total >= 350 ? '😊' : '📚';
  document.getElementById('mt-result-emoji').textContent  = emoji;
  document.getElementById('mt-result-total').textContent  = total;
  document.getElementById('mt-result-listen').textContent = listen || '—';
  document.getElementById('mt-result-read').textContent   = read   || '—';

  // Time
  const timeEl = document.getElementById('mt-result-time');
  if (timeEl) timeEl.textContent = d.time_spent_secs ? _fmtSecs(d.time_spent_secs) : '—';
  const corrEl = document.getElementById('mt-result-correct');
  if (corrEl) corrEl.textContent = (sc.total_correct || 0) + ' / ' + (sc.total_questions || 0);

  // By-part breakdown
  const bpEl = document.getElementById('mt-result-bypart');
  if (bpEl) {
    const PART_NAMES = { '1':'Part 1','2':'Part 2','3':'Part 3','4':'Part 4','5':'Part 5','6':'Part 6','7':'Part 7' };
    const PART_COLORS = { '1':'#9f7aea','2':'#ed8936','3':'#38b2ac','4':'#4299e1','5':'#48bb78','6':'#ed64a6','7':'#667eea' };
    bpEl.innerHTML = Object.entries(d.by_part || {}).sort((a, b) => a[0] - b[0]).map(([p, v]) => {
      const acc = v.accuracy || 0;
      const color = acc >= 70 ? '#38a169' : acc >= 50 ? '#d69e2e' : '#e53e3e';
      return `<div class="mt-result-part-card" style="border-color:${PART_COLORS[p]}40">
        <div class="mt-result-part-label" style="color:${PART_COLORS[p]}">${PART_NAMES[p] || 'P' + p}</div>
        <div class="mt-result-part-val" style="color:${color}">${acc}%</div>
        <div class="mt-result-part-sub">${v.correct}/${v.total}</div>
      </div>`;
    }).join('');
  }

  // Hide review initially
  const revEl = document.getElementById('mt-review');
  if (revEl) revEl.style.display = 'none';
}

function toggleMTReview() {
  MTState.reviewVisible = !MTState.reviewVisible;
  const revEl = document.getElementById('mt-review');
  if (!revEl) return;

  if (!MTState.reviewVisible) {
    revEl.style.display = 'none';
    return;
  }
  revEl.style.display = '';

  const d = MTState.resultData;
  if (!d || !d.results) return;

  const LABELS_4 = ['A', 'B', 'C', 'D'];
  const LABELS_3 = ['A', 'B', 'C'];
  const PART_COLORS = { 1:'#9f7aea',2:'#ed8936',3:'#38b2ac',4:'#4299e1',5:'#48bb78',6:'#ed64a6',7:'#667eea' };

  revEl.innerHTML = d.results.map(res => {
    const LABELS = res.part === 2 ? LABELS_3 : LABELS_4;
    const bg     = res.is_correct ? 'hsl(142 76% 36% / .05)' : 'hsl(0 84% 60% / .05)';
    const color  = PART_COLORS[res.part] || '#667eea';
    return `<div style="margin-bottom:.65rem;padding:.85rem;border:1px solid hsl(var(--border));border-radius:10px;background:${bg}">
      <div style="display:flex;align-items:center;gap:.5rem;margin-bottom:.4rem">
        <span style="font-size:.7rem;font-weight:700;padding:2px 7px;border-radius:5px;background:${color}22;color:${color}">P${res.part}</span>
        <span style="font-size:.82rem;font-weight:700">Câu ${res.qnum}</span>
        <span style="margin-left:auto;font-size:.82rem;font-weight:800;color:${res.is_correct ? '#38a169' : '#e53e3e'}">${res.is_correct ? '✓' : '✗'}</span>
      </div>
      ${res.stem ? `<div style="font-size:.85rem;margin-bottom:.4rem">${_esc(res.stem)}</div>` : ''}
      <div style="font-size:.8rem">
        ${res.is_correct
          ? `<span style="color:#38a169">Đúng — ${LABELS[res.selected_index] ?? '?'}</span>`
          : `<span style="color:#e53e3e">Bạn chọn ${LABELS[res.selected_index] ?? '?'}, đúng là ${LABELS[res.correct_index] ?? '?'}</span>`}
      </div>
      ${res.explanation ? `<div style="font-size:.77rem;color:hsl(var(--muted-foreground));margin-top:.3rem">💡 ${_esc(res.explanation)}</div>` : ''}
    </div>`;
  }).join('');
}

function backToMTSetup() {
  if (MTState.examPlayer) { MTState.examPlayer.destroy(); MTState.examPlayer = null; }
  _stopTimer();
  _stopAutoSave();
  MTState.sessionId   = null;
  MTState.questions   = [];
  MTState.groups      = [];
  MTState.answers     = {};
  MTState.flagged     = new Set();
  MTState.resultData  = null;
  MTState.selectedType = null;
  MTState.lastGroupId  = null;
  MTState.lastBuiltGroupId = null;

  document.querySelectorAll('.mt-type-card').forEach(c => c.classList.remove('selected'));
  const btn = document.getElementById('mt-start-btn');
  if (btn) { btn.disabled = true; btn.textContent = 'Bắt đầu làm bài →'; }

  document.getElementById('mt-setup').style.display  = '';
  document.getElementById('mt-exam').style.display   = 'none';
  document.getElementById('mt-result').style.display = 'none';

  loadMTHistory();
}

// ── Entry point (called when view loads) ───────────────────────────────────────
function initMockTest() {
  loadMTHistory();
}

// ── Expose globally ────────────────────────────────────────────────────────────
window.selectMTType   = selectMTType;
window.loadMTHistory  = loadMTHistory;
window.startMockTest  = startMockTest;
window.resumeTest     = resumeTest;
window.jumpToQ        = jumpToQ;
window.selectMTOpt    = selectMTOpt;
window.toggleFlag     = toggleFlag;
window.confirmSubmit  = confirmSubmit;
window.closeConfirm   = closeConfirm;
window.doSubmit       = doSubmit;
window.viewResult     = viewResult;
window.toggleMTReview = toggleMTReview;
window.backToMTSetup  = backToMTSetup;
window.initMockTest   = initMockTest;
