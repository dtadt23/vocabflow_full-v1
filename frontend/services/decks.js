// =========================================================
// DATA PERSISTENCE
// =========================================================
function saveDataToStorage() {
  const progressToSave = {};
  for (const deckId in progress) {
    if (progress[deckId] && progress[deckId].learnedWords) {
      progressToSave[deckId] = {
        learnedWords:  Array.from(progress[deckId].learnedWords),
        reviewNeeded:  Array.from(progress[deckId].reviewNeeded || []),
      };
    }
  }
  if (!currentUser) {
    localStorage.setItem("vocabflow_decks",    JSON.stringify(decks));
    localStorage.setItem("vocabflow_progress", JSON.stringify(progressToSave));
  }
}

// ─── Lấy tất cả từ đang cần xem lại (từ mọi bộ từ) ───────────────────────
function getReviewNeededWords() {
  const result = [];
  for (const deck of decks) {
    const p = progress[deck.id];
    if (!p || !p.reviewNeeded || p.reviewNeeded.size === 0) continue;
    for (const wordId of p.reviewNeeded) {
      const word = (deck.words || []).find(w => w.id === wordId);
      if (word) result.push({ ...word, deckId: deck.id, deckName: deck.name });
    }
  }
  return result;
}
window.getReviewNeededWords = getReviewNeededWords;

async function loadDataFromStorage() {
  const storedToken = localStorage.getItem("vocabflow_authToken");
  const storedUser = localStorage.getItem("vocabflow_currentUser");
  if (storedToken && storedUser) {
    try {
      const parsedUser = JSON.parse(storedUser);
      parsedUser.token = storedToken;
      currentUser = parsedUser;
      window.currentUser = currentUser; // expose ra window cho các script khác
      const decksResponse = await fetch(`${BACKEND_API_URL}/decks`, {
        headers: { Authorization: `Bearer ${currentUser.token}` },
      });
      if (decksResponse.ok) {
        const decksData = await decksResponse.json();
        decks = decksData.decks || [];
        const lastActiveId = localStorage.getItem("vocabflow_lastActiveDeck");
        if (lastActiveId && decks.some(d => d.id === lastActiveId)) activeDeckId = lastActiveId;
        else if (decks.length > 0) activeDeckId = decks[0].id;
      } else if (decksResponse.status === 401) {
        handleLogout(true); return;
      }
      // Fetch profile (bao gồm avatar) từ server
      try {
        const meRes = await fetch(`${BACKEND_API_URL}/user/me`, {
          headers: { Authorization: `Bearer ${currentUser.token}` },
        });
        if (meRes.ok) {
          const meData = await meRes.json();
          if (meData.theme) applyTheme(meData.theme);
          if (meData.avatar_url) {
            const base = BACKEND_API_URL.replace(/\/api$/, '');
            currentUser.avatar_url = base + meData.avatar_url + '?t=' + Date.now();
          } else {
            currentUser.avatar_url = null;
          }
          window.currentUser = currentUser;
          // Gọi loadAvatar ngay sau khi có avatar_url — không chờ updateAuthUI
          if (typeof window.loadAvatar === 'function') {
            window.loadAvatar(currentUser.username || '');
          }
        }
      } catch(e) { /* bỏ qua nếu lỗi mạng */ }
      const progRes = await fetch(`${BACKEND_API_URL}/progress`, {
        headers: { Authorization: `Bearer ${currentUser.token}` },
      });
      if (progRes.ok) {
        const progData = await progRes.json();
        progress = {};
        for (const dId in progData.progress) {
          progress[dId] = {
            learnedWords: new Set(progData.progress[dId].learnedWords || []),
            reviewNeeded: new Set(progData.progress[dId].reviewNeeded  || []),
          };
        }
      }
    } catch (e) { console.warn("⚠️ Lỗi kết nối API.", e); }
  }
  if (decks.length === 0) {
    const localDecks = localStorage.getItem("vocabflow_decks");
    decks = localDecks ? JSON.parse(localDecks) : [...defaultDecks];
    if (decks.length > 0 && !activeDeckId) activeDeckId = decks[0].id;
  }

  // Khôi phục reviewNeeded từ localStorage (cho user chưa đăng nhập)
  if (!currentUser) {
    const rawProg = localStorage.getItem("vocabflow_progress");
    if (rawProg) {
      try {
        const parsed = JSON.parse(rawProg);
        for (const dId in parsed) {
          if (!progress[dId]) progress[dId] = { learnedWords: new Set(), reviewNeeded: new Set() };
          progress[dId].learnedWords = new Set(parsed[dId].learnedWords || []);
          progress[dId].reviewNeeded = new Set(parsed[dId].reviewNeeded  || []);
        }
      } catch {}
    }
  }
}

async function handleShareDeck(deckId) {
  if (!currentUser) { alert("Vui lòng đăng nhập để chia sẻ bộ từ."); return; }
  if (!confirm("Bạn có chắc chắn muốn gửi yêu cầu chia sẻ bộ từ này lên Thư viện Cộng đồng?")) return;
  try {
    const response = await fetch(`${BACKEND_API_URL}/decks/submit/${deckId}`, {
      method: "POST", headers: { Authorization: `Bearer ${currentUser.token}` }
    });
    const data = await response.json();
    alert(response.ok ? data.msg : "Lỗi: " + data.msg);
  } catch { alert("Không thể kết nối đến server."); }
}

// =========================================================
// DECK RENDERING
// =========================================================
function renderDeckList(filteredDecks = null) {
  // Expose ra window cho Pronunciation module
  window.__decks_ref        = decks;
  window.__activeDeckId_ref = activeDeckId;
  if (!elements.deckList) return;
  elements.deckList.innerHTML = "";
  const listToRender = filteredDecks || decks;
  if (listToRender.length === 0) {
    elements.deckList.innerHTML = '<p style="text-align:center;color:#94a3b8;font-size:0.8rem;padding:10px">Không tìm thấy kết quả.</p>';
    return;
  }
  listToRender.forEach((deck) => {
    const item = document.createElement("div");
    item.className = "deck-item" + (deck.id === activeDeckId ? " active" : "");
    item.innerHTML = `
      <span title="${escHtml(deck.name)}">${escHtml(deck.name)}</span>
      <div class="deck-item-actions">
        <button class="deck-action-btn share-btn" title="Chia sẻ"><i class="fa-solid fa-share-nodes"></i></button>
        <button class="deck-action-btn edit-btn"><i class="fa-solid fa-pen"></i></button>
        <button class="deck-action-btn delete-btn"><i class="fa-solid fa-trash"></i></button>
      </div>`;
    item.addEventListener("click", () => handleSelectDeck(deck.id));
    item.querySelector(".share-btn").onclick = (e) => { e.stopPropagation(); handleShareDeck(deck.id); };
    item.querySelector(".edit-btn").onclick = (e) => { e.stopPropagation(); handleEditDeck(deck.id); };
    item.querySelector(".delete-btn").onclick = (e) => { e.stopPropagation(); handleDeleteDeck(deck.id); };
    elements.deckList.appendChild(item);
  });
}

function updateDisplay() {
  // Nếu đang học bộ từ nhóm thì dùng activeGroupDeck, không dùng decks[]
  const activeDeck = groupStudyMode && activeGroupDeck
    ? activeGroupDeck
    : decks.find((d) => d.id === activeDeckId);
  if (!activeDeck || activeDeck.words.length === 0) { showPlaceholder(true); return; }
  showLearningContent();
  const word = activeDeck.words[currentIndex];
  const deckProgress = progress[activeDeck.id] || { learnedWords: new Set() };
  const total = activeDeck.words.length, learned = deckProgress.learnedWords.size;

  // Đổi màu flashcard theo index từ — mỗi từ 1 màu, lặp 0–9
  if (elements.flashcard) {
    elements.flashcard.setAttribute('data-color-index', currentIndex % 10);
  }

  elements.wordText.textContent = word.word;
  // từ dài nhất trên thẻ: CSS điện thoại thu chữ theo số này để không cắt đôi từ
  elements.wordText.style.setProperty('--dai', Math.max(10, ...String(word.word).split(/\s+/).map(x => x.length)));
  elements.wordIpa.textContent = word.ipa || "";
  const typeBadge = document.getElementById("word-type-badge");
  if (typeBadge) { typeBadge.textContent = word.type || ""; typeBadge.style.display = word.type ? "inline-block" : "none"; }
  elements.meaningText.textContent = word.meaning;
  elements.exampleBox.innerHTML = `
    ${word.example?.en ? `<p class="example-text example-en" lang="en">"${escHtml(word.example.en)}"</p>` : ""}
    ${word.example?.vi ? `<p class="example-text example-vi" lang="vi">"${escHtml(word.example.vi)}"</p>` : ""}`;
  const sessionPerc = total > 0 ? Math.round(((currentIndex + 1) / total) * 100) : 0;
  const learnedPerc = total > 0 ? Math.round((learned / total) * 100) : 0;
  elements.sessionProgress.style.width = `${sessionPerc}%`;
  elements.learnedProgress.style.width = `${learnedPerc}%`;
  elements.sessionPercentage.textContent = `${sessionPerc}%`;
  elements.learnedPercentage.textContent = `${learnedPerc}%`;
  elements.currentWord.textContent = currentIndex + 1;
  elements.totalWords.textContent = total;
  elements.currentIndicator.textContent = currentIndex + 1;
  elements.totalIndicator.textContent = total;
  elements.reviewedCount.textContent = currentIndex + 1;
  elements.learnedCount.textContent = learned;
  elements.remainingCount.textContent = total - learned;
  elements.wordListBadge.textContent = `${total} từ`;
  elements.prevBtn.disabled = currentIndex === 0;
  elements.nextBtn.disabled = currentIndex === total - 1;
  elements.completionMessage.classList.toggle("show", learned === total && total > 0);
  renderWordList();
  renderProgressDots();
}

function renderWordList() {
  const activeDeck = (groupStudyMode && activeGroupDeck)
    ? activeGroupDeck
    : decks.find((d) => d.id === activeDeckId);
  if (!activeDeck) { elements.wordList.innerHTML = ''; elements.wordListBadge.textContent = "0 từ"; return; }
  const deckId = activeDeck.id;
  const deckProgress = progress[deckId] || { learnedWords: new Set() };
  elements.wordList.innerHTML = "";
  activeDeck.words.forEach((word, index) => {
    const item = document.createElement("div");
    item.className = "word-item";
    let status = "pending";
    if (deckProgress.learnedWords.has(word.id)) status = "learned";
    else if (index === currentIndex) status = "current";
    else if (index < currentIndex) status = "reviewed";
    item.classList.add(status);
    let iconHtml = status === "learned"
      ? `<svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 6 9 17l-5-5"/></svg>`
      : status === "current"
      ? `<svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/></svg>`
      : `<div style="width:1rem;height:1rem;border-radius:50%;border:2px solid rgba(0,0,0,0.15)"></div>`;
    item.innerHTML = `
      <div class="word-status-icon">${iconHtml}</div>
      <div class="word-content">
        <p class="word-title" lang="en">${escHtml(word.word)}</p>
        <p class="word-meaning" lang="vi">${escHtml(word.meaning)}</p>
      </div>
      <span class="word-number">${index + 1}</span>`;
    item.addEventListener("click", () => { currentIndex = index; if (isFlipped) flipCard(); updateDisplay(); });
    elements.wordList.appendChild(item);
  });
}

function renderProgressDots() {
  const activeDeck = (groupStudyMode && activeGroupDeck)
    ? activeGroupDeck
    : decks.find((d) => d.id === activeDeckId);
  if (!activeDeck) { elements.progressDots.innerHTML = ""; return; }
  const deckProgress = progress[activeDeck.id] || { learnedWords: new Set() };
  elements.progressDots.innerHTML = "";
  activeDeck.words.forEach((word, index) => {
    const dot = document.createElement("div");
    dot.className = "progress-dot";
    if (index === currentIndex) dot.classList.add("current");
    else if (deckProgress.learnedWords.has(word.id)) dot.classList.add("completed");
    dot.addEventListener("click", () => { currentIndex = index; if (isFlipped) flipCard(); updateDisplay(); });
    elements.progressDots.appendChild(dot);
  });
}

function showPlaceholder(isDeckEmpty = false) {
  elements.learningContent.classList.remove("visible");
  elements.placeholder.classList.remove("hidden");
  elements.progressCard.style.display = "none";
  elements.wordListCard.style.display = "none";
  elements.placeholder.innerHTML = isDeckEmpty
    ? `<h2>Bộ từ này trống.</h2><p>Vui lòng chỉnh sửa để thêm từ.</p>`
    : `<h2>Chào mừng đến với VocabFlow!</h2><p>Chọn một bộ từ để bắt đầu học, hoặc tạo một bộ từ mới.</p>`;
}

function showLearningContent() {
  elements.learningContent.classList.add("visible");
  elements.placeholder.classList.add("hidden");
  elements.progressCard.style.display = "block";
  elements.wordListCard.style.display = "block";
}


// =========================================================
// DECK MANAGEMENT
// =========================================================
function handleSelectDeck(deckId) {
  if (activeDeckId === deckId && !groupStudyMode) return;
  activeDeckId = deckId;
  localStorage.setItem("vocabflow_lastActiveDeck", deckId);
  currentIndex = 0; isFlipped = false;
  if (elements.flashcard) elements.flashcard.classList.remove("flipped");
  const selectedDeck = decks.find(d => d.id === deckId);
  // Chuyển sang deck cá nhân → thoát group study mode
  groupStudyMode = false; groupStudyDeck = null; groupStudyGroupId = null; activeGroupDeck = null;
  // Đóng dropdown khi chọn deck
  deckPanelOpen = false;
  const panel   = document.getElementById('deck-dropdown-panel');
  const chevron = document.getElementById('deck-panel-chevron');
  if (panel)   panel.style.display    = 'none';
  if (chevron) chevron.style.transform = '';
  updateActiveDeckLabel();
  renderDeckList();
  updateDisplay();
}

function openModal(id)  { const el = document.getElementById(id); if (el) el.classList.remove('hidden'); document.body.style.overflow = 'hidden'; }
function closeModal(id) { const el = document.getElementById(id); if (el) el.classList.add('hidden');    document.body.style.overflow = '';       }

function handleOpenDeckModal() {
  editingDeckId = null; aiPreviewWords = [];
  elements.wordPreviewContainer.classList.add("hidden");
  elements.wordCountInModal.textContent = "0 từ";
  elements.modalTitle.textContent = "Tạo Bộ Từ Mới";
  elements.deckNameInput.value = "";
  elements.wordInputsContainer.innerHTML = "";
  elements.quickImportText.value = "";
  addWordInputField(); addWordInputField(); addWordInputField();
  handleAiSourceChange();
  elements.deckModal.classList.remove("hidden");
}

function handleEditDeck(deckId) {
  editingDeckId = deckId; aiPreviewWords = [];
  elements.wordPreviewContainer.classList.add("hidden");
  const deck = decks.find((d) => d.id === deckId);
  if (!deck) return;
  elements.modalTitle.textContent = "Sửa Bộ Từ";
  elements.deckNameInput.value = deck.name;
  elements.wordInputsContainer.innerHTML = "";
  elements.quickImportText.value = "";
  elements.wordCountInModal.textContent = `${(deck.words || []).length} từ`;
  (deck.words || []).forEach((word) => addWordInputField(word));
  addWordInputField();
  handleAiSourceChange();
  elements.deckModal.classList.remove("hidden");
}

const isServerDeckId = (id) => /^[a-f0-9]{24}$/i.test(id || "");

async function handleDeleteDeck(deckId) {
  if (!confirm("Bạn có chắc chắn muốn xóa bộ từ này không?")) return;
  if (currentUser && isServerDeckId(deckId)) {
    try {
      const response = await fetch(`${BACKEND_API_URL}/decks/${deckId}`, {
        method: "DELETE", headers: { Authorization: `Bearer ${currentUser.token}` },
      });
      const data = await response.json();
      if (response.ok) {
        await loadDataFromStorage();
        if (activeDeckId === deckId) { activeDeckId = decks.length > 0 ? decks[0].id : null; localStorage.removeItem("vocabflow_lastActiveDeck"); }
        renderDeckList(); updateActiveDeckLabel(); updateDisplay();
      } else alert(`Lỗi khi xóa bộ từ: ${data.msg || "Không xác định"}`);
    } catch { alert("Không thể kết nối đến server để xóa bộ từ."); }
  } else {
    decks = decks.filter((d) => d.id !== deckId);
    if (progress[deckId]) delete progress[deckId];
    saveDataToStorage();
    if (activeDeckId === deckId) { activeDeckId = decks.length > 0 ? decks[0].id : null; }
    renderDeckList(); updateActiveDeckLabel(); updateDisplay();
  }
}

function handleCloseDeckModal() { elements.deckModal.classList.add("hidden"); document.body.style.overflow = ""; }

function addWordInputField(word = { word: "", type: "", ipa: "", meaning: "", example: { en: "", vi: "" } }) {
  const group = document.createElement("div");
  group.className = "word-input-group";
  const wordId = word.id || `word-${Date.now()}-${Math.random().toString(36).substring(2, 9)}`;
  const typeVal = word.type || "";
  const typeOptions = ["", "n.", "v.", "adj.", "adv.", "prep.", "conj.", "phr.", "int."]
    .map(t => `<option value="${t}" ${t === typeVal ? "selected" : ""}>${t || "Từ loại"}</option>`).join("");
  group.innerHTML = `
    <input type="hidden" class="word-id-input" value="${wordId}">
    <div class="word-input-field">
      <label>Từ</label><input type="text" placeholder="Từ tiếng Anh" class="word-input" value="${escHtml(word.word)}" lang="en">
      <label>Phiên âm IPA</label><input type="text" placeholder="/fəˈnɛtɪk/" class="ipa-input" value="${escHtml(word.ipa || "")}" lang="en">
    </div>
    <div class="word-input-field">
      <label>Từ loại</label><select class="type-input" style="padding:.4rem .6rem;border:1px solid var(--border);border-radius:6px;font-size:.85rem;background:var(--surface)">${typeOptions}</select>
      <label>Nghĩa</label><input type="text" placeholder="Nghĩa của từ" class="meaning-input" value="${escHtml(word.meaning)}" lang="vi">
    </div>
    <div class="word-input-field">
      <label>Ví dụ (Anh)</label><input type="text" placeholder="Câu ví dụ tiếng Anh" class="example-en-input" value="${escHtml(word.example?.en || "")}" lang="en">
      <label>Ví dụ (Việt)</label><input type="text" placeholder="Bản dịch tiếng Việt" class="example-vi-input" value="${escHtml(word.example?.vi || "")}" lang="vi">
    </div>
    <button class="remove-word-btn" title="Xóa Từ">&times;</button>`;
  group.querySelector(".remove-word-btn").addEventListener("click", () => {
    group.remove();
    elements.wordCountInModal.textContent = `${elements.wordInputsContainer.children.length} từ`;
  });
  elements.wordInputsContainer.appendChild(group);
  elements.wordCountInModal.textContent = `${elements.wordInputsContainer.children.length} từ`;
}

// =========================================================
// FLASHCARD LOGIC
// =========================================================
function flipCard() {
  isFlipped = !isFlipped;
  elements.flashcard.classList.toggle("flipped", isFlipped);
  elements.actionButtons.classList.toggle("show", isFlipped);
  elements.flipBackBtn.classList.toggle("show", isFlipped);
}

let globalFlashcardAudio = null;

function _speakWithBrowser(text) {
  if (!window.speechSynthesis) return;
  window.speechSynthesis.cancel();
  const utt = new SpeechSynthesisUtterance(text);
  utt.lang = "en-US";
  utt.rate = 0.9;
  window.speechSynthesis.speak(utt);
}

function handlePronunciation() {
  const activeDeck = (groupStudyMode && activeGroupDeck)
    ? activeGroupDeck
    : decks.find((d) => d.id === activeDeckId);
  if (!activeDeck || !activeDeck.words || activeDeck.words.length === 0) return;
  const word = activeDeck.words[currentIndex];
  if (!word || !word.word) return;
  if (globalFlashcardAudio) { globalFlashcardAudio.pause(); globalFlashcardAudio.src = ""; globalFlashcardAudio.load(); globalFlashcardAudio = null; }

  const btn = elements.pronunciationBtn;
  if (btn) btn.style.opacity = "0.4";
  const resetBtn = () => { if (btn) btn.style.opacity = "1"; };

  try {
    const voiceId = (currentUser && currentUser.preferred_voice) ? currentUser.preferred_voice : "en-US-AriaNeural";
    globalFlashcardAudio = new Audio(`${BACKEND_API_URL}/audio?text=${encodeURIComponent(word.word)}&voice=${voiceId}`);

    globalFlashcardAudio.onended = () => { resetBtn(); globalFlashcardAudio = null; };
    globalFlashcardAudio.onerror = () => {
      console.warn("Backend TTS không khả dụng, dùng Web Speech API.");
      resetBtn();
      globalFlashcardAudio = null;
      _speakWithBrowser(word.word);
    };

    globalFlashcardAudio.play().catch((err) => {
      console.warn("Audio play() thất bại:", err);
      resetBtn();
      globalFlashcardAudio = null;
      _speakWithBrowser(word.word);
    });
  } catch (e) {
    console.error("Lỗi phát âm:", e);
    resetBtn();
    _speakWithBrowser(word.word);
  }
}

async function handleMarkWord(status) {
  // Lấy deck đang active — nhóm hoặc cá nhân
  const activeDeck = (groupStudyMode && activeGroupDeck)
    ? activeGroupDeck
    : decks.find((d) => d.id === activeDeckId);
  if (!activeDeck || !activeDeck.words || activeDeck.words.length === 0) return;
  const deckId = activeDeck.id;
  const currentWord = activeDeck.words[currentIndex];
  if (!currentWord) return;
  if (!progress[deckId]) progress[deckId] = { learnedWords: new Set(), reviewNeeded: new Set() };
  if (!progress[deckId].reviewNeeded) progress[deckId].reviewNeeded = new Set();

  if (status === "learned") {
    progress[deckId].learnedWords.add(currentWord.id);
    progress[deckId].reviewNeeded.delete(currentWord.id);   // xóa khỏi "cần ôn" khi đã thuộc
  } else if (status === "review") {
    progress[deckId].learnedWords.delete(currentWord.id);
    progress[deckId].reviewNeeded.add(currentWord.id);      // ghi nhớ từ này cần ôn lại
  }
  if (currentUser) {
    try {
      if (!groupStudyMode) {
        // Bộ từ cá nhân
        const response = await fetch(`${BACKEND_API_URL}/progress/${deckId}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${currentUser.token}` },
          body: JSON.stringify({ word_id: currentWord.id, status }),
        });
        if (response.ok && status === "learned") { trackStudyActivity(); loadProgressViewData(); }
      } else if (groupStudyGroupId && groupStudyDeck) {
        // Bộ từ nhóm — lưu progress nhóm
        const res = await fetch(`${BACKEND_API_URL}/groups/${groupStudyGroupId}/progress/${groupStudyDeck.id}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${currentUser.token}` },
          body: JSON.stringify({ word_id: currentWord.id, status }),
        });
        if (res.ok && status === "learned") trackStudyActivity();
      }
    } catch { console.error("Error updating progress"); }
  }
  saveDataToStorage(); updateDisplay(); handleNext();
}

function _getActiveDeck() {
  return (groupStudyMode && activeGroupDeck)
    ? activeGroupDeck
    : decks.find((d) => d.id === activeDeckId);
}

function handleNext() {
  const activeDeck = _getActiveDeck();
  if (!activeDeck || activeDeck.words.length === 0) return;
  if (currentIndex < activeDeck.words.length - 1) currentIndex++;
  if (isFlipped) flipCard();
  updateDisplay();
}

function handlePrevious() {
  const activeDeck = _getActiveDeck();
  if (!activeDeck || activeDeck.words.length === 0) return;
  if (currentIndex > 0) currentIndex--;
  if (isFlipped) flipCard();
  updateDisplay();
}

function handleShuffle() {
  const activeDeck = _getActiveDeck();
  if (!activeDeck || activeDeck.words.length === 0) return;
  // H1-FIX: shuffle trên copy, không mutate mảng gốc
  // M9-FIX: với bộ từ nhóm chỉ xáo trong session, không ghi đè activeGroupDeck
  const shuffled = [...activeDeck.words];
  for (let i = shuffled.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
  }
  if (window.groupStudyMode && window.activeGroupDeck) {
    window.activeGroupDeck.words = shuffled; // session-only, không ảnh hưởng server
  } else {
    activeDeck.words = shuffled;
  }
  currentIndex = 0; isFlipped = false;
  elements.flashcard.classList.remove("flipped");
  elements.actionButtons.classList.remove("show");
  saveDataToStorage(); updateDisplay();
}

function handleReset() {
  if (!confirm("Đặt lại toàn bộ tiến độ cho bộ từ này?")) return;
  const activeDeck = _getActiveDeck();
  if (!activeDeck) return;

  // M1-FIX: đồng bộ reset lên server (nếu đã đăng nhập), không chỉ localStorage
  if (window.currentUser && window.currentUser.token && activeDeck.id) {
    const noi = groupStudyMode && activeGroupDeck
      ? `groups/${groupStudyGroupId}/progress/${activeDeck.id}` : `progress/${activeDeck.id}/reset`;
    fetch(`${BACKEND_API_URL}/${noi}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${window.currentUser.token}` },
    }).catch(err => console.warn("Reset server progress failed:", err));
  }

  if (progress[activeDeck.id]) {
    progress[activeDeck.id].learnedWords.clear();
    progress[activeDeck.id].reviewNeeded?.clear?.();
  }
  currentIndex = 0; isFlipped = false;
  elements.flashcard.classList.remove("flipped");
  elements.actionButtons.classList.remove("show");
  saveDataToStorage(); updateDisplay();
}

function handleKeyPress(e) {
  // Đang gõ chữ thì không bắt phím tắt
  if (e.target.closest?.("input, textarea, select, [contenteditable=true]")) return;
  const modalsOpen = !elements.deckModal.classList.contains("hidden") ||
    !elements.loginModal.classList.contains("hidden") ||
    !elements.registerModal.classList.contains("hidden") ||
    !elements.chatModal.classList.contains("hidden") ||
    !elements.reviewGameContainer.classList.contains("hidden");
  if (!modalsOpen) {
    if (e.key === " ") { e.preventDefault(); flipCard(); }
    else if (e.key === "ArrowLeft") handlePrevious();
    else if (e.key === "ArrowRight") handleNext();
    else if (e.key === "Enter" && isFlipped) handleMarkWord("learned");
    // Phím 1/2 như gợi ý trên màn hình, chỉ khi đang thấy thẻ từ
    else if ((e.key === "1" || e.key === "2") && !e.ctrlKey && !e.metaKey && !e.altKey && elements.flashcard.offsetParent
             && (document.getElementById("srs-overlay")?.classList.contains("hidden") ?? true))
      handleMarkWord(e.key === "2" ? "learned" : "review");
    else if (e.key === "Escape") { handleCloseDeckModal(); closeLoginModal(); closeRegisterModal(); closeChatModal(); document.body.style.overflow = ""; }
  }
}

// =========================================================
// SAVE DECK
// =========================================================
async function handleSaveDeck() {
  const name = elements.deckNameInput.value.trim();
  if (!name) { alert("Tên bộ từ là bắt buộc."); return; }
  const words = Array.from(elements.wordInputsContainer.querySelectorAll(".word-input-group"))
    .map((g) => ({
      id: g.querySelector(".word-id-input").value,
      word: g.querySelector(".word-input").value.trim(),
      type: g.querySelector(".type-input")?.value.trim() || "",
      ipa: g.querySelector(".ipa-input").value.trim(),
      meaning: g.querySelector(".meaning-input").value.trim(),
      example: { en: g.querySelector(".example-en-input").value.trim(), vi: g.querySelector(".example-vi-input").value.trim() },
    }))
    .filter((w) => w.word && w.meaning);
  if (words.length === 0) { alert("Vui lòng thêm ít nhất một từ."); return; }

  // ── Save bộ từ nhóm ──────────────────────────────────
  if (editingDeckId && editingDeckId.startsWith('GROUP:')) {
    const parts = editingDeckId.split(':'); // GROUP:groupId:deckId
    const groupId = parts[1], deckId = parts[2];
    if (!currentUser) { alert("Vui lòng đăng nhập."); return; }
    try {
      const res = await fetch(`${BACKEND_API_URL}/groups/${groupId}/decks/${deckId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${currentUser.token}` },
        body: JSON.stringify({ name, words })
      });
      const data = await res.json();
      if (res.ok) {
        alert("Đã cập nhật bộ từ nhóm!");
        handleCloseDeckModal();
        editingDeckId = null;
        loadGroupDecksToSidebar(); // reload group tab
        return;
      } else { alert(`Lỗi: ${data.msg}`); return; }
    } catch { alert("Không thể kết nối server."); return; }
  }

  // ── Save bộ từ thường ─────────────────────────────────
  const deckData = { name, words };
  let method = "POST", url = `${BACKEND_API_URL}/decks`;
  // Bộ mẫu chỉ có trên máy: sửa xong thì lưu thành bộ mới trên máy chủ
  if (editingDeckId && (!currentUser || isServerDeckId(editingDeckId))) { method = "PUT"; url = `${BACKEND_API_URL}/decks/${editingDeckId}`; }
  if (currentUser) {
    try {
      const res = await fetch(url, { method, headers: { "Content-Type": "application/json", Authorization: `Bearer ${currentUser.token}` }, body: JSON.stringify(deckData) });
      const data = await res.json();
      if (res.ok) {
        alert(data.msg || "Bộ từ đã được lưu!");
        await loadDataFromStorage();
        if (method === "POST" && data.deck) {   // vừa tạo thì mở luôn bộ đó
          activeDeckId = data.deck.id;
          localStorage.setItem("vocabflow_lastActiveDeck", activeDeckId);
        }
        currentIndex = 0; isFlipped = false;
        elements.flashcard.classList.remove("flipped"); elements.actionButtons.classList.remove("show");
        handleCloseDeckModal(); renderDeckList(); updateActiveDeckLabel(); updateDisplay();
        editingDeckId = null; return;
      } else alert(`Lỗi: ${data.msg || "Không xác định"}`);
    } catch { alert("Không thể kết nối đến server."); }
    return;   // chưa lưu được thì giữ nguyên cửa sổ, không giả vờ đã lưu
  }
  // Fallback local
  if (editingDeckId) {
    const i = decks.findIndex(d => d.id === editingDeckId);
    if (i > -1) decks[i] = { ...decks[i], name, words };
  } else {
    decks.push({ id: `deck-${Date.now()}`, name, words });
  }
  saveDataToStorage(); renderDeckList(); handleCloseDeckModal();
  if (editingDeckId === activeDeckId) { currentIndex = 0; isFlipped = false; elements.flashcard.classList.remove("flipped"); updateDisplay(); }
  else if (!activeDeckId && decks.length > 0) handleSelectDeck(decks[0].id);
  editingDeckId = null;
}
