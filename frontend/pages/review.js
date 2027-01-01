/* ==========================================================================
   VocabFlow — review.js
   Quiz & Fill-in-the-blank review game engine.
   Phụ thuộc globals: elements, decks, progress, currentUser,
                      reviewMode, reviewDeckId, reviewWordList,
                      reviewTotalWordsPool, reviewCurrentIndex,
                      reviewScore, reviewTotalQuestions,
                      reviewTimerInterval, timeLeft,
                      groupStudyMode, activeGroupDeck (main.js)
   ========================================================================== */

// =========================================================
// REVIEW MODULE
// =========================================================
function resetReviewState() {
  if (reviewTimerInterval) clearInterval(reviewTimerInterval);
  reviewMode = null;
  reviewDeckId = null;
  reviewWordList = [];
  reviewTotalWordsPool = [];
  reviewCurrentIndex = 0;
  reviewScore = 0;
  reviewTotalQuestions = 0;
}

function populateReviewDeckSelect() {
  if (!elements.reviewDeckSelect) return;
  elements.reviewDeckSelect.innerHTML =
    '<option value="all">Tất cả các bộ từ</option>';
  decks.forEach((deck) => {
    const option = document.createElement("option");
    option.value = deck.id;
    option.textContent = deck.name;
    elements.reviewDeckSelect.appendChild(option);
  });
}

// ─── Bắt đầu ôn với filter "cần xem lại + SRS đến hạn" ──────────────────
function startReviewWithFilter(mode) {
  // Đọc deck filter từ select
  const deckFilter = document.getElementById('review-needed-deck-select')?.value || 'all';

  // Lấy từ cần xem lại
  let reviewNeeded = typeof window.getReviewNeededWords === 'function'
    ? window.getReviewNeededWords() : [];

  // Lấy SRS đến hạn
  let srsDue = typeof window.getSrsDueWords === 'function'
    ? window.getSrsDueWords().map(w => ({
        id: w.id, word: w.word, ipa: w.ipa, meaning: w.meaning,
        example_en: w.exampleEn || '', example_vi: '',
        // Tìm bộ chứa từ này để trả lời sai còn đưa được vào "Cần xem lại"
        deckId: decks.find(d => (d.words || []).some(x => x.id === w.id))?.id || 'srs',
        deckName: w.deckName || 'SRS',
      }))
    : [];

  // Áp dụng filter theo bộ từ
  if (deckFilter === 'srs') {
    // Chỉ SRS
    reviewNeeded = [];
  } else if (deckFilter !== 'all') {
    // Lọc theo deckId cụ thể
    reviewNeeded = reviewNeeded.filter(w => w.deckId === deckFilter);
    srsDue = srsDue.filter(w => w.deckId === deckFilter);
  }

  // Merge, loại trùng theo word
  const seen = new Set();
  const pool = [...reviewNeeded, ...srsDue].filter(w => {
    if (!w.word || !w.meaning) return false;
    if (seen.has(w.word.toLowerCase())) return false;
    seen.add(w.word.toLowerCase());
    return true;
  });

  if (pool.length === 0) {
    const deckName = document.getElementById('review-needed-deck-select')
      ?.selectedOptions[0]?.text || 'bộ từ này';
    alert(`Không có từ nào cần ôn trong ${deckName}.`);
    return;
  }

  reviewMode = mode || 'quiz';
  reviewTotalWordsPool = pool;
  const shuffled = [...pool].sort(() => Math.random() - 0.5);
  reviewWordList = shuffled;
  reviewTotalQuestions = shuffled.length;
  reviewCurrentIndex = 0;
  reviewScore = 0;

  if (elements.reviewSetup) elements.reviewSetup.classList.add('hidden');
  if (elements.reviewGameContainer) elements.reviewGameContainer.classList.remove('hidden');
  if (elements.reviewResultCard) elements.reviewResultCard.classList.add('hidden');
  if (elements.gameTotalQ) elements.gameTotalQ.textContent = reviewTotalQuestions;
  if (elements.gameScore) elements.gameScore.textContent = 0;
  if (elements.feedbackSection) elements.feedbackSection.classList.add('hidden');
  if (elements.quizArea) elements.quizArea.classList.toggle('hidden', reviewMode !== 'quiz');
  if (elements.fillArea) elements.fillArea.classList.toggle('hidden', reviewMode !== 'fill');
  loadNextQuestion();
}

window.startReviewWithFilter = startReviewWithFilter;

function shuffleArray(array) {
  for (let i = array.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [array[i], array[j]] = [array[j], array[i]];
  }
}

function prepareReviewGame() {
  if (!elements.reviewDeckSelect || !elements.reviewCountSelect) return false;

  reviewDeckId = elements.reviewDeckSelect.value;
  const selectedCountValue = elements.reviewCountSelect.value;

  let pool = [];
  reviewTotalWordsPool = [];

  decks.forEach((deck) => {
    const wordsWithInfo = (deck.words || [])
      .filter((w) => w.word && w.meaning)
      .map((w) => ({ ...w, deckId: deck.id }));

    if (reviewDeckId === "all" || deck.id === reviewDeckId) {
      pool.push(...wordsWithInfo);
    }
    reviewTotalWordsPool.push(...wordsWithInfo);
  });

  if (pool.length < 1) {
    alert("Bộ từ này không có dữ liệu để ôn tập.");
    return false;
  }

  let targetCount = 0;
  if (selectedCountValue === "all") {
    targetCount = pool.length;
  } else {
    targetCount = parseInt(selectedCountValue);
  }

  let finalReviewList = [];
  while (finalReviewList.length < targetCount) {
    const shuffledPool = [...pool];
    shuffleArray(shuffledPool);
    finalReviewList.push(...shuffledPool);
  }

  reviewWordList = finalReviewList.slice(0, targetCount);
  reviewTotalQuestions = reviewWordList.length;
  reviewCurrentIndex = 0;
  reviewScore = 0;
  return true;
}

function handleStartReview(mode) {
  if (groupStudyMode && activeGroupDeck) {
    // Group study: dùng bộ từ nhóm trực tiếp
    const words = (activeGroupDeck.words || []).filter(w => w.word && w.meaning);
    if (words.length < 1) { alert("Bộ từ nhóm này không có dữ liệu để ôn tập."); return; }
    reviewMode = mode;
    reviewWordList = [...words].sort(() => Math.random() - 0.5);
    reviewTotalQuestions = reviewWordList.length;
    reviewTotalWordsPool = reviewWordList;
    reviewCurrentIndex = 0;
    reviewScore = 0;
  } else {
    if (decks.length === 0) { alert("Bạn chưa có bộ từ nào để ôn tập. Hãy tạo một bộ từ mới!"); return; }
    if (!prepareReviewGame()) return;
    reviewMode = mode;
  }

  elements.reviewSetup.classList.add("hidden");
  elements.reviewGameContainer.classList.remove("hidden");
  elements.reviewResultCard.classList.add("hidden");

  elements.gameTotalQ.textContent = reviewTotalQuestions;
  elements.gameScore.textContent = reviewScore;
  elements.feedbackSection.classList.add("hidden");

  elements.quizArea.classList.toggle("hidden", reviewMode !== "quiz");
  elements.fillArea.classList.toggle("hidden", reviewMode !== "fill");

  loadNextQuestion();
}

function loadNextQuestion() {
  if (reviewCurrentIndex >= reviewTotalQuestions) {
    showReviewResults();
    return;
  }

  const currentWord = reviewWordList[reviewCurrentIndex];
  elements.gameCurrentQ.textContent = reviewCurrentIndex + 1;
  elements.gameScore.textContent = reviewScore;
  elements.feedbackSection.classList.add("hidden");
  elements.questionText.textContent = currentWord.meaning;
  elements.questionHint.classList.add("hidden");

  if (reviewMode === "quiz") renderQuizOptions(currentWord);
  else if (reviewMode === "fill") setupFillInput(currentWord);

  reviewCurrentIndex++;
  startReviewTimer();
}

function renderQuizOptions(correctWord) {
  elements.quizOptionsContainer.innerHTML = "";
  elements.quizArea.classList.remove("hidden");
  elements.fillArea.classList.add("hidden");

  let sameDeckDistractors = reviewTotalWordsPool.filter(
    (word) => word.deckId === correctWord.deckId && word.word !== correctWord.word
  );
  let otherDistractors = reviewTotalWordsPool.filter(
    (word) => word.deckId !== correctWord.deckId && word.word !== correctWord.word
  );

  shuffleArray(sameDeckDistractors);
  shuffleArray(otherDistractors);

  let finalDistractors = [];
  if (sameDeckDistractors.length >= 3) {
    finalDistractors = sameDeckDistractors.slice(0, 3);
  } else {
    finalDistractors = [
      ...sameDeckDistractors,
      ...otherDistractors.slice(0, 3 - sameDeckDistractors.length),
    ];
  }

  const options = [...finalDistractors.map((w) => w.word), correctWord.word];
  shuffleArray(options);

  options.forEach((option) => {
    const button = document.createElement("button");
    button.className = "btn btn-option";
    button.textContent = option;
    button.setAttribute("data-answer", option);
    button.addEventListener("click", handleQuizAnswer);
    elements.quizOptionsContainer.appendChild(button);
  });

  Array.from(elements.quizOptionsContainer.children).forEach(
    (btn) => (btn.disabled = false)
  );
}

function handleQuizAnswer(e) {
  const selectedBtn = e.target.closest(".btn-option");
  if (!selectedBtn) return;

  const correctWord = reviewWordList[reviewCurrentIndex - 1];
  const correctAnswer = correctWord.word;
  const selectedAnswer = selectedBtn.dataset.answer;
  const isCorrect = selectedAnswer === correctAnswer;

  Array.from(elements.quizOptionsContainer.children).forEach((btn) => {
    btn.disabled = true;
    if (btn.dataset.answer === correctAnswer) btn.classList.add("correct");
    else if (btn === selectedBtn) btn.classList.add("wrong");
  });

  showFeedback(isCorrect, correctAnswer);
}

function setupFillInput(currentWord) {
  elements.fillInput.value = "";
  elements.fillInput.classList.remove("correct", "wrong");
  elements.fillInput.disabled = false;
  elements.submitFillBtn.disabled = false;
  elements.fillArea.classList.remove("hidden");
  elements.quizArea.classList.add("hidden");

  let hint = "";
  if (currentWord.ipa) hint += `/ ${currentWord.ipa.replace(/^\/|\/$/g, '')} /`;
  elements.questionHint.textContent = hint;
  elements.questionHint.classList.remove("hidden");
  elements.fillInput.focus();
}

function handleFillAnswer() {
  const submittedAnswer = elements.fillInput.value.trim().toLowerCase();
  if (!submittedAnswer) return;

  const correctWord = reviewWordList[reviewCurrentIndex - 1];
  const correctAnswer = correctWord.word.toLowerCase();
  const isCorrect = submittedAnswer === correctAnswer;

  elements.fillInput.disabled = true;
  elements.submitFillBtn.disabled = true;
  elements.fillInput.classList.toggle("correct", isCorrect);
  elements.fillInput.classList.toggle("wrong", !isCorrect);

  showFeedback(isCorrect, correctWord.word);
}

// Trả lời sai: đưa từ vào "Cần xem lại".
function _markReviewNeededWord(word) {
  if (!word || !word.id || !word.deckId || word.deckId === 'srs') return;
  if (!progress[word.deckId]) progress[word.deckId] = { learnedWords: new Set(), reviewNeeded: new Set() };
  if (!progress[word.deckId].reviewNeeded) progress[word.deckId].reviewNeeded = new Set();
  progress[word.deckId].learnedWords.delete(word.id);
  progress[word.deckId].reviewNeeded.add(word.id);
  if (currentUser && currentUser.token) {
    fetch(`${BACKEND_API_URL}/progress/${word.deckId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${currentUser.token}` },
      body: JSON.stringify({ word_id: word.id, status: 'review' }),
    }).catch(() => {});
  }
  saveDataToStorage();
}

function showFeedback(isCorrect, correctAnswer) {
  if (reviewTimerInterval) clearInterval(reviewTimerInterval);
  const tuVuaHoi = reviewWordList[reviewCurrentIndex - 1];
  if (!isCorrect) _markReviewNeededWord(tuVuaHoi);
  window.srsGradeByWord?.(tuVuaHoi, isCorrect);

  if (isCorrect) {
    reviewScore++;
    elements.gameScore.textContent = reviewScore;
    elements.feedbackMessage.textContent = "Chính xác! 🎉";
    elements.feedbackMessage.classList.remove("error");
    elements.feedbackMessage.classList.add("success");
    elements.feedbackDetail.textContent = "";
    // M2-FIX: trackStudyActivity chỉ gọi 1 lần tại showReviewResults() — bỏ call ở đây

    // Xóa từ khỏi reviewNeeded khi trả lời đúng (chỉ áp dụng khi chạy filter mode)
    _resolveReviewNeededWord(reviewWordList[reviewCurrentIndex - 1]);
  } else {
    elements.feedbackMessage.textContent =
      timeLeft <= 0 ? "Hết giờ rồi! ⏰" : "Sai rồi. 😔";
    elements.feedbackMessage.classList.remove("success");
    elements.feedbackMessage.classList.add("error");
    elements.feedbackDetail.innerHTML = `Đáp án đúng là: <b lang="en" translate="no">${escHtml(correctAnswer)}</b>`;
  }
  elements.feedbackSection.classList.remove("hidden");
  elements.questionHint.classList.add("hidden");

  if (reviewMode === "fill") elements.nextQuestionBtn.focus();
}

// H6-FIX: loadNextQuestionStep() removed — dead code, double-increment nếu gọi

function startReviewTimer() {
  if (reviewTimerInterval) clearInterval(reviewTimerInterval);

  timeLeft = 15;
  if (elements.reviewTimerVal) {
    elements.reviewTimerVal.textContent = timeLeft;
    // M11-FIX: đặt màu xanh khi reset, chỉ đỏ khi ≤ 5s
    elements.reviewTimerVal.parentElement.style.color = "hsl(158 64% 42%)";
  }

  reviewTimerInterval = setInterval(() => {
    timeLeft--;
    if (elements.reviewTimerVal) {
      elements.reviewTimerVal.textContent = timeLeft;
      // Đổi màu cảnh báo khi gần hết giờ
      const timerEl = elements.reviewTimerVal.parentElement;
      if (timeLeft <= 5)       timerEl.style.color = "#ef4444";
      else if (timeLeft <= 10) timerEl.style.color = "hsl(45 90% 50%)";
      else                     timerEl.style.color = "hsl(158 64% 42%)";
    }

    if (timeLeft <= 0) {
      clearInterval(reviewTimerInterval);
      handleReviewTimeout();
    }
  }, 1000);
}

function handleReviewTimeout() {
  const currentWord = reviewWordList[reviewCurrentIndex - 1];
  if (currentWord) {
    showFeedback(false, currentWord.word);
    if (reviewMode === "fill" && elements.fillInput) {
      elements.fillInput.disabled = true;
      elements.submitFillBtn.disabled = true;
    }
  }
}

function showReviewResults() {
  elements.reviewGameContainer.classList.add("hidden");
  elements.reviewSetup.classList.add("hidden");
  elements.reviewResultCard.classList.remove("hidden");

  const percentage =
    reviewTotalQuestions > 0
      ? Math.round((reviewScore / reviewTotalQuestions) * 100)
      : 0;

  if (elements.finalScore) elements.finalScore.textContent = `${reviewScore}/${reviewTotalQuestions}`;
  if (elements.finalPercent) elements.finalPercent.textContent = `${percentage}%`;

  if (percentage >= 50) trackStudyActivity();

  const iconWrapper = elements.reviewResultCard.querySelector(".result-icon-wrapper");
  const resultTitle = elements.reviewResultCard.querySelector("h2");

  if (percentage < 50) {
    if (iconWrapper) iconWrapper.innerHTML = `<svg class="icon-lg" viewBox="0 0 24 24" fill="none" stroke="#ef4444" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="width:48px;height:48px"><path d="m18 6-6 6-6-6"/><path d="m6 18 6-6 6-6"/></svg>`;
    if (resultTitle) resultTitle.textContent = "Cần cố gắng thêm!";
  } else {
    if (iconWrapper) iconWrapper.innerHTML = `<svg class="icon-lg" viewBox="0 0 24 24" fill="none" stroke="#10b981" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="width:48px;height:48px"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline></svg>`;
    if (resultTitle) resultTitle.textContent = "Hoàn Thành Ôn Tập! 🎉";
  }

  resetReviewState();

  // Cập nhật badge sau khi session kết thúc
  if (typeof window.updateReviewInbox === 'function') window.updateReviewInbox();
}

// ── Xóa từ khỏi reviewNeeded sau khi trả lời đúng ────────────────────────
function _resolveReviewNeededWord(word) {
  if (!word || !word.id || !word.deckId || word.deckId === 'srs') return;

  // Cập nhật in-memory progress
  const p = typeof progress !== 'undefined' ? progress : window.__progress;
  if (!p || !p[word.deckId] || !p[word.deckId].reviewNeeded) return;
  if (!p[word.deckId].reviewNeeded.has(word.id)) return; // từ này không phải review → bỏ qua

  p[word.deckId].reviewNeeded.delete(word.id);
  p[word.deckId].learnedWords.add(word.id);

  // Sync lên backend (fire-and-forget, không block UI)
  const user = typeof currentUser !== 'undefined' ? currentUser : window.currentUser;
  if (user && user.token) {
    fetch(`${BACKEND_API_URL}/progress/${word.deckId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${user.token}` },
      body: JSON.stringify({ word_id: word.id, status: 'learned' }),
    }).catch(() => {});
  }

  // Lưu localStorage (cho user chưa đăng nhập)
  if (typeof saveDataToStorage === 'function') saveDataToStorage();
}
