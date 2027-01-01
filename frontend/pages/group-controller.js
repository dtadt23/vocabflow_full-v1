/**
 * group-controller.js — VocabFlow Frontend
 * Module quản lý toàn bộ Group Learning view trong SPA.
 *
 * Được gọi bởi main.js qua GroupController.init() khi switchView('group').
 * Sử dụng window.Api (api.js) thay vì gọi fetch trực tiếp.
 * Sử dụng window.currentUser từ main.js để lấy thông tin user.
 */

const GroupController = (() => {
  'use strict';

  // ── State ────────────────────────────────────────────────
  let _eventsReady = false;
  let myGroups     = [];
  let activeGroup  = null;
  let activeTab    = 'progress';
  let previewWords = [];

  // ── Helpers ──────────────────────────────────────────────

  function esc(str) {
    return String(str || '')
      .replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function toast(msg, type = 'default') {
    const c = document.getElementById('grp-toast-container');
    if (!c) return;
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.textContent = msg;
    c.appendChild(el);
    setTimeout(() => el.remove(), 3200);
  }

  function openModal(id) {
    const el = document.getElementById(id);
    if (el) { el.classList.remove('hidden'); document.body.style.overflow = 'hidden'; }
  }

  function closeModal(id) {
    const el = document.getElementById(id);
    if (el) { el.classList.add('hidden'); document.body.style.overflow = ''; }
  }

  function $(id) { return document.getElementById(id); }

  // ── Group list ────────────────────────────────────────────

  async function loadMyGroups() {
    $('grp-group-list').innerHTML =
      '<div style="text-align:center;padding:2rem"><div class="spinner"></div></div>';
    try {
      const data = await Api.get('/groups');
      myGroups = data.groups || [];
      renderGroupList();
    } catch (e) {
      $('grp-group-list').innerHTML =
        `<div style="text-align:center;padding:1.5rem;
                     color:hsl(var(--danger-color));font-size:0.85rem">
          ${esc(e.message)}
         </div>`;
    }
  }

  function renderGroupList() {
    const el      = $('grp-group-list');
    const drawerEl = $('group-drawer-body');

    const makeCard = (g, onClick) => `
      <div class="group-card ${activeGroup && activeGroup.id === g.id ? 'active' : ''}"
           onclick="${onClick}">
        ${g.is_owner ? `<span class="group-code-badge">${esc(g.code)}</span>` : ''}
        ${g.is_owner ? '<span class="group-owner-badge">Chủ nhóm</span>' : ''}
        <div class="group-card-name">${esc(g.name)}</div>
        <div class="group-card-meta">
          <span><i class="fa fa-users"></i>${g.member_count} người</span>
          <span><i class="fa fa-book"></i>${g.deck_count} bộ từ</span>
        </div>
      </div>`;

    if (!myGroups.length) {
      const empty = `<div class="empty-state" style="padding:1.5rem 0">
        <div class="empty-icon">📭</div>
        <p>Bạn chưa có nhóm nào.<br>Tạo hoặc tham gia nhóm để bắt đầu!</p>
      </div>`;
      if (el) el.innerHTML = empty;
      if (drawerEl) drawerEl.innerHTML =
        '<div style="text-align:center;padding:2rem 1rem;' +
        'color:hsl(var(--muted-foreground));font-size:0.85rem">Chưa có nhóm nào</div>';
      return;
    }

    if (el) el.innerHTML = myGroups
      .map(g => makeCard(g, `GroupController.selectGroup('${g.id}')`))
      .join('');
    if (drawerEl) drawerEl.innerHTML = myGroups
      .map(g => makeCard(g,
        `GroupController.selectGroup('${g.id}');GroupController.closeGroupDrawer()`))
      .join('');
  }

  // ── Select group ──────────────────────────────────────────

  async function selectGroup(gid) {
    $('grp-welcome-panel').classList.add('hidden');
    $('grp-detail').classList.remove('hidden');
    $('grp-progress-content').innerHTML  = '<div class="spinner"></div>';
    $('grp-decks-content').innerHTML     = '<div class="spinner"></div>';
    $('grp-members-content').innerHTML   = '<div class="spinner"></div>';
    try {
      const data = await Api.get(`/groups/${gid}`);
      activeGroup = data.group;
      renderGroupHeader();
      renderGroupList();
      switchTab(activeTab, null);
    } catch (e) { toast(e.message, 'error'); }
  }

  function renderGroupHeader() {
    const g = activeGroup;
    $('grp-detail-name').textContent    = g.name;
    $('grp-detail-desc').textContent    = g.description || '';
    $('grp-detail-code').textContent    = g.code;
    $('grp-detail-members').textContent = g.member_count;
    $('grp-detail-decks').textContent   = g.deck_count;
    $('grp-detail-created').textContent = g.created_at;
    $('grp-btn-create-deck').style.display  = g.is_owner ? '' : 'none';
    $('grp-danger-zone').style.display      = g.is_owner ? '' : 'none';
    $('grp-leave-zone').style.display       = g.is_owner ? 'none' : '';
    $('grp-code-section').style.display     = g.is_owner ? '' : 'none';
  }

  // ── Tabs ──────────────────────────────────────────────────

  function switchTab(tab, btn) {
    activeTab = tab;
    ['progress', 'decks', 'members'].forEach(t => {
      $(`grp-tab-${t}`).classList.toggle('hidden', t !== tab);
    });
    document.querySelectorAll('.group-tab').forEach(b => b.classList.remove('active'));
    if (btn) btn.classList.add('active');
    else document.querySelector(`[data-grp-tab="${tab}"]`)?.classList.add('active');

    if (tab === 'progress') loadProgress();
    if (tab === 'decks')    renderDecks();
    if (tab === 'members')  renderMembers();
  }

  // ── Progress tab ──────────────────────────────────────────

  async function loadProgress() {
    if (!activeGroup) return;
    $('grp-progress-content').innerHTML = '<div class="spinner"></div>';
    try {
      const data = await Api.get(`/groups/${activeGroup.id}/progress`);
      renderProgress(data.progress, data.my_id);
    } catch (e) {
      $('grp-progress-content').innerHTML =
        `<p style="color:hsl(var(--danger-color));font-size:0.85rem">${esc(e.message)}</p>`;
    }
  }

  function renderProgress(list, myId) {
    const el = $('grp-progress-content');
    if (!list || !list.length) {
      el.innerHTML = `<div class="empty-state">
        <div class="empty-icon">📊</div>
        <h4>Chưa có tiến độ</h4>
        <p>Khi thành viên bắt đầu học bộ từ nhóm, tiến độ sẽ xuất hiện ở đây.</p>
      </div>`;
      return;
    }

    const rankIcon = i => {
      if (i === 0) return '<span class="rank-badge rank-1">🥇</span>';
      if (i === 1) return '<span class="rank-badge rank-2">🥈</span>';
      if (i === 2) return '<span class="rank-badge rank-3">🥉</span>';
      return `<span class="rank-badge rank-n">${i + 1}</span>`;
    };
    const barClass = pct => pct >= 70 ? 'good' : pct >= 40 ? 'warn' : 'poor';

    const rows = list.map((p, i) => {
      const isMe = p.user_id === myId;
      return `<tr style="${isMe ? 'background:hsl(var(--primary-muted))' : ''}">
        <td>${rankIcon(i)}</td>
        <td>
          <div style="font-weight:${isMe ? '800' : '600'};color:hsl(var(--foreground))">
            ${esc(p.username)}
            ${isMe ? '<span style="font-size:0.7rem;background:hsl(var(--primary));color:white;padding:0.1rem 0.4rem;border-radius:4px;margin-left:0.3rem">Bạn</span>' : ''}
          </div>
          ${p.role === 'owner' ? '<div style="font-size:0.72rem;color:hsl(var(--warning));font-weight:700">Chủ nhóm</div>' : ''}
        </td>
        <td>
          <div style="display:flex;align-items:center;gap:0.6rem">
            <div class="progress-bar-wrap">
              <div class="progress-bar-fill ${barClass(p.overall_pct)}"
                   style="width:${p.overall_pct}%"></div>
            </div>
            <span style="font-size:0.82rem;font-weight:700;min-width:36px">
              ${p.overall_pct}%
            </span>
          </div>
        </td>
        <td style="font-size:0.85rem;font-weight:600;color:hsl(var(--foreground))">
          ${p.total_learned}/${p.total_words} từ
        </td>
      </tr>`;
    }).join('');

    el.innerHTML = `<table class="progress-table">
      <thead>
        <tr>
          <th style="width:42px">Hạng</th>
          <th>Học viên</th>
          <th>Tiến độ</th>
          <th>Từ đã học</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>`;
  }

  // ── Decks tab ─────────────────────────────────────────────

  function renderDecks() {
    if (!activeGroup) return;
    const decks = activeGroup.decks || [];
    const el    = $('grp-decks-content');

    if (!decks.length) {
      el.innerHTML = `<div class="empty-state">
        <div class="empty-icon">📖</div>
        <h4>Chưa có bộ từ nào</h4>
        <p>${activeGroup.is_owner
          ? 'Bấm "Thêm bộ từ" để tạo bộ từ đầu tiên cho nhóm.'
          : 'Chủ nhóm chưa thêm bộ từ nào.'}</p>
        ${activeGroup.is_owner
          ? '<button class="btn btn-primary" onclick="GroupController.openCreateDeck()">'
            + '<i class="fa fa-plus"></i> Thêm bộ từ</button>'
          : ''}
      </div>`;
      return;
    }

    // BUG-FIX H5: không nhúng JSON vào onclick attribute (crash khi tên có dấu ' hoặc ký tự đặc biệt)
    // Thay bằng data-deck-id + event delegation để truyền data an toàn
    el.innerHTML = `<div class="deck-grid">${decks.map(d => `
      <div class="deck-item">
        <div class="deck-item-name">${esc(d.name)}</div>
        <div class="deck-item-meta">
          <i class="fa fa-layer-group"></i> ${d.words.length} từ &nbsp;·&nbsp; ${d.created_at}
        </div>
        <div class="deck-item-actions">
          <button class="btn btn-primary btn-sm grp-study-btn"
                  data-deck-id="${esc(d.id)}">
            <i class="fa fa-play"></i> Học
          </button>
          ${activeGroup.is_owner ? `
            <button class="btn btn-outline btn-sm grp-edit-btn"
                    data-deck-id="${esc(d.id)}">
              <i class="fa fa-edit"></i>
            </button>
            <button class="btn btn-sm grp-delete-btn"
                    data-deck-id="${esc(d.id)}"
                    data-deck-name="${esc(d.name)}"
                    style="border:1px solid hsl(var(--danger-color));
                           color:hsl(var(--danger-color));background:transparent;
                           cursor:pointer;font-family:Nunito,sans-serif;
                           font-size:0.78rem;font-weight:600;padding:0.3rem 0.6rem;
                           border-radius:var(--radius)">
              <i class="fa fa-trash"></i>
            </button>` : ''}
        </div>
      </div>`).join('')}</div>`;
  }

  // ── Members tab ───────────────────────────────────────────

  function renderMembers() {
    if (!activeGroup) return;
    const members = activeGroup.members || [];
    const el      = $('grp-members-content');
    if (!members.length) {
      el.innerHTML =
        '<p style="color:hsl(var(--muted-foreground));font-size:0.85rem">Chưa có thành viên.</p>';
      return;
    }
    el.innerHTML = `<div class="member-list">${members.map(m => `
      <div class="member-item">
        <div class="member-avatar">${(m.username || '?')[0].toUpperCase()}</div>
        <div class="member-info">
          <div class="member-name">${esc(m.username)}</div>
          <div class="member-role ${m.role === 'owner' ? 'owner' : ''}">
            ${m.role === 'owner' ? '👑 Chủ nhóm' : 'Thành viên'} · Tham gia ${m.joined_at}
          </div>
        </div>
        ${activeGroup.is_owner && m.role !== 'owner'
          ? `<button class="btn-kick"
                     onclick="GroupController.kickMember('${m.user_id}','${esc(String(m.username).replace(/\\/g,'\\\\').replace(/'/g,"\\'"))}')">
               Xóa
             </button>`
          : ''}
      </div>`).join('')}</div>`;
  }

  // ── Study deck (tích hợp SPA — không redirect) ───────────

  function studyDeck(deck) {
    // Gắn context nhóm rồi dùng handleLoadGroupDeck từ groups.js
    const deckWithGroup = {
      ...deck,
      group_id:   activeGroup.id,
      group_name: activeGroup.name,
    };
    const fakeEl = document.createElement('div');
    fakeEl.setAttribute('data-deck', JSON.stringify(deckWithGroup));
    if (typeof handleLoadGroupDeck === 'function') {
      handleLoadGroupDeck(fakeEl);
    } else {
      // Fallback: chuyển về dashboard view với deck nhóm
      sessionStorage.setItem('study_group_deck', JSON.stringify(deckWithGroup));
      sessionStorage.setItem('study_group_id',   activeGroup.id);
      if (typeof switchView === 'function') switchView('dashboard');
    }
  }

  // ── Create / Edit deck ────────────────────────────────────

  function openCreateDeck() {
    $('grp-modal-deck-title').textContent = '➕ Tạo bộ từ nhóm';
    $('grp-input-deck-name').value        = '';
    $('grp-editing-deck-id').value        = '';
    $('grp-deck-word-inputs').innerHTML   = '';
    $('grp-ai-text').value                = '';
    $('grp-preview-wrap').style.display   = 'none';
    updateWordCount();
    addWordRow(); addWordRow(); addWordRow();
    openModal('grp-modal-deck');
    setTimeout(() => $('grp-input-deck-name').focus(), 100);
  }

  function openEditDeck(deck) {
    $('grp-modal-deck-title').textContent = '✏️ Chỉnh sửa bộ từ';
    $('grp-input-deck-name').value        = deck.name;
    $('grp-editing-deck-id').value        = deck.id;
    $('grp-deck-word-inputs').innerHTML   = '';
    $('grp-ai-text').value                = '';
    $('grp-preview-wrap').style.display   = 'none';
    (deck.words || []).forEach(w => addWordRow(w));
    if (!deck.words || !deck.words.length) addWordRow();
    updateWordCount();
    openModal('grp-modal-deck');
  }

  function addWordRow(w = null) {
    const row = document.createElement('div');
    row.className = 'word-input-row';
    // M12-FIX: lưu ID gốc vào dataset để submitDeck() đọc lại
    if (w?.id) row.dataset.wordId = w.id;
    row._goc = w;   // giữ câu ví dụ, từ loại… không có ô nhập ở đây
    row.style.cssText =
      'display:grid;grid-template-columns:1fr 1fr 1fr auto;gap:0.4rem;align-items:center';
    row.innerHTML = `
      <input type="text" placeholder="Từ (VD: Serendipity)"
             value="${esc(w?.word || '')}" data-field="word"
             style="padding:6px 9px;border-radius:7px;
                    border:1px solid hsl(var(--border)/0.6);
                    font-size:0.82rem;background:hsl(var(--card)/0.8)"
             oninput="GroupController.updateWordCount()"/>
      <input type="text" placeholder="IPA (/ˌsɛr.../)"
             value="${esc(w?.ipa || '')}" data-field="ipa"
             style="padding:6px 9px;border-radius:7px;
                    border:1px solid hsl(var(--border)/0.6);
                    font-size:0.82rem;background:hsl(var(--card)/0.8)"/>
      <input type="text" placeholder="Nghĩa tiếng Việt"
             value="${esc(w?.meaning || '')}" data-field="meaning"
             style="padding:6px 9px;border-radius:7px;
                    border:1px solid hsl(var(--border)/0.6);
                    font-size:0.82rem;background:hsl(var(--card)/0.8)"/>
      <button onclick="this.closest('.word-input-row').remove();
                       GroupController.updateWordCount()"
              style="width:26px;height:26px;border-radius:50%;border:none;
                     background:hsl(var(--danger-color,0 84% 60%)/0.12);
                     color:hsl(var(--danger-color,0 84% 60%));
                     font-size:0.9rem;cursor:pointer;display:flex;
                     align-items:center;justify-content:center;flex-shrink:0"
              title="Xóa">✕</button>`;
    $('grp-deck-word-inputs').appendChild(row);
    updateWordCount();
  }

  function updateWordCount() {
    const n  = document.querySelectorAll('#grp-deck-word-inputs .word-input-row').length;
    const el = $('grp-word-count');
    if (el) el.textContent = `${n} từ`;
  }

  async function submitDeck() {
    if (!activeGroup) return;
    const name = $('grp-input-deck-name').value.trim();
    const did  = $('grp-editing-deck-id').value;
    if (!name) { toast('Vui lòng nhập tên bộ từ', 'error'); return; }

    const words = [];
    document.querySelectorAll('#grp-deck-word-inputs .word-input-row').forEach((row, idx) => {
      const word    = row.querySelector('[data-field="word"]').value.trim();
      const ipa     = row.querySelector('[data-field="ipa"]').value.trim();
      const meaning = row.querySelector('[data-field="meaning"]').value.trim();
      // M12-FIX: giữ lại ID gốc khi edit (data-word-id attribute), chỉ sinh ID mới cho từ chưa có
      // Tránh regenerate ID → mất toàn bộ SRS progress của thành viên sau khi chủ nhóm edit
      const existingId = row.dataset.wordId;
      const id = existingId || `w-${Date.now()}-${idx}`;
      if (word) words.push({ ...(row._goc || {}), id, word, ipa, meaning });
    });
    if (!words.length) { toast('Vui lòng thêm ít nhất 1 từ', 'error'); return; }

    const btn = document.querySelector('#grp-modal-deck .btn-primary');
    if (btn) { btn.disabled = true; btn.innerHTML = '<i class="fa fa-spinner fa-spin"></i> Đang lưu...'; }
    try {
      if (did) {
        await Api.put(`/groups/${activeGroup.id}/decks/${did}`, { name, words });
        toast('Đã cập nhật bộ từ!', 'success');
      } else {
        await Api.post(`/groups/${activeGroup.id}/decks`, { name, words });
        toast(`Đã tạo bộ từ với ${words.length} từ!`, 'success');
      }
      closeModal('grp-modal-deck');
      const data = await Api.get(`/groups/${activeGroup.id}`);
      activeGroup = data.group;
      renderGroupHeader();
      renderDecks();
    } catch (e) { toast(e.message, 'error'); }
    finally {
      if (btn) { btn.disabled = false; btn.innerHTML = '<i class="fa fa-save"></i> Lưu bộ từ'; }
    }
  }

  function confirmDeleteDeck(did, dname) {
    if (!confirm(`Xóa bộ từ "${dname}" khỏi nhóm? Thao tác này không thể hoàn tác.`)) return;
    Api.delete(`/groups/${activeGroup.id}/decks/${did}`)
      .then(async () => {
        toast('Đã xóa bộ từ', 'success');
        const data = await Api.get(`/groups/${activeGroup.id}`);
        activeGroup = data.group;
        renderGroupHeader();
        renderDecks();
      })
      .catch(e => toast(e.message, 'error'));
  }

  // ── Members actions ───────────────────────────────────────

  function kickMember(uid, uname) {
    if (!confirm(`Xóa "${uname}" khỏi nhóm?`)) return;
    Api.delete(`/groups/${activeGroup.id}/members/${uid}`)
      .then(async () => {
        toast(`Đã xóa ${uname} khỏi nhóm`, 'success');
        const data = await Api.get(`/groups/${activeGroup.id}`);
        activeGroup = data.group;
        renderGroupHeader();
        renderMembers();
      })
      .catch(e => toast(e.message, 'error'));
  }

  function confirmDeleteGroup() {
    if (!confirm(
      `Giải tán nhóm "${activeGroup.name}"?\nToàn bộ bộ từ và tiến độ học sẽ bị xóa vĩnh viễn.`
    )) return;
    Api.delete(`/groups/${activeGroup.id}`)
      .then(async () => {
        toast('Đã giải tán nhóm', 'success');
        activeGroup = null;
        $('grp-welcome-panel').classList.remove('hidden');
        $('grp-detail').classList.add('hidden');
        await loadMyGroups();
      })
      .catch(e => toast(e.message, 'error'));
  }

  function confirmLeaveGroup() {
    if (!confirm(`Rời khỏi nhóm "${activeGroup.name}"?`)) return;
    Api.post(`/groups/${activeGroup.id}/leave`, {})
      .then(async () => {
        toast('Đã rời nhóm', 'success');
        activeGroup = null;
        $('grp-welcome-panel').classList.remove('hidden');
        $('grp-detail').classList.add('hidden');
        await loadMyGroups();
      })
      .catch(e => toast(e.message, 'error'));
  }

  // ── Create / Join group ───────────────────────────────────

  async function submitCreateGroup() {
    const name = $('grp-input-group-name').value.trim();
    const desc = $('grp-input-group-desc').value.trim();
    if (!name) { toast('Vui lòng nhập tên nhóm', 'error'); return; }
    const btn = $('grp-btn-submit-create');
    btn.disabled = true; btn.textContent = 'Đang tạo...';
    try {
      const data = await Api.post('/groups', { name, description: desc });
      toast(`Tạo nhóm thành công! Mã: ${data.group.code}`, 'success');
      closeModal('grp-modal-create');
      await loadMyGroups();
      selectGroup(data.group.id);
    } catch (e) { toast(e.message, 'error'); }
    finally {
      btn.disabled = false;
      btn.innerHTML = '<i class="fa fa-plus"></i> Tạo nhóm';
    }
  }

  async function submitJoinGroup() {
    const code = $('grp-input-join-code').value.trim().toUpperCase();
    if (code.length !== 6) { toast('Mã nhóm phải đúng 6 ký tự', 'error'); return; } // BUG-FIX H4: backend tạo mã 6 ký tự, validate đúng
    try {
      const data = await Api.post('/groups/join', { code });
      toast(data.msg, 'success');
      closeModal('grp-modal-join');
      await loadMyGroups();
      selectGroup(data.group.id);
    } catch (e) { toast(e.message, 'error'); }
  }

  function copyCode() {
    const code = $('grp-detail-code').textContent;
    // M5-FIX: thêm .catch() — clipboard API thất bại im lặng trên HTTP / Firefox strict
    navigator.clipboard.writeText(code)
      .then(() => toast(`Đã sao chép mã: ${code}`, 'success'))
      .catch(() => toast(`Không thể copy tự động. Mã nhóm: ${code}`, 'error'));
  }

  // ── AI analyze ────────────────────────────────────────────

  function toggleAiSource() {
    const v = $('grp-ai-source').value;
    $('grp-ai-text-area').style.display = v === 'text' ? '' : 'none';
    $('grp-ai-file-area').style.display = v === 'file' ? '' : 'none';
  }

  async function runAiAnalyze() {
    const btn = $('grp-analyze-btn');
    btn.disabled = true;
    btn.innerHTML = '<i class="fa fa-spinner fa-spin"></i> Đang phân tích...';
    try {
      let data;
      const source = $('grp-ai-source').value;
      if (source === 'text') {
        const text = $('grp-ai-text').value.trim();
        if (!text) { toast('Vui lòng nhập văn bản', 'error'); return; }
        data = await Api.post('/ai/analyze_text', { text });
      } else {
        const file = $('grp-ai-file').files[0];
        if (!file) { toast('Vui lòng chọn file', 'error'); return; }
        if (file.size > 20 * 1024 * 1024) { toast('File quá lớn (tối đa 20MB)', 'error'); return; }
        const fd = new FormData();
        fd.append('file', file);
        data = await Api.postForm('/ai/analyze_text', fd);
      }
      const words = data.word_list || [];
      if (!words.length) { toast('Không tìm thấy từ vựng nào', 'error'); return; }
      renderPreview(words);
    } catch (e) { toast('Lỗi kết nối: ' + e.message, 'error'); }
    finally {
      btn.disabled = false;
      btn.innerHTML = '<i class="fa fa-magic"></i> Phân Tích &amp; Trích Xuất (AI)';
    }
  }

  function renderPreview(words) {
    previewWords = words;
    $('grp-preview-count').textContent = `${words.length} từ`;
    $('grp-select-all').checked = true;
    $('grp-preview-body').innerHTML = words.map((w, i) => `
      <tr style="border-top:1px solid hsl(var(--border)/0.4)">
        <td style="padding:5px 8px">
          <input type="checkbox" class="grp-word-cb" data-idx="${i}" checked>
        </td>
        <td style="padding:5px 8px;font-weight:700">${esc(w.word || '')}</td>
        <td style="padding:5px 8px;font-size:0.78rem;color:hsl(var(--muted-foreground))">
          ${esc(w.ipa || '')}
        </td>
        <td style="padding:5px 8px">${esc(w.meaning || '')}</td>
      </tr>`).join('');
    $('grp-preview-wrap').style.display = '';
  }

  function toggleAllPreview(checked) {
    document.querySelectorAll('.grp-word-cb').forEach(cb => { cb.checked = checked; });
  }

  function addSelectedPreview() {
    document.querySelectorAll('.grp-word-cb:checked').forEach(cb => {
      addWordRow(previewWords[parseInt(cb.dataset.idx)]);
    });
    $('grp-preview-wrap').style.display = 'none';
    updateWordCount();
    toast('Đã thêm từ đã chọn vào danh sách!', 'success');
  }

  function addAllPreview() {
    previewWords.forEach(w => addWordRow(w));
    $('grp-preview-wrap').style.display = 'none';
    updateWordCount();
    toast(`Đã thêm tất cả ${previewWords.length} từ!`, 'success');
  }

  // ── Mobile drawer ─────────────────────────────────────────

  function openGroupDrawer() {
    $('group-drawer').classList.add('open');
    $('group-drawer-overlay').classList.add('open');
    document.body.style.overflow = 'hidden';
  }

  function closeGroupDrawer() {
    $('group-drawer').classList.remove('open');
    $('group-drawer-overlay').classList.remove('open');
    document.body.style.overflow = '';
  }

  // ── Event binding ─────────────────────────────────────────

  function bindEvents() {
    if (_eventsReady) return;
    _eventsReady = true;

    $('grp-btn-create').onclick = () => {
      $('grp-input-group-name').value = '';
      $('grp-input-group-desc').value = '';
      openModal('grp-modal-create');
      setTimeout(() => $('grp-input-group-name').focus(), 100);
    };

    $('grp-btn-join').onclick = () => {
      $('grp-input-join-code').value = '';
      openModal('grp-modal-join');
      setTimeout(() => $('grp-input-join-code').focus(), 100);
    };

    $('grp-btn-create-deck').onclick = openCreateDeck;

    // BUG-FIX H5: event delegation cho deck buttons — tránh JSON trong onclick
    const decksContent = $('grp-decks-content');
    if (decksContent) {
      decksContent.addEventListener('click', e => {
        const studyBtn  = e.target.closest('.grp-study-btn');
        const editBtn   = e.target.closest('.grp-edit-btn');
        const deleteBtn = e.target.closest('.grp-delete-btn');
        if (!studyBtn && !editBtn && !deleteBtn) return;

        const deckId = (studyBtn || editBtn || deleteBtn).dataset.deckId;
        const deck   = (activeGroup?.decks || []).find(d => String(d.id) === String(deckId));
        if (!deck) return;

        if (studyBtn)  studyDeck(deck);
        if (editBtn)   openEditDeck(deck);
        if (deleteBtn) confirmDeleteDeck(deck.id, deleteBtn.dataset.deckName || deck.name);
      });
    }

    // Click ngoài modal để đóng
    ['grp-modal-create', 'grp-modal-join', 'grp-modal-deck'].forEach(id => {
      const el = $(id);
      if (el) el.addEventListener('click', e => {
        if (e.target === el) closeModal(id);
      });
    });

    // Mobile drawer FAB — hiện/ẩn theo viewport
    const fab = $('group-drawer-fab');
    const mq  = window.matchMedia('(max-width: 480px)');
    const toggleFab = e => { if (fab) fab.style.display = e.matches ? 'flex' : 'none'; };
    mq.addEventListener('change', toggleFab);
    toggleFab(mq);
  }

  // ── Public init ───────────────────────────────────────────

  async function init() {
    const token = localStorage.getItem('vocabflow_authToken');
    const user  = window.currentUser;

    if (!token || !user) {
      $('grp-not-logged-in').classList.remove('hidden');
      $('grp-app').classList.add('hidden');
      return;
    }

    $('grp-not-logged-in').classList.add('hidden');
    $('grp-app').classList.remove('hidden');

    bindEvents();
    await loadMyGroups();
  }

  // ── Public API ────────────────────────────────────────────
  return {
    init,
    openGroupDrawer,
    closeGroupDrawer,
    closeModal,
    selectGroup,
    switchTab,
    copyCode,
    submitCreateGroup,
    submitJoinGroup,
    openCreateDeck,
    openEditDeck,
    addWordRow,
    updateWordCount,
    submitDeck,
    confirmDeleteDeck,
    confirmDeleteGroup,
    confirmLeaveGroup,
    kickMember,
    studyDeck,
    toggleAiSource,
    runAiAnalyze,
    toggleAllPreview,
    addSelectedPreview,
    addAllPreview,
  };
})();

window.GroupController = GroupController;
