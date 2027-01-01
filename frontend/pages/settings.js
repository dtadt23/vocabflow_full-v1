/* ==========================================================================
   VocabFlow — settings.js
   Theme + Settings view logic.
   Phụ thuộc globals: BACKEND_API_URL, currentUser (main.js)
   ========================================================================== */

// =========================================================
// THEME
// =========================================================
function applyTheme(theme) {
  if (theme === "dark") {
    document.documentElement.style.setProperty("--background", "222.2 84% 4.9%");
    document.documentElement.style.setProperty("--foreground", "210 40% 98%");
    document.documentElement.style.setProperty("--card", "222.2 84% 4.9%");
    document.documentElement.style.setProperty("--card-foreground", "210 40% 98%");
    document.documentElement.style.setProperty("--border", "217.2 32.6% 17.5%");
    document.documentElement.style.setProperty("--muted", "217.2 32.6% 17.5%");
  } else {
    document.documentElement.style = "";
  }
}

// =========================================================
// NOTIFICATION & REMINDER SETTINGS (không cần đăng nhập)
// Gọi 1 lần từ init() sau loadComponents()
// =========================================================
let _notifSettingsWired = false;
function setupNotificationSettings() {
  if (_notifSettingsWired) {
    // Chỉ refresh trạng thái hiển thị, không gắn listener lần 2
    _refreshNotifStatus();
    return;
  }
  _notifSettingsWired = true;

  _refreshNotifStatus();

  const notifBtn = document.getElementById('btn-request-notif');
  if (notifBtn) {
    notifBtn.addEventListener('click', async () => {
      const granted = typeof window.vfRequestNotificationPermission === 'function'
        ? await window.vfRequestNotificationPermission()
        : false;
      _refreshNotifStatus();
      if (!granted) {
        const st = document.getElementById('notif-permission-status');
        if (st) {
          st.textContent = '✗ Đã bị chặn — mở lại trong cài đặt trình duyệt';
          st.style.color = 'hsl(0 72% 51%)';
        }
      }
    });
  }

  // In-app reminder toggle persistence
  const reminderToggle = document.getElementById('setting-inapp-reminder');
  if (reminderToggle) {
    reminderToggle.checked = localStorage.getItem('vf_inapp_reminder') !== 'off';
    reminderToggle.addEventListener('change', () => {
      localStorage.setItem('vf_inapp_reminder', reminderToggle.checked ? 'on' : 'off');
    });
  }
}

function _refreshNotifStatus() {
  const notifBtn    = document.getElementById('btn-request-notif');
  const notifStatus = document.getElementById('notif-permission-status');
  if (!notifStatus) return;
  const perm = ('Notification' in window) ? Notification.permission : 'unsupported';
  if (perm === 'granted') {
    notifStatus.textContent = '✓ Đã bật';
    notifStatus.style.color = 'hsl(142 71% 45%)';
    if (notifBtn) { notifBtn.disabled = true; notifBtn.style.opacity = '0.6'; }
  } else if (perm === 'denied') {
    notifStatus.textContent = '✗ Đã bị chặn — vào cài đặt trình duyệt để mở lại';
    notifStatus.style.color = 'hsl(0 72% 51%)';
    if (notifBtn) { notifBtn.disabled = true; notifBtn.style.opacity = '0.5'; }
  } else if (perm === 'unsupported') {
    notifStatus.textContent = 'Trình duyệt không hỗ trợ thông báo';
    notifStatus.style.color = 'hsl(var(--muted-foreground))';
    if (notifBtn) { notifBtn.disabled = true; notifBtn.style.opacity = '0.5'; }
  } else {
    // 'default' — chưa hỏi
    notifStatus.textContent = 'Chưa cấp quyền';
    notifStatus.style.color = 'hsl(var(--muted-foreground))';
    if (notifBtn) { notifBtn.disabled = false; notifBtn.style.opacity = ''; }
  }
}

// =========================================================
// SETTINGS (cần đăng nhập)
// =========================================================
// Tách riêng để gọi lại khi cần refresh (nút tải lại giọng)
async function _fetchAndPopulateVoices(voiceSelect) {
  if (!currentUser || !voiceSelect) return;
  const refreshBtn = document.getElementById("refresh-voices-btn");
  try {
    if (refreshBtn) { refreshBtn.disabled = true; refreshBtn.querySelector('i')?.classList.add('fa-spin'); }
    const voicesRes = await fetch(`${BACKEND_API_URL}/voices`, { headers: { Authorization: `Bearer ${currentUser.token}` } });
    if (!voicesRes.ok) return;
    const data = await voicesRes.json();
    const currentVal = voiceSelect.value;
    voiceSelect.innerHTML = "";
    data.voices.forEach(v => {
      const opt = document.createElement("option"); opt.value = v.id; opt.textContent = v.name; voiceSelect.appendChild(opt);
    });
    // Giữ lựa chọn hiện tại nếu vẫn còn trong list
    if (currentVal && [...voiceSelect.options].some(o => o.value === currentVal)) {
      voiceSelect.value = currentVal;
    }
    return data.voices;
  } finally {
    if (refreshBtn) { refreshBtn.disabled = false; refreshBtn.querySelector('i')?.classList.remove('fa-spin'); }
  }
}

async function setupSettings() {
  // Luôn refresh notification UI khi vào trang settings
  setupNotificationSettings();

  if (!currentUser) return;

  const voiceSelect = document.getElementById("setting-voice");
  const testVoiceBtn = document.getElementById("test-user-voice-btn");
  const refreshVoicesBtn = document.getElementById("refresh-voices-btn");
  const saveBtn = document.getElementById("save-settings-btn");
  try {
    await _fetchAndPopulateVoices(voiceSelect);
    const userRes = await fetch(`${BACKEND_API_URL}/user/me`, { headers: { Authorization: `Bearer ${currentUser.token}` } });
    if (userRes.ok) {
      const userData = await userRes.json();
      document.getElementById("setting-email").value = userData.username || "";
      document.getElementById("setting-daily-goal").value = userData.daily_goal || 5;
      document.getElementById("setting-theme").value = userData.theme || "light";
      if (voiceSelect && voiceSelect.options.length > 0) {
        const requestedVoice = userData.preferred_voice || '';
        voiceSelect.value = requestedVoice;
        const voiceApplied = voiceSelect.value === requestedVoice;
        if (voiceApplied) {
          currentUser.preferred_voice = requestedVoice;
        } else {
          // Giọng preferred bị admin tắt — fallback về giọng đầu tiên đang bật
          currentUser.preferred_voice = voiceSelect.options[0].value;
          voiceSelect.value = currentUser.preferred_voice;
          // Hiện cảnh báo nhẹ
          const voiceRow = voiceSelect.closest('.settings-row') || voiceSelect.parentElement;
          if (voiceRow && !voiceRow.querySelector('.voice-disabled-warning')) {
            const warn = document.createElement('p');
            warn.className = 'voice-disabled-warning';
            warn.style.cssText = 'font-size:0.78rem;color:hsl(38 92% 50%);margin-top:4px;';
            warn.textContent = '⚠ Giọng đọc đã chọn không còn khả dụng. Đã chuyển sang giọng mặc định.';
            voiceRow.appendChild(warn);
          }
        }
      }
      if (userData.theme) applyTheme(userData.theme);
    }
  } catch { console.error("Lỗi đồng bộ cài đặt"); }

  if (saveBtn) {
    const newSaveBtn = saveBtn.cloneNode(true);
    saveBtn.parentNode.replaceChild(newSaveBtn, saveBtn);
    newSaveBtn.addEventListener("click", handleSaveSettings);
  }
  if (testVoiceBtn) {
    testVoiceBtn.onclick = (e) => {
      e.preventDefault();
      if (voiceSelect) new Audio(`${BACKEND_API_URL}/audio?text=Hello, this is my new voice.&voice=${voiceSelect.value}`).play()
        .catch(() => alert('Chưa phát được giọng này, thử lại sau.'));
    };
  }
  if (refreshVoicesBtn) {
    refreshVoicesBtn.onclick = async (e) => {
      e.preventDefault();
      const prevVal = voiceSelect ? voiceSelect.value : '';
      await _fetchAndPopulateVoices(voiceSelect);
      // Thử giữ lựa chọn cũ hoặc fallback
      if (voiceSelect && prevVal) {
        const stillExists = [...voiceSelect.options].some(o => o.value === prevVal);
        if (stillExists) {
          voiceSelect.value = prevVal;
        } else if (voiceSelect.options.length > 0) {
          currentUser.preferred_voice = voiceSelect.options[0].value;
          voiceSelect.value = currentUser.preferred_voice;
        }
      }
    };
  }
}

async function handleSaveSettings() {
  const goalInput = document.getElementById("setting-daily-goal");
  const themeSelect = document.getElementById("setting-theme");
  const voiceSelect = document.getElementById("setting-voice");
  const newPassInput = document.getElementById("setting-new-password");
  const confirmPassInput = document.getElementById("setting-confirm-password");
  const saveBtn = document.getElementById("save-settings-btn");
  if (!currentUser) { alert("Vui lòng đăng nhập."); return; }
  const payload = { daily_goal: goalInput.value, theme: themeSelect.value, preferred_voice: voiceSelect ? voiceSelect.value : "en-US-AriaNeural" };
  const curPassInput = document.getElementById("setting-current-password");
  if (newPassInput.value) {
    if (!curPassInput.value) { alert("Vui lòng nhập mật khẩu hiện tại."); return; }
    payload.current_password = curPassInput.value;
    if (newPassInput.value.length < 6) { alert("Mật khẩu mới phải có ít nhất 6 ký tự."); return; }
    if (newPassInput.value !== confirmPassInput.value) { alert("Mật khẩu xác nhận không khớp."); return; }
    payload.new_password = newPassInput.value;
  }
  saveBtn.disabled = true; saveBtn.textContent = "Đang lưu...";
  try {
    const res = await fetch(`${BACKEND_API_URL}/user/settings`, {
      method: "PUT", headers: { "Content-Type": "application/json", Authorization: `Bearer ${currentUser.token}` }, body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (res.ok) {
      alert("Cập nhật cài đặt thành công!");
      if (voiceSelect) {
        currentUser.preferred_voice = voiceSelect.value;
        // Xóa cảnh báo giọng không khả dụng nếu user đã chọn giọng mới và lưu thành công
        const voiceRow = voiceSelect.closest('.settings-row') || voiceSelect.parentElement;
        if (voiceRow) {
          const warn = voiceRow.querySelector('.voice-disabled-warning');
          if (warn) warn.remove();
        }
      }
      applyTheme(themeSelect.value);
      curPassInput.value = "";
      newPassInput.value = "";
      confirmPassInput.value = "";
    }
    else alert(`Lỗi: ${data.msg}`);
  } catch { alert("Không thể kết nối đến server."); }
  finally { saveBtn.disabled = false; saveBtn.textContent = "Lưu Thay Đổi"; }
}
