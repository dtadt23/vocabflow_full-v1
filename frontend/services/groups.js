// =========================================================
// LIBRARY
// =========================================================
async function loadLibrary() {
  const grid = document.getElementById("library-grid");
  if (!grid) return;
  grid.innerHTML = '<p style="text-align:center;width:100%">Đang tải dữ liệu...</p>';
  if (!currentUser) { grid.innerHTML = '<p style="text-align:center">Vui lòng đăng nhập để xem thư viện.</p>'; return; }
  try {
    const response = await fetch(`${BACKEND_API_URL}/library`, { headers: { Authorization: `Bearer ${currentUser.token}` } });
    if (response.ok) renderLibrary((await response.json()).library);
    else grid.innerHTML = '<p style="text-align:center;color:red">Không thể tải thư viện.</p>';
  } catch { grid.innerHTML = '<p style="text-align:center;color:red">Lỗi kết nối.</p>'; }
}

function switchLibTab(tab) {
  const exploreBtn = document.getElementById("lib-tab-explore");
  const mineBtn = document.getElementById("lib-tab-mine");
  document.getElementById("lib-content-explore").classList.toggle("hidden", tab !== "explore");
  document.getElementById("lib-content-mine").classList.toggle("hidden", tab !== "mine");
  if (tab === "explore") {
    exploreBtn.className = "btn btn-sm btn-primary"; mineBtn.className = "btn btn-sm btn-ghost"; loadLibrary();
  } else {
    mineBtn.className = "btn btn-sm btn-primary"; exploreBtn.className = "btn btn-sm btn-ghost"; loadMySubmissions();
  }
}

async function loadMySubmissions() {
  const tableBody = document.getElementById("my-submissions-table");
  if (!tableBody) return;
  tableBody.innerHTML = '<tr><td colspan="4" style="text-align:center;padding:2rem">Đang tải...</td></tr>';
  try {
    const res = await fetch(`${BACKEND_API_URL}/user/submissions`, { headers: { Authorization: `Bearer ${currentUser.token}` } });
    if (res.ok) renderSubmissions((await res.json()).submissions);
  } catch { console.error("Lỗi tải đóng góp"); }
}

function renderSubmissions(submissions) {
  const tableBody = document.getElementById("my-submissions-table");
  if (!tableBody) return;
  tableBody.innerHTML = "";
  if (submissions.length === 0) {
    tableBody.innerHTML = '<tr><td colspan="4" style="text-align:center;padding:2rem">Bạn chưa chia sẻ bộ từ nào.</td></tr>'; return;
  }
  submissions.forEach(s => {
    let statusBadge = s.share_status === "pending" ? '<span class="badge status-unlearned">Đang chờ duyệt</span>'
      : s.share_status === "approved" ? '<span class="badge status-learned">Đã đăng</span>'
      : '<span class="badge status-review">Bị từ chối</span>';
    let actionButtons = s.share_status === "approved"
      ? `<button class="btn btn-sm btn-outline" onclick="handleEditDeck('${s.id}')">Sửa</button>
         <button class="btn btn-sm btn-outline" style="color:#ef4444" onclick="handleDeleteRequest('${s.id}')">Gỡ bỏ</button>`
      : s.share_status === "pending" ? `<span style="color:#64748b;font-size:0.8rem">Đang xử lý...</span>`
      : `<button class="btn btn-sm btn-outline" onclick="handleShareDeck('${s.id}')">Gửi lại</button>`;
    const tr = document.createElement("tr");
    tr.innerHTML = `<td><strong>${escHtml(s.name)}</strong></td><td>${new Date(s.submitted_at).toLocaleDateString("vi-VN")}</td><td>${statusBadge}</td><td style="text-align:right">${actionButtons}</td>`;
    tableBody.appendChild(tr);
  });
}

async function handleDeleteRequest(deckId) {
  if (!currentUser || !confirm("Bạn có chắc muốn yêu cầu gỡ bỏ bộ từ này?")) return;
  try {
    const res = await fetch(`${BACKEND_API_URL}/decks/request_delete/${deckId}`, { method: "POST", headers: { Authorization: `Bearer ${currentUser.token}` } });
    const data = await res.json();
    alert(res.ok ? data.msg : "Lỗi: " + data.msg);
    if (res.ok) loadMySubmissions();
  } catch { alert("Không thể kết nối đến server."); }
}

window.openSubmitDeckModal = async function() {
  if (decks.length === 0) { alert("Bạn chưa có bộ từ nào."); return; }
  let msg = "Chọn bộ từ bạn muốn gửi:\n\n";
  decks.forEach((d, i) => { msg += `${i + 1}. ${d.name}\n`; });
  const choice = parseInt(prompt(msg + "\nNhập số thứ tự:")) - 1;
  if (decks[choice]) handleShareDeck(decks[choice].id);
};

function renderLibrary(libDecks) {
  const grid = document.getElementById("library-grid");
  grid.innerHTML = "";
  if (libDecks.length === 0) {
    grid.innerHTML = `<div style="grid-column:1/-1;text-align:center;padding:40px;background:var(--muted);border-radius:12px"><h3>Thư viện trống</h3><p>Chưa có bộ từ nào được chia sẻ.</p></div>`; return;
  }
  const icons = ["📚", "🌟", "🔥", "💡", "🎓"];
  // L5-FIX: icon deterministic theo deck.id — không nhảy loạn mỗi lần render
  const _iconFor = (id) => icons[(String(id).split('').reduce((a,c)=>a+c.charCodeAt(0),0)) % icons.length];
  libDecks.forEach((deck) => {
    const card = document.createElement("div");
    card.className = "data-card";
    card.style.cssText = "display:flex;flex-direction:column;transition:transform 0.2s";
    card.innerHTML = `
      <div style="flex:1">
        <div style="display:flex;justify-content:space-between;margin-bottom:10px">
          <span style="font-size:2rem">${_iconFor(deck.id)}</span>
          <span class="badge" style="background:#e0e7ff;color:#4338ca;height:fit-content">${deck.word_count} từ</span>
        </div>
        <h3 style="margin:0 0 5px">${escHtml(deck.name)}</h3>
        <p class="text-secondary" style="font-size:0.85rem;margin-bottom:15px">Tác giả: <strong>${escHtml(deck.author)}</strong><br>Lượt tải: ${deck.downloads}</p>
      </div>
      <button class="btn btn-primary btn-full" onclick="handleCloneDeck('${deck.id}', this)">
        <svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="12" x2="12" y2="3"/></svg>
        Tải Về
      </button>`;
    card.onmouseover = () => card.style.transform = "translateY(-5px)";
    card.onmouseout = () => card.style.transform = "translateY(0)";
    grid.appendChild(card);
  });
}

// BUG-FIX H3: nhận btn trực tiếp qua tham số thay vì dùng window.event (deprecated, không hoạt động Firefox)
window.handleCloneDeck = async function(deckId, btn) {
  if (!confirm("Thêm bộ từ này vào danh sách học của bạn?")) return;
  const oldText = btn.innerHTML; btn.disabled = true; btn.textContent = "Đang tải...";
  try {
    const res = await fetch(`${BACKEND_API_URL}/library/clone/${deckId}`, { method: "POST", headers: { Authorization: `Bearer ${currentUser.token}` } });
    if (res.ok) {
      alert("Đã thêm thành công!"); await loadDataFromStorage(); renderDeckList();
    } else { alert((await res.json()).msg || "Lỗi."); }
  } catch { alert("Lỗi kết nối."); }
  finally { btn.disabled = false; btn.innerHTML = oldText; }
};

// =========================================================
// LIBRARY SEARCH
// =========================================================
// M3-FIX: không bind ở top-level (library-search chưa tồn tại khi script chạy)
// Dùng event delegation trên document — hoạt động dù DOM inject sau
document.addEventListener("input", function(e) {
  if (!e.target || e.target.id !== "library-search") return;
  const term = e.target.value.toLowerCase().trim();
  const grid = document.getElementById("library-grid");
  if (!grid) return;
  grid.querySelectorAll(".data-card").forEach(card => {
    const name = card.querySelector("h3")?.textContent?.toLowerCase() || "";
    card.style.display = name.includes(term) ? "flex" : "none";
  });
});

// =========================================================
// DECK SELECTOR — COMPACT DROPDOWN
// =========================================================
let deckPanelOpen = false;

window.toggleDeckPanel = function() {
  deckPanelOpen = !deckPanelOpen;
  const panel   = document.getElementById('deck-dropdown-panel');
  const chevron = document.getElementById('deck-panel-chevron');
  if (panel)   panel.style.display    = deckPanelOpen ? '' : 'none';
  if (chevron) chevron.style.transform = deckPanelOpen ? 'rotate(180deg)' : '';
  if (deckPanelOpen) {
    const groupPanel = document.getElementById('deck-panel-group');
    if (groupPanel && groupPanel.style.display !== 'none') loadGroupDecksToSidebar();
  }
};

window.switchDeckTab = function(tab) {
  const mine    = document.getElementById('deck-panel-mine');
  const group   = document.getElementById('deck-panel-group');
  const btnMine = document.getElementById('tab-btn-mine');
  const btnGrp  = document.getElementById('tab-btn-group');
  if (tab === 'mine') {
    if (mine)    mine.style.display  = '';
    if (group)   group.style.display = 'none';
    if (btnMine) { btnMine.style.background = 'hsl(var(--primary))'; btnMine.style.color = '#fff'; }
    if (btnGrp)  { btnGrp.style.background  = 'transparent'; btnGrp.style.color = 'hsl(var(--muted-foreground))'; }
  } else {
    if (mine)    mine.style.display  = 'none';
    if (group)   group.style.display = '';
    if (btnMine) { btnMine.style.background = 'transparent'; btnMine.style.color = 'hsl(var(--muted-foreground))'; }
    if (btnGrp)  { btnGrp.style.background  = 'hsl(var(--primary))'; btnGrp.style.color = '#fff'; }
    loadGroupDecksToSidebar();
  }
};

function updateActiveDeckLabel() {
  const label = document.getElementById('active-deck-label');
  const icon  = document.getElementById('active-deck-icon');
  if (!label) return;
  if (!activeDeckId) { label.textContent = 'Chọn bộ từ...'; if (icon) icon.textContent = '📖'; return; }
  const deck = decks.find(d => d.id === activeDeckId);
  if (!deck) return;
  label.textContent = deck.name.replace(/^🏫\s?/, '');
  if (icon) icon.textContent = deck._isGroupDeck ? '🏫' : '📖';
}

async function loadGroupDecksToSidebar() {
  if (!currentUser || !currentUser.token) return;
  const list  = document.getElementById('group-deck-list');
  const empty = document.getElementById('group-deck-empty');
  if (!list) return;
  list.innerHTML = '<div style="text-align:center;padding:0.8rem"><div style="width:18px;height:18px;border:2px solid hsl(var(--primary)/0.3);border-top-color:hsl(var(--primary));border-radius:50%;animation:spin 0.7s linear infinite;margin:auto"></div></div>';
  try {
    const res = await fetch(`${BACKEND_API_URL}/groups/my-decks`, {
      headers: { Authorization: `Bearer ${currentUser.token}` }
    });
    const data = await res.json();
    const groupDecks = data.decks || [];
    if (!groupDecks.length) {
      list.innerHTML = '';
      if (empty) empty.style.display = '';
      return;
    }
    if (empty) empty.style.display = 'none';
    list.innerHTML = groupDecks.map(d => {
      const safe = JSON.stringify(d).replace(/\\/g,'\\\\').replace(/`/g,'\\`').replace(/\$/g,'\\$');
      const safeAttr = JSON.stringify(d).replace(/"/g,'&quot;');
      return `<div onclick="handleLoadGroupDeck(this)"
        data-deck="${safeAttr}"
        style="padding:0.5rem 0.65rem;border-radius:8px;border:1px solid hsl(var(--border)/0.5);cursor:pointer;transition:background .15s;margin-bottom:0.3rem"
        onmouseover="this.style.background='hsl(var(--primary)/0.07)'"
        onmouseout="this.style.background='transparent'">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:0.3rem">
          <span style="font-weight:700;font-size:0.8rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:1">${escHtml(d.name)}</span>
          <div style="display:flex;gap:0.25rem;flex-shrink:0;align-items:center">
            <span style="font-size:0.67rem;background:hsl(var(--primary)/0.1);color:hsl(var(--primary));padding:1px 5px;border-radius:20px;font-weight:700">${(d.words||[]).length} từ</span>
            <button ${d.is_owner ? '' : 'hidden'} onclick="event.stopPropagation();openEditGroupDeck(this.closest('[data-deck]'))"
              style="font-size:0.65rem;padding:1px 5px;border:1px solid hsl(var(--border));border-radius:5px;background:transparent;cursor:pointer;color:hsl(var(--muted-foreground))" title="Sửa">✏️</button>
          </div>
        </div>
        <div style="font-size:0.68rem;color:hsl(var(--muted-foreground));margin-top:1px">🏫 ${escHtml(d.group_name||'')}</div>
      </div>`;
    }).join('');
  } catch {
    list.innerHTML = '<div style="font-size:0.78rem;color:hsl(var(--muted-foreground));padding:0.5rem">Không tải được</div>';
  }
}

window.handleLoadGroupDeck = async function(el) {
  let deck;
  try { deck = JSON.parse(el.getAttribute('data-deck')); } catch { return; }

  // Lưu vào state riêng, không động vào decks[] của tôi
  activeGroupDeck = {
    id: deck.id,
    name: deck.name,
    words: (deck.words || []).map((w, i) => ({
      // BUG-FIX H2: dùng stable ID dựa trên deck.id + word + index
      // tránh id tạm gw-N bị reset mỗi lần load (phá vỡ SRS tracking)
      id: w.id || `${deck.id || 'grp'}_${(w.word || '').toLowerCase().replace(/\s+/g,'_')}_${i}`,
      word: w.word, ipa: w.ipa || '', meaning: w.meaning,
      type: w.type || '',
      example: { en: w.example_en || w.example?.en || '', vi: w.example_vi || w.example?.vi || '' }
    })),
    _isGroupDeck: true,
    _groupId: deck.group_id,
    _groupName: deck.group_name
  };
  groupStudyMode    = true;
  groupStudyDeck    = deck;
  groupStudyGroupId = deck.group_id;
  currentIndex = 0;
  isFlipped    = false;

  // Load progress nhóm từ server để biết từ nào đã học
  if (currentUser && deck.group_id && deck.id) {
    try {
      const res = await fetch(`${BACKEND_API_URL}/groups/${deck.group_id}/progress/${deck.id}`, {
        headers: { Authorization: `Bearer ${currentUser.token}` }
      });
      if (res.ok) {
        const data = await res.json();
        const ds = data.learned_words || [];
        const learnedIds = new Set(ds.filter(w => w.status !== 'review').map(w => w.word_id || w));
        progress[deck.id] = { learnedWords: learnedIds,
          reviewNeeded: new Set(ds.filter(w => w.status === 'review').map(w => w.word_id)) };
        // Tìm từ đầu tiên chưa học để bắt đầu
        const firstUnlearned = activeGroupDeck.words.findIndex(w => !learnedIds.has(w.id));
        currentIndex = firstUnlearned >= 0 ? firstUnlearned : 0;
      }
    } catch(e) { console.error('Không load được progress nhóm', e); }
  }

  // Cập nhật label ô selector
  const label = document.getElementById('active-deck-label');
  const icon  = document.getElementById('active-deck-icon');
  if (label) label.textContent = deck.name;
  if (icon)  icon.textContent  = '🏫';

  // Đóng dropdown, GIỮ nguyên tab Nhóm
  deckPanelOpen = false;
  const panel   = document.getElementById('deck-dropdown-panel');
  const chevron = document.getElementById('deck-panel-chevron');
  if (panel)   panel.style.display    = 'none';
  if (chevron) chevron.style.transform = '';

  switchView('dashboard');
  updateDisplay();
};

window.openEditGroupDeck = async function(el) {
  let deck;
  try { deck = JSON.parse(el.getAttribute('data-deck')); } catch { return; }
  editingDeckId = `GROUP:${deck.group_id}:${deck.id}`;
  document.getElementById('modal-title').textContent = `✏️ Sửa bộ từ nhóm: ${deck.name}`;
  document.getElementById('deck-name').value = deck.name || '';
  const container = document.getElementById('word-inputs-container');
  container.innerHTML = '';
  (deck.words || []).forEach(w => addWordInputField({ ...w,
    example: { en: w.example_en || w.example?.en || '', vi: w.example_vi || w.example?.vi || '' } }));
  const countEl = document.getElementById('word-count-in-modal');
  if (countEl) countEl.textContent = `${(deck.words||[]).length} từ`;
  const preview = document.getElementById('word-preview-container');
  if (preview) preview.classList.add('hidden');
  elements.deckModal.classList.remove('hidden');
};
