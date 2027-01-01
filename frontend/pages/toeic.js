/**
 * pages/toeic.js — VocabFlow TOEIC Practice (VocaPrep-style)
 */

// ── CSS Injection ─────────────────────────────────────────────────────────────
(function injectVpStyles() {
  if (document.getElementById('vp-style')) return;
  const s = document.createElement('style');
  s.id = 'vp-style';
  s.textContent = `
/* ── Top Nav ── */
.vp-top-nav{display:flex;gap:.35rem;padding:.75rem 0 1rem;flex-wrap:wrap}
.vp-nav-btn{display:flex;align-items:center;gap:.4rem;padding:.55rem 1.1rem;font-size:.88rem;font-weight:700;border-radius:10px;border:none;cursor:pointer;transition:all .18s;background:hsl(var(--muted)/.5);color:hsl(var(--muted-foreground));font-family:inherit}
.vp-nav-btn:hover{background:hsl(var(--muted));color:hsl(var(--foreground))}
.vp-nav-btn.active{background:hsl(var(--primary));color:#fff;box-shadow:0 4px 14px hsl(var(--primary)/.35)}
.vp-pane{animation:vpFadeIn .2s ease}
@keyframes vpFadeIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}

/* ── Skill Tabs ── */
.vp-skill-tabs-wrap{display:flex;gap:.5rem;border-bottom:2px solid hsl(var(--border));margin-bottom:1.25rem}
.vp-skill-tab{padding:.6rem 1.25rem;font-size:.93rem;font-weight:700;border:none;background:none;cursor:pointer;color:hsl(var(--muted-foreground));border-bottom:3px solid transparent;margin-bottom:-2px;transition:all .15s;font-family:inherit}
.vp-skill-tab.active{color:hsl(var(--primary));border-bottom-color:hsl(var(--primary))}

/* ── Part Cards ── */
.vp-part-list{display:flex;flex-direction:column;gap:.75rem}
.vp-part-card{display:flex;align-items:center;gap:1rem;background:hsl(var(--card));border:1.5px solid hsl(var(--border));border-radius:14px;padding:1rem 1.25rem;cursor:pointer;transition:all .18s;text-decoration:none;color:inherit}
.vp-part-card:hover{border-color:hsl(var(--primary)/.4);box-shadow:0 4px 20px hsl(var(--primary)/.1);transform:translateY(-1px)}
.vp-part-icon{width:48px;height:48px;border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:1.5rem;flex-shrink:0}
.vp-part-body{flex:1;min-width:0}
.vp-part-name{font-size:.97rem;font-weight:700;margin-bottom:.2rem}
.vp-part-sub{font-size:.78rem;color:hsl(var(--muted-foreground));margin-bottom:.5rem}
.vp-part-progress-bar{height:5px;background:hsl(var(--muted));border-radius:3px;overflow:hidden;margin-bottom:.3rem}
.vp-part-progress-fill{height:100%;border-radius:3px;transition:width .4s ease;background:hsl(var(--primary))}
.vp-part-stats{display:flex;gap:1rem;font-size:.75rem;color:hsl(var(--muted-foreground))}
.vp-part-acc{font-size:.95rem;font-weight:800;color:hsl(var(--primary));text-align:right;min-width:56px}

/* ── Sets Grid ── */
.vp-sets-section{margin-bottom:2rem}
.vp-sets-section-title{display:flex;align-items:center;gap:.6rem;font-size:1rem;font-weight:800;margin-bottom:.85rem;padding-bottom:.5rem;border-bottom:2px solid hsl(var(--border))}
.vp-sets-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:.85rem}
.vp-set-card{background:hsl(var(--card));border:1.5px solid hsl(var(--border));border-radius:14px;padding:1.1rem 1rem;cursor:pointer;transition:all .18s;text-align:center;display:flex;flex-direction:column;align-items:center;gap:.6rem}
.vp-set-card:hover{border-color:hsl(var(--primary)/.4);box-shadow:0 4px 20px hsl(var(--primary)/.12);transform:translateY(-2px)}
.vp-set-icon{width:56px;height:56px;border-radius:14px;background:hsl(var(--primary)/.1);display:flex;align-items:center;justify-content:center;font-size:1.6rem}
.vp-set-name{font-size:.82rem;font-weight:700;line-height:1.3;color:hsl(var(--foreground))}
.vp-set-meta{font-size:.72rem;color:hsl(var(--muted-foreground))}
.vp-spinner{text-align:center;padding:3rem;color:hsl(var(--muted-foreground));font-size:.95rem}

/* ── Error Book ── */
.vp-error-stats{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:.75rem;margin-bottom:1.25rem}
.vp-error-stat{background:hsl(var(--card));border:1.5px solid hsl(var(--border));border-radius:12px;padding:.85rem 1rem;text-align:center}
.vp-error-stat-val{font-size:1.6rem;font-weight:800;color:hsl(var(--primary))}
.vp-error-stat-lbl{font-size:.75rem;color:hsl(var(--muted-foreground));margin-top:.15rem}
.vp-error-list{display:flex;flex-direction:column;gap:.6rem}
.vp-error-item{background:hsl(var(--card));border:1.5px solid hsl(var(--border));border-radius:12px;padding:.9rem 1.1rem;display:flex;align-items:center;gap:.85rem;cursor:pointer;transition:all .15s}
.vp-error-item:hover{border-color:hsl(var(--primary)/.4)}
.vp-error-badge{padding:.25rem .65rem;border-radius:6px;font-size:.72rem;font-weight:700;background:hsl(var(--primary)/.1);color:hsl(var(--primary));white-space:nowrap}
.vp-error-badge.mastered{background:#dcfce7;color:#16a34a}
.vp-error-stem{flex:1;font-size:.87rem;font-weight:600;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.vp-error-next{font-size:.73rem;color:hsl(var(--muted-foreground));white-space:nowrap}
.vp-empty{text-align:center;padding:4rem 1rem;color:hsl(var(--muted-foreground))}
.vp-empty-icon{font-size:3rem;margin-bottom:.75rem}

/* ── Setup Modal ── */
.vp-setup-overlay{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:900;display:flex;align-items:center;justify-content:center;padding:1rem;backdrop-filter:blur(4px)}
.vp-setup-box{background:#1a1a2e;color:#e2e8f0;border-radius:20px;padding:2rem;width:100%;max-width:480px;max-height:90vh;overflow-y:auto;position:relative}
.vp-setup-back{position:absolute;top:1rem;left:1rem;background:none;border:none;color:#94a3b8;cursor:pointer;font-size:1.1rem;padding:.3rem}
.vp-setup-icon{text-align:center;margin-bottom:.75rem;font-size:2.5rem}
.vp-setup-title{text-align:center;font-size:1.15rem;font-weight:800;color:#f1f5f9;margin-bottom:.3rem}
.vp-setup-sub{text-align:center;font-size:.82rem;color:#94a3b8;margin-bottom:1.5rem}
.vp-setup-divider{height:1px;background:#2d3748;margin:.85rem 0}
.vp-setup-row{display:flex;align-items:center;justify-content:space-between;padding:.5rem 0;font-size:.9rem;color:#e2e8f0}
.vp-setup-toggle{position:relative;width:44px;height:24px;cursor:pointer}
.vp-setup-toggle input{opacity:0;width:0;height:0}
.vp-setup-slider{position:absolute;inset:0;background:#334155;border-radius:24px;transition:.3s}
.vp-setup-slider::before{content:'';position:absolute;width:18px;height:18px;left:3px;bottom:3px;background:#fff;border-radius:50%;transition:.3s}
.vp-setup-toggle input:checked+.vp-setup-slider{background:#3b82f6}
.vp-setup-toggle input:checked+.vp-setup-slider::before{transform:translateX(20px)}
.vp-setup-parts{margin-top:.5rem}
.vp-setup-part-chk{display:flex;align-items:center;gap:.65rem;padding:.5rem 0;color:#cbd5e1;font-size:.87rem;cursor:pointer;border-bottom:1px solid #1e293b}
.vp-setup-part-chk:last-child{border-bottom:none}
.vp-setup-part-chk input[type=checkbox]{width:16px;height:16px;accent-color:#3b82f6;cursor:pointer}
.vp-setup-select{background:#0f172a;color:#e2e8f0;border:1.5px solid #334155;border-radius:8px;padding:.4rem .75rem;font-size:.85rem;cursor:pointer}
.vp-setup-btn{width:100%;padding:.85rem;background:#3b82f6;color:#fff;border:none;border-radius:12px;font-size:1rem;font-weight:800;cursor:pointer;margin-top:1.25rem;transition:background .15s;letter-spacing:.03em}
.vp-setup-btn:hover{background:#2563eb}

/* ── Practice Overlay ── */
#vp-practice{position:fixed;inset:0;z-index:1000;background:#0d1117;color:#e2e8f0;display:flex;flex-direction:column;overflow:hidden}
.vp-prac-header{display:flex;align-items:center;gap:.75rem;padding:.65rem 1rem;border-bottom:1px solid #1e293b;flex-shrink:0;min-height:52px}
.vp-prac-close{background:none;border:none;color:#94a3b8;cursor:pointer;font-size:1rem;padding:.35rem .5rem;border-radius:7px;flex-shrink:0;transition:all .15s}
.vp-prac-close:hover{background:#1e293b;color:#e2e8f0}
.vp-prac-bar-wrap{flex:1;height:6px;background:#1e293b;border-radius:3px;overflow:hidden}
.vp-prac-bar-fill{height:100%;border-radius:3px;background:#3b82f6;transition:width .3s ease}
.vp-prac-counter{font-size:.82rem;font-weight:700;color:#94a3b8;white-space:nowrap}
.vp-prac-timer{background:#dc2626;color:#fff;padding:.3rem .7rem;border-radius:8px;font-size:.85rem;font-weight:800;display:flex;align-items:center;gap:.3rem;white-space:nowrap}
.vp-prac-flag{background:none;border:none;color:#94a3b8;cursor:pointer;font-size:1rem;padding:.35rem;border-radius:7px;transition:all .15s}
.vp-prac-flag.flagged{color:#f59e0b}
.vp-prac-flag:hover{background:#1e293b}
.vp-prac-nav{display:flex;align-items:center;justify-content:center;gap:.75rem;padding:.6rem 1rem;border-bottom:1px solid #1e293b;flex-shrink:0}
.vp-prac-nav-btn{display:flex;align-items:center;gap:.4rem;padding:.45rem 1.1rem;background:#1e293b;color:#94a3b8;border:none;border-radius:9px;font-size:.83rem;font-weight:700;cursor:pointer;transition:all .15s;font-family:inherit}
.vp-prac-nav-btn:hover:not(:disabled){background:#293548;color:#e2e8f0}
.vp-prac-nav-btn:disabled{opacity:.35;cursor:not-allowed}
.vp-prac-ans-btn{background:#3b82f6;color:#fff;border-radius:9px}
.vp-prac-ans-btn:hover{background:#2563eb!important;color:#fff!important}
.vp-prac-body{flex:1;display:grid;grid-template-columns:1fr 1fr;overflow:hidden}
@media(max-width:768px){.vp-prac-body{grid-template-columns:1fr;grid-template-rows:auto 1fr;overflow-y:auto}}
.vp-prac-left{display:flex;flex-direction:column;padding:1rem;border-right:1px solid #1e293b;overflow-y:auto;gap:.75rem}
.vp-prac-right{display:flex;flex-direction:column;padding:1rem 1.25rem;gap:.6rem;overflow-y:auto}
.vp-prac-q-num{font-size:.78rem;font-weight:700;color:#64748b;margin-bottom:.1rem}
.vp-prac-q-text{font-size:.92rem;line-height:1.6;color:#cbd5e1;background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:.85rem 1rem;min-height:60px}
.vp-prac-image{width:100%;border-radius:10px;object-fit:cover;max-height:320px}
.vp-audio-player{background:#0f172a;border:1px solid #1e293b;border-radius:12px;padding:.75rem 1rem;display:flex;align-items:center;gap:.6rem;flex-shrink:0}
.vp-audio-btn{width:36px;height:36px;border-radius:9px;background:#1e3a5f;border:none;color:#60a5fa;cursor:pointer;display:flex;align-items:center;justify-content:center;font-size:.9rem;transition:all .15s;flex-shrink:0}
.vp-audio-btn:hover{background:#1d4ed8;color:#fff}
.vp-audio-btn.playing{background:#1d4ed8;color:#fff}
.vp-audio-progress{flex:1;display:flex;align-items:center;gap:.4rem;min-width:0}
.vp-audio-slider{flex:1;-webkit-appearance:none;height:4px;background:#1e293b;border-radius:2px;outline:none;cursor:pointer}
.vp-audio-slider::-webkit-slider-thumb{-webkit-appearance:none;width:14px;height:14px;border-radius:50%;background:#3b82f6;cursor:pointer}
.vp-audio-time{font-size:.72rem;color:#64748b;white-space:nowrap}
.vp-prac-right-title{font-size:.82rem;font-weight:700;color:#94a3b8;margin-bottom:.25rem}
.vp-opt{display:flex;align-items:center;gap:.85rem;padding:.75rem 1rem;background:#0f172a;border:2px solid #1e293b;border-radius:12px;cursor:pointer;transition:all .15s;user-select:none}
.vp-opt:hover:not(.answered){border-color:#334155;background:#1a2234}
.vp-opt.selected{border-color:#3b82f6;background:#1e3a5f}
.vp-opt.correct{border-color:#16a34a;background:#052e16;cursor:default}
.vp-opt.wrong{border-color:#dc2626;background:#2c0b0b;cursor:default}
.vp-opt.revealed{border-color:#16a34a;background:#052e16;cursor:default}
.vp-opt-circle{width:34px;height:34px;border-radius:50%;border:2px solid #334155;display:flex;align-items:center;justify-content:center;font-size:.85rem;font-weight:800;color:#94a3b8;flex-shrink:0;transition:all .15s}
.vp-opt.selected .vp-opt-circle{background:#3b82f6;border-color:#3b82f6;color:#fff}
.vp-opt.correct .vp-opt-circle{background:#16a34a;border-color:#16a34a;color:#fff}
.vp-opt.wrong .vp-opt-circle{background:#dc2626;border-color:#dc2626;color:#fff}
.vp-opt.revealed .vp-opt-circle{background:#16a34a;border-color:#16a34a;color:#fff}
.vp-opt-text{font-size:.87rem;color:#cbd5e1;line-height:1.4}
.vp-opt.correct .vp-opt-text,.vp-opt.revealed .vp-opt-text{color:#86efac}
.vp-opt.wrong .vp-opt-text{color:#fca5a5}

/* ── Explanation Panel ── */
.vp-explain-panel{position:absolute;top:0;bottom:0;left:0;right:50%;background:#0ea5e9;color:#fff;padding:1rem;overflow-y:auto;z-index:10;display:flex;flex-direction:column;gap:.6rem;animation:vpSlideIn .2s ease}
@media(max-width:768px){.vp-explain-panel{right:0;top:50%;left:0}}
@keyframes vpSlideIn{from{opacity:0;transform:translateX(-12px)}to{opacity:1;transform:none}}
.vp-explain-close{position:absolute;top:.75rem;right:.75rem;background:rgba(0,0,0,.2);border:none;color:#fff;border-radius:7px;width:28px;height:28px;cursor:pointer;display:flex;align-items:center;justify-content:center;font-size:.85rem}
.vp-explain-tabs{display:flex;gap:.4rem;margin-bottom:.3rem}
.vp-explain-tab{padding:.3rem .75rem;border-radius:7px;border:none;font-size:.8rem;font-weight:700;cursor:pointer;background:rgba(255,255,255,.15);color:#fff;transition:background .15s;font-family:inherit}
.vp-explain-tab.active{background:rgba(255,255,255,.35)}
.vp-explain-section{font-size:.83rem;line-height:1.65}
.vp-explain-section b{display:block;font-size:.78rem;text-transform:uppercase;letter-spacing:.06em;opacity:.75;margin-bottom:.3rem}
.vp-explain-section p{margin:0 0 .5rem;opacity:.92}
.vp-explain-section .opt-line{padding:.2rem 0;opacity:.9}
.vp-explain-correct{font-size:.9rem;font-weight:800}

/* ── Result Screen ── */
.vp-result{position:absolute;inset:0;background:#0d1117;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:2rem;gap:1.25rem;overflow-y:auto}
.vp-result-score{font-size:4rem;font-weight:900;color:#3b82f6;line-height:1}
.vp-result-label{font-size:1rem;color:#94a3b8;font-weight:600}
.vp-result-breakdown{display:flex;gap:1.5rem;margin-top:.5rem}
.vp-result-item{text-align:center}
.vp-result-item-val{font-size:1.6rem;font-weight:800}
.vp-result-item-lbl{font-size:.75rem;color:#64748b}
.vp-result-actions{display:flex;gap:.75rem;flex-wrap:wrap;justify-content:center;margin-top:.5rem}
.vp-result-btn{padding:.7rem 1.5rem;border-radius:10px;font-size:.9rem;font-weight:700;cursor:pointer;border:none;transition:all .15s;font-family:inherit}
.vp-result-btn-primary{background:#3b82f6;color:#fff}
.vp-result-btn-primary:hover{background:#2563eb}
.vp-result-btn-outline{background:#1e293b;color:#e2e8f0;border:1.5px solid #334155}
.vp-result-btn-outline:hover{background:#293548}
.vp-result-review{width:100%;max-width:560px;display:flex;flex-direction:column;gap:.5rem;margin-top:.25rem}
.vp-result-q{background:#0f172a;border:1.5px solid #1e293b;border-radius:10px;padding:.75rem 1rem;font-size:.83rem}
.vp-result-q.correct{border-color:#166534}
.vp-result-q.wrong{border-color:#991b1b}
.vp-result-q-top{display:flex;align-items:center;gap:.5rem;margin-bottom:.3rem}
.vp-result-dot{width:8px;height:8px;border-radius:50%;flex-shrink:0}
.vp-result-dot.correct{background:#22c55e}
.vp-result-dot.wrong{background:#ef4444}

/* ── Part 3/4 sub-questions ── */
.vp-sub-questions{display:flex;flex-direction:column;gap:.5rem}
.vp-sub-q{background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:.75rem 1rem}
.vp-sub-q-text{font-size:.85rem;color:#94a3b8;margin-bottom:.6rem;font-weight:600}
.vp-sub-opts{display:flex;flex-direction:column;gap:.35rem}
.vp-sub-opt{display:flex;align-items:center;gap:.6rem;padding:.45rem .75rem;border-radius:8px;border:1.5px solid #1e293b;cursor:pointer;font-size:.82rem;color:#cbd5e1;transition:all .12s}
.vp-sub-opt:hover:not(.answered){border-color:#334155;background:#1a2234}
.vp-sub-opt.selected{border-color:#3b82f6;background:#1e3a5f}
.vp-sub-opt.correct{border-color:#16a34a;background:#052e16;color:#86efac;cursor:default}
.vp-sub-opt.wrong{border-color:#dc2626;background:#2c0b0b;color:#fca5a5;cursor:default}
.vp-sub-opt.revealed{border-color:#16a34a;background:#052e16;color:#86efac;cursor:default}
.vp-sub-lbl{width:22px;height:22px;border-radius:50%;border:1.5px solid #334155;display:flex;align-items:center;justify-content:center;font-size:.73rem;font-weight:800;flex-shrink:0;color:#94a3b8}
.vp-sub-opt.selected .vp-sub-lbl{background:#3b82f6;border-color:#3b82f6;color:#fff}
.vp-sub-opt.correct .vp-sub-lbl{background:#16a34a;border-color:#16a34a;color:#fff}
.vp-sub-opt.wrong .vp-sub-lbl{background:#dc2626;border-color:#dc2626;color:#fff}
.vp-sub-opt.revealed .vp-sub-lbl{background:#16a34a;border-color:#16a34a;color:#fff}
`;
  document.head.appendChild(s);
})();

// ── API helper ────────────────────────────────────────────────────────────────
const VP_API = (typeof BACKEND_API_URL !== 'undefined') ? BACKEND_API_URL : 'http://127.0.0.1:5000/api';
function _vpHeaders() {
  const t = localStorage.getItem('vocabflow_authToken');
  return { 'Content-Type': 'application/json', ...(t ? { Authorization: 'Bearer ' + t } : {}) };
}
async function _vpApi(path, method = 'GET', body = null) {
  const opts = { method, headers: _vpHeaders() };
  if (body) opts.body = JSON.stringify(body);
  const r = await fetch(VP_API + path, opts);
  return r;
}
function _esc(s) {
  return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

// ── Local progress storage ────────────────────────────────────────────────────
const VPProgress = {
  _key: 'vp_progress',
  _get() { try { return JSON.parse(localStorage.getItem(this._key) || '{}'); } catch { return {}; } },
  _set(d) { localStorage.setItem(this._key, JSON.stringify(d)); },
  record(part, total, correct) {
    const d = this._get();
    if (!d[part]) d[part] = { done: 0, correct: 0 };
    d[part].done += total;
    d[part].correct += correct;
    this._set(d);
  },
  get(part) {
    const d = this._get();
    return d[part] || { done: 0, correct: 0 };
  }
};

// ── State ─────────────────────────────────────────────────────────────────────
const VP = {
  mode: null,         // 'skill' | 'set'
  part: null,         // 'p1','p2','p34','p5','p6','p7'
  setCode: null,
  parts: [],          // selected parts for set mode
  timedMode: false,
  timeLimit: 120,     // minutes
  questions: [],      // current session questions
  qIdx: 0,
  answers: {},        // { qid: optionIndex }
  flagged: new Set(),
  submitted: false,
  timerInterval: null,
  timeLeft: 0,
  audio: null,
  explainVisible: false,
  explainTab: 'transcript',
};

// ── Top Navigation ────────────────────────────────────────────────────────────
function vpNav(btn, pane) {
  document.querySelectorAll('.vp-nav-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('.vp-pane').forEach(p => p.style.display = 'none');
  const el = document.getElementById('vp-pane-' + pane);
  if (el) el.style.display = '';
  if (pane === 'sets') _vpLoadSets();
  if (pane === 'errorbook') _vpLoadErrorBook();
}

function vpSkillTab(btn, skill) {
  document.querySelectorAll('.vp-skill-tab').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('#vp-skill-nghe, #vp-skill-doc').forEach(el => el.style.display = 'none');
  const el = document.getElementById('vp-skill-' + skill);
  if (el) el.style.display = '';
}

// ── Skill Mode: Part Cards ────────────────────────────────────────────────────
const VP_PARTS = {
  nghe: [
    { key: 'p1', name: 'Part 1: Mô tả hình',        icon: '🖼️', color: '#3b82f6', desc: '6 câu — Chọn mô tả đúng về ảnh' },
    { key: 'p2', name: 'Part 2: Hỏi & Đáp',          icon: '🗣️', color: '#8b5cf6', desc: '25 câu — Chọn câu trả lời phù hợp' },
    { key: 'p3', name: 'Part 3: Hội thoại ngắn',      icon: '💬', color: '#10b981', desc: '39 câu — Nghe hội thoại, trả lời câu hỏi' },
    { key: 'p4', name: 'Part 4: Bài nói chuyện ngắn', icon: '🎙️', color: '#f59e0b', desc: '30 câu — Nghe bài nói, trả lời câu hỏi' },
  ],
  doc: [
    { key: 'p5', name: 'Part 5: Hoàn thành câu',      icon: '✏️', color: '#ef4444', desc: '30 câu — Điền từ vào chỗ trống' },
    { key: 'p6', name: 'Part 6: Hoàn thành đoạn văn', icon: '📄', color: '#0ea5e9', desc: '16 câu — Điền vào đoạn văn' },
    { key: 'p7', name: 'Part 7: Đọc hiểu đoạn văn',   icon: '📖', color: '#a855f7', desc: '54 câu — Đọc và trả lời câu hỏi' },
  ]
};

function _vpRenderSkillParts() {
  ['nghe', 'doc'].forEach(skill => {
    const el = document.getElementById('vp-skill-' + skill);
    if (!el) return;
    el.innerHTML = VP_PARTS[skill].map(p => {
      const prog = VPProgress.get(p.key);
      const pct  = prog.done ? Math.min(100, Math.round(prog.correct / prog.done * 100)) : 0;
      return `
<div class="vp-part-card" onclick="vpStartSkill('${p.key}')">
  <div class="vp-part-icon" style="background:${p.color}22">${p.icon}</div>
  <div class="vp-part-body">
    <div class="vp-part-name">${_esc(p.name)}</div>
    <div class="vp-part-sub">${_esc(p.desc)}</div>
    <div class="vp-part-progress-bar">
      <div class="vp-part-progress-fill" style="width:${prog.done ? Math.min(100, prog.done / 10 * 100) : 0}%;background:${p.color}"></div>
    </div>
    <div class="vp-part-stats">
      <span>Đã làm: <b>${prog.done}</b> câu</span>
    </div>
  </div>
  <div class="vp-part-acc" style="color:${p.color}">${prog.done ? pct + '%' : '—'}</div>
</div>`;
    }).join('');
  });
}

// ── Sets Grid ─────────────────────────────────────────────────────────────────
async function _vpLoadSets() {
  const el = document.getElementById('vp-sets-content');
  if (!el) return;
  if (el.dataset.loaded) return;
  el.innerHTML = '<div class="vp-spinner"><i class="fa fa-spinner fa-spin"></i> Đang tải bộ đề...</div>';
  try {
    const r = await _vpApi('/toeic/sets');
    const d = await r.json();
    const sets = d.sets || [];
    if (!sets.length) {
      el.innerHTML = '<div class="vp-empty"><div class="vp-empty-icon">📚</div>Chưa có bộ đề nào</div>';
      return;
    }
    // Group by source then year
    const groups = {};
    sets.forEach(s => {
      const key = (s.source || 'Khác') + ' ' + (s.year || '');
      if (!groups[key]) groups[key] = [];
      groups[key].push(s);
    });
    el.innerHTML = Object.entries(groups).map(([title, items]) => `
<div class="vp-sets-section">
  <div class="vp-sets-section-title">
    <i class="fa fa-book" style="color:hsl(var(--primary))"></i>
    ${_esc(title)} <span style="font-size:.78rem;color:hsl(var(--muted-foreground));font-weight:600">| ${items.length}</span>
  </div>
  <div class="vp-sets-grid">
    ${items.map(s => `
    <div class="vp-set-card" onclick="vpOpenSetSetup('${_esc(s.code)}','${_esc(String(s.name).replace(/\\/g,'\\\\').replace(/'/g,"\\'"))}',${s.count_part5||0},${s.count_part6||0},${s.count_part7||0},${s.count_listening||0})">
      <div class="vp-set-icon">📝</div>
      <div class="vp-set-name">${_esc(s.name)}</div>
      <div class="vp-set-meta">${[s.count_part5 && 'RC', s.count_listening && 'LC'].filter(Boolean).join(' · ') || 'Chưa có câu hỏi'}</div>
    </div>`).join('')}
  </div>
</div>`).join('');
    el.dataset.loaded = '1';
  } catch (e) {
    el.innerHTML = '<div class="vp-empty" style="color:#ef4444"><i class="fa fa-exclamation-circle"></i> Lỗi tải bộ đề</div>';
  }
}

// ── Setup Screen ──────────────────────────────────────────────────────────────
function vpStartSkill(partKey) {
  const info = [...VP_PARTS.nghe, ...VP_PARTS.doc].find(p => p.key === partKey);
  _vpShowSetup({
    title: info?.name || partKey,
    sub:   info?.desc || '',
    icon:  info?.icon || '📝',
    type:  'skill',
    partKey,
  });
}

function vpOpenSetSetup(code, name, cp5, cp6, cp7, cListen) {
  const total = cp5 + cp6 + cp7 + cListen;
  _vpShowSetup({
    title:   name,
    sub:     `${total} câu · 120 phút`,
    icon:    '📝',
    type:    'set',
    code,
    hasParts: { p5: cp5 > 0, p6: cp6 > 0, p7: cp7 > 0, listen: cListen > 0 },
  });
}

function _vpShowSetup(cfg) {
  const existing = document.getElementById('vp-setup-overlay');
  if (existing) existing.remove();

  const isSet = cfg.type === 'set';
  const partCheckboxes = isSet ? `
<div class="vp-setup-divider"></div>
<div class="vp-setup-row" style="cursor:pointer" onclick="document.getElementById('chk-full').click()">
  <span>Làm Full Test</span>
  <input type="checkbox" id="chk-full" checked style="width:16px;height:16px;accent-color:#3b82f6" onclick="event.stopPropagation();_vpToggleFullTest()">
</div>
<div id="setup-parts" style="display:none" class="vp-setup-parts">
  <div style="font-size:.78rem;color:#64748b;margin-bottom:.25rem">Hoặc làm từng phần:</div>
  ${cfg.hasParts?.listen ? '<label class="vp-setup-part-chk"><input type="checkbox" class="part-chk" value="listen">Part 1-4: Listening</label>' : ''}
  ${cfg.hasParts?.p5    ? '<label class="vp-setup-part-chk"><input type="checkbox" class="part-chk" value="p5">Part 5: Hoàn thành câu</label>' : ''}
  ${cfg.hasParts?.p6    ? '<label class="vp-setup-part-chk"><input type="checkbox" class="part-chk" value="p6">Part 6: Hoàn thành đoạn văn</label>' : ''}
  ${cfg.hasParts?.p7    ? '<label class="vp-setup-part-chk"><input type="checkbox" class="part-chk" value="p7">Part 7: Đọc hiểu đoạn văn</label>' : ''}
</div>
<div class="vp-setup-divider"></div>
<div class="vp-setup-row">
  <span>Thời gian làm bài</span>
  <select class="vp-setup-select" id="setup-time">
    <option value="30">30 phút</option>
    <option value="60">60 phút</option>
    <option value="90">90 phút</option>
    <option value="120" selected>120 phút</option>
  </select>
</div>
<div class="vp-setup-row">
  <span>Bật chế độ thi thật</span>
  <label class="vp-setup-toggle"><input type="checkbox" id="setup-exam"><span class="vp-setup-slider"></span></label>
</div>` : `
<div class="vp-setup-divider"></div>
<div class="vp-setup-row">
  <span>Số câu</span>
  <select class="vp-setup-select" id="setup-count">
    ${cfg.partKey?.startsWith('p') ? '<option value="10">10</option><option value="20" selected>20</option><option value="30">30</option>' : '<option value="6">6</option><option value="10" selected>10</option><option value="20">20</option>'}
  </select>
</div>
<div class="vp-setup-row">
  <span>Xem đáp án sau mỗi câu</span>
  <label class="vp-setup-toggle"><input type="checkbox" id="setup-feedback" checked><span class="vp-setup-slider"></span></label>
</div>`;

  const ov = document.createElement('div');
  ov.className = 'vp-setup-overlay';
  ov.id = 'vp-setup-overlay';
  ov.innerHTML = `
<div class="vp-setup-box">
  <button class="vp-setup-back" onclick="document.getElementById('vp-setup-overlay').remove()"><i class="fa fa-arrow-left"></i></button>
  <div class="vp-setup-icon">${cfg.icon}</div>
  <div class="vp-setup-title">${_esc(cfg.title)}</div>
  <div class="vp-setup-sub">${_esc(cfg.sub)}</div>
  ${partCheckboxes}
  <button class="vp-setup-btn">BẮT ĐẦU</button>
</div>`;
  document.body.appendChild(ov);
  ov.querySelector('.vp-setup-btn').addEventListener('click', () => _vpLaunch(cfg));
  ov.addEventListener('click', e => { if (e.target === ov) ov.remove(); });
}

function _vpToggleFullTest() {
  const full = document.getElementById('chk-full')?.checked;
  const parts = document.getElementById('setup-parts');
  if (parts) parts.style.display = full ? 'none' : '';
}

// ── Launch Session ────────────────────────────────────────────────────────────
async function _vpLaunch(cfg) {
  // Read values BEFORE removing modal
  const count     = parseInt(document.getElementById('setup-count')?.value || '10');
  const timedMode = document.getElementById('setup-exam')?.checked || false;
  const timeMin   = parseInt(document.getElementById('setup-time')?.value || '120');
  const feedback  = document.getElementById('setup-feedback')?.checked ?? true;
  const fullTest  = document.getElementById('chk-full')?.checked ?? true;
  const selParts  = Array.from(document.querySelectorAll('.part-chk:checked')).map(c => c.value);

  document.getElementById('vp-setup-overlay')?.remove();

  VP.mode = cfg.type;
  VP.part = cfg.partKey || null;
  VP.setCode = cfg.code || null;
  VP.submitted = false;
  VP.answers = {};
  VP.flagged = new Set();
  VP.qIdx = 0;
  VP.questions = [];
  VP.explainVisible = false;
  VP.timedMode = timedMode;
  VP.timeLeft  = timeMin * 60;
  VP.feedback  = !timedMode && feedback;

  if (cfg.type === 'set') {
    VP.parts = fullTest
      ? Object.entries(cfg.hasParts || {}).filter(([,v]) => v).map(([k]) => k)
      : selParts;
    if (!VP.parts.length) {
      if (typeof toast === 'function') toast('Vui lòng chọn ít nhất một phần để luyện tập', 'error');
      else alert('Vui lòng chọn ít nhất một phần để luyện tập');
      return;
    }
  }

  _vpShowPractice();
  await _vpFetchQuestions(cfg, count);
  _vpRenderQuestion();
  if (VP.timedMode) _vpStartTimer();
}

async function _vpFetchQuestions(cfg, count) {
  const overlay = document.getElementById('vp-practice');
  const loadEl = overlay?.querySelector('#vp-prac-loading');
  if (loadEl) loadEl.style.display = '';

  try {
    if (cfg.type === 'skill') {
      const key = cfg.partKey;
      const sc  = VP.setCode ? '&set=' + VP.setCode : '';
      if (key === 'p1') {
        const r = await _vpApi(`/toeic/listening/part1?count=${count}${sc}`);
        const d = await r.json();
        VP.questions = (d.questions || []).map(q => ({ ...q, _type: 'listen12', _part: 1 }));
      } else if (key === 'p2') {
        const r = await _vpApi(`/toeic/listening/part2?count=${count}${sc}`);
        const d = await r.json();
        VP.questions = (d.questions || []).map(q => ({ ...q, _type: 'listen12', _part: 2 }));
      } else if (key === 'p3' || key === 'p4') {
        const part = key === 'p3' ? 3 : 4;
        const r = await _vpApi(`/toeic/listening/part34?count=${Math.ceil(count/3)}&part=${part}${sc}`);
        const d = await r.json();
        VP.questions = (d.sets || []).map(s => ({ ...s, _type: 'listen34', _part: part }));
      } else if (key === 'p5') {
        const r = await _vpApi(`/toeic/part5?count=${count}${sc}`);
        const d = await r.json();
        VP.questions = (d.questions || []).map(q => ({ ...q, _type: 'reading5' }));
      } else if (key === 'p6' || key === 'p7') {
        const part = key === 'p6' ? 6 : 7;
        const r = await _vpApi(`/toeic/part${part}?count=${Math.ceil(count/4)}${sc}`);
        const d = await r.json();
        VP.questions = (d.passages || []).map(p => ({ ...p, _type: 'passage', _part: part }));
      }
    } else {
      // Set mode: load each selected part
      const sc = VP.setCode ? '&set=' + VP.setCode : '';
      let all = [];
      for (const p of (VP.parts || [])) {
        if (p === 'listen') {
          for (const part of [1,2]) {
            const r = await _vpApi(`/toeic/listening/part${part}?count=6${sc}`);
            const d = await r.json();
            all.push(...(d.questions || []).map(q => ({ ...q, _type: 'listen12', _part: part })));
          }
          const r34 = await _vpApi(`/toeic/listening/part34?count=6${sc}`);
          const d34 = await r34.json();
          all.push(...(d34.sets || []).map(s => ({ ...s, _type: 'listen34', _part: s.part || 3 })));
        } else if (p === 'p5') {
          const r = await _vpApi(`/toeic/part5?count=30${sc}`);
          const d = await r.json();
          all.push(...(d.questions || []).map(q => ({ ...q, _type: 'reading5' })));
        } else if (p === 'p6' || p === 'p7') {
          const part = p === 'p6' ? 6 : 7;
          const r = await _vpApi(`/toeic/part${part}?count=4${sc}`);
          const d = await r.json();
          all.push(...(d.passages || []).map(x => ({ ...x, _type: 'passage', _part: part })));
        }
      }
      VP.questions = all;
    }
  } catch (e) {
    console.error('fetch questions', e);
  }
  if (loadEl) loadEl.style.display = 'none';
  _vpUpdateHeader();
}

// ── Practice Overlay ──────────────────────────────────────────────────────────
function _vpShowPractice() {
  let ov = document.getElementById('vp-practice');
  if (!ov) {
    ov = document.createElement('div');
    ov.id = 'vp-practice';
    ov.innerHTML = `
<div class="vp-prac-header">
  <button class="vp-prac-close" onclick="vpClosePractice()" title="Thoát"><i class="fa fa-times"></i></button>
  <div class="vp-prac-bar-wrap"><div class="vp-prac-bar-fill" id="vp-bar" style="width:0%"></div></div>
  <div class="vp-prac-counter" id="vp-counter">1/—</div>
  <div class="vp-prac-timer" id="vp-timer" style="display:none"><i class="fa fa-clock"></i> <span id="vp-timer-txt">—</span></div>
  <button class="vp-prac-flag" id="vp-flag-btn" onclick="vpToggleFlag()" title="Đánh dấu"><i class="fa fa-flag"></i></button>
</div>
<div class="vp-prac-nav">
  <button class="vp-prac-nav-btn" id="vp-prev-btn" onclick="vpPracNav(-1)"><i class="fa fa-arrow-left"></i> Câu trước</button>
  <button class="vp-prac-nav-btn vp-prac-ans-btn" onclick="vpShowExplain()"><i class="fa fa-lightbulb"></i> Đáp án</button>
  <button class="vp-prac-nav-btn" id="vp-next-btn" onclick="vpPracNav(1)">Câu sau <i class="fa fa-arrow-right"></i></button>
</div>
<div class="vp-prac-body" id="vp-prac-body" style="position:relative">
  <div class="vp-prac-left" id="vp-prac-left">
    <div id="vp-prac-loading" style="text-align:center;padding:2rem;color:#64748b;display:none"><i class="fa fa-spinner fa-spin"></i> Đang tải câu hỏi...</div>
  </div>
  <div class="vp-prac-right" id="vp-prac-right">
    <div class="vp-prac-right-title">Chọn đáp án</div>
    <div id="vp-opts"></div>
  </div>
</div>`;
    document.body.appendChild(ov);
  }
  ov.style.display = 'flex';
  document.body.style.overflow = 'hidden';
}

function vpClosePractice() {
  if (VP.questions.length > 0 && !VP.submitted) {
    if (!confirm('Thoát bài luyện? Tiến độ sẽ không được lưu.')) return;
  }
  _vpCleanup();
}

function _vpCleanup() {
  clearInterval(VP.timerInterval);
  const ov = document.getElementById('vp-practice');
  if (ov) ov.remove();
  if (VP.audio) { VP.audio.pause(); VP.audio = null; }
  document.body.style.overflow = '';
  VP.questions = [];
}

// ── Timer ─────────────────────────────────────────────────────────────────────
function _vpStartTimer() {
  const el = document.getElementById('vp-timer');
  const txt = document.getElementById('vp-timer-txt');
  if (el) el.style.display = 'flex';
  _vpUpdateTimer();
  VP.timerInterval = setInterval(() => {
    VP.timeLeft--;
    _vpUpdateTimer();
    if (VP.timeLeft <= 0) { clearInterval(VP.timerInterval); vpSubmitAll(); }
  }, 1000);
}

function _vpUpdateTimer() {
  const txt = document.getElementById('vp-timer-txt');
  if (!txt) return;
  const h = Math.floor(VP.timeLeft / 3600);
  const m = Math.floor((VP.timeLeft % 3600) / 60);
  const s = VP.timeLeft % 60;
  txt.textContent = (h ? h + ':' : '') + String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
  const timerEl = document.getElementById('vp-timer');
  if (timerEl) timerEl.style.background = VP.timeLeft < 300 ? '#b91c1c' : '#dc2626';
}

// ── Header Update ─────────────────────────────────────────────────────────────
function _vpUpdateHeader() {
  const total = VP.questions.length;
  const idx   = VP.qIdx + 1;
  const bar   = document.getElementById('vp-bar');
  const ctr   = document.getElementById('vp-counter');
  const prev  = document.getElementById('vp-prev-btn');
  const next  = document.getElementById('vp-next-btn');
  const flag  = document.getElementById('vp-flag-btn');
  if (bar) bar.style.width = (total ? (idx / total * 100) : 0) + '%';
  if (ctr) ctr.textContent = idx + '/' + total;
  if (prev) prev.disabled = VP.qIdx === 0;
  if (next) next.textContent = VP.qIdx === total - 1 ? 'Nộp bài' : 'Câu sau ';
  if (next && VP.qIdx === total - 1) next.innerHTML = 'Nộp bài <i class="fa fa-check"></i>';
  else if (next) next.innerHTML = 'Câu sau <i class="fa fa-arrow-right"></i>';
  const qid = _vpQid();
  if (flag) flag.classList.toggle('flagged', VP.flagged.has(qid));
}

function _vpQid() {
  const q = VP.questions[VP.qIdx];
  if (!q) return '';
  return q.id || q._id || String(VP.qIdx);
}

// ── Navigation ────────────────────────────────────────────────────────────────
function vpPracNav(dir) {
  _vpHideExplain();
  if (dir === 1 && VP.qIdx >= VP.questions.length - 1) { vpSubmitAll(); return; }
  VP.qIdx = Math.max(0, Math.min(VP.questions.length - 1, VP.qIdx + dir));
  _vpRenderQuestion();
  _vpUpdateHeader();
  // Auto-play audio
  setTimeout(() => { const btn = document.getElementById('vp-play-btn'); if (btn) btn.click(); }, 300);
}

function vpToggleFlag() {
  const qid = _vpQid();
  if (VP.flagged.has(qid)) VP.flagged.delete(qid);
  else VP.flagged.add(qid);
  _vpUpdateHeader();
}

// ── Render Question ───────────────────────────────────────────────────────────
function _vpRenderQuestion() {
  const q = VP.questions[VP.qIdx];
  if (!q) return;
  const left  = document.getElementById('vp-prac-left');
  const right = document.getElementById('vp-prac-right');
  if (!left || !right) return;

  if (VP.audio) { VP.audio.pause(); VP.audio = null; }
  _vpHideExplain();

  if (q._type === 'listen12') _vpRenderListen12(q, left, right);
  else if (q._type === 'listen34') _vpRenderListen34(q, left, right);
  else if (q._type === 'reading5') _vpRenderReading5(q, left, right);
  else if (q._type === 'passage') _vpRenderPassage(q, left, right);

  _vpUpdateHeader();
}

function _vpRenderListen12(q, left, right) {
  const answered = VP.answers.hasOwnProperty(q.id);
  const opts = q.options || [];
  const labels = ['A','B','C','D'];
  const isP1 = q._part === 1;

  left.innerHTML = `
<div class="vp-prac-q-num">Câu ${VP.qIdx + 1} — Part ${q._part}</div>
${q.audio_url ? `
<div class="vp-audio-player">
  <button class="vp-audio-btn" id="vp-play-btn" onclick="vpAudioPlay('${_esc(q.audio_url)}',this)"><i class="fa fa-play"></i></button>
  <button class="vp-audio-btn" onclick="vpAudioRewind()"><i class="fa fa-rotate-left"></i></button>
  <button class="vp-audio-btn" onclick="vpAudioReplay()"><i class="fa fa-rotate-right"></i></button>
  <div class="vp-audio-progress">
    <input type="range" class="vp-audio-slider" id="vp-audio-slider" value="0" min="0" max="100" step="0.1" oninput="vpAudioSeek(this.value)">
  </div>
  <span class="vp-audio-time"><span id="vp-audio-cur">0:00</span> / <span id="vp-audio-dur">0:00</span></span>
</div>` : '<div class="vp-prac-q-text" style="color:#64748b">Không có audio</div>'}
${isP1 && q.image_url ? `<img class="vp-prac-image" src="${_esc(q.image_url)}" alt="Part 1">` : `<div class="vp-prac-q-text">Listen and choose the correct answer</div>`}`;

  // Only Part 1 has 4 options, Part 2 has 3
  const visibleOpts = isP1 ? opts : opts.slice(0, 3);
  right.innerHTML = `
<div class="vp-prac-right-title">Chọn đáp án</div>
<div id="vp-opts">${visibleOpts.map((o, i) => {
    const sel = VP.answers[q.id] === i;
    const cls = answered
      ? (i === q.correct_index ? 'correct' : (sel ? 'wrong' : ''))
      : (sel ? 'selected' : '');
    const ansClass = answered ? 'answered' : '';
    return `<div class="vp-opt ${cls} ${ansClass}" onclick="vpSelectOpt('${_esc(q.id)}',${i},${q.correct_index})">
  <div class="vp-opt-circle">${labels[i]}</div>
  <div class="vp-opt-text">${_esc(o)}</div>
</div>`;
  }).join('')}</div>`;
}

function _vpRenderListen34(q, left, right) {
  const subQs = q.questions || [];
  const answered = subQs.every(sq => VP.answers.hasOwnProperty(_vpSubQid(q.id, sq.id)));

  left.innerHTML = `
<div class="vp-prac-q-num">Part ${q._part} — Câu ${VP.qIdx + 1}</div>
${q.audio_url ? `
<div class="vp-audio-player">
  <button class="vp-audio-btn" id="vp-play-btn" onclick="vpAudioPlay('${_esc(q.audio_url)}',this)"><i class="fa fa-play"></i></button>
  <button class="vp-audio-btn" onclick="vpAudioRewind()"><i class="fa fa-rotate-left"></i></button>
  <button class="vp-audio-btn" onclick="vpAudioReplay()"><i class="fa fa-rotate-right"></i></button>
  <div class="vp-audio-progress">
    <input type="range" class="vp-audio-slider" id="vp-audio-slider" value="0" min="0" max="100" step="0.1" oninput="vpAudioSeek(this.value)">
  </div>
  <span class="vp-audio-time"><span id="vp-audio-cur">0:00</span> / <span id="vp-audio-dur">0:00</span></span>
</div>` : ''}
<div class="vp-prac-q-text" style="font-size:.8rem;color:#64748b">Listen and answer the questions below</div>`;

  const labels = ['A','B','C','D'];
  right.innerHTML = `
<div class="vp-prac-right-title">Câu hỏi (${subQs.length})</div>
<div class="vp-sub-questions">${subQs.map((sq, si) => {
    const sqid = _vpSubQid(q.id, sq.id);
    const userAns = VP.answers[sqid];
    const isAns = userAns !== undefined;
    const opts = sq.options || [];
    return `<div class="vp-sub-q">
  <div class="vp-sub-q-text">${si+1}. ${_esc(sq.stem || '')}</div>
  <div class="vp-sub-opts">${opts.map((o, oi) => {
    const sel = userAns === oi;
    const cls = isAns ? (oi === sq.correct_index ? 'correct' : (sel ? 'wrong' : '')) : (sel ? 'selected' : '');
    const ansClass = isAns ? 'answered' : '';
    return `<div class="vp-sub-opt ${cls} ${ansClass}" data-ref="${_esc(q.id)}" data-sub="${_esc(String(sq.id))}" data-oi="${oi}" onclick="vpSelectSubOpt('${_esc(q.id)}','${_esc(String(sq.id))}',${oi},${sq.correct_index})">
  <div class="vp-sub-lbl">${labels[oi]}</div>
  <span>${_esc(o)}</span>
</div>`;
  }).join('')}</div></div>`;
  }).join('')}</div>`;
}

function _vpSubQid(refId, subId) { return refId + '::' + subId; }

function _vpRenderReading5(q, left, right) {
  const answered = VP.answers.hasOwnProperty(q.id);
  const opts = q.options || [];
  const labels = ['A','B','C','D'];

  left.innerHTML = `
<div class="vp-prac-q-num">Câu ${VP.qIdx + 1} — Part 5</div>
<div class="vp-prac-q-text" style="font-size:.97rem;font-weight:600;color:#e2e8f0">${_esc(q.stem || '')}</div>
${q.grammar_point ? `<div style="font-size:.74rem;color:#64748b;margin-top:.25rem">📌 ${_esc(q.grammar_point)}</div>` : ''}`;

  right.innerHTML = `
<div class="vp-prac-right-title">Chọn đáp án</div>
<div id="vp-opts">${opts.map((o, i) => {
    const sel = VP.answers[q.id] === i;
    const cls = answered ? (i === q.correct_index ? 'correct' : (sel ? 'wrong' : '')) : (sel ? 'selected' : '');
    const ansClass = answered ? 'answered' : '';
    return `<div class="vp-opt ${cls} ${ansClass}" onclick="vpSelectOpt('${_esc(q.id)}',${i},${q.correct_index})">
  <div class="vp-opt-circle">${labels[i]}</div>
  <div class="vp-opt-text">${_esc(o)}</div>
</div>`;
  }).join('')}</div>`;
}

function _vpRenderPassage(q, left, right) {
  const texts = q.texts || q.passage_texts || (q.text ? [q.text] : []);
  const subQs = q.questions || [];
  const labels = ['A','B','C','D'];

  left.innerHTML = `
<div class="vp-prac-q-num">Part ${q._part} — Câu ${VP.qIdx + 1}</div>
<div style="display:flex;flex-direction:column;gap:.5rem">
  ${texts.map(t => `<div class="vp-prac-q-text" style="font-size:.85rem;line-height:1.7">${_esc(t).replace(/\n/g,'<br>')}</div>`).join('')}
</div>`;

  right.innerHTML = `
<div class="vp-prac-right-title" style="margin-bottom:.5rem">Câu hỏi (${subQs.length})</div>
<div class="vp-sub-questions">${subQs.map((sq, si) => {
    const sqid = _vpSubQid(q.id, sq.id || String(si));
    const userAns = VP.answers[sqid];
    const isAns = userAns !== undefined;
    const opts = sq.options || [];
    return `<div class="vp-sub-q">
  <div class="vp-sub-q-text">${si+1}. ${_esc(sq.stem || '')}</div>
  <div class="vp-sub-opts">${opts.map((o, oi) => {
    const sel = userAns === oi;
    const cls = isAns ? (oi === sq.correct_index ? 'correct' : (sel ? 'wrong' : '')) : (sel ? 'selected' : '');
    const ansClass = isAns ? 'answered' : '';
    return `<div class="vp-sub-opt ${cls} ${ansClass}" data-ref="${_esc(q.id)}" data-sub="${_esc(String(sq.id || si))}" data-oi="${oi}" onclick="vpSelectSubOpt('${_esc(q.id)}','${_esc(String(sq.id || si))}',${oi},${sq.correct_index})">
  <div class="vp-sub-lbl">${labels[oi]}</div>
  <span>${_esc(o)}</span>
</div>`;
  }).join('')}</div></div>`;
  }).join('')}</div>`;
}

// ── Option Selection ──────────────────────────────────────────────────────────
function vpSelectOpt(qid, optIdx, correctIdx) {
  if (VP.answers.hasOwnProperty(qid)) return; // already answered
  VP.answers[qid] = optIdx;
  // Re-render options with colors
  document.querySelectorAll('#vp-opts .vp-opt').forEach((el, i) => {
    el.classList.add('answered');
    if (i === correctIdx) el.classList.add('correct');
    else if (i === optIdx) el.classList.add('wrong');
    el.classList.remove('selected');
  });
  if (VP.feedback) setTimeout(() => vpShowExplain(), 400);
}

function vpSelectSubOpt(refId, subId, optIdx, correctIdx) {
  const sqid = _vpSubQid(refId, subId);
  if (VP.answers.hasOwnProperty(sqid)) return;
  VP.answers[sqid] = optIdx;
  // Find opts by data attributes (reliable, no fragile onclick selector)
  const subOpts = document.querySelectorAll(`.vp-sub-opt[data-ref="${CSS.escape(refId)}"][data-sub="${CSS.escape(String(subId))}"]`);
  subOpts.forEach(el => {
    const oi = parseInt(el.dataset.oi, 10);
    el.classList.add('answered');
    el.classList.remove('selected');
    if (oi === correctIdx) el.classList.add('correct');
    else if (oi === optIdx) el.classList.add('wrong');
  });
}

// ── Explanation Panel ─────────────────────────────────────────────────────────
function vpShowExplain() {
  const q = VP.questions[VP.qIdx];
  if (!q) return;
  _vpHideExplain();

  const panel = document.createElement('div');
  panel.className = 'vp-explain-panel';
  panel.id = 'vp-explain';

  const transcript = q.transcript || q.stem || '';
  const opts       = q.options || (q._type === 'listen34' || q._type === 'passage' ? [] : []);
  const labels     = ['A','B','C','D'];
  const correct    = q.correct_index;
  const explanation= q.explanation || '';

  // For listen34/passage show first sub-question info
  let qHtml = '', transHtml = '';
  if (q._type === 'listen34' || q._type === 'passage') {
    const sqs = q.questions || [];
    qHtml = sqs.map((sq, si) => {
      const sqOpts = sq.options || [];
      return `<div style="margin-bottom:.75rem">
<b>${si+1}. ${_esc(sq.stem || '')}</b>
${sqOpts.map((o, i) => `<div class="opt-line" style="${i===sq.correct_index?'font-weight:800':''}">
  (${labels[i]}) ${_esc(o)} ${i===sq.correct_index?'✓':''}
</div>`).join('')}
${sq.explanation ? `<div style="margin-top:.25rem;font-size:.8rem;opacity:.85">${_esc(sq.explanation)}</div>` : ''}
</div>`;
    }).join('');
    transHtml = transcript ? `<div class="vp-explain-section"><b>Transcript</b><p>${_esc(transcript).replace(/\n/g,'<br>')}</p></div>` : '';
  } else {
    qHtml = `
<div style="margin-bottom:.5rem;font-weight:700">${_esc(q.stem || 'Listen and choose the correct answer')}</div>
${opts.map((o, i) => `<div class="opt-line" style="${i===correct?'font-weight:800':''}">
  (${labels[i]}) ${_esc(o)} ${i===correct?'✓':''}
</div>`).join('')}
<div class="vp-explain-correct" style="margin-top:.5rem">Đáp án đúng: (${labels[correct] || '?'})</div>
${explanation ? `<div style="margin-top:.5rem;font-size:.82rem;opacity:.9">${_esc(explanation).replace(/\n/g,'<br>')}</div>` : ''}`;
    transHtml = transcript ? `<div class="vp-explain-section"><b>Transcript</b><p>${_esc(transcript)}</p></div>` : '';
  }

  panel.innerHTML = `
<button class="vp-explain-close" onclick="_vpHideExplain()"><i class="fa fa-times"></i></button>
<div class="vp-explain-tabs">
  <button class="vp-explain-tab active" data-tab="q" onclick="vpExplainTab(this,'q')">Q ${VP.qIdx+1}</button>
  ${transHtml ? '<button class="vp-explain-tab" data-tab="t" onclick="vpExplainTab(this,\'t\')">Transcript</button>' : ''}
</div>
<div id="vp-ex-q" class="vp-explain-section">${qHtml}</div>
<div id="vp-ex-t" class="vp-explain-section" style="display:none">${transHtml}</div>`;

  document.getElementById('vp-prac-body')?.appendChild(panel);
  VP.explainVisible = true;
}

function vpExplainTab(btn, tab) {
  document.querySelectorAll('.vp-explain-tab').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.getElementById('vp-ex-q').style.display = tab === 'q' ? '' : 'none';
  const te = document.getElementById('vp-ex-t');
  if (te) te.style.display = tab === 't' ? '' : 'none';
}

function _vpHideExplain() {
  document.getElementById('vp-explain')?.remove();
  VP.explainVisible = false;
}

// ── Audio Player ──────────────────────────────────────────────────────────────
function vpAudioPlay(url, btn) {
  if (VP.audio && VP.audio._vpUrl === url) {
    if (VP.audio.paused) { VP.audio.play(); btn.innerHTML = '<i class="fa fa-pause"></i>'; btn.classList.add('playing'); }
    else { VP.audio.pause(); btn.innerHTML = '<i class="fa fa-play"></i>'; btn.classList.remove('playing'); }
    return;
  }
  if (VP.audio) { VP.audio.pause(); }
  const audio = new Audio(url);
  audio._vpUrl = url;
  VP.audio = audio;
  audio.addEventListener('timeupdate', () => {
    const slider = document.getElementById('vp-audio-slider');
    const cur    = document.getElementById('vp-audio-cur');
    if (slider && audio.duration) slider.value = audio.currentTime / audio.duration * 100;
    if (cur) cur.textContent = _vpFmtTime(audio.currentTime);
  });
  audio.addEventListener('loadedmetadata', () => {
    const dur = document.getElementById('vp-audio-dur');
    if (dur) dur.textContent = _vpFmtTime(audio.duration);
  });
  audio.addEventListener('ended', () => {
    if (btn) { btn.innerHTML = '<i class="fa fa-play"></i>'; btn.classList.remove('playing'); }
  });
  audio.play().then(() => {
    if (btn) { btn.innerHTML = '<i class="fa fa-pause"></i>'; btn.classList.add('playing'); }
  }).catch(() => {});
}

function vpAudioRewind()  { if (VP.audio) VP.audio.currentTime = Math.max(0, VP.audio.currentTime - 5); }
function vpAudioReplay()  { if (VP.audio) { VP.audio.currentTime = 0; VP.audio.play(); } }
function vpAudioSeek(v)   { if (VP.audio && VP.audio.duration) VP.audio.currentTime = v / 100 * VP.audio.duration; }
function _vpFmtTime(s)    { const m = Math.floor(s/60); return m + ':' + String(Math.floor(s%60)).padStart(2,'0'); }

// ── Submit ────────────────────────────────────────────────────────────────────
async function vpSubmitAll() {
  if (VP.submitted) return;
  if (!confirm('Nộp bài và xem kết quả?')) return;
  VP.submitted = true;
  clearInterval(VP.timerInterval);
  if (VP.audio) VP.audio.pause();

  // Calculate score
  let total = 0, correct = 0;
  const resultItems = [];

  VP.questions.forEach(q => {
    if (q._type === 'listen12' || q._type === 'reading5') {
      total++;
      const ans = VP.answers[q.id];
      const isCorrect = ans === q.correct_index;
      if (isCorrect) correct++;
      resultItems.push({ stem: q.stem || 'Câu nghe', correct: isCorrect, type: q._type });
    } else if (q._type === 'listen34' || q._type === 'passage') {
      (q.questions || []).forEach((sq, si) => {
        total++;
        const sqid = _vpSubQid(q.id, sq.id || String(si));
        const ans = VP.answers[sqid];
        const isCorrect = ans === sq.correct_index;
        if (isCorrect) correct++;
        resultItems.push({ stem: sq.stem || '', correct: isCorrect, type: q._type });
      });
    }
  });

  // Save progress
  VPProgress.record(VP.part || 'mixed', total, correct);
  _vpRenderSkillParts();

  // Submit to backend (best effort)
  _vpSubmitToBackend().catch(() => {});

  _vpShowResult(correct, total, resultItems);
}

async function _vpSubmitToBackend() {
  // Group by type and submit attempts
  for (const q of VP.questions) {
    try {
      if (q._type === 'listen12') {
        const ans = VP.answers[q.id];
        if (ans === undefined) continue;
        await _vpApi('/toeic/listening/attempt', 'POST', {
          part: q._part,
          answers: [{ question_id: q.id, selected_index: ans }],
          time_spent: 0,
        });
      } else if (q._type === 'listen34') {
        const answers = (q.questions || []).map(sq => ({
          question_id: sq.id, selected_index: VP.answers[_vpSubQid(q.id, sq.id)] ?? -1
        })).filter(a => a.selected_index !== -1);
        if (!answers.length) continue;
        await _vpApi('/toeic/listening/attempt', 'POST', {
          part: q._part, ref_id: q.id, answers, time_spent: 0,
        });
      } else if (q._type === 'reading5') {
        const ans = VP.answers[q.id];
        if (ans === undefined) continue;
        await _vpApi('/toeic/attempt', 'POST', {
          type: 'part5', answers: [{ question_id: q.id, selected_index: ans }], time_spent: 0,
        });
      } else if (q._type === 'passage') {
        const answers = (q.questions || []).map((sq, si) => ({
          question_id: sq.id || String(si), selected_index: VP.answers[_vpSubQid(q.id, sq.id || String(si))] ?? -1
        })).filter(a => a.selected_index !== -1);
        if (!answers.length) continue;
        await _vpApi('/toeic/attempt', 'POST', {
          type: 'part' + q._part, ref_id: q.id, answers, time_spent: 0,
        });
      }
    } catch {}
  }
}

function _vpShowResult(correct, total, items) {
  const pct = total ? Math.round(correct / total * 100) : 0;
  const body = document.getElementById('vp-prac-body');
  if (!body) return;

  const resultDiv = document.createElement('div');
  resultDiv.className = 'vp-result';
  resultDiv.innerHTML = `
<div style="text-align:center">
  <div class="vp-result-score">${pct}<span style="font-size:1.5rem">%</span></div>
  <div class="vp-result-label">Tỉ lệ đúng</div>
</div>
<div class="vp-result-breakdown">
  <div class="vp-result-item">
    <div class="vp-result-item-val" style="color:#22c55e">${correct}</div>
    <div class="vp-result-item-lbl">Đúng</div>
  </div>
  <div class="vp-result-item">
    <div class="vp-result-item-val" style="color:#ef4444">${total - correct}</div>
    <div class="vp-result-item-lbl">Sai</div>
  </div>
  <div class="vp-result-item">
    <div class="vp-result-item-val">${total}</div>
    <div class="vp-result-item-lbl">Tổng</div>
  </div>
</div>
<div class="vp-result-actions">
  <button class="vp-result-btn vp-result-btn-outline" onclick="_vpCleanup()">Thoát</button>
  <button class="vp-result-btn vp-result-btn-primary" onclick="_vpRestart()">Làm lại</button>
</div>
<div class="vp-result-review">
  ${items.slice(0, 20).map((r, i) => `
<div class="vp-result-q ${r.correct ? 'correct' : 'wrong'}">
  <div class="vp-result-q-top">
    <div class="vp-result-dot ${r.correct ? 'correct' : 'wrong'}"></div>
    <span style="font-size:.72rem;color:#64748b">Câu ${i+1}</span>
    <span style="font-size:.72rem;font-weight:700;color:${r.correct?'#22c55e':'#ef4444'}">${r.correct?'Đúng':'Sai'}</span>
  </div>
  <div style="font-size:.8rem;color:#94a3b8;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">${_esc(r.stem || '—')}</div>
</div>`).join('')}
  ${items.length > 20 ? `<div style="text-align:center;font-size:.78rem;color:#64748b">...và ${items.length - 20} câu khác</div>` : ''}
</div>`;

  // Hide header nav and body, show result
  const header = document.querySelector('.vp-prac-header');
  const nav    = document.querySelector('.vp-prac-nav');
  if (header) header.style.display = 'none';
  if (nav)    nav.style.display = 'none';
  body.innerHTML = '';
  body.style.display = 'block';
  body.appendChild(resultDiv);
}

function _vpRestart() {
  _vpCleanup();
  // Re-show setup
  if (VP.part) vpStartSkill(VP.part);
}

// ── Error Book ────────────────────────────────────────────────────────────────
async function _vpLoadErrorBook() {
  const el = document.getElementById('vp-error-content');
  if (!el) return;
  el.innerHTML = '<div class="vp-spinner"><i class="fa fa-spinner fa-spin"></i> Đang tải...</div>';
  try {
    const [rList, rStats] = await Promise.all([
      _vpApi('/toeic/error-book?limit=50'),
      _vpApi('/toeic/error-book/stats'),
    ]);
    const dList  = await rList.json();
    const dStats = await rStats.json();
    const items  = dList.entries || [];
    const stats  = dStats || {};
    VP.errorItems = items;

    el.innerHTML = `
<div class="vp-error-stats">
  <div class="vp-error-stat"><div class="vp-error-stat-val">${stats.total || 0}</div><div class="vp-error-stat-lbl">Tổng câu sai</div></div>
  <div class="vp-error-stat"><div class="vp-error-stat-val" style="color:#f59e0b">${stats.due_today || 0}</div><div class="vp-error-stat-lbl">Cần ôn hôm nay</div></div>
  <div class="vp-error-stat"><div class="vp-error-stat-val" style="color:#22c55e">${stats.mastered || 0}</div><div class="vp-error-stat-lbl">Đã thành thạo</div></div>
</div>
${!items.length ? '<div class="vp-empty"><div class="vp-empty-icon">🎉</div><div>Chưa có câu sai nào!</div><div style="font-size:.82rem;margin-top:.4rem">Làm bài và hệ thống sẽ tự lưu câu sai</div></div>' : `
<div class="vp-error-list">
  ${items.map(item => {
    const snap = item.snapshot || {};
    const stem = snap.stem || snap.question_id || item.question_key || '';
    const type = item.source_type || '';
    const due  = item.next_review ? new Date(item.next_review) : null;
    const isToday = due && due <= new Date();
    return `<div class="vp-error-item" onclick="vpErrorItemAction('${_esc(item.question_key)}')">
  <div class="vp-error-badge ${item.is_mastered ? 'mastered' : ''}">${item.is_mastered ? '✓ Thành thạo' : _esc(type)}</div>
  <div class="vp-error-stem">${_esc(stem)}</div>
  <div class="vp-error-next" style="color:${isToday?'#f59e0b':'#64748b'}">${isToday ? '📌 Ôn hôm nay' : (due ? _vpFmtDate(due) : '—')}</div>
</div>`;
  }).join('')}
</div>`}`;
  } catch (e) {
    el.innerHTML = '<div class="vp-empty" style="color:#ef4444"><i class="fa fa-exclamation-circle"></i> Lỗi tải dữ liệu</div>';
  }
}

function _vpFmtDate(d) {
  const diff = Math.ceil((d - new Date()) / 86400000);
  if (diff <= 0) return 'Hôm nay';
  if (diff === 1) return 'Ngày mai';
  return `${diff} ngày nữa`;
}

function vpErrorItemAction(key) {
  const item = (VP.errorItems || []).find(i => i.question_key === key);
  if (!item) return;
  const s = item.snapshot || {};
  const ov = document.createElement('div');
  ov.className = 'vp-setup-overlay';
  ov.innerHTML = `
<div class="vp-setup-box" style="max-height:85vh;overflow:auto;text-align:left">
  <button class="vp-setup-back" data-act="close"><i class="fa fa-arrow-left"></i></button>
  ${(s.passage_texts || []).map(t => `<div style="font-size:.82rem;line-height:1.6;margin-bottom:.5rem">${_esc(t)}</div>`).join('')}
  ${s.image_url ? `<img src="${_esc(s.image_url)}" alt="" style="max-width:100%">` : ''}
  ${s.audio_url ? `<audio controls src="${_esc(s.audio_url)}" style="width:100%"></audio>` : ''}
  <div style="font-weight:700;margin:.6rem 0">${_esc(s.stem || 'Nghe và chọn đáp án')}</div>
  ${(s.options || []).map((o, i) => `<div class="vp-opt" data-opt="${i}"><div class="vp-opt-circle">${'ABCD'[i]}</div><div class="vp-opt-text">${_esc(o)}</div></div>`).join('')}
  <div data-result style="display:none;margin:.6rem 0;font-size:.85rem">${_esc(s.explanation || '')}</div>
  <button class="vp-setup-btn" data-act="delete" style="background:#475569">Xóa khỏi sổ</button>
</div>`;
  document.body.appendChild(ov);
  let answered = false;
  ov.addEventListener('click', async e => {
    const opt = e.target.closest('[data-opt]');
    const act = e.target.closest('[data-act]')?.dataset.act;
    const url = '/toeic/error-book/' + encodeURIComponent(key);
    if (e.target === ov || act === 'close') { ov.remove(); _vpLoadErrorBook(); return; }
    if (opt && !answered) {
      answered = true;
      const chon = Number(opt.dataset.opt);
      ov.querySelectorAll('[data-opt]').forEach((el, i) => {
        el.classList.add('answered');
        if (i === s.correct_index) el.classList.add('correct');
        else if (i === chon) el.classList.add('wrong');
      });
      ov.querySelector('[data-result]').style.display = '';
      // Đúng nhưng chưa đến hạn (vừa làm sai xong, xem lại ngay) thì không đẩy lịch
      const dung = chon === s.correct_index;
      if (!dung || item.is_due) await _vpApi(url + '/review', 'POST', { quality: dung ? 4 : 1 });
    }
    if (act === 'delete' && confirm('Xóa câu này khỏi sổ câu sai?')) {
      await _vpApi(url, 'DELETE');
      ov.remove(); _vpLoadErrorBook();
    }
  });
}

// ── Entry point (called from main.js when view activates) ────────────────────
function initToeicView() {
  _vpRenderSkillParts();
}
