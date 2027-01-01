/* ==========================================================================
   VocabFlow — script.js  |  Session-based AI Chat + Full App Logic
   ========================================================================== */


// =========================================================
// APPLICATION STATE
// =========================================================
const defaultDecks = [
  {
    id: "deck-default-1",
    name: "Từ Vựng Tiếng Anh Cơ Bản",
    words: [
      { id: "word-1", word: "Serendipity", ipa: "/ˌsɛrənˈdɪpəti/", meaning: "Sự tình cờ may mắn", example: { en: "Finding that old book was pure serendipity.", vi: "Tìm thấy cuốn sách cũ đó là một sự tình cờ may mắn." } },
      { id: "word-2", word: "Ephemeral", ipa: "/ɪˈfɛmərəl/", meaning: "Kéo dài rất ngắn, phù du", example: { en: "The beauty of cherry blossoms is ephemeral.", vi: "Vẻ đẹp của hoa anh đào thật phù du." } },
      { id: "word-3", word: "Ubiquitous", ipa: "/juːˈbɪkwɪtəs/", meaning: "Phổ biến khắp mọi nơi", example: { en: "Smartphones have become ubiquitous in modern society.", vi: "Điện thoại thông minh đã trở nên phổ biến khắp mọi nơi." } },
      { id: "word-4", word: "Mellifluous", ipa: "/məˈlɪfluəs/", meaning: "Ngọt ngào hoặc du dương", example: { en: "Her mellifluous voice captivated the entire audience.", vi: "Giọng hát du dương của cô ấy đã mê hoặc toàn bộ khán giả." } },
      { id: "word-5", word: "Cogent", ipa: "/ˈkoʊdʒənt/", meaning: "Rõ ràng, hợp lý và thuyết phục", example: { en: "She presented a cogent argument for renewable energy.", vi: "Cô ấy đã trình bày một lập luận chặt chẽ về năng lượng tái tạo." } },
    ],
  },
];

let decks = [];
let progress = {};
let activeDeckId = null;
let currentIndex = 0;
let isFlipped = false;
let editingDeckId = null;
let currentUser = null;
let _initDone = false; // flag để biết init() đã xong chưa
let currentView = (() => {
  try {
    const v = sessionStorage.getItem('vocabflow_view') || 'dashboard';
    // "group" là external page, không phải view của index.html → fallback dashboard
    const validViews = ['dashboard', 'review', 'wordlist', 'progress', 'settings', 'group', 'toeic'];
    return validViews.includes(v) ? v : 'dashboard';
  } catch { return 'dashboard'; }
})();
let _viewSetByUser = false; // user đã chủ động chọn tab trong khi init chưa xong

// =========================================================
// CHAT STATE — SESSION-BASED
// =========================================================
let chatSessions = [];
let activeSessionId = null;
let activeSessionMessages = [];
const INITIAL_BOT_MESSAGE = "Xin chào! Tôi là AI Coach của VocabFlow. Bạn muốn luyện tập về từ vựng hay ngữ pháp nào hôm nay?";
let chatLayoutRendered = false;

// =========================================================
// REVIEW STATE
// =========================================================
let reviewMode = null;
let reviewDeckId = null;
let reviewWordList = [];

// ── Group Study State ─────────────────────────────────────
let groupStudyMode = false;
let groupStudyDeck = null;
let groupStudyGroupId = null;
let activeGroupDeck = null; // deck nhóm đang học, tách riêng khỏi decks[]
let reviewTotalWordsPool = [];
let reviewCurrentIndex = 0;
let reviewScore = 0;
let reviewTotalQuestions = 0;
let reviewTimerInterval = null;
let timeLeft = 15;
let aiPreviewWords = [];

// Charts
let difficultyChart = null;
let dailyWordsChart = null;

// =========================================================
// DOM ELEMENTS
// =========================================================
let elements = {};

function mapDOM() {
  elements = {
    reviewCountSelect: document.getElementById("review-count-select"),
    reviewTimerVal: document.getElementById("review-timer-val"),
    deckList: document.getElementById("deck-list"),
    createDeckBtn: document.getElementById("create-deck-btn"),
    deckModal: document.getElementById("deck-modal"),
    modalTitle: document.getElementById("modal-title"),
    closeDeckModalBtn: document.getElementById("close-deck-modal-btn"),
    cancelDeckModalBtn: document.getElementById("cancel-deck-modal-btn"),
    saveDeckBtn: document.getElementById("save-deck-btn"),
    addWordFieldBtn: document.getElementById("add-word-field-btn"),
    deckNameInput: document.getElementById("deck-name"),
    wordInputsContainer: document.getElementById("word-inputs-container"),
    settingVoice: document.getElementById("setting-voice"),
    testUserVoiceBtn: document.getElementById("test-user-voice-btn"),
    searchDeckInput: document.getElementById("search-deck-input"),
    aiSourceType: document.getElementById("ai-source-type"),
    aiTextInputArea: document.getElementById("ai-text-input-area"),
    aiFileInputArea: document.getElementById("ai-file-input-area"),
    aiFileInput: document.getElementById("ai-file-input"),
    quickImportText: document.getElementById("quick-import-text"),
    analyzeWithAiBtn: document.getElementById("analyze-with-ai-btn"),
    wordPreviewContainer: document.getElementById("word-preview-container"),
    aiPreviewTableBody: document.getElementById("ai-preview-table-body"),
    addSelectedWordsBtn: document.getElementById("add-selected-words-btn"),
    wordCountInModal: document.getElementById("word-count-in-modal"),
    selectAllWords: document.getElementById("select-all-words"),
    placeholder: document.getElementById("placeholder"),
    learningContent: document.getElementById("learning-content"),
    flashcard: document.getElementById("flashcard"),
    wordText: document.getElementById("word-text"),
    wordIpa: document.getElementById("word-ipa"),
    meaningText: document.getElementById("meaning-text"),
    exampleBox: document.getElementById("example-box"),
    actionButtons: document.getElementById("action-buttons"),
    learnedBtn: document.getElementById("learned-btn"),
    reviewBtn: document.getElementById("review-btn"),
    flipBackBtn: document.getElementById("flip-back-btn"),
    pronunciationBtn: document.getElementById("pronunciation-btn"),
    prevBtn: document.getElementById("prev-btn"),
    nextBtn: document.getElementById("next-btn"),
    shuffleBtn: document.getElementById("shuffle-btn"),
    resetBtn: document.getElementById("reset-btn"),
    progressCard: document.getElementById("progress-card"),
    wordListCard: document.getElementById("word-list-card"),
    currentWord: document.getElementById("current-word"),
    totalWords: document.getElementById("total-words"),
    currentIndicator: document.getElementById("current-indicator"),
    totalIndicator: document.getElementById("total-indicator"),
    sessionProgress: document.getElementById("session-progress"),
    learnedProgress: document.getElementById("learned-progress"),
    sessionPercentage: document.getElementById("session-percentage"),
    learnedPercentage: document.getElementById("learned-percentage"),
    reviewedCount: document.getElementById("reviewed-count"),
    learnedCount: document.getElementById("learned-count"),
    remainingCount: document.getElementById("remaining-count"),
    wordList: document.getElementById("word-list"),
    wordListBadge: document.getElementById("word-list-badge"),
    progressDots: document.getElementById("progress-dots"),
    completionMessage: document.getElementById("completion-message"),
    userArea: document.querySelector(".user-area"),
    loginRegisterBtn: document.getElementById("open-login-modal-btn"),
    logoutBtn: document.createElement("button"),
    registerModal: document.getElementById("register-modal"),
    closeRegisterModalBtn: document.getElementById("close-register-modal-btn"),
    registerEmailInput: document.getElementById("register-email"),
    registerPasswordInput: document.getElementById("register-password"),
    registerEmailBtn: document.getElementById("register-email-btn"),
    registerFacebookBtn: document.getElementById("register-facebook-btn"),
    openLoginFromRegister: document.getElementById("open-login-from-register"),
    registerMessage: document.getElementById("register-message"),
    loginModal: document.getElementById("login-modal"),
    closeLoginModalBtn: document.getElementById("close-login-modal-btn"),
    loginEmailInput: document.getElementById("login-email"),
    loginPasswordInput: document.getElementById("login-password"),
    loginEmailBtn: document.getElementById("login-email-btn"),
    loginFacebookBtn: document.getElementById("login-facebook-btn"),
    openRegisterFromLogin: document.getElementById("open-register-from-login"),
    loginMessage: document.getElementById("login-message"),
    navLinks: document.querySelectorAll(".navigation .nav-link, .user-area .btn-ghost"),
    dashboardView: document.getElementById("dashboard-view"),
    wordlistView: document.getElementById("wordlist-view"),
    progressView: document.getElementById("progress-view"),
    settingsView: document.getElementById("settings-view"),
    reviewView: document.getElementById("review-view"),
    openChatBtn: document.getElementById("open-chat-btn"),
    chatModal: document.getElementById("chat-modal"),
    closeChatModalBtn: document.getElementById("close-chat-modal-btn"),
    chatInput: document.getElementById("chat-input"),
    sendChatBtn: document.getElementById("send-chat-btn"),
    reviewSetup: document.getElementById("review-setup"),
    reviewDeckSelect: document.getElementById("review-deck-select"),
    startQuizBtn: document.getElementById("start-quiz-btn"),
    startFillBtn: document.getElementById("start-fill-btn"),
    reviewGameContainer: document.getElementById("review-game-container"),
    gameCurrentQ: document.getElementById("game-current-q"),
    gameTotalQ: document.getElementById("game-total-q"),
    gameScore: document.getElementById("game-score"),
    exitReviewBtn: document.getElementById("exit-review-btn"),
    questionText: document.getElementById("question-text"),
    questionHint: document.getElementById("question-hint"),
    quizArea: document.getElementById("quiz-area"),
    quizOptionsContainer: document.getElementById("quiz-options-container"),
    fillArea: document.getElementById("fill-area"),
    fillInput: document.getElementById("fill-input"),
    submitFillBtn: document.getElementById("submit-fill-btn"),
    feedbackSection: document.getElementById("feedback-section"),
    feedbackMessage: document.getElementById("feedback-message"),
    feedbackDetail: document.getElementById("feedback-detail"),
    nextQuestionBtn: document.getElementById("next-question-btn"),
    reviewResultCard: document.getElementById("review-result-card"),
    finalScore: document.getElementById("final-score"),
    finalPercent: document.getElementById("final-percent"),
    reviewAgainBtn: document.getElementById("review-again-btn"),
    backToDashboardBtn: document.getElementById("back-to-dashboard-btn"),
    totalLearnedCount: document.getElementById("total-learned-count"),
    currentStreakVal: document.getElementById("current-streak-val"),
    averageWeeklyWords: document.getElementById("average-weekly-words"),
    totalXpVal: document.getElementById("total-xp-val"),
    activityList: document.getElementById("activity-list"),
    dailyGoalText: document.getElementById("daily-goal-text"),
    dailyGoalProgress: document.getElementById("daily-goal-progress"),
    dailyGoalMessage: document.getElementById("daily-goal-message"),
    leaderboardBody: document.getElementById("leaderboard-body"),
  };

  elements.logoutBtn.className = "btn btn-outline";
  elements.logoutBtn.innerHTML = `
    <svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/>
      <polyline points="16 17 21 12 16 7"/>
      <line x1="21" y1="12" x2="9" y2="12"/>
    </svg> Đăng Xuất`;
}



// =========================================================
// INITIALIZATION
// =========================================================
async function loadComponents() {
  const loadView = async (id, path) => {
    const el = document.getElementById(id);
    if (!el) {
      // Create it if it doesn't exist (because we commented them out in index.html)
      const container = document.createElement('div');
      container.id = id;
      document.querySelector('.main-grid').appendChild(container);
      try {
        const res = await fetch(path);
        if (res.ok) container.outerHTML = await res.text();
      } catch (e) {
        console.error('Cannot load', path, e);
      }
    }
  };

  try {
    // We are replacing comments with actual HTML elements sequentially to preserve order
    const htmlText = document.body.innerHTML;
    // Actually, we'll just inject the views at the end of the main-grid, 
    // or replace the comment placeholders directly if they exist.
    const components = [
      { id: 'dashboard-view', path: './views/dashboard.html' },
      { id: 'review-view', path: './views/learning.html' },
      { id: 'wordlist-view', path: './views/library.html' },
      { id: 'settings-view', path: './views/settings.html' },
      { id: 'progress-view', path: './views/progress.html' },
      { id: 'group-view', path: './views/group.html' },
      { id: 'toeic-view', path: './views/toeic.html' },
      { id: 'mocktest-view', path: './views/mocktest.html' },
      { id: 'modals', path: './components/modals.html' }
    ];
    
    // We fetch all concurrently
    const fetches = await Promise.all(components.map(c => fetch(c.path).then(r => r.ok ? r.text() : '')));
    
    // Replace comment markers
    let bodyHtml = document.body.innerHTML;
    components.forEach((c, i) => {
      if (c.id === 'modals') {
        // Use DocumentFragment so modals are direct <body> children
        // (avoids anonymous wrapper <div> creating unintended stacking context)
        const frag = document.createRange().createContextualFragment(fetches[i]);
        document.body.appendChild(frag);
      } else {
        const marker = `<!-- [${c.id}] -->`;
        if (bodyHtml.includes(marker)) {
          bodyHtml = bodyHtml.replace(marker, fetches[i]);
        }
      }
    });

    // Only update innerHTML for the main part (so we don't destroy scripts)
    const container = document.querySelector('main.main .container');
    if (container) {
      // Re-evaluate the inner markers natively within the DOM instead of replacing body innerHTML
      components.forEach((c, i) => {
        if (c.id !== 'modals') {
          // Iterate over all comments and replace
          const iterator = document.createNodeIterator(document.body, NodeFilter.SHOW_COMMENT, null, false);
          let node;
          while (node = iterator.nextNode()) {
            if (node.nodeValue.trim() === `[${c.id}]`) {
              const temp = document.createElement('div');
              temp.innerHTML = fetches[i];
              while (temp.firstChild) {
                node.parentNode.insertBefore(temp.firstChild, node);
              }
              node.parentNode.removeChild(node);
              break;
            }
          }
        }
      });
    }
  } catch (e) {
    console.error('Lỗi tải components', e);
  }
}

async function init() {
  await loadComponents();
  mapDOM();
  setupEventListeners();
  // Notification/reminder settings không cần auth — wire ngay sau khi DOM sẵn sàng
  if (typeof setupNotificationSettings === 'function') setupNotificationSettings();
  setupSettings();
  try { await loadDataFromStorage(); } catch (e) { console.error("❌ Lỗi tải dữ liệu:", e); }
  // Sync SRS từ DB (nếu đã đăng nhập từ session trước)
  if (window.currentUser && window.currentUser.token && typeof window.loadSrsFromDb === 'function') {
    window.loadSrsFromDb().catch(() => {});
  }
  updateAuthUI();
  renderDeckList();
  updateActiveDeckLabel();

  // ── Detect group_study mode ──────────────────────────
  const urlParams = new URLSearchParams(window.location.search);
  if (urlParams.get('mode') === 'group_study') {
    try {
      const raw = sessionStorage.getItem('study_group_deck');
      const gid = sessionStorage.getItem('study_group_id');
      if (raw && gid) {
        groupStudyDeck = JSON.parse(raw);
        groupStudyGroupId = gid;
        groupStudyMode = true;
        sessionStorage.removeItem('study_group_deck');
        sessionStorage.removeItem('study_group_id');
        // Xóa ?mode=group_study khỏi URL không reload
        window.history.replaceState({}, '', window.location.pathname);
        const tempDeck = {
          id: groupStudyDeck.id,
          name: groupStudyDeck.name,
          words: (groupStudyDeck.words || []).map((w, i) => ({
            id: w.id || `gw-${i}`,
            word: w.word, ipa: w.ipa || '', meaning: w.meaning,
            example: { en: w.example_en || '', vi: w.example_vi || '' }
          })),
          _isGroupDeck: true,
          _groupId: groupStudyDeck.group_id,
          _groupName: groupStudyDeck.group_name
        };
        activeGroupDeck = tempDeck;
        // Không inject vào decks[]
        currentIndex = 0;
        const label = document.getElementById('active-deck-label');
        const icon  = document.getElementById('active-deck-icon');
        if (label) label.textContent = groupStudyDeck.name;
        if (icon)  icon.textContent  = '🏫';
        renderDeckList();
        switchView('dashboard');
        updateDisplay();
        return;
      }
    } catch(e) { console.error('group_study parse error', e); }
  }
  // ── End group_study ──────────────────────────────────

  // Không override nếu user đã chủ động chọn tab trong khi init đang chạy
  if (!_viewSetByUser) {
    switchView(currentView);
  }
  _initDone = true;
  _viewSetByUser = false; // reset cho lần sau
  if ((groupStudyMode && activeGroupDeck) || (activeDeckId && decks.length > 0)) updateDisplay();
  else if (!_viewSetByUser) showPlaceholder();

  // Khởi động hệ thống nhắc nhở sau khi data đã load
  // SRS badges cũng cần update trước để window.__srsDueCount có giá trị
  setTimeout(() => {
    if (typeof window.runReminderCheck === 'function') window.runReminderCheck();
  }, 600);
}

// =========================================================
// NAVIGATION
// =========================================================
function switchView(targetViewId) {
  if (reviewTimerInterval) clearInterval(reviewTimerInterval);
  document.querySelectorAll(".main-grid, .page-view").forEach((v) => v.classList.add("hidden"));
  const targetElement = document.getElementById(targetViewId + "-view");
  if (targetViewId === "dashboard") elements.dashboardView.classList.remove("hidden");
  else if (targetElement) targetElement.classList.remove("hidden");
  else { elements.dashboardView.classList.remove("hidden"); targetViewId = "dashboard"; }
  currentView = targetViewId;
  try { sessionStorage.setItem('vocabflow_view', targetViewId); } catch {}
  elements.navLinks.forEach((link) => {
    link.classList.remove("active");
    if (link.getAttribute("data-view-target") === targetViewId) link.classList.add("active");
  });
  // Khởi tạo group view khi chuyển tới
  if (targetViewId === "group" && typeof GroupController !== "undefined") {
    GroupController.init();
  }
  // Sync mobile bottom nav active state
  document.querySelectorAll('.mobile-nav-item').forEach(item => {
    item.classList.remove('active');
    if (item.getAttribute('data-view-target') === targetViewId) item.classList.add('active');
  });
  if (currentView !== "dashboard") {
    elements.progressCard.style.display = "none";
    elements.wordListCard.style.display = "none";
  } else if (activeDeckId) {
    elements.progressCard.style.display = "block";
    elements.wordListCard.style.display = "block";
  }
  if (targetViewId === "wordlist") loadLibrary();
  if (targetViewId === "review") {
    resetReviewState();
    elements.reviewSetup.classList.remove("hidden");
    elements.reviewGameContainer.classList.add("hidden");
    elements.reviewResultCard.classList.add("hidden");
    populateReviewDeckSelect();
    // Cập nhật inbox mỗi lần mở tab Ôn Tập
    if (typeof window.updateReviewInbox === 'function') window.updateReviewInbox();
  }
  if (targetViewId === "progress") loadProgressViewData();
  if (targetViewId === "settings") setupSettings();
  if (targetViewId === "admin") { window.location.href = "/admin.html"; return; }
  if (targetViewId === "toeic" && typeof initToeicView === 'function') {
    initToeicView();
  }
  if (targetViewId === "mocktest" && typeof initMockTest === 'function') {
    initMockTest();
  }
}

// =========================================================
// EVENT LISTENERS
// =========================================================
function setupEventListeners() {
  // ── Mobile bottom nav bar ─────────────────────────────────
  const mobileNavBar = document.getElementById('mobile-nav-bar');
  const mq = window.matchMedia('(max-width: 480px)');
  function toggleMobileNav(e) {
    if (mobileNavBar) mobileNavBar.style.display = e.matches ? 'flex' : 'none';
  }
  mq.addEventListener('change', toggleMobileNav);
  toggleMobileNav(mq);

  // Mobile nav items click — reuse same data-view-target logic
  document.querySelectorAll('.mobile-nav-item[data-view-target]').forEach(item => {
    item.addEventListener('click', (e) => {
      e.preventDefault();
      _viewSetByUser = true;
      switchView(item.getAttribute('data-view-target'));
    });
  });
  // Ngăn "Thêm": bấm nút thì mở/đóng, bấm chỗ khác (kể cả một mục trong ngăn) thì đóng
  const moreBtn = document.getElementById('mnav-more');
  const sheet = document.getElementById('mnav-sheet');
  document.addEventListener('click', (e) => {
    if (!moreBtn || !sheet) return;
    sheet.hidden = moreBtn.contains(e.target) ? !sheet.hidden : true;
    moreBtn.setAttribute('aria-expanded', String(!sheet.hidden));
  }, true);
  // ──────────────────────────────────────────────────────────

  // Click ngoài modal để đóng
  ['deck-modal','login-modal','register-modal'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.addEventListener('click', (e) => {
      if (e.target === el) {
        if (id === 'deck-modal') handleCloseDeckModal();
        else if (id === 'login-modal') closeLoginModal();
        else if (id === 'register-modal') closeRegisterModal();
      }
    });
  });
  if (elements.chatModal) elements.chatModal.addEventListener('click', (e) => {
    if (e.target === elements.chatModal) closeChatModal();
  });

  if (elements.createDeckBtn) elements.createDeckBtn.addEventListener("click", handleOpenDeckModal);
  if (elements.closeDeckModalBtn) elements.closeDeckModalBtn.addEventListener("click", handleCloseDeckModal);
  if (elements.cancelDeckModalBtn) elements.cancelDeckModalBtn.addEventListener("click", handleCloseDeckModal);
  if (elements.saveDeckBtn) elements.saveDeckBtn.addEventListener("click", handleSaveDeck);
  if (elements.addWordFieldBtn) elements.addWordFieldBtn.addEventListener("click", () => addWordInputField());
  if (elements.searchDeckInput) {
    elements.searchDeckInput.addEventListener("input", (e) => {
      const term = e.target.value.toLowerCase().trim();
      renderDeckList(decks.filter(d => d.name.toLowerCase().includes(term)));
    });
  }
  if (elements.analyzeWithAiBtn) elements.analyzeWithAiBtn.addEventListener("click", handleAnalyzeWithAi);
  if (elements.aiSourceType) elements.aiSourceType.addEventListener("change", handleAiSourceChange);
  if (elements.aiFileInput) {
    elements.aiFileInput.addEventListener("change", (e) => {
      const display = document.getElementById("file-name-display");
      if (display) display.textContent = e.target.files.length > 0 ? e.target.files[0].name : "Chọn tệp";
    });
  }
  if (elements.flashcard) {
    elements.flashcard.addEventListener("click", (e) => {
      if (!e.target.closest(".pronunciation-btn") && !e.target.closest(".action-buttons") && !e.target.closest(".navigation-controls")) flipCard();
    });
  }
  if (elements.pronunciationBtn) {
    elements.pronunciationBtn.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); handlePronunciation(); });
  }
  if (elements.learnedBtn) elements.learnedBtn.addEventListener("click", (e) => {
    e.preventDefault(); handleMarkWord("learned");
    setTimeout(() => { if (typeof window.updateReviewInbox === 'function') window.updateReviewInbox(); }, 50);
  });
  if (elements.reviewBtn) elements.reviewBtn.addEventListener("click", (e) => {
    e.preventDefault(); handleMarkWord("review");
    setTimeout(() => { if (typeof window.updateReviewInbox === 'function') window.updateReviewInbox(); }, 50);
  });
  if (elements.flipBackBtn) elements.flipBackBtn.addEventListener("click", (e) => { e.preventDefault(); flipCard(); });
  if (elements.prevBtn) elements.prevBtn.addEventListener("click", (e) => { e.preventDefault(); handlePrevious(); });
  if (elements.nextBtn) elements.nextBtn.addEventListener("click", (e) => { e.preventDefault(); handleNext(); });
  if (elements.shuffleBtn) elements.shuffleBtn.addEventListener("click", (e) => { e.preventDefault(); handleShuffle(); });
  if (elements.resetBtn) elements.resetBtn.addEventListener("click", (e) => { e.preventDefault(); handleReset(); });
  document.addEventListener("keydown", handleKeyPress);

  // Auth
  if (elements.loginRegisterBtn) elements.loginRegisterBtn.addEventListener("click", openLoginModal);
  if (elements.closeRegisterModalBtn) elements.closeRegisterModalBtn.addEventListener("click", closeRegisterModal);
  if (elements.closeLoginModalBtn) elements.closeLoginModalBtn.addEventListener("click", closeLoginModal);
  if (elements.registerEmailBtn) elements.registerEmailBtn.addEventListener("click", handleRegisterEmail);
  if (elements.loginEmailBtn) elements.loginEmailBtn.addEventListener("click", handleLoginEmail);
  if (elements.registerFacebookBtn) elements.registerFacebookBtn.addEventListener("click", handleRegisterFacebook);
  if (elements.loginFacebookBtn) elements.loginFacebookBtn.addEventListener("click", handleLoginFacebook);
  if (elements.openLoginFromRegister) elements.openLoginFromRegister.addEventListener("click", (e) => { e.preventDefault(); closeRegisterModal(); openLoginModal(); });
  if (elements.openRegisterFromLogin) elements.openRegisterFromLogin.addEventListener("click", (e) => { e.preventDefault(); closeLoginModal(); openRegisterModal(); });

  // Nav links
  elements.navLinks.forEach((link) => {
    link.addEventListener("click", (e) => {
      const target = link.getAttribute("data-view-target");
      if (target) {
        e.preventDefault();
        _viewSetByUser = true;
        switchView(target);
      }
    });
  });

  // Chat FAB
  if (elements.openChatBtn) elements.openChatBtn.addEventListener("click", openChatModal);

  // Từ Cần Xem Lại mode card buttons
  document.getElementById('start-review-needed-quiz-btn')?.addEventListener('click', () => startReviewWithFilter('quiz'));
  document.getElementById('start-review-needed-fill-btn')?.addEventListener('click', () => startReviewWithFilter('fill'));

  // Review
  if (elements.startQuizBtn) elements.startQuizBtn.addEventListener("click", () => handleStartReview("quiz"));
  if (elements.startFillBtn) elements.startFillBtn.addEventListener("click", () => handleStartReview("fill"));
  if (elements.exitReviewBtn) elements.exitReviewBtn.addEventListener("click", () => switchView("review"));
  if (elements.nextQuestionBtn) elements.nextQuestionBtn.addEventListener("click", () => { loadNextQuestion(); }); // BUG-FIX C1: reviewCurrentIndex++ removed — loadNextQuestion() already increments internally

  // Luyện Phát Âm AI
  document.getElementById('start-pronun-btn')?.addEventListener('click', () => {
    const deckId = document.getElementById('review-deck-select')?.value;
    let words = [];
    if (deckId === 'all') {
      decks.forEach(d => words.push(...(d.words || [])));
    } else {
      const deck = decks.find(d => d.id === deckId);
      words = deck ? (deck.words || []) : [];
    }
    const count = parseInt(document.getElementById('review-count-select')?.value) || words.length;
    words = [...words].sort(() => Math.random() - 0.5).slice(0, isNaN(count) ? words.length : count);
    if (typeof window.startPronunciationMode === 'function') {
      window.startPronunciationMode(words);
    }
  });
  if (elements.submitFillBtn) elements.submitFillBtn.addEventListener("click", handleFillAnswer);
  if (elements.fillInput) elements.fillInput.addEventListener("keypress", (e) => { if (e.key === "Enter") { e.preventDefault(); handleFillAnswer(); } });
  if (elements.reviewAgainBtn) elements.reviewAgainBtn.addEventListener("click", () => switchView("review"));
  if (elements.backToDashboardBtn) elements.backToDashboardBtn.addEventListener("click", () => switchView("dashboard"));

  // Settings logout
  const logoutSettingsBtn = document.getElementById("logout-settings-btn");
  if (logoutSettingsBtn) logoutSettingsBtn.addEventListener("click", () => handleLogout(false));
}

// =========================================================
// GAMIFICATION
// =========================================================
async function trackStudyActivity() {
  if (!currentUser) return;
  try {
    const local_date = localDay();
    const response = await fetch(`${BACKEND_API_URL}/user/study_action`, {
      method: "POST",
      headers: { Authorization: `Bearer ${currentUser.token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ local_date }),
    });
    if (response.ok) {
      const data = await response.json();
      const streakEl = document.getElementById("dashboard-streak");
      const xpEl = document.getElementById("dashboard-xp");
      if (streakEl) streakEl.textContent = `${data.streak} Ngày 🔥`;
      if (xpEl) xpEl.textContent = `${data.xp} XP`;
    }
  } catch { console.error("Lỗi ghi nhận học tập"); }
}

// =========================================================
// GAMIFICATION HELPERS
// =========================================================
function updateDashboardStreakUI(streak, xp) {
  const streakEl = document.getElementById("dashboard-streak");
  if (streakEl) streakEl.textContent = `${streak} Ngày 🔥`;
  const xpEl = document.getElementById("dashboard-xp");
  if (xpEl) xpEl.textContent = `${xp} XP`;
}

// =========================================================
// THEME + SETTINGS → pages/settings.js
// PROGRESS VIEW   → pages/progress.js
// REVIEW MODULE   → pages/review.js
// (Các hàm đã được tách ra file riêng, tải trước main.js)
// =========================================================

// =========================================================
// START APP
// =========================================================
document.addEventListener("DOMContentLoaded", async () => {
  await init();

  // ── Scroll-to-top button ──────────────────────────────────────────────────
  const _scrollBtn = document.getElementById('scroll-top-btn');
  if (_scrollBtn) {
    window.addEventListener('scroll', () => {
      _scrollBtn.classList.toggle('visible', window.scrollY > 320);
    }, { passive: true });
  }

  // ── View Transition khi navigate sang group.html ──
  document.querySelectorAll('a[href*="group.html"]').forEach(link => {
    link.addEventListener('click', (e) => {
      const href = link.getAttribute('href');
      if (!href || href.startsWith('http')) return; // external link, skip
      if (!document.startViewTransition) {
        // Browser không hỗ trợ → navigate bình thường
        return;
      }
      e.preventDefault();
      document.startViewTransition(() => {
        window.location.href = href;
      });
    });
  });
});