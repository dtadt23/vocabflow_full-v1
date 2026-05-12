// =========================================================
// AUTH UI
// =========================================================
function updateAuthUI() {
  if (!elements.userArea) return;
  const oldLogout = document.getElementById("logout-btn");
  if (oldLogout) oldLogout.remove();
  if (currentUser && currentUser.token) {
    if (elements.loginRegisterBtn) elements.loginRegisterBtn.classList.add("hidden");
    // KHÔNG thêm logout vào header — chỉ có ở Settings
    const rawName = currentUser.username || "Học viên";
    const displayName = rawName.includes('@') ? rawName.split('@')[0] : rawName;
    if (elements.loginRegisterBtn) {
      elements.loginRegisterBtn.textContent = `Chào, ${displayName}`;
      elements.loginRegisterBtn.classList.remove("hidden");
      elements.loginRegisterBtn.disabled = true;
    }
    if (elements.openChatBtn) elements.openChatBtn.classList.remove("hidden");
    // Khởi động chuông thông báo
    if (typeof window.initNotifications === 'function') window.initNotifications();
    if (currentView === "dashboard") {
      if (activeDeckId && decks.length > 0) showLearningContent();
      else showPlaceholder(decks.length === 0);
    }
  } else {
    if (elements.loginRegisterBtn) {
      elements.loginRegisterBtn.classList.remove("hidden");
      elements.loginRegisterBtn.textContent = "Đăng Nhập";
      elements.loginRegisterBtn.disabled = false;
      elements.loginRegisterBtn.onclick = openLoginModal;
    }
    if (elements.openChatBtn) elements.openChatBtn.classList.add("hidden");
    // Tắt chuông thông báo khi logout
    if (typeof window.destroyNotifications === 'function') window.destroyNotifications();
    if (elements.progressCard) elements.progressCard.style.display = 'none';
    if (elements.wordListCard) elements.wordListCard.style.display = 'none';
    if (currentView === "dashboard") showPlaceholder(false);
  }
}

// =========================================================
// AUTH MODALS
// =========================================================
function openRegisterModal() { document.body.style.overflow="hidden"; elements.registerModal.classList.remove("hidden"); elements.registerEmailInput.value = ""; elements.registerPasswordInput.value = ""; elements.registerMessage.textContent = ""; elements.registerMessage.classList.add("hidden"); }
function closeRegisterModal() { elements.registerModal.classList.add("hidden"); document.body.style.overflow=""; }
function openLoginModal() { document.body.style.overflow="hidden"; elements.loginModal.classList.remove("hidden"); elements.loginEmailInput.value = ""; elements.loginPasswordInput.value = ""; elements.loginMessage.textContent = ""; elements.loginMessage.classList.add("hidden"); }
function closeLoginModal() { elements.loginModal.classList.add("hidden"); document.body.style.overflow=""; }

function displayAuthMessage(element, message, type = "info") {
  element.textContent = message;
  element.classList.remove("success", "error", "hidden");
  if (type === "success") element.classList.add("success");
  else if (type === "error") element.classList.add("error");
  setTimeout(() => { element.classList.add("hidden"); element.textContent = ""; }, 5000);
}

async function registerUser(username, password, loginType) {
  try {
    const res = await fetch(`${BACKEND_API_URL}/register`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ username, password, login_type: loginType }) });
    const data = await res.json();
    if (res.ok) {
      displayAuthMessage(elements.registerMessage, data.msg || "Đăng ký thành công! Vui lòng đăng nhập.", "success");
      setTimeout(() => { closeRegisterModal(); openLoginModal(); elements.loginEmailInput.value = username; }, 1500);
    } else displayAuthMessage(elements.registerMessage, `Đăng ký thất bại: ${data.msg}`, "error");
  } catch { displayAuthMessage(elements.registerMessage, "Không thể kết nối đến server.", "error"); }
}

async function loginUser(username, password, loginType) {
  const loginBtn = document.getElementById("login-email-btn");
  const origText = loginBtn ? loginBtn.innerText : "Đăng Nhập";
  if (loginBtn) { loginBtn.disabled = true; loginBtn.innerText = "Đang xử lý..."; }
  try {
    const res = await fetch(`${BACKEND_API_URL}/login`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ username, password, login_type: loginType }) });
    const data = await res.json();
    if (res.ok) {
      displayAuthMessage(elements.loginMessage, "Đăng nhập thành công!", "success");
      localStorage.setItem("vocabflow_authToken", data.access_token);
      if (data.refresh_token) localStorage.setItem("vocabflow_refreshToken", data.refresh_token);
      localStorage.setItem("vocabflow_currentUser", JSON.stringify({ id: data.userId, username: data.username, role: data.role }));
      currentUser = { id: data.userId, username: data.username, token: data.access_token, role: data.role };
      window.currentUser = currentUser; // expose ra window
      chatSessions = []; activeSessionId = null; activeSessionMessages = []; chatLayoutRendered = false;
      setTimeout(async () => {
        closeLoginModal(); updateAuthUI();
        if (currentUser.role === "admin") { alert("Xin chào Admin! Chuyển đến Bảng Quản Trị."); const adminUrl = (BACKEND_API_URL || 'http://127.0.0.1:5000/api').replace('/api', '') + '/admin'; window.open(adminUrl, "_blank"); return; }
        try {
          await loadDataFromStorage();
          // Load SRS progress từ DB về localStorage (merge strategy)
          if (typeof window.loadSrsFromDb === 'function') await window.loadSrsFromDb();
          renderDeckList();
          if (decks.length > 0) handleSelectDeck(decks[0].id); else showPlaceholder(false);
          updateDisplay(); switchView("dashboard");
        }
        catch (err) { console.error("Lỗi sau đăng nhập:", err); }
      }, 1000);
    } else {
      displayAuthMessage(elements.loginMessage, `Đăng nhập thất bại: ${data.msg}`, "error");
      if (loginBtn) { loginBtn.disabled = false; loginBtn.innerText = origText; }
    }
  } catch {
    displayAuthMessage(elements.loginMessage, "Lỗi kết nối Server.", "error");
    if (loginBtn) { loginBtn.disabled = false; loginBtn.innerText = origText; }
  }
}

async function handleRegisterEmail() {
  const u = elements.registerEmailInput.value.trim(), p = elements.registerPasswordInput.value.trim();
  if (!u || !p) { displayAuthMessage(elements.registerMessage, "Vui lòng nhập đầy đủ.", "error"); return; }
  await registerUser(u, p, "email");
}
async function handleLoginEmail() {
  const u = elements.loginEmailInput.value.trim(), p = elements.loginPasswordInput.value.trim();
  if (!u || !p) { displayAuthMessage(elements.loginMessage, "Vui lòng nhập đầy đủ.", "error"); return; }
  await loginUser(u, p, "email");
}
async function handleRegisterFacebook() {
  const u = elements.registerEmailInput.value.trim(), p = elements.registerPasswordInput.value.trim();
  if (!u || !p) { displayAuthMessage(elements.registerMessage, "Vui lòng nhập đầy đủ.", "error"); return; }
  await registerUser(u, p, "facebook");
}
async function handleLoginFacebook() {
  const u = elements.loginEmailInput.value.trim(), p = elements.loginPasswordInput.value.trim();
  if (!u || !p) { displayAuthMessage(elements.loginMessage, "Vui lòng nhập đầy đủ.", "error"); return; }
  await loginUser(u, p, "facebook");
}

async function handleLogout(isSilent = false) {
  if (!isSilent && !confirm("Bạn có muốn đăng xuất không?")) return;
  localStorage.removeItem("vocabflow_authToken");
  localStorage.removeItem("vocabflow_refreshToken");
  localStorage.removeItem("vocabflow_currentUser");
  window.currentUser = null;
  window._avatarCache = null;
  // Reload trang để reset hoàn toàn UI về trạng thái chưa đăng nhập
  window.location.reload();
}
