function handleAiSourceChange() {
  const sourceType = elements.aiSourceType ? elements.aiSourceType.value : "text";
  const fileWarning = document.getElementById("file-warning-message");
  if (elements.aiTextInputArea) elements.aiTextInputArea.classList.toggle("hidden", sourceType !== "text");
  if (elements.aiFileInputArea) elements.aiFileInputArea.classList.toggle("hidden", sourceType !== "file");
  if (elements.wordPreviewContainer) elements.wordPreviewContainer.classList.add("hidden");
  if (fileWarning) fileWarning.classList.toggle("hidden", sourceType !== "file");
  aiPreviewWords = [];
}

async function handleAnalyzeWithAi() {
  if (!currentUser) { alert("Vui lòng đăng nhập để sử dụng tính năng AI."); return; }
  const sourceType = document.getElementById("ai-source-type").value;
  let payload = null, headers = { Authorization: `Bearer ${currentUser.token}` };
  if (sourceType === "file") {
    const file = elements.aiFileInput.files[0];
    if (!file) { alert("Vui lòng chọn một file."); return; }
    if (file.size > 20 * 1024 * 1024) { alert("File quá lớn (>20MB). Vui lòng chọn file nhỏ hơn."); return; }
    const formData = new FormData();
    formData.append("file", file);
    payload = formData;
  } else {
    const text = elements.quickImportText.value.trim();
    if (!text || text.length < 10) { alert("Vui lòng dán đoạn văn bản tiếng Anh vào ô phân tích."); return; }
    payload = JSON.stringify({ text });
    headers["Content-Type"] = "application/json";
  }
  elements.analyzeWithAiBtn.disabled = true;
  const originalBtnHtml = elements.analyzeWithAiBtn.innerHTML;
  elements.analyzeWithAiBtn.textContent = "AI Đang Phân Tích...";
  try {
    const response = await fetch(`${BACKEND_API_URL}/ai/analyze_text`, { method: "POST", headers, body: payload });
    if (!response.ok) { const err = await response.json(); throw new Error(err.msg || "Lỗi server."); }
    const data = await response.json();
    const newWords = data.word_list;
    if (!Array.isArray(newWords) || newWords.length === 0) { alert("AI không tìm thấy từ vựng nào."); return; }
    const previewContainer = document.getElementById("word-preview-container");
    const previewBody = document.getElementById("ai-preview-table-body");
    previewBody.innerHTML = "";
    let localPreviewWords = newWords.map((w) => ({ ...w, selected: true, id: `word-${Date.now()}-${Math.random().toString(36).substring(2, 9)}` }));
    localPreviewWords.forEach((word, index) => {
      const row = document.createElement("tr");
      row.innerHTML = `
        <td><input type="checkbox" class="word-select-cb" checked data-idx="${index}"></td>
        <td><strong>${escHtml(word.word)}</strong></td>
        <td><code style="color:var(--primary)">${escHtml(word.ipa || "N/A")}</code></td>
        <td>${escHtml(word.meaning)}</td>
        <td><em style="font-size:0.8rem">${escHtml(word.example_en || "")}</em></td>`;
      previewBody.appendChild(row);
    });
    const selectAllCb = document.getElementById("select-all-words");
    previewBody.querySelectorAll(".word-select-cb").forEach((cb) => {
      cb.addEventListener("change", (e) => {
        localPreviewWords[parseInt(e.target.getAttribute("data-idx"))].selected = e.target.checked;
        selectAllCb.checked = localPreviewWords.every((w) => w.selected);
      });
    });
    selectAllCb.checked = true;
    selectAllCb.onchange = (e) => {
      previewBody.querySelectorAll(".word-select-cb").forEach(cb => cb.checked = e.target.checked);
      localPreviewWords.forEach(w => w.selected = e.target.checked);
    };
    document.getElementById("add-selected-words-btn").onclick = () => {
      const selected = localPreviewWords.filter(w => w.selected);
      selected.forEach(wordData => addWordInputField({
        id: wordData.id, word: wordData.word, type: wordData.type || "",
        ipa: wordData.ipa || "", meaning: wordData.meaning,
        example: { en: wordData.example_en || "", vi: wordData.example_vi || "" },
      }));
      previewContainer.classList.add("hidden");
      elements.quickImportText.value = "";
      elements.aiFileInput.value = "";
      alert(`Đã thêm ${selected.length} từ vào danh sách chỉnh sửa.`);
    };
    previewContainer.classList.remove("hidden");
    elements.wordCountInModal.textContent = `Tìm thấy ${newWords.length} từ`;
    alert(`AI đã trích xuất thành công ${newWords.length} từ vựng!`);
  } catch (error) {
    alert(`Thất bại: ${error.message}`);
  } finally {
    elements.analyzeWithAiBtn.innerHTML = originalBtnHtml;
    elements.analyzeWithAiBtn.disabled = false;
  }
}

// =========================================================
// FILE TO TEXT (for AI import)
// =========================================================
function fileToText(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = (e) => resolve(e.target.result);
    reader.onerror = (e) => reject(e);
    reader.readAsText(file, "UTF-8");
  });
}

// =========================================================
// ██████╗██╗  ██╗ █████╗ ████████╗     ███████╗███████╗███████╗███████╗██╗ ██████╗ ███╗   ██╗███████╗
// ██╔════╝██║  ██║██╔══██╗╚══██╔══╝     ██╔════╝██╔════╝██╔════╝██╔════╝██║██╔═══██╗████╗  ██║██╔════╝
// ██║     ███████║███████║   ██║        ███████╗█████╗  ███████╗███████╗██║██║   ██║██╔██╗ ██║███████╗
// ██║     ██╔══██║██╔══██║   ██║        ╚════██║██╔══╝  ╚════██║╚════██║██║██║   ██║██║╚██╗██║╚════██║
// ╚██████╗██║  ██║██║  ██║   ██║        ███████║███████╗███████║███████║██║╚██████╔╝██║ ╚████║███████║
//  ╚═════╝╚═╝  ╚═╝╚═╝  ╚═╝   ╚═╝        ╚══════╝╚══════╝╚══════╝╚══════╝╚═╝ ╚═════╝ ╚═╝  ╚═══╝╚══════╝
// SESSION-BASED MULTI-THREAD AI CHAT
// =========================================================

function closeChatModal() {
  if (elements.chatModal) elements.chatModal.classList.add("hidden");
  document.body.style.overflow = "";
}

function getChatMessagesArea() {
  return document.getElementById("chat-messages-area");
}

function scrollToBottomOfChat() {
  const area = getChatMessagesArea();
  if (area) area.scrollTop = area.scrollHeight;
}

/**
 * Mở chat modal. Lần đầu: render layout 2 cột + load sessions.
 * Lần tiếp theo: chỉ refresh sessions list.
 */
async function openChatModal() {
  if (!currentUser) {
    alert("Vui lòng đăng nhập để sử dụng tính năng AI Coach.");
    openLoginModal();
    return;
  }
  if (!elements.chatModal) return;
  elements.chatModal.classList.remove("hidden"); document.body.style.overflow="hidden";

  if (!chatLayoutRendered) {
    buildChatLayout();
    chatLayoutRendered = true;
  }

  await loadChatSessions();

  if (activeSessionId) {
    highlightActiveSession(activeSessionId);
    // Không reload nếu đã có messages
    if (activeSessionMessages.length === 0) {
      await loadSessionMessages(activeSessionId);
    } else {
      renderMessages(activeSessionMessages);
    }
  } else if (chatSessions.length > 0) {
    await loadSessionMessages(chatSessions[0].id);
  } else {
    showEmptyChatState();
  }
}

/**
 * Build layout 2 cột vào trong chat-modal.
 * Gọi một lần duy nhất sau khi user đăng nhập.
 */
function buildChatLayout() {
  if (!elements.chatModal) return;

  // Override modal-content class để full-width hơn
  const content = elements.chatModal.querySelector(".chat-modal-content") || elements.chatModal.querySelector(".modal");
  if (content) {
    content.style.maxWidth = "900px";
    content.style.width = "calc(100vw - 2rem)";
    content.style.height = "calc(100vh - 4rem)";
    content.style.display = "flex";
    content.style.flexDirection = "column";
    content.style.overflow = "hidden";
  }

  // Header
  const header = elements.chatModal.querySelector(".modal-header");
  if (header) {
    header.innerHTML = `
      <div style="display:flex;align-items:center;gap:0.65rem">
        <div style="width:34px;height:34px;border-radius:10px;background:linear-gradient(135deg,hsl(214 90% 52%),hsl(225 85% 60%));display:flex;align-items:center;justify-content:center;flex-shrink:0;box-shadow:0 4px 12px rgba(29,110,234,0.35)">
          <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 2a2 2 0 0 1 2 2c0 .74-.4 1.39-1 1.73V7h1a7 7 0 0 1 7 7h1a1 1 0 0 1 1 1v3a1 1 0 0 1-1 1h-1v1a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-1H2a1 1 0 0 1-1-1v-3a1 1 0 0 1 1-1h1a7 7 0 0 1 7-7h1V5.73c-.6-.34-1-.99-1-1.73a2 2 0 0 1 2-2z"/>
            <circle cx="9" cy="13" r="1" fill="white" stroke="none"/>
            <circle cx="15" cy="13" r="1" fill="white" stroke="none"/>
          </svg>
        </div>
        <div>
          <div style="font-weight:700;font-size:0.92rem;color:hsl(var(--foreground))">VocabFlow AI Coach</div>
          <div style="font-size:0.7rem;color:hsl(var(--muted-foreground));display:flex;align-items:center;gap:4px">
            <span style="width:6px;height:6px;border-radius:50%;background:#10b981;display:inline-block"></span>
            Powered by Gemini AI
          </div>
        </div>
      </div>
      <div style="display:flex;align-items:center;gap:0.4rem">
        <button id="new-chat-btn" title="Cuộc hội thoại mới" style="
          display:flex;align-items:center;gap:5px;padding:6px 12px;border-radius:8px;
          border:1.5px solid hsl(214 90% 52% / 0.35);background:hsl(214 90% 52% / 0.08);
          color:hsl(214 90% 52%);font-size:0.78rem;font-weight:600;cursor:pointer;
          transition:all 0.2s;font-family:inherit">
          <svg style="width:12px;height:12px" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
          Cuộc hội thoại mới
        </button>
        <button id="toggle-chat-sidebar-btn" title="Ẩn/hiện lịch sử chat" style="
          display:flex;align-items:center;justify-content:center;
          width:34px;height:34px;border-radius:8px;border:1.5px solid hsl(var(--border));
          background:hsl(var(--muted)/0.6);cursor:pointer;flex-shrink:0;transition:all 0.2s">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg>
        </button>
        <button class="close-btn" id="close-chat-modal-btn-inner" style="width:32px;height:32px;border-radius:8px;border:none;background:hsl(var(--muted));cursor:pointer;font-size:1.1rem;display:flex;align-items:center;justify-content:center">&times;</button>
      </div>`;
    header.querySelector("#close-chat-modal-btn-inner").addEventListener("click", closeChatModal);
    header.querySelector("#new-chat-btn").addEventListener("click", handleNewChatSession);
    header.querySelector("#new-chat-btn").addEventListener("mouseenter", (e) => { e.target.closest("button").style.background = "hsl(214 90% 52% / 0.15)"; });
    header.querySelector("#new-chat-btn").addEventListener("mouseleave", (e) => { e.target.closest("button").style.background = "hsl(214 90% 52% / 0.08)"; });

    // ── Mobile sidebar toggle ──────────────────────────────
    const toggleBtn = header.querySelector("#toggle-chat-sidebar-btn");

    // ── Chat sidebar toggle ──────────────────────────────
    // State rõ ràng: sidebarVisible = sidebar đang hiện hay không
    let sidebarVisible = true;   // mặc định: hiện
    let isMobileMode = false;    // mobile = slide overlay, desktop = push layout

    const mq = window.matchMedia("(max-width: 780px)");

    function getSidebar() { return document.getElementById("chat-sidebar"); }
    function getOverlay() { return document.getElementById("chat-sidebar-overlay"); }

    function ensureOverlay(sidebar) {
      let overlay = getOverlay();
      if (!overlay) {
        overlay = document.createElement("div");
        overlay.id = "chat-sidebar-overlay";
        overlay.style.cssText = "position:absolute;inset:0;z-index:19;background:hsl(0 0% 0%/0.35);backdrop-filter:blur(2px);cursor:pointer;display:none;";
        overlay.addEventListener("click", () => showSidebar(false));
        sidebar.parentElement?.appendChild(overlay);
      }
      return overlay;
    }

    function updateToggleBtn(active) {
      toggleBtn.style.background = active ? "hsl(214 90% 52%/0.15)" : "hsl(var(--muted)/0.6)";
      toggleBtn.style.borderColor = active ? "hsl(214 90% 52%/0.5)" : "hsl(var(--border))";
      toggleBtn.style.color      = active ? "hsl(214 90% 52%)"      : "hsl(var(--foreground))";
    }

    function showSidebar(show) {
      const sidebar = getSidebar();
      if (!sidebar) return;
      sidebarVisible = show;
      updateToggleBtn(show);

      if (isMobileMode) {
        // Mobile: slide overlay
        const overlay = ensureOverlay(sidebar);
        sidebar.style.transform = show ? "translateX(0)" : "translateX(-100%)";
        overlay.style.display   = show ? "block" : "none";
      } else {
        // Desktop: push layout (hiện/ẩn hoàn toàn)
        sidebar.style.display = show ? "flex" : "none";
        const newChatBtn = header.querySelector("#new-chat-btn");
        if (newChatBtn) newChatBtn.style.display = show ? "flex" : "none";
      }
    }

    function applyMode(mobile) {
      isMobileMode = mobile;
      const sidebar = getSidebar();
      if (!sidebar) return;
      const newChatBtn = header.querySelector("#new-chat-btn");

      if (mobile) {
        // Mobile: sidebar float absolute, ẩn mặc định
        sidebar.style.cssText = `
          position:absolute;top:0;left:0;bottom:0;z-index:20;
          width:240px;min-width:240px;
          border-right:1px solid hsl(var(--border));
          display:flex;flex-direction:column;overflow:hidden;
          background:hsl(var(--card));
          transform:translateX(-100%);
          transition:transform 0.25s cubic-bezier(0.4,0,0.2,1);
          box-shadow:4px 0 24px hsl(0 0% 0%/0.15);
        `;
        sidebar.parentElement && (sidebar.parentElement.style.position = "relative");
        if (newChatBtn) newChatBtn.style.display = "flex";
        sidebarVisible = false;
        updateToggleBtn(false);
        const ov = getOverlay(); if (ov) ov.style.display = "none";
      } else {
        // Desktop: sidebar tĩnh, luôn hiện khi init
        sidebar.style.cssText = `
          width:220px;min-width:220px;
          border-right:1px solid hsl(var(--border));
          display:flex;flex-direction:column;overflow:hidden;
          background:hsl(var(--muted)/0.4);backdrop-filter:blur(8px);
          transform:none;transition:none;position:static;
        `;
        if (newChatBtn) newChatBtn.style.display = "flex";
        sidebarVisible = true;
        updateToggleBtn(false);
        const ov = getOverlay(); if (ov) ov.style.display = "none";
      }
    }

    toggleBtn.addEventListener("click", () => showSidebar(!sidebarVisible));

    window._chatCloseSidebarOnSelect = () => {
      if (isMobileMode && sidebarVisible) showSidebar(false);
    };

    mq.addEventListener("change", (e) => applyMode(e.matches));
    // Khung chat (#chat-sidebar) được dựng ở dưới, dựng xong mới áp chế độ được
    window._chatApplyMode = () => applyMode(mq.matches);
    // ─────────────────────────────────────────────────────
  }

  // Body → 2 cột
  const body = elements.chatModal.querySelector(".modal-body");
  if (body) {
    body.className = "";
    body.style.cssText = "flex:1;display:flex;min-height:0;overflow:hidden;padding:0;gap:0;";
    body.innerHTML = `
      <!-- ── SIDEBAR ── -->
      <div id="chat-sidebar" style="
        width:220px;min-width:220px;border-right:1px solid hsl(var(--border));
        display:flex;flex-direction:column;overflow:hidden;
        background:hsl(var(--muted)/0.4);backdrop-filter:blur(8px);">
        <div style="padding:12px 14px 8px;border-bottom:1px solid hsl(var(--border)/0.5)">
          <span style="font-size:0.68rem;font-weight:700;text-transform:uppercase;letter-spacing:0.1em;color:hsl(var(--muted-foreground))">Lịch Sử Chat</span>
        </div>
        <div id="chat-sessions-list" style="flex:1;overflow-y:auto;padding:6px;">
          <div style="text-align:center;padding:1.5rem 1rem;color:hsl(var(--muted-foreground));font-size:0.8rem">Đang tải...</div>
        </div>
      </div>

      <!-- ── MAIN AREA ── -->
      <div id="chat-main-area" style="flex:1;display:flex;flex-direction:column;min-width:0;overflow:hidden;">
        <div id="chat-messages-area" style="
          flex:1;overflow-y:auto;padding:1.25rem 1.5rem;
          display:flex;flex-direction:column;gap:1rem;">
        </div>
        <div style="padding:0.75rem 1rem;border-top:1px solid hsl(var(--border)/0.5);background:hsl(var(--background)/0.8);backdrop-filter:blur(8px);">
          <div style="display:flex;gap:0.5rem;align-items:flex-end;background:hsl(var(--muted)/0.5);border:1.5px solid hsl(var(--border));border-radius:14px;padding:8px 10px;">
            <textarea id="chat-input-new" placeholder="Nhập tin nhắn của bạn..." rows="1" maxlength="500" style="
              flex:1;border:none;background:transparent;resize:none;outline:none;
              font-family:inherit;font-size:0.9rem;line-height:1.5;max-height:120px;
              color:hsl(var(--foreground));padding:0;"></textarea>
            <button id="send-chat-btn-new" style="
              width:36px;height:36px;border-radius:10px;border:none;cursor:pointer;flex-shrink:0;
              background:linear-gradient(135deg,hsl(214 90% 52%),hsl(225 85% 60%));
              display:flex;align-items:center;justify-content:center;
              box-shadow:0 3px 10px rgba(29,110,234,0.35);transition:all 0.2s">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.5"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
            </button>
          </div>
          <div class="chat-goi-y" style="text-align:center;margin-top:6px;font-size:0.68rem;color:hsl(var(--muted-foreground))">Enter để gửi · Shift+Enter xuống dòng</div>
        </div>
      </div>`;

    window._chatApplyMode?.();

    // Bind send events
    const newInput = body.querySelector("#chat-input-new");
    const newSendBtn = body.querySelector("#send-chat-btn-new");
    elements.chatInput = newInput;
    elements.sendChatBtn = newSendBtn;

    if (newInput) {
      newInput.addEventListener("keypress", (e) => {
        if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSendMessage(); }
      });
      newInput.addEventListener("input", function () {
        this.style.height = "auto";
        this.style.height = Math.min(this.scrollHeight, 120) + "px";
      });
    }
    if (newSendBtn) {
      newSendBtn.addEventListener("click", handleSendMessage);
      newSendBtn.addEventListener("mouseenter", (e) => e.currentTarget.style.transform = "scale(1.08)");
      newSendBtn.addEventListener("mouseleave", (e) => e.currentTarget.style.transform = "scale(1)");
    }
  }

  // Ẩn footer gốc
  const footer = elements.chatModal.querySelector(".modal-footer");
  if (footer) footer.style.display = "none";
}

// ── SESSIONS ──────────────────────────────────────────────

async function loadChatSessions() {
  try {
    const res = await fetch(`${BACKEND_API_URL}/ai/sessions`, {
      headers: { Authorization: `Bearer ${currentUser.token}` },
    });
    if (res.ok) chatSessions = (await res.json()).sessions || [];
    else chatSessions = [];
  } catch { chatSessions = []; }
  renderSessionsSidebar();
}

function renderSessionsSidebar() {
  const list = document.getElementById("chat-sessions-list");
  if (!list) return;
  list.innerHTML = "";
  if (chatSessions.length === 0) {
    list.innerHTML = `
      <div style="text-align:center;padding:2rem 1rem;color:hsl(var(--muted-foreground))">
        <div style="font-size:2.5rem;margin-bottom:0.5rem">💬</div>
        <div style="font-size:0.78rem;line-height:1.5">Chưa có cuộc<br>trò chuyện nào</div>
      </div>`; return;
  }
  chatSessions.forEach((session) => {
    const isActive = session.id === activeSessionId;
    const item = document.createElement("div");
    item.dataset.sessionId = session.id;
    item.style.cssText = `
      display:flex;align-items:center;gap:6px;padding:8px 10px;border-radius:10px;
      cursor:pointer;margin-bottom:3px;transition:all 0.15s;position:relative;
      background:${isActive ? "hsl(214 90% 52% / 0.12)" : "transparent"};
      border:1px solid ${isActive ? "hsl(214 90% 52% / 0.25)" : "transparent"};`;
    const date = new Date(session.updated_at).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" });
    item.innerHTML = `
      <div style="flex:1;min-width:0">
        <div style="font-size:0.8rem;font-weight:${isActive ? "600" : "500"};color:hsl(var(--foreground));white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.4">${escHtml(session.title)}</div>
        <div style="font-size:0.68rem;color:hsl(var(--muted-foreground));margin-top:1px">${date} · ${Math.floor(session.message_count / 2)} tin</div>
      </div>
      <button class="session-del-btn" title="Xóa" style="
        width:22px;height:22px;border-radius:6px;border:none;background:transparent;
        color:hsl(var(--muted-foreground));cursor:pointer;display:flex;align-items:center;
        justify-content:center;opacity:0;transition:opacity 0.15s;flex-shrink:0">
        <svg style="width:11px;height:11px" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M9 6V4h6v2"/></svg>
      </button>`;
    item.addEventListener("mouseenter", () => {
      if (session.id !== activeSessionId) item.style.background = "hsl(var(--muted))";
      item.querySelector(".session-del-btn").style.opacity = "1";
    });
    item.addEventListener("mouseleave", () => {
      if (session.id !== activeSessionId) item.style.background = "transparent";
      item.querySelector(".session-del-btn").style.opacity = "0";
    });
    item.addEventListener("click", (e) => {
      if (!e.target.closest(".session-del-btn")) loadSessionMessages(session.id);
    });
    item.querySelector(".session-del-btn").addEventListener("click", (e) => {
      e.stopPropagation();
      handleDeleteSession(session.id);
    });
    list.appendChild(item);
  });
}

function highlightActiveSession(sessionId) {
  const items = document.querySelectorAll("#chat-sessions-list > div[data-session-id]");
  items.forEach(item => {
    const isActive = item.dataset.sessionId === sessionId;
    item.style.background = isActive ? "hsl(214 90% 52% / 0.12)" : "transparent";
    item.style.border = `1px solid ${isActive ? "hsl(214 90% 52% / 0.25)" : "transparent"}`;
    const title = item.querySelector("div > div:first-child");
    if (title) title.style.fontWeight = isActive ? "600" : "500";
  });
}

async function loadSessionMessages(sessionId) {
  activeSessionId = sessionId;
  activeSessionMessages = []; // reset ngay để tránh history cũ lẫn vào session mới
  highlightActiveSession(sessionId);
  // Đóng sidebar trên mobile khi chọn session
  if (typeof window._chatCloseSidebarOnSelect === "function") window._chatCloseSidebarOnSelect();
  const messagesArea = getChatMessagesArea();
  if (!messagesArea) return;
  messagesArea.innerHTML = `<div style="text-align:center;padding:2rem;color:hsl(var(--muted-foreground));font-size:0.85rem;margin:auto">Đang tải tin nhắn...</div>`;
  try {
    const res = await fetch(`${BACKEND_API_URL}/ai/sessions/${sessionId}`, {
      headers: { Authorization: `Bearer ${currentUser.token}` },
    });
    if (res.ok) {
      const data = await res.json();
      activeSessionMessages = data.messages || [];
      renderMessages(activeSessionMessages);
    }
  } catch { messagesArea.innerHTML = `<div style="text-align:center;padding:2rem;color:#ef4444">Lỗi tải tin nhắn.</div>`; }
}

function renderMessages(messages) {
  const messagesArea = getChatMessagesArea();
  if (!messagesArea) return;
  messagesArea.innerHTML = "";
  if (messages.length === 0) { showEmptyChatState(); return; }
  messages.forEach(msg => appendMessageToArea(msg.role === "user" ? "user" : "bot", msg.content));
  scrollToBottomOfChat();
}

function showEmptyChatState() {
  const messagesArea = getChatMessagesArea();
  if (!messagesArea) return;
  messagesArea.innerHTML = `
    <div style="margin:auto;text-align:center;padding:2rem 1.5rem;max-width:380px">
      <div style="font-size:3.5rem;margin-bottom:1rem;filter:drop-shadow(0 4px 12px rgba(29,110,234,0.2))">🤖</div>
      <div style="font-weight:700;font-size:1rem;margin-bottom:0.5rem;color:hsl(var(--foreground))">VocabFlow AI Coach</div>
      <div style="font-size:0.85rem;color:hsl(var(--muted-foreground));margin-bottom:1.5rem;line-height:1.6">${INITIAL_BOT_MESSAGE}</div>
      <div style="display:flex;flex-wrap:wrap;gap:0.5rem;justify-content:center">
        ${["Giải thích từ 'ephemeral'","Cách dùng Present Perfect","Phân tích câu của tôi","Gợi ý từ vựng IELTS"].map(s =>
          `<button onclick="handleQuickSuggestion(this.textContent)" style="
            padding:6px 12px;border-radius:20px;border:1.5px solid hsl(214 90% 52% / 0.3);
            background:hsl(214 90% 52% / 0.06);color:hsl(214 90% 52%);
            font-size:0.78rem;font-weight:500;cursor:pointer;transition:all 0.2s;font-family:inherit"
          onmouseover="this.style.background='hsl(214 90% 52% / 0.15)'"
          onmouseout="this.style.background='hsl(214 90% 52% / 0.06)'">${s}</button>`
        ).join("")}
      </div>
    </div>`;
}

window.handleQuickSuggestion = function(text) {
  const input = document.getElementById("chat-input-new") || elements.chatInput;
  if (input) { input.value = text; input.focus(); }
};

async function handleNewChatSession() {
  activeSessionId = null;
  activeSessionMessages = [];
  highlightActiveSession(null);
  showEmptyChatState();
  const input = document.getElementById("chat-input-new") || elements.chatInput;
  if (input) { input.value = ""; input.style.height = "auto"; input.focus(); }
}

async function handleDeleteSession(sessionId) {
  if (!confirm("Xóa cuộc trò chuyện này?")) return;
  try {
    const res = await fetch(`${BACKEND_API_URL}/ai/sessions/${sessionId}`, {
      method: "DELETE", headers: { Authorization: `Bearer ${currentUser.token}` },
    });
    if (res.ok) {
      chatSessions = chatSessions.filter(s => s.id !== sessionId);
      if (activeSessionId === sessionId) {
        activeSessionId = null; activeSessionMessages = [];
        chatSessions.length > 0 ? await loadSessionMessages(chatSessions[0].id) : showEmptyChatState();
      }
      renderSessionsSidebar();
    }
  } catch { alert("Lỗi kết nối khi xóa."); }
}

// ── MESSAGES ──────────────────────────────────────────────

function formatAiText(text) {
  if (!text) return "";
  // M13-FIX: escape HTML entities trước khi apply markdown — ngăn XSS từ AI response
  let f = text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
  // Áp dụng markdown formatting SAU khi đã escape
  f = f.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
  f = f.replace(/\*(.*?)\*/g, "<em>$1</em>");
  f = f.replace(/^[\*\-]\s+(.*)$/gm, `<div style="padding-left:1em;margin:2px 0">• $1</div>`);
  f = f.replace(/\n/g, "<br>");
  return f;
}

function appendMessageToArea(sender, text) {
  const messagesArea = getChatMessagesArea();
  if (!messagesArea) return;
  const isUser = sender === "user";
  const div = document.createElement("div");
  div.style.cssText = `
    display:flex;gap:0.6rem;
    justify-content:${isUser ? "flex-end" : "flex-start"};
    align-items:flex-end;`;
  const content = isUser ? escHtml(text) : formatAiText(text);
  if (!isUser) {
    div.innerHTML = `
      <div style="width:28px;height:28px;border-radius:8px;background:linear-gradient(135deg,hsl(214 90% 52%),hsl(225 85% 60%));display:flex;align-items:center;justify-content:center;flex-shrink:0;margin-bottom:2px">
        <span style="font-size:0.75rem">🤖</span>
      </div>
      <div style="
        max-width:var(--chat-bong,72%);background:hsl(var(--muted));border:1px solid hsl(var(--border)/0.5);
        border-radius:16px 16px 16px 4px;padding:10px 14px;
        font-size:0.875rem;line-height:1.65;color:hsl(var(--foreground));
        box-shadow:0 1px 4px rgba(0,0,0,0.06)">${content}</div>`;
  } else {
    div.innerHTML = `
      <div style="
        max-width:var(--chat-bong,72%);background:linear-gradient(135deg,hsl(214 90% 52%),hsl(225 85% 60%));
        border-radius:16px 16px 4px 16px;padding:10px 14px;
        font-size:0.875rem;line-height:1.65;color:white;
        box-shadow:0 2px 8px rgba(29,110,234,0.25)">${content}</div>`;
  }
  messagesArea.appendChild(div);
  scrollToBottomOfChat();
}

function appendTypingIndicator() {
  const messagesArea = getChatMessagesArea();
  if (!messagesArea) return null;
  const div = document.createElement("div");
  div.className = "typing-indicator-wrapper";
  div.style.cssText = "display:flex;gap:0.6rem;align-items:flex-end;";
  div.innerHTML = `
    <div style="width:28px;height:28px;border-radius:8px;background:linear-gradient(135deg,hsl(214 90% 52%),hsl(225 85% 60%));display:flex;align-items:center;justify-content:center;flex-shrink:0;margin-bottom:2px">
      <span style="font-size:0.75rem">🤖</span>
    </div>
    <div style="background:hsl(var(--muted));border:1px solid hsl(var(--border)/0.5);border-radius:16px 16px 16px 4px;padding:12px 16px;display:flex;gap:5px;align-items:center;">
      <div style="width:7px;height:7px;border-radius:50%;background:hsl(var(--muted-foreground));animation:typing-bounce 1.2s infinite 0s"></div>
      <div style="width:7px;height:7px;border-radius:50%;background:hsl(var(--muted-foreground));animation:typing-bounce 1.2s infinite 0.2s"></div>
      <div style="width:7px;height:7px;border-radius:50%;background:hsl(var(--muted-foreground));animation:typing-bounce 1.2s infinite 0.4s"></div>
    </div>`;
  messagesArea.appendChild(div);
  // Inject animation if not present
  if (!document.getElementById("typing-keyframe")) {
    const style = document.createElement("style");
    style.id = "typing-keyframe";
    style.textContent = `@keyframes typing-bounce { 0%,80%,100%{transform:translateY(0);opacity:.5} 40%{transform:translateY(-5px);opacity:1} }`;
    document.head.appendChild(style);
  }
  scrollToBottomOfChat();
  return div;
}

// ── LEGACY CHAT HELPERS (compat) ───────────────────────────

function appendMessage(sender, text, shouldSave = true) {
  const messageDiv = document.createElement("div");
  messageDiv.className = `chat-message ${sender}`;
  const displayContent = sender === "bot" ? formatAiText(text) : escHtml(text);
  messageDiv.innerHTML = `<p>${displayContent}</p>`;
  if (elements.chatMessagesContainer)
    elements.chatMessagesContainer.appendChild(messageDiv);
  scrollToBottomOfChat();
}

async function handleClearChatHistory() {
  if (!currentUser) return;
  if (!confirm("Bạn có chắc muốn xóa toàn bộ lịch sử trò chuyện không?")) return;
  try {
    const res = await fetch(`${BACKEND_API_URL}/ai/history`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${currentUser.token}` },
    });
    if (res.ok) {
      activeSessionMessages = [];
      chatSessions = [];
      activeSessionId = null;
      chatLayoutRendered = false;
      await loadChatSessions();
      showEmptyChatState();
    } else {
      alert("Không thể xóa lịch sử. Vui lòng thử lại.");
    }
  } catch (e) {
    console.error("Lỗi xóa lịch sử chat:", e);
    alert("Lỗi kết nối server.");
  }
}

// ── SEND MESSAGE ──────────────────────────────────────────

async function handleSendMessage() {
  const chatInput = document.getElementById("chat-input-new") || elements.chatInput;
  if (!chatInput) return;
  const message = chatInput.value.trim();
  if (!message || !currentUser) return;

  // Clear input
  chatInput.value = ""; chatInput.style.height = "auto";

  // Tin đầu tiên: dọn lời chào trước khi hiện hội thoại
  if (activeSessionMessages.length === 0) { const area = getChatMessagesArea(); if (area) area.innerHTML = ""; }

  // Append user message
  appendMessageToArea("user", message);
  activeSessionMessages.push({ role: "user", content: message });

  // Show typing
  const typingIndicator = appendTypingIndicator();

  // Prepare history (last 20 messages to avoid token limit)
  const historyForApi = activeSessionMessages.slice(-20).slice(0, -1).map(m => ({
    role: m.role === "user" ? "user" : "assistant",
    content: m.content,
  }));

  try {
    const sendBtn = document.getElementById("send-chat-btn-new") || elements.sendChatBtn;
    if (sendBtn) sendBtn.disabled = true;

    const res = await fetch(`${BACKEND_API_URL}/ai/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${currentUser.token}` },
      body: JSON.stringify({
        user_message: message,
        session_id: activeSessionId,
        history: historyForApi,
      }),
    });

    if (typingIndicator) typingIndicator.remove();

    if (res.ok) {
      const data = await res.json();
      const botResponse = data.response;
      const newSessionId = data.session_id;

      // Cập nhật session_id nếu là session mới
      const wasNewSession = !activeSessionId;
      if (newSessionId) activeSessionId = newSessionId;

      appendMessageToArea("bot", botResponse);
      activeSessionMessages.push({ role: "assistant", content: botResponse });

      // Nếu là session mới → refresh sidebar để hiện title mới
      if (wasNewSession) {
        await loadChatSessions();
      } else {
        // Cập nhật thời gian session hiện tại trong danh sách local
        const sessionIdx = chatSessions.findIndex(s => s.id === activeSessionId);
        if (sessionIdx !== -1) {
          chatSessions[sessionIdx].updated_at = new Date().toISOString();
          chatSessions[sessionIdx].message_count += 2;
          // Sort by updated_at
          chatSessions.sort((a, b) => new Date(b.updated_at) - new Date(a.updated_at));
          renderSessionsSidebar();
        }
      }
      highlightActiveSession(activeSessionId);
    } else {
      const errData = await res.json();
      appendMessageToArea("bot", `⚠️ Lỗi: ${errData.msg || "Không thể kết nối đến AI."}`);
    }
  } catch (e) {
    if (typingIndicator) typingIndicator.remove();
    appendMessageToArea("bot", "⚠️ Lỗi kết nối đến server. Vui lòng thử lại.");
    console.error("Chat error:", e);
  } finally {
    const sendBtn = document.getElementById("send-chat-btn-new") || elements.sendChatBtn;
    if (sendBtn) sendBtn.disabled = false;
    const input = document.getElementById("chat-input-new") || elements.chatInput;
    if (input) input.focus();
  }
}
