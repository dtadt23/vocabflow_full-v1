// ─── AVATAR MODULE ───────────────────────────────────────────────
    // Avatar lưu trên SERVER (MongoDB) — không dùng localStorage nữa
    // API: POST /api/user/avatar  { avatar: base64DataURL }
    //      GET  /api/user/me      → trả về field avatar
    // Cache nhẹ trong memory để tránh nhấp nháy
    window._avatarCache = null;

    function migrateAvatar() {} // giữ lại để không lỗi nếu nơi khác gọi

    function getInitials(name) {
      if (!name) return '?';
      const clean = name.includes('@') ? name.split('@')[0] : name;
      const parts = clean.split(/[\s._-]+/).filter(Boolean);
      if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
      return clean.slice(0, 2).toUpperCase();
    }

    function avatarGradient(name) {
      const gradients = [
        'linear-gradient(135deg, hsl(214 90% 52%), hsl(258 80% 62%))',
        'linear-gradient(135deg, hsl(162 72% 42%), hsl(214 90% 52%))',
        'linear-gradient(135deg, hsl(280 72% 55%), hsl(214 90% 52%))',
        'linear-gradient(135deg, hsl(24 90% 55%), hsl(280 72% 55%))',
        'linear-gradient(135deg, hsl(340 80% 55%), hsl(24 90% 55%))',
      ];
      let hash = 0;
      for (const c of (name||'')) hash += c.charCodeAt(0);
      return gradients[hash % gradients.length];
    }

    function loadAvatar(username) {
      // Lấy avatar_url từ currentUser — thêm backend base URL nếu là relative path
      const rawUrl = (window.currentUser && window.currentUser.avatar_url) || null;
      const apiBase = (window.BACKEND_API_URL || 'http://127.0.0.1:5000/api').replace(/\/api$/, '');
      const stored = rawUrl
        ? (rawUrl.startsWith('http') ? rawUrl : apiBase + rawUrl)
        : null;
      const initials = getInitials(username);
      const grad = avatarGradient(username);

      // Helper to apply avatar to a circle
      function applyToCircle(img, ini, circle) {
        if (!circle) return;
        circle.style.background = stored ? 'transparent' : grad;
        if (stored) {
          // Ảnh mất thì hiện chữ cái thay vì khung ảnh hỏng.
          img.onerror = () => { img.style.display = 'none'; ini.style.display = 'flex'; ini.textContent = initials; circle.style.background = grad; };
          img.src = stored; img.style.display = 'block'; ini.style.display = 'none';
        }
        else { img.style.display = 'none'; ini.style.display = 'flex'; ini.textContent = initials; }
      }

      // Header avatar
      const hBtn = document.getElementById('header-avatar-btn');
      const hImg = document.getElementById('header-avatar-img');
      const hIni = document.getElementById('header-avatar-initials');
      if (hBtn) {
        hBtn.classList.remove('hidden');
        applyToCircle(hImg, hIni, hBtn);
      }

      // Settings avatar
      const sCircle = document.getElementById('settings-avatar-circle');
      const sImg = document.getElementById('settings-avatar-img');
      const sIni = document.getElementById('settings-avatar-initials');
      const sName = document.getElementById('settings-username-display');
      if (sCircle) applyToCircle(sImg, sIni, sCircle);
      if (sName) sName.textContent = username ? (username.includes('@') ? username.split('@')[0] : username) : 'Học viên';
    }

    function hideAvatar() {
      const hBtn = document.getElementById('header-avatar-btn');
      if (hBtn) hBtn.classList.add('hidden');
    }

    // Expose ra window để script.js có thể gọi trực tiếp
    window.loadAvatar = loadAvatar;
    window.hideAvatar = hideAvatar;

    // File upload handler (in Settings)
    // Ô chọn ảnh nằm trong views/settings.html, nạp sau file này: bắt sự kiện ở document.
    document.addEventListener('change', function(e) {
      if (e.target.id !== 'avatar-file-input') return;
      const file = e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = ev => {
        const img = new Image();
        img.onload = async () => {
          const canvas = document.createElement('canvas');
          canvas.width = canvas.height = 200;
          const ctx = canvas.getContext('2d');
          const size = Math.min(img.width, img.height);
          const sx = (img.width - size) / 2, sy = (img.height - size) / 2;
          ctx.drawImage(img, sx, sy, size, size, 0, 0, 200, 200);
          const dataUrl = canvas.toDataURL('image/jpeg', 0.85);
          // Lấy token — ưu tiên window.currentUser, fallback localStorage
          const u = window.currentUser;
          const token = (u && u.token) || localStorage.getItem('vocabflow_authToken');
          const username = (u && u.username) || '';
          if (!token) { alert('Vui lòng đăng nhập để lưu ảnh đại diện.'); return; }
          // Upload lên server — lưu vào MongoDB
          try {
            const apiBase = window.BACKEND_API_URL || 'http://127.0.0.1:5000/api';
            const res = await fetch(apiBase + '/user/avatar', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
              body: JSON.stringify({ avatar: dataUrl })
            });
            if (res.ok) {
              const result = await res.json();
              // Lưu full URL ngay để loadAvatar dùng được
              const base = (window.BACKEND_API_URL || 'http://127.0.0.1:5000/api').replace(/\/api$/, '');
              const avatarUrl = result.avatar_url
                ? base + result.avatar_url + '?t=' + Date.now()
                : null;
              if (window.currentUser) window.currentUser.avatar_url = avatarUrl;
              loadAvatar(username);
            } else {
              const err = await res.json();
              alert('Lỗi lưu ảnh: ' + (err.msg || 'Không xác định'));
            }
          } catch(e) {
            alert('Không thể kết nối server để lưu ảnh.');
          }
        };
        img.src = ev.target.result;
      };
      reader.readAsDataURL(file);
      e.target.value = '';
    });

    // Hide any "Chào, ..." greeting button that script.js may inject into .user-area
    (function hideGreeting() {
      function scanAndHide() {
        document.querySelectorAll('.user-area button, .user-area a').forEach(el => {
          if (/ch[àa]o/i.test(el.textContent)) el.style.display = 'none';
        });
      }
      scanAndHide();
      const ua = document.querySelector('.user-area');
      if (ua) new MutationObserver(scanAndHide).observe(ua, { childList: true, subtree: true, characterData: true });
    })();

    // Hook into updateAuthUI to sync avatar
    const _origUpdateAuthUI = window.updateAuthUI;
    window.updateAuthUI = function() {
      if (_origUpdateAuthUI) _origUpdateAuthUI.apply(this, arguments);
      migrateAvatar();
      if (window.currentUser && window.currentUser.token) {
        loadAvatar(window.currentUser.username || '');
        const loginBtn = document.getElementById('open-login-modal-btn');
        if (loginBtn) loginBtn.classList.add('hidden');
      } else {
        hideAvatar();
      }
    };

    // *** KEY FIX: gọi loadAvatar sau khi toàn bộ JS đã load + init() đã chạy xong ***
    // script.js gọi updateAuthUI() trước khi hook này được gắn vào window
    // nên cần gọi lại ở đây để đảm bảo avatar hiện ngay khi vào trang
    window.addEventListener('load', function() {
      if (window.currentUser && window.currentUser.token) {
        // avatar_url đã có từ loadDataFromStorage() — hiển thị ngay
        loadAvatar(window.currentUser.username || '');
        const loginBtn = document.getElementById('open-login-modal-btn');
        if (loginBtn) loginBtn.classList.add('hidden');
      }
    });

    // Also hook into settings view switch
    const _origSwitchView = window.switchView;
    window.switchView = function(view) {
      if (_origSwitchView) _origSwitchView.apply(this, arguments);
      if (view === 'settings' && window.currentUser) {
        loadAvatar(window.currentUser.username || '');
        updateSrsBadges();
      }
      if (view === 'review') updateSrsBadges();
    };

    // ─── SRS MODULE ───────────────────────────────────────────────────
    const SRS_KEY = 'vocabflow_srs';

    const SRS_OWNER_KEY = 'vocabflow_srs_owner';
    // Đổi sang tài khoản khác trên cùng máy thì bỏ lịch của người trước
    // (lịch của họ vẫn nằm trên máy chủ). Lịch học lúc chưa đăng nhập thì được giữ.
    function claimSrsOwner() {
      const user = window.currentUser?.username;
      if (!user) return;
      const owner = localStorage.getItem(SRS_OWNER_KEY);
      if (owner === user) return;
      if (owner) localStorage.removeItem(SRS_KEY);
      localStorage.setItem(SRS_OWNER_KEY, user);
    }
    function getSrsData() {
      claimSrsOwner();
      try { return JSON.parse(localStorage.getItem(SRS_KEY) || '{}'); }
      catch { return {}; }
    }
    function saveSrsData(data) {
      localStorage.setItem(SRS_KEY, JSON.stringify(data));
      scheduleSrsSync();
    }

    // ─── SRS DB SYNC ──────────────────────────────────────────────────
    // Debounce: gom các thay đổi trong 3s rồi mới gửi một request duy nhất
    let _srsSyncTimer = null;
    function scheduleSrsSync() {
      if (!window.currentUser || !window.currentUser.token) return;
      clearTimeout(_srsSyncTimer);
      _srsSyncTimer = setTimeout(() => _pushSrsToDb(), 3000);
    }

    async function _pushSrsToDb() {
      const data = getSrsData();
      if (!data || Object.keys(data).length === 0) return;
      const token = window.currentUser && window.currentUser.token;
      if (!token) return;
      try {
        await fetch((window.BACKEND_API_URL || '/api') + '/srs/progress', {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
          body: JSON.stringify({ words: data }),
        });
      } catch (e) {
        console.warn('SRS sync thất bại (sẽ thử lại lần sau):', e.message);
      }
    }

    async function loadSrsFromDb() {
      const token = window.currentUser && window.currentUser.token;
      if (!token) return;
      claimSrsOwner();
      try {
        const res = await fetch((window.BACKEND_API_URL || '/api') + '/srs/progress', {
          headers: { 'Authorization': 'Bearer ' + token },
        });
        if (!res.ok) return;
        const { srs } = await res.json();
        if (!srs || Object.keys(srs).length === 0) return;
        // Lần ôn mới nhất thắng; cùng ngày ôn thì giữ bản trên máy
        const local = getSrsData();
        const merged = { ...local };
        for (const [k, v] of Object.entries(srs)) {
          const loc = local[k];
          if (!loc || (v.lastReview || '') > (loc.lastReview || '')) {
            merged[k] = v;
          }
        }
        saveSrsData(merged);
        updateSrsBadges();
      } catch (e) {
        console.warn('Không load được SRS từ DB:', e.message);
      }
    }

    // Expose để auth.js gọi khi login thành công
    window.loadSrsFromDb = loadSrsFromDb;

    // SM-2 simplified: rate ∈ {0=again, 1=hard, 2=good, 3=easy}
    function sm2Update(card, rating) {
      let { interval = 1, ef = 2.5, reps = 0 } = card;
      const today = todayStr();
      if (rating === 0) { // again
        interval = 1; reps = 0;
      } else if (rating === 1) { // hard
        ef = Math.max(1.3, ef - 0.15);
        interval = Math.max(1, Math.round(interval * 1.2));
        reps++;
      } else if (rating === 2) { // good
        if (reps === 0) interval = 1;
        else if (reps === 1) interval = 3;
        else interval = Math.round(interval * ef);
        ef = Math.max(1.3, ef + 0.0);
        reps++;
      } else { // easy
        if (reps === 0) interval = 4;
        else interval = Math.round(interval * ef * 1.3);
        ef = Math.min(3.0, ef + 0.15);
        reps++;
      }
      const next = new Date();
      next.setDate(next.getDate() + interval);
      return { ...card, interval, ef, reps, lastReview: today, nextReview: localDay(next) };
    }

    function todayStr() { return localDay(); }

    // Kết quả Trắc nghiệm / Điền từ cập nhật lịch ôn ngắt quãng.
    window.srsGradeByWord = function(wordObj, correct) {
      const data = getSrsData();
      const chu = (wordObj?.word || '').toLowerCase();
      const key = data[wordObj?.id] ? wordObj.id
        : Object.keys(data).find(k => (data[k].word || '').toLowerCase() === chu);
      if (!key) return;
      if (correct && data[key].nextReview > todayStr()) return; // chưa đến hạn thì không đẩy lịch
      data[key] = sm2Update(data[key], correct ? 2 : 0);
      saveSrsData(data);
      updateSrsBadges();
    };

    // Register a word as "learned today" for SRS
    function srsRegisterWord(wordObj, deckName) {
      const data = getSrsData();
      const key = wordObj.id;
      if (!data[key]) {
        data[key] = { word: wordObj.word, ipa: wordObj.ipa || '', meaning: wordObj.meaning,
          exampleEn: wordObj.example?.en || '', deckName: deckName || '',
          interval: 1, ef: 2.5, reps: 0,
          learnedDate: todayStr(),
          nextReview: todayStr() // due tomorrow after first review
        };
      }
      saveSrsData(data);
    }

    // Hook into handleMarkWord to capture learned words
    const _origHandleMarkWord = window.handleMarkWord;
    window.handleMarkWord = async function(status) {
      // Lấy từ TRƯỚC khi gọi hàm gốc (hàm gốc nhảy sang từ kế). Các biến khai báo bằng let
      // trong main.js không nằm trên window nên phải gọi thẳng tên.
      const deck = _getActiveDeck();
      const word = deck?.words?.[currentIndex];
      const deckName = deck?.name || '';
      if (_origHandleMarkWord) await _origHandleMarkWord.apply(this, arguments);
      if (status === 'learned' && word) srsRegisterWord(word, deckName);
      updateSrsBadges();
    };

    function allCards() {
      return Object.entries(getSrsData()).map(([id, card]) => ({ ...card, id }));
    }

    function getDueWords() {
      const today = todayStr();
      return allCards().filter(w => w.nextReview <= today);
    }

    function getTodayWords() {
      const today = todayStr();
      return allCards().filter(w => w.learnedDate === today);
    }

    function updateSrsBadges() {
      const due = getDueWords().length;
      const tod = getTodayWords().length;
      const dBadge = document.getElementById('srs-due-count-badge');
      const tBadge = document.getElementById('srs-today-count-badge');
      if (dBadge) dBadge.textContent = due + ' từ đến hạn';
      if (tBadge) tBadge.textContent = tod + ' từ hôm nay';
      if (dBadge) dBadge.style.background = due > 0 ? 'hsl(214 90% 52%)' : '';
      if (dBadge) dBadge.style.color = due > 0 ? 'white' : '';
      // Expose cho reminder system
      window.__srsDueCount = due;
      if (typeof window.updateReviewInbox === 'function') window.updateReviewInbox();
    }

    // Expose getDueWords ra global scope cho reminder system
    window.getSrsDueCount  = () => getDueWords().length;
    window.getSrsDueWords  = () => getDueWords();

    // ─── SRS GAME ────────────────────────────────────────────────────
    let srsQueue = [], srsIdx = 0, srsStats = { again:0, good:0, easy:0 };
    let srsDataSnapshot = {};

    function openSrsGame(mode) {
      const words = mode === 'due' ? getDueWords() : getTodayWords();
      if (words.length === 0) {
        alert(mode === 'due'
          ? 'Chưa có từ nào đến hạn ôn! Hãy học thêm từ mới hoặc quay lại sau.'
          : 'Bạn chưa học từ nào hôm nay. Hãy vào Bài học để bắt đầu!');
        return;
      }
      srsDataSnapshot = getSrsData();
      // Shuffle
      srsQueue = [...words].sort(() => Math.random() - 0.5);
      srsIdx = 0;
      srsStats = { again: 0, good: 0, easy: 0 };

      const label = document.getElementById('srs-mode-label');
      if (label) label.textContent = mode === 'due' ? '⏰ Ôn Lặp Lại Ngắt Quãng' : '📅 Từ Học Hôm Nay';

      document.getElementById('srs-overlay').classList.remove('hidden');
      document.getElementById('srs-result').classList.add('hidden');
      document.getElementById('srs-card-area').classList.remove('hidden');
      srsShowCard();
    }

    function srsShowCard() {
      if (srsIdx >= srsQueue.length) { srsShowResult(); return; }
      const word = srsQueue[srsIdx];
      const total = srsQueue.length;

      document.getElementById('srs-current-num').textContent = srsIdx + 1;
      document.getElementById('srs-total-num').textContent = total;
      const pct = ((srsIdx) / total) * 100;
      document.getElementById('srs-progress-fill').style.width = pct + '%';

      document.getElementById('srs-meaning-display').textContent = word.meaning;
      document.getElementById('srs-example-hint').textContent = word.exampleEn ? '"' + word.exampleEn + '"' : '';
      document.getElementById('srs-word-display').textContent = word.word;
      document.getElementById('srs-ipa-display').textContent = word.ipa || '';
      document.getElementById('srs-example-back').textContent = word.exampleEn ? '"' + word.exampleEn + '"' : '';

      // Compute preview intervals
      const cur = srsDataSnapshot[word.id] || { interval: word.interval || 1, ef: word.ef || 2.5, reps: word.reps || 0 };
      const iHard = Math.max(1, Math.round((cur.interval || 1) * 1.2));
      const iGood = (cur.reps||0) < 2 ? (cur.reps||0) === 0 ? 1 : 3 : Math.round((cur.interval||1) * (cur.ef||2.5));
      const iEasy = (cur.reps||0) === 0 ? 4 : Math.round((cur.interval||1) * (cur.ef||2.5) * 1.3);
      document.getElementById('srs-int-hard').textContent = '+' + iHard + ' ngày';
      document.getElementById('srs-int-good').textContent = '+' + iGood + ' ngày';
      document.getElementById('srs-int-easy').textContent = '+' + iEasy + ' ngày';

      // Show front
      document.getElementById('srs-card-front').classList.remove('hidden');
      document.getElementById('srs-card-back').classList.add('hidden');
    }

    function srsRate(rating) {
      const word = srsQueue[srsIdx];
      // Find key in srs data
      const data = getSrsData();
      const key = data[word.id] ? word.id : null;
      if (key && (rating === 0 || data[key].nextReview <= todayStr())) {
        data[key] = sm2Update(data[key], rating);
        saveSrsData(data);
        srsDataSnapshot = data;
      }
      if (rating === 0) srsStats.again++;
      else if (rating === 2) srsStats.good++;
      else if (rating === 3) srsStats.easy++;
      else srsStats.good++;

      srsIdx++;
      srsShowCard();
    }

    function srsShowResult() {
      document.getElementById('srs-card-area').classList.add('hidden');
      document.getElementById('srs-result').classList.remove('hidden');
      document.getElementById('srs-res-again').textContent = srsStats.again;
      document.getElementById('srs-res-good').textContent = srsStats.good;
      document.getElementById('srs-res-easy').textContent = srsStats.easy;
      const total = srsQueue.length;
      const pct = total > 0 ? Math.round(((srsStats.good + srsStats.easy) / total) * 100) : 0;
      document.getElementById('srs-result-msg').textContent =
        pct >= 80 ? '🔥 Tuyệt vời! Bộ nhớ của bạn rất tốt hôm nay.' :
        pct >= 50 ? '💪 Tiến bộ tốt! Tiếp tục ôn tập nhé.' :
        '🌱 Đừng nản lòng — lặp lại nhiều hơn sẽ nhớ thôi!';
      document.getElementById('srs-progress-fill').style.width = '100%';
      updateSrsBadges();
      if (total > 0) window.trackStudyActivity?.(); // ôn thẻ cũng tính là có học hôm nay
    }

    // Wire up buttons
    // Hai nút này nằm trong views/learning.html, nạp sau file này.
    document.addEventListener('click', (e) => {
      if (e.target.closest('#start-srs-due-btn')) openSrsGame('due');
      else if (e.target.closest('#start-srs-today-btn')) openSrsGame('today');
    });
    document.getElementById('srs-show-btn')?.addEventListener('click', () => {
      document.getElementById('srs-card-front').classList.add('hidden');
      document.getElementById('srs-card-back').classList.remove('hidden');
    });
    document.getElementById('srs-btn-again')?.addEventListener('click', () => srsRate(0));
    document.getElementById('srs-btn-hard')?.addEventListener('click',  () => srsRate(1));
    document.getElementById('srs-btn-good')?.addEventListener('click',  () => srsRate(2));
    document.getElementById('srs-btn-easy')?.addEventListener('click',  () => srsRate(3));
    document.getElementById('srs-close-btn')?.addEventListener('click', () => {
      document.getElementById('srs-overlay').classList.add('hidden');
      updateSrsBadges();
    });
    document.getElementById('srs-finish-btn')?.addEventListener('click', () => {
      document.getElementById('srs-overlay').classList.add('hidden');
      updateSrsBadges();
    });

    // Init on load
    document.addEventListener('DOMContentLoaded', () => {
      setTimeout(() => {
        updateSrsBadges();
        if (window.currentUser) loadAvatar(window.currentUser.username || '');
      }, 600);
    });