/* ==========================================================================
   VocabFlow — reminders.js
   Hệ thống nhắc nhở ôn tập:
     1. Nav badge — luôn hiển thị số từ cần ôn trên menu "Ôn Tập"
     2. Review Inbox — card tổng hợp đầu tab Ôn Tập
     3. In-app reminder toast — 1 lần / ngày khi mở app
     4. Browser Notification API — sau khi user cấp quyền
   ========================================================================== */

(function () {
  'use strict';

  // ── Helpers ──────────────────────────────────────────────────────────────
  function todayKey() {
    return new Date().toISOString().slice(0, 10); // "YYYY-MM-DD"
  }

  function getReviewCount() {
    return typeof window.getReviewNeededWords === 'function'
      ? window.getReviewNeededWords().length : 0;
  }

  function getSrsCount() {
    return typeof window.getSrsDueCount === 'function'
      ? window.getSrsDueCount() : (window.__srsDueCount || 0);
  }

  // ── 1. NAV BADGE ─────────────────────────────────────────────────────────
  function updateNavBadge() {
    const total = getReviewCount() + getSrsCount();

    // Desktop nav
    const navLink = document.querySelector('.navigation .nav-link[data-view-target="review"]');
    if (navLink) {
      let badge = navLink.querySelector('.review-nav-badge');
      if (!badge) {
        badge = document.createElement('span');
        badge.className = 'review-nav-badge';
        navLink.appendChild(badge);
      }
      badge.textContent = total > 99 ? '99+' : String(total);
      badge.style.display = total > 0 ? 'inline-flex' : 'none';
    }

    // Mobile bottom nav
    const mobileNavItem = document.querySelector('.mobile-nav-item[data-view-target="review"]');
    if (mobileNavItem) {
      let mbadge = mobileNavItem.querySelector('.review-nav-badge');
      if (!mbadge) {
        mbadge = document.createElement('span');
        mbadge.className = 'review-nav-badge review-nav-badge--mobile';
        mobileNavItem.style.position = 'relative';
        mobileNavItem.appendChild(mbadge);
      }
      mbadge.textContent = total > 99 ? '99+' : String(total);
      mbadge.style.display = total > 0 ? 'inline-flex' : 'none';
    }
  }

  // ── 2. REVIEW NEEDED MODE CARD ───────────────────────────────────────────
  function updateReviewInbox() {
    const reviewCount = getReviewCount();
    const srsCount    = getSrsCount();
    const total       = reviewCount + srsCount;

    const rnReviewEl = document.getElementById('rn-review-count');
    const rnSrsEl    = document.getElementById('rn-srs-count');
    const rnEmptyMsg = document.getElementById('rn-empty-msg');
    const modeCard   = document.getElementById('mode-review-needed');
    const quizBtn    = document.getElementById('start-review-needed-quiz-btn');
    const fillBtn    = document.getElementById('start-review-needed-fill-btn');

    if (rnReviewEl) rnReviewEl.textContent = reviewCount;
    if (rnSrsEl)    rnSrsEl.textContent    = srsCount;

    if (total === 0) {
      if (rnEmptyMsg) rnEmptyMsg.style.display = 'block';
      if (quizBtn)    quizBtn.disabled = true;
      if (fillBtn)    fillBtn.disabled = true;
      if (modeCard)   modeCard.classList.add('rn-empty');
    } else {
      if (rnEmptyMsg) rnEmptyMsg.style.display = 'none';
      if (quizBtn)    quizBtn.disabled = false;
      if (fillBtn)    fillBtn.disabled = false;
      if (modeCard)   modeCard.classList.remove('rn-empty');
    }

    // Cập nhật deck select với các bộ từ có từ cần ôn
    _populateDeckSelect();

    // Thông báo bộ từ nhóm
    _checkGroupDeckReview();

    // Cập nhật nav badge
    updateNavBadge();
  }

  function _populateDeckSelect() {
    const sel = document.getElementById('review-needed-deck-select');
    if (!sel) return;
    const currentVal = sel.value;

    sel.innerHTML = '<option value="all">📚 Tất cả bộ từ</option>';

    if (typeof window.getReviewNeededWords === 'function') {
      const words = window.getReviewNeededWords();
      // Tổng hợp các deckId có từ cần ôn
      const deckMap = new Map();
      words.forEach(w => {
        if (!deckMap.has(w.deckId)) deckMap.set(w.deckId, { name: w.deckName, count: 0 });
        deckMap.get(w.deckId).count++;
      });
      deckMap.forEach((info, deckId) => {
        const opt = document.createElement('option');
        opt.value = deckId;
        opt.textContent = `${info.name} (${info.count} từ)`;
        sel.appendChild(opt);
      });
    }

    // SRS nếu có
    const srsCount = getSrsCount();
    if (srsCount > 0) {
      const srsOpt = document.createElement('option');
      srsOpt.value = 'srs';
      srsOpt.textContent = `🔄 SRS đến hạn (${srsCount} từ)`;
      sel.appendChild(srsOpt);
    }

    // Khôi phục giá trị đã chọn nếu còn hợp lệ
    if ([...sel.options].some(o => o.value === currentVal)) sel.value = currentVal;
  }

  function _checkGroupDeckReview() {
    const chip     = document.getElementById('rn-group-chip');
    const nameEl   = document.getElementById('rn-group-name');
    if (!chip) return;

    // Kiểm tra xem có đang ở group study mode không và có từ cần xem lại không
    const inGroup = typeof window.groupStudyMode !== 'undefined' && window.groupStudyMode;
    const deck    = window.activeGroupDeck || window.groupStudyDeck;

    if (inGroup && deck) {
      const reviewNeededInGroup = typeof window.getReviewNeededWords === 'function'
        ? window.getReviewNeededWords().filter(w => w.deckId === deck.id)
        : [];
      if (reviewNeededInGroup.length > 0 || getSrsCount() > 0) {
        chip.classList.remove('hidden');
        if (nameEl) nameEl.textContent = deck.name || 'bộ từ nhóm';
        return;
      }
    }
    chip.classList.add('hidden');
  }

  // Expose để srs.js và decks.js có thể gọi
  window.updateReviewInbox = updateReviewInbox;

  // ── 3. IN-APP REMINDER TOAST ─────────────────────────────────────────────
  function showReminderToast(total, reviewCount, srsCount) {
    if (total === 0) return;

    let parts = [];
    if (reviewCount > 0) parts.push(`<b>${reviewCount}</b> từ cần xem lại`);
    if (srsCount    > 0) parts.push(`<b>${srsCount}</b> từ SRS đến hạn`);

    const toast = document.createElement('div');
    toast.className = 'reminder-toast';
    toast.innerHTML = `
      <div class="reminder-toast-icon">📚</div>
      <div class="reminder-toast-body">
        <p class="reminder-toast-title">Nhắc ôn tập hôm nay</p>
        <p class="reminder-toast-sub">${parts.join(' · ')}</p>
      </div>
      <button class="reminder-toast-action" id="reminder-toast-go">Ôn ngay →</button>
      <button class="reminder-toast-close" id="reminder-toast-close" title="Đóng">✕</button>
    `;
    document.body.appendChild(toast);

    // Hiệu ứng slide-in
    requestAnimationFrame(() => toast.classList.add('reminder-toast--show'));

    // Auto-close sau 12 giây
    const autoClose = setTimeout(() => dismissToast(toast), 12000);

    toast.querySelector('#reminder-toast-close').addEventListener('click', () => {
      clearTimeout(autoClose);
      dismissToast(toast);
    });

    toast.querySelector('#reminder-toast-go').addEventListener('click', () => {
      clearTimeout(autoClose);
      dismissToast(toast);
      if (typeof switchView === 'function') switchView('review');
    });
  }

  function dismissToast(toast) {
    toast.classList.remove('reminder-toast--show');
    toast.classList.add('reminder-toast--hide');
    setTimeout(() => toast.remove(), 400);
  }

  // ── 4. BROWSER NOTIFICATION API ──────────────────────────────────────────
  function sendBrowserNotification(total, reviewCount, srsCount) {
    if (!('Notification' in window)) return;
    if (Notification.permission !== 'granted') return;
    // Chỉ gửi 1 lần / session
    if (sessionStorage.getItem('vf_notif_sent')) return;
    sessionStorage.setItem('vf_notif_sent', '1');

    let body = '';
    if (reviewCount > 0 && srsCount > 0)
      body = `${reviewCount} từ cần xem lại · ${srsCount} từ SRS đến hạn`;
    else if (reviewCount > 0)
      body = `Bạn có ${reviewCount} từ đang chờ được ôn lại.`;
    else
      body = `Bạn có ${srsCount} từ SRS đến hạn ôn tập hôm nay.`;

    try {
      new Notification('VocabFlow — Nhắc ôn tập 📚', {
        body,
        icon: '/favicon.ico',
        badge: '/favicon.ico',
        tag: 'vocabflow-review',
        renotify: false,
      });
    } catch {}
  }

  function requestNotificationPermission() {
    if (!('Notification' in window)) return;
    if (Notification.permission === 'default') {
      // Không hỏi ngay — chờ user tương tác (best practice)
      // Sẽ hỏi khi user click "Bật nhắc nhở" trong settings
    }
  }

  // Gọi bởi Settings page khi user bật notification
  window.vfRequestNotificationPermission = async function () {
    if (!('Notification' in window)) {
      alert('Trình duyệt của bạn không hỗ trợ thông báo.');
      return false;
    }
    const result = await Notification.requestPermission();
    return result === 'granted';
  };

  // ── MAIN: chạy sau khi data đã load ──────────────────────────────────────
  function runReminderCheck() {
    const reviewCount = getReviewCount();
    const srsCount    = getSrsCount();
    const total       = reviewCount + srsCount;

    updateNavBadge();
    updateReviewInbox();

    if (total === 0) return;

    // In-app toast: 1 lần / ngày (nếu user chưa tắt)
    const inappEnabled = localStorage.getItem('vf_inapp_reminder') !== 'off';
    if (inappEnabled) {
      const lastShown = localStorage.getItem('vf_reminder_date');
      if (lastShown !== todayKey()) {
        localStorage.setItem('vf_reminder_date', todayKey());
        // Delay nhỏ để app đã render xong
        setTimeout(() => showReminderToast(total, reviewCount, srsCount), 1800);
      }
    }

    // Browser notification
    sendBrowserNotification(total, reviewCount, srsCount);
  }

  // Expose để main.js có thể gọi sau khi data load xong
  window.runReminderCheck = runReminderCheck;


})();
