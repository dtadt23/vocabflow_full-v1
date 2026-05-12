/**
 * components/audio-player.js — VocabFlow Custom Audio Player
 * Dùng cho TOEIC Listening (Part 1–4).
 *
 * Cách dùng:
 *   const player = new ToeicAudioPlayer(containerEl, { examMode: false });
 *   player.load('/api/toeic/audio/abc123.mp3');
 *   player.play();
 *   player.on('ended', () => { ... });
 */

class ToeicAudioPlayer {
  /**
   * @param {HTMLElement} container  - phần tử chứa player
   * @param {object}      opts
   *   @param {boolean}   opts.examMode    - true = không tua lại, ẩn progress bar seek
   *   @param {boolean}   opts.autoPlay    - tự play khi load xong
   *   @param {boolean}   opts.showSpeed   - hiện nút tốc độ (0.75/1/1.25/1.5)
   *   @param {boolean}   opts.showCounter - hiện bộ đếm play lại
   *   @param {number}    opts.maxReplays  - số lần replay tối đa (exam mode)
   */
  constructor(container, opts = {}) {
    this.container   = container;
    this.examMode    = opts.examMode    ?? false;
    this.autoPlay    = opts.autoPlay    ?? false;
    this.showSpeed   = opts.showSpeed   ?? true;
    this.showCounter = opts.showCounter ?? false;
    this.maxReplays  = opts.maxReplays  ?? 2;
    this.replayCount = 0;
    this._handlers   = {};
    this._speeds     = [0.75, 1, 1.25, 1.5];
    this._speedIdx   = 1;  // default 1x

    this._audio = new Audio();
    this._audio.preload = 'auto';
    this._buildUI();
    this._bindAudio();
  }

  // ── Public API ───────────────────────────────────────────────────────────────

  load(src) {
    this.replayCount = 0;
    this._audio.src  = src;
    this._audio.load();
    this._updateCounter();
    this._setPlayBtn('idle');
    this._setProgress(0, 0);
    if (this.autoPlay) {
      this._audio.addEventListener('canplay', () => this.play(), { once: true });
    }
  }

  play() {
    if (this.examMode && this.replayCount >= this.maxReplays) {
      this._showMsg('Đã hết lượt nghe lại');
      return;
    }
    this._audio.play().catch(e => {
      console.warn('ToeicAudioPlayer play failed:', e);
      this._setPlayBtn('idle');
    });
  }

  pause() { this._audio.pause(); }

  stop() {
    this._audio.pause();
    this._audio.currentTime = 0;
    this._setPlayBtn('idle');
    this._setProgress(0, 0);
  }

  setSpeed(rate) {
    this._audio.playbackRate = rate;
    const btns = this.container.querySelectorAll('.tap-speed-btn');
    btns.forEach(b => b.classList.toggle('tap-speed-active', parseFloat(b.dataset.rate) === rate));
  }

  on(event, fn) {
    this._handlers[event] = this._handlers[event] || [];
    this._handlers[event].push(fn);
  }

  destroy() {
    this._audio.pause();
    this._audio.src = '';
    this.container.innerHTML = '';
  }

  // ── UI Build ─────────────────────────────────────────────────────────────────

  _buildUI() {
    this.container.innerHTML = '';
    this.container.className = (this.container.className || '') + ' tap-player';
    this.container.style.cssText += `
      display:flex;flex-direction:column;gap:.5rem;
      background:hsl(var(--muted)/.35);border:1px solid hsl(var(--border));
      border-radius:12px;padding:.85rem 1rem;`;

    // Top row: play button + time + speed
    const topRow = document.createElement('div');
    topRow.style.cssText = 'display:flex;align-items:center;gap:.65rem';

    // Play/Pause button
    this._playBtn = document.createElement('button');
    this._playBtn.className = 'tap-play-btn';
    this._playBtn.style.cssText = `
      width:40px;height:40px;border-radius:50%;border:none;cursor:pointer;
      background:hsl(var(--primary));color:#fff;font-size:1rem;
      display:flex;align-items:center;justify-content:center;flex-shrink:0;
      transition:all .15s;`;
    this._playBtn.innerHTML = '▶';
    this._playBtn.onclick = () => {
      if (this._audio.paused) this.play();
      else this.pause();
    };
    topRow.appendChild(this._playBtn);

    // Time display
    this._timeEl = document.createElement('span');
    this._timeEl.style.cssText = 'font-size:.78rem;font-weight:700;color:hsl(var(--muted-foreground));min-width:75px;font-family:monospace';
    this._timeEl.textContent = '0:00 / 0:00';
    topRow.appendChild(this._timeEl);

    // Speed buttons
    if (this.showSpeed) {
      const speedWrap = document.createElement('div');
      speedWrap.style.cssText = 'display:flex;gap:.25rem;margin-left:auto';
      this._speeds.forEach(rate => {
        const btn = document.createElement('button');
        btn.className = 'tap-speed-btn' + (rate === 1 ? ' tap-speed-active' : '');
        btn.dataset.rate = rate;
        btn.style.cssText = `
          padding:.2rem .45rem;border:1.5px solid hsl(var(--border));border-radius:6px;
          font-size:.72rem;font-weight:700;cursor:pointer;background:transparent;
          color:hsl(var(--muted-foreground));transition:all .15s;font-family:inherit`;
        btn.textContent = rate + 'x';
        btn.onclick = () => this.setSpeed(rate);
        speedWrap.appendChild(btn);
      });
      topRow.appendChild(speedWrap);
    }

    // Counter
    if (this.showCounter || this.examMode) {
      this._counterEl = document.createElement('span');
      this._counterEl.style.cssText = `
        font-size:.72rem;color:hsl(var(--muted-foreground));
        ${this.showSpeed ? '' : 'margin-left:auto'}`;
      topRow.appendChild(this._counterEl);
      this._updateCounter();
    }

    this.container.appendChild(topRow);

    // Progress bar
    const progWrap = document.createElement('div');
    progWrap.style.cssText = `
      height:6px;background:hsl(var(--border));border-radius:999px;
      position:relative;overflow:hidden;cursor:${this.examMode ? 'not-allowed' : 'pointer'}`;

    this._progFill = document.createElement('div');
    this._progFill.style.cssText = `
      height:100%;width:0%;background:hsl(var(--primary));
      border-radius:999px;transition:width .1s linear;pointer-events:none`;
    progWrap.appendChild(this._progFill);

    if (!this.examMode) {
      progWrap.addEventListener('click', e => {
        const rect = progWrap.getBoundingClientRect();
        const pct  = (e.clientX - rect.left) / rect.width;
        if (this._audio.duration) {
          this._audio.currentTime = pct * this._audio.duration;
        }
      });
    }

    this.container.appendChild(progWrap);

    // Message area
    this._msgEl = document.createElement('div');
    this._msgEl.style.cssText = 'font-size:.75rem;color:hsl(var(--muted-foreground));min-height:1rem;text-align:center;display:none';
    this.container.appendChild(this._msgEl);

    // Inject speed-active style once
    if (!document.getElementById('tap-style')) {
      const style = document.createElement('style');
      style.id = 'tap-style';
      style.textContent = `
        .tap-speed-btn.tap-speed-active{background:hsl(var(--primary))!important;color:#fff!important;border-color:hsl(var(--primary))!important}
        .tap-play-btn:hover{opacity:.85}
        .tap-play-btn:disabled{opacity:.45;cursor:not-allowed}`;
      document.head.appendChild(style);
    }
  }

  // ── Audio Event Binding ──────────────────────────────────────────────────────

  _bindAudio() {
    const a = this._audio;

    a.addEventListener('play', () => {
      this._setPlayBtn('playing');
      this._emit('play');
    });

    a.addEventListener('pause', () => {
      this._setPlayBtn('idle');
      this._emit('pause');
    });

    a.addEventListener('ended', () => {
      this.replayCount++;
      this._setPlayBtn('idle');
      this._setProgress(100, a.duration || 0);
      this._updateCounter();
      if (this.examMode && this.replayCount >= this.maxReplays) {
        this._playBtn.disabled = true;
        this._showMsg('Đã nghe xong — không thể phát lại');
      }
      this._emit('ended');
    });

    a.addEventListener('timeupdate', () => {
      if (!a.duration) return;
      const pct = (a.currentTime / a.duration) * 100;
      this._setProgress(pct, a.duration);
    });

    a.addEventListener('loadedmetadata', () => {
      this._setProgress(0, a.duration);
      this._emit('ready', a.duration);
    });

    a.addEventListener('error', e => {
      this._setPlayBtn('idle');
      this._showMsg('Không tải được file audio');
      this._emit('error', e);
    });

    a.addEventListener('waiting', () => this._setPlayBtn('loading'));
    a.addEventListener('playing', () => this._setPlayBtn('playing'));
  }

  // ── Internal helpers ─────────────────────────────────────────────────────────

  _setPlayBtn(state) {
    if (!this._playBtn) return;
    const icons = { idle: '▶', playing: '⏸', loading: '⏳' };
    this._playBtn.innerHTML = icons[state] || '▶';
    this._playBtn.disabled  = state === 'loading';
  }

  _setProgress(pct, duration) {
    if (this._progFill) this._progFill.style.width = Math.min(100, pct) + '%';
    if (this._timeEl) {
      const cur = this._audio.currentTime || 0;
      this._timeEl.textContent = _fmtTime(cur) + ' / ' + _fmtTime(duration || 0);
    }
  }

  _updateCounter() {
    if (!this._counterEl) return;
    if (this.examMode) {
      const left = Math.max(0, this.maxReplays - this.replayCount);
      this._counterEl.textContent = `Còn ${left} lần nghe`;
      this._counterEl.style.color = left === 0 ? '#e53e3e' : 'hsl(var(--muted-foreground))';
    } else if (this.showCounter) {
      this._counterEl.textContent = `Đã nghe ${this.replayCount} lần`;
    }
  }

  _showMsg(msg) {
    if (this._msgEl) { this._msgEl.textContent = msg; this._msgEl.style.display = ''; }
  }

  _emit(event, ...args) {
    (this._handlers[event] || []).forEach(fn => fn(...args));
  }
}

// ── Utility ────────────────────────────────────────────────────────────────────
function _fmtTime(secs) {
  if (!isFinite(secs) || secs < 0) return '0:00';
  const m = Math.floor(secs / 60);
  const s = Math.floor(secs % 60);
  return m + ':' + String(s).padStart(2, '0');
}

window.ToeicAudioPlayer = ToeicAudioPlayer;
