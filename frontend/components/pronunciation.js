(function () {
  'use strict';

  // ── State ─────────────────────────────────────────────────────────────────
  let pgWords    = [];
  let pgIndex    = 0;
  let pgScores   = [];
  let mediaRecorder  = null;
  let audioChunks    = [];

  // Web Speech API state
  let _srRecog   = null;   // SpeechRecognition instance
  let _srResult  = null;   // [{transcript, confidence}]
  let _srDone    = false;  // recognition finished flag

  const $ = id => document.getElementById(id);
  const _SR = window.SpeechRecognition || window.webkitSpeechRecognition || null;

  // ── Helpers ───────────────────────────────────────────────────────────────
  function showState(name) {
    ['idle', 'recording', 'analyzing', 'result', 'final'].forEach(s => {
      const el = $(`pg-state-${s}`);
      if (el) el.classList.toggle('hidden', s !== name);
    });
  }

  function updateProgress() {
    const numEl = $('pronun-current-num');
    const totEl = $('pronun-total-num');
    const fill  = $('pronun-progress-fill');
    if (numEl) numEl.textContent = Math.min(pgIndex + 1, pgWords.length);
    if (totEl) totEl.textContent = pgWords.length;
    if (fill)  fill.style.width = (pgWords.length ? (pgIndex / pgWords.length) * 100 : 0) + '%';
    if (pgScores.length) {
      const avg = Math.round(pgScores.reduce((a, b) => a + b, 0) / pgScores.length);
      const avgEl = $('pronun-avg-score');
      if (avgEl) avgEl.textContent = avg;
    }
  }

  function loadWord(idx) {
    if (idx >= pgWords.length) { showFinalResult(); return; }
    const w = pgWords[idx];
    if ($('pg-word'))    $('pg-word').textContent    = w.word    || '';
    if ($('pg-ipa'))     $('pg-ipa').textContent     = w.ipa     ? `/${w.ipa.replace(/^\/|\/$/g, '')}/` : '';
    if ($('pg-meaning')) $('pg-meaning').textContent = w.meaning || '';
    // Hiển thị badge engine
    const badge = $('pg-engine-badge');
    if (badge) badge.textContent = '🤖 Gemini AI';
    showState('idle');
    updateProgress();
  }

  function scoreColor(s) {
    if (s >= 80) return 'hsl(158 64% 42%)';
    if (s >= 60) return 'hsl(45 90% 50%)';
    return 'hsl(4 86% 56%)';
  }

  function renderResult(data) {
    const score = data.score || 0;
    pgScores.push(score);

    const arc = $('pg-score-arc');
    if (arc) {
      const circ = 2 * Math.PI * 26;
      arc.style.strokeDasharray  = circ;
      arc.style.strokeDashoffset = circ * (1 - score / 100);
      arc.style.stroke = scoreColor(score);
    }
    const numEl = $('pg-score-num');
    if (numEl) { numEl.textContent = score; numEl.style.color = scoreColor(score); }

    const word = pgWords[pgIndex] || {};
    if ($('pg-verdict'))     $('pg-verdict').textContent     = data.overall || '';
    if ($('pg-verdict-sub')) $('pg-verdict-sub').textContent = word.word    || '';

    let html = '';
    if (data.correct)           html += `<div class="pg-fb-item correct">&#10003; ${escHtml(data.correct)}</div>`;
    if (data.errors)            html += `<div class="pg-fb-item error">&#9888; ${escHtml(data.errors)}</div>`;
    if (data.tip)               html += `<div class="pg-fb-item tip">&#128161; ${escHtml(data.tip)}</div>`;
    if (data.phonetic_feedback) html += `<div class="pg-fb-item phonetic">&#128288; ${escHtml(data.phonetic_feedback)}</div>`;
    // Engine badge trong result
    const engineLabel = data.engine === 'webspeech' ? '⚡ Web Speech (miễn phí)' : '🤖 Gemini AI';
    html += `<div class="pg-fb-item engine-info" style="opacity:.6;font-size:.75rem;margin-top:4px">${engineLabel}</div>`;
    if ($('pg-feedback-list')) $('pg-feedback-list').innerHTML = html;

    const dot = document.createElement('div');
    dot.className = 'pg-score-dot ' + (score >= 80 ? 'great' : score >= 60 ? 'good' : 'poor');
    dot.title = `${word.word || ''}: ${score}`;
    dot.textContent = score;
    const scores = $('pronun-session-scores');
    if (scores) scores.appendChild(dot);

    showState('result');
    updateProgress();
  }

  function showFinalResult() {
    const avg  = pgScores.length ? Math.round(pgScores.reduce((a, b) => a + b, 0) / pgScores.length) : 0;
    const best = pgScores.length ? Math.max(...pgScores) : 0;
    const emoji = avg >= 80 ? '🏆' : avg >= 60 ? '👍' : '💪';
    const title = avg >= 80 ? 'Xuất sắc!' : avg >= 60 ? 'Tốt lắm!' : 'Cần luyện thêm!';

    if ($('pg-final-emoji')) $('pg-final-emoji').textContent = emoji;
    if ($('pg-final-title')) $('pg-final-title').textContent = title;
    if ($('pg-final-avg'))   $('pg-final-avg').textContent   = avg  + '/100';
    if ($('pg-final-best'))  $('pg-final-best').textContent  = best + '/100';
    if ($('pg-final-words')) $('pg-final-words').textContent = pgScores.length + ' từ';

    const breakdown = $('pg-final-breakdown');
    if (breakdown) {
      breakdown.innerHTML = pgWords.slice(0, pgScores.length).map((w, i) => {
        const s   = pgScores[i] || 0;
        const cls = s >= 80 ? 'great' : s >= 60 ? 'good' : 'poor';
        return `<span class="pg-final-word-badge ${cls}">${escHtml(w.word)} ${s}</span>`;
      }).join('');
    }

    showState('final');
    const fill  = $('pronun-progress-fill');
    const numEl = $('pronun-current-num');
    if (fill)  fill.style.width = '100%';
    if (numEl) numEl.textContent = pgWords.length;
  }

  // ── Web Speech API engine (FREE — không cần API key) ──────────────────────

  /** Levenshtein similarity 0..1 */
  function _lev(a, b) {
    if (a === b) return 1;
    if (!a || !b) return 0;
    // Kiểm tra nhanh: b chứa a (ví dụ phrase ngắn trong chuỗi dài hơn)
    if (b.includes(a)) return 0.95;
    if (a.includes(b)) return 0.80;
    const al = a.length, bl = b.length;
    const m = Array.from({ length: bl + 1 }, (_, i) => [i]);
    for (let j = 0; j <= al; j++) m[0][j] = j;
    for (let i = 1; i <= bl; i++)
      for (let j = 1; j <= al; j++)
        m[i][j] = b[i-1] === a[j-1]
          ? m[i-1][j-1]
          : 1 + Math.min(m[i-1][j], m[i][j-1], m[i-1][j-1]);
    return 1 - m[bl][al] / Math.max(al, bl);
  }

  function _normalizeWord(w) {
    return (w || '').toLowerCase().replace(/[^a-z0-9\s'-]/g, '').trim();
  }

  /** Tính điểm từ các alternative của Web Speech API */
  function _scoreWebSpeech(targetWord, alts) {
    const target = _normalizeWord(targetWord);
    let best = { score: 0, said: '', confidence: 0 };

    for (const alt of alts) {
      const said = _normalizeWord(alt.transcript);
      const sim  = _lev(target, said);
      // Kết hợp similarity + confidence của Web Speech
      const raw  = Math.round(sim * 100);
      const conf = alt.confidence || 0.75;
      const score = Math.min(100, Math.round(raw * (0.65 + 0.35 * conf)));
      if (score > best.score) best = { score, said, confidence: conf };
    }

    const s    = best.score;
    const said = best.said || '';
    let overall, correct, errors, tip, phonetic_feedback;

    if (s >= 85) {
      overall           = 'Xuất sắc';
      correct           = `Phát âm chính xác "${targetWord}"`;
      errors            = '';
      tip               = 'Tuyệt vời! Tiếp tục duy trì tốc độ và độ rõ.';
      phonetic_feedback = said ? `Trợ lý nghe: "${said}" ✓` : '';
    } else if (s >= 70) {
      overall           = 'Tốt';
      correct           = `Nhận diện được "${said || target}"`;
      errors            = '';
      tip               = 'Khá tốt! Luyện thêm độ rõ từng âm tiết.';
      phonetic_feedback = `Bạn nói: "${said}" — Mục tiêu: "${target}"`;
    } else if (s >= 45) {
      overall           = 'Khá';
      correct           = '';
      errors            = said ? `Trợ lý nghe: "${said}"` : 'Không nhận diện rõ';
      tip               = 'Hãy nghe mẫu phát âm, nói chậm và rõ từng âm.';
      phonetic_feedback = `Bạn nói: "${said || '(không rõ)'}" — Cần nói: "${target}"`;
    } else {
      overall           = 'Cần cải thiện';
      correct           = '';
      errors            = said ? `Nhận diện được: "${said}" — chưa khớp` : 'Không nhận diện được';
      tip               = 'Phát âm gần micro, to và rõ hơn. Nghe mẫu trước khi thử.';
      phonetic_feedback = `Mục tiêu: "${target}" — Hãy nghe mẫu và thử lại.`;
    }

    return { score: s, overall, correct, errors, tip, phonetic_feedback, engine: 'webspeech' };
  }

  function _startSpeechRecognition() {
    _srResult = null;
    _srDone   = false;
    if (!_SR) { _srDone = true; return; }
    try {
      _srRecog = new _SR();
      _srRecog.lang              = 'en-US';
      _srRecog.interimResults    = false;
      _srRecog.maxAlternatives   = 5;
      _srRecog.continuous        = false;
      _srRecog.onresult = e => {
        _srResult = Array.from(e.results[0]).map(r => ({
          transcript: r.transcript.trim(),
          confidence: r.confidence || 0.75,
        }));
        _srDone = true;
      };
      _srRecog.onerror = () => { _srDone = true; };
      _srRecog.onend   = () => { _srDone = true; };
      _srRecog.start();
    } catch(e) {
      _srDone = true;
    }
  }

  function _stopSpeechRecognition() {
    if (_srRecog) { try { _srRecog.stop(); } catch(_) {} }
  }

  // ── Recording ─────────────────────────────────────────────────────────────
  async function startRecording() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      audioChunks = [];
      // iPhone chỉ ghi được mp4.
      const mimeType = ['audio/webm', 'audio/ogg', 'audio/mp4'].find(t => MediaRecorder.isTypeSupported(t));
      mediaRecorder = new MediaRecorder(stream, { mimeType });
      mediaRecorder.ondataavailable = e => { if (e.data.size > 0) audioChunks.push(e.data); };
      mediaRecorder.start(100);

      // Khởi động Web Speech API song song (free engine)
      _startSpeechRecognition();

      showState('recording');
    } catch (e) {
      alert('Không thể truy cập microphone. Vui lòng cấp quyền trong trình duyệt.');
    }
  }

  function stopRecording() {
    if (!mediaRecorder || mediaRecorder.state === 'inactive') return;
    showState('analyzing');
    _stopSpeechRecognition();
    mediaRecorder.stop();
    mediaRecorder.stream.getTracks().forEach(t => t.stop());

    mediaRecorder.onstop = async () => {
      // Đợi tối đa 2.5 giây để Web Speech API trả kết quả
      const waitMs = 2500;
      const started = Date.now();
      await new Promise(resolve => {
        const check = setInterval(() => {
          if (_srDone || Date.now() - started > waitMs) {
            clearInterval(check);
            resolve();
          }
        }, 80);
      });

      // Gemini nghe chính bản ghi âm nên chấm trước; lỗi hoặc hết lượt mới so chữ trình duyệt nghe được.
      const w = pgWords[pgIndex] || {};
      try {
        const blob = new Blob(audioChunks, { type: audioChunks[0]?.type || 'audio/webm' });
        const audio = await _dataUrl(await _toWav(blob));
        const token = (window.currentUser && window.currentUser.token)
                      || localStorage.getItem('vocabflow_authToken');
        const huy = new AbortController();
        const hen = setTimeout(() => huy.abort(), 28000);
        let data;
        try {
          const res = await fetch(window.BACKEND_API_URL + '/pronunciation/check', {
            method : 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
            body: JSON.stringify({ word: w.word || '', ipa: w.ipa || '', audio }),
            signal: huy.signal,
          });
          if (!res.ok) throw new Error('Máy chủ báo lỗi ' + res.status);
          data = await res.json();
        } finally { clearTimeout(hen); }
        if (data.overall === 'Không phân tích được') throw new Error(data.errors);
        data.engine = 'gemini';
        renderResult(data);
      } catch (e) {
        if (_srResult && _srResult.length > 0) {
          renderResult(_scoreWebSpeech(w.word || '', _srResult));
          return;
        }
        renderResult({
          score: 0, overall: 'Chưa chấm được',
          errors: 'AI đang lỗi hoặc hết lượt.', correct: '', tip: 'Thử lại sau ít phút.',
          phonetic_feedback: '', engine: 'error',
        });
      }
    };
  }

  function _dataUrl(blob) {
    return new Promise((xong, loi) => {
      const r = new FileReader();
      r.onload = () => xong(r.result);
      r.onerror = loi;
      r.readAsDataURL(blob);
    });
  }

  // Đổi bản ghi sang WAV 16 kHz một kênh: định dạng Gemini chắc chắn đọc được. Không đổi được thì gửi nguyên.
  async function _toWav(blob) {
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const buf = await ctx.decodeAudioData(await blob.arrayBuffer());
      ctx.close();
      const rate = 16000;
      const off = new OfflineAudioContext(1, Math.ceil(buf.duration * rate), rate);
      const src = off.createBufferSource();
      src.buffer = buf; src.connect(off.destination); src.start();
      const pcm = (await off.startRendering()).getChannelData(0);
      const v = new DataView(new ArrayBuffer(44 + pcm.length * 2));
      const chu = (vt, s) => [...s].forEach((c, i) => v.setUint8(vt + i, c.charCodeAt(0)));
      chu(0, 'RIFF'); v.setUint32(4, 36 + pcm.length * 2, true); chu(8, 'WAVEfmt ');
      v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
      v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true);
      v.setUint16(32, 2, true); v.setUint16(34, 16, true);
      chu(36, 'data'); v.setUint32(40, pcm.length * 2, true);
      pcm.forEach((x, i) => v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, x)) * 32767, true));
      return new Blob([v], { type: 'audio/wav' });
    } catch {
      return blob;
    }
  }

  // ── Event delegation ──────────────────────────────────────────────────────
  document.addEventListener('click', function (e) {
    const target = e.target.closest
      ? (e.target.closest('#pg-mic-start')      || e.target.closest('#pg-mic-stop')      ||
         e.target.closest('#pg-listen-btn')      || e.target.closest('#pg-retry-btn')     ||
         e.target.closest('#pg-next-btn')        || e.target.closest('#pronun-game-close') ||
         e.target.closest('#pg-final-close-btn'))
      : null;
    if (!target) return;

    const id = target.id;
    if      (id === 'pg-mic-start') { startRecording(); }
    else if (id === 'pg-mic-stop')  { stopRecording(); }
    else if (id === 'pg-listen-btn') {
      const word = pgWords[pgIndex]?.word;
      if (!word) return;
      const docTrinhDuyet = () => {
        const utter = new SpeechSynthesisUtterance(word);
        utter.lang = 'en-US'; utter.rate = 0.85;
        speechSynthesis.cancel();
        speechSynthesis.speak(utter);
      };
      const voice = (window.currentUser && window.currentUser.preferred_voice) || 'en-US-AriaNeural';
      new Audio(`${window.BACKEND_API_URL}/audio?text=${encodeURIComponent(word)}&voice=${voice}`)
        .play().catch(docTrinhDuyet);
    }
    else if (id === 'pg-retry-btn') {
      pgScores.pop();
      const dot = $('pronun-session-scores')?.lastElementChild;
      if (dot) dot.remove();
      showState('idle');
    }
    else if (id === 'pg-next-btn') {
      pgIndex++;
      loadWord(pgIndex);
    }
    else if (id === 'pronun-game-close' || id === 'pg-final-close-btn') {
      if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
        mediaRecorder.stream?.getTracks().forEach(t => t.stop());
      }
      _stopSpeechRecognition();
      const overlay = $('pronun-overlay');
      if (overlay) overlay.classList.add('hidden');
      speechSynthesis.cancel();
    }
  });

  // Click overlay background để đóng
  document.addEventListener('click', function (e) {
    if (e.target && e.target.id === 'pronun-overlay') {
      if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
        mediaRecorder.stream?.getTracks().forEach(t => t.stop());
      }
      _stopSpeechRecognition();
      e.target.classList.add('hidden');
      speechSynthesis.cancel();
    }
  });

  // ── Entry point ───────────────────────────────────────────────────────────
  window.startPronunciationMode = function (words) {
    pgWords = (words || []).filter(w => w && w.word);
    if (!pgWords.length) {
      alert('Bộ từ này chưa có từ nào!');
      return;
    }
    pgIndex  = 0;
    pgScores = [];
    const scores = $('pronun-session-scores');
    if (scores) scores.innerHTML = '';
    const overlay = $('pronun-overlay');
    if (overlay) overlay.classList.remove('hidden');
    loadWord(0);
  };

})();
