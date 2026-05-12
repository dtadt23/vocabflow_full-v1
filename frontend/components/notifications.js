/* ==========================================================================
   VocabFlow — notifications.js
   Chuông thông báo (bell) trong header.
   Phụ thuộc globals: BACKEND_API_URL, currentUser (main.js)
   ========================================================================== */

(function () {
  'use strict';

  let _notifications = [];
  let _open = false;
  let _pollTimer = null;
  let _wired = false; // guard: tránh wire event listener 2 lần

  // ── DOM refs (lazy) ───────────────────────────────────────────────────────
  function els() {
    return {
      wrap:        document.getElementById('notif-bell-wrap'),
      btn:         document.getElementById('notif-bell-btn'),
      badge:       document.getElementById('notif-bell-badge'),
      dropdown:    document.getElementById('notif-dropdown'),
      list:        document.getElementById('notif-list'),
      empty:       document.getElementById('notif-empty'),
      markAllBtn:  document.getElementById('notif-mark-all-btn'),
    };
  }

  // ── Fetch từ backend ──────────────────────────────────────────────────────
  async function fetchNotifications() {
    if (!window.currentUser || !window.currentUser.token) return;
    try {
      const res = await fetch(`${window.BACKEND_API_URL}/user/notifications`, {
        headers: { Authorization: `Bearer ${window.currentUser.token}` },
      });
      if (!res.ok) return;
      const data = await res.json();
      _notifications = data.notifications || [];
      renderBadge();
      if (_open) renderList();
    } catch {}
  }

  // ── Badge count ───────────────────────────────────────────────────────────
  function renderBadge() {
    const { badge } = els();
    if (!badge) return;
    const unread = _notifications.filter(n => !n.read).length;
    badge.textContent = unread > 99 ? '99+' : String(unread);
    badge.classList.toggle('hidden', unread === 0);
  }

  // ── Danh sách thông báo ───────────────────────────────────────────────────
  function renderList() {
    const { list, empty } = els();
    if (!list) return;

    // Xóa các item cũ (giữ lại #notif-empty)
    Array.from(list.children).forEach(c => {
      if (c.id !== 'notif-empty') c.remove();
    });

    if (_notifications.length === 0) {
      if (empty) empty.style.display = 'block';
      return;
    }
    if (empty) empty.style.display = 'none';

    _notifications.forEach(n => {
      const item = document.createElement('div');
      item.className = 'notif-item' + (n.read ? ' notif-item--read' : '');
      item.dataset.id = n.id;

      const time = n.sent_at
        ? new Date(n.sent_at).toLocaleString('vi-VN', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
        : '';

      item.innerHTML = `
        <div class="notif-item-dot" aria-hidden="true"></div>
        <div class="notif-item-body">
          <p class="notif-item-title">${escHtml(n.title || 'Thông báo')}</p>
          <p class="notif-item-msg">${escHtml(n.message || '')}</p>
          <span class="notif-item-time">${time}</span>
        </div>
      `;
      item.addEventListener('click', () => markRead(n.id, item));
      list.appendChild(item);
    });
  }

  // ── Mark đơn lẻ ──────────────────────────────────────────────────────────
  async function markRead(notifId, itemEl) {
    if (!window.currentUser?.token) return;
    const notif = _notifications.find(n => n.id === notifId);
    if (notif && !notif.read) {
      notif.read = true;
      if (itemEl) itemEl.classList.add('notif-item--read');
      renderBadge();
      try {
        await fetch(`${window.BACKEND_API_URL}/user/notifications/${notifId}/read`, {
          method: 'PUT',
          headers: { Authorization: `Bearer ${window.currentUser.token}` },
        });
      } catch {}
    }
  }

  // ── Mark tất cả đã đọc ────────────────────────────────────────────────────
  async function markAllRead() {
    if (!window.currentUser?.token) return;
    const unread = _notifications.filter(n => !n.read);
    if (unread.length === 0) return;
    // Optimistic update
    _notifications.forEach(n => (n.read = true));
    renderBadge();
    renderList();
    // Gửi từng cái (API hiện tại chưa có mark-all endpoint)
    await Promise.all(
      unread.map(n =>
        fetch(`${window.BACKEND_API_URL}/user/notifications/${n.id}/read`, {
          method: 'PUT',
          headers: { Authorization: `Bearer ${window.currentUser.token}` },
        }).catch(() => {})
      )
    );
  }

  // ── Toggle dropdown ───────────────────────────────────────────────────────
  function toggleDropdown() {
    const { dropdown } = els();
    if (!dropdown) return;
    _open = !_open;
    dropdown.classList.toggle('hidden', !_open);
    if (_open) renderList();
  }

  function closeDropdown() {
    const { dropdown } = els();
    if (!dropdown) return;
    _open = false;
    dropdown.classList.add('hidden');
  }

  // ── Khởi động ─────────────────────────────────────────────────────────────
  function initNotifications() {
    const { wrap, btn, markAllBtn } = els();
    if (!wrap || !btn) return;

    // Hiển thị bell
    wrap.classList.remove('hidden');

    if (!_wired) {
      _wired = true;

      // Click bell → toggle dropdown
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        toggleDropdown();
      });

      // Mark all
      if (markAllBtn) markAllBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        markAllRead();
      });

      // Click ngoài → đóng
      document.addEventListener('click', (e) => {
        if (_open && !wrap.contains(e.target)) closeDropdown();
      });
    }

    // Hủy timer cũ nếu có (tránh double poll)
    if (_pollTimer) clearInterval(_pollTimer);

    // Fetch ngay + polling mỗi 90 giây
    fetchNotifications();
    _pollTimer = setInterval(fetchNotifications, 90_000);
  }

  function destroyNotifications() {
    const { wrap, dropdown } = els();
    if (wrap) wrap.classList.add('hidden');
    if (dropdown) dropdown.classList.add('hidden');
    if (_pollTimer) { clearInterval(_pollTimer); _pollTimer = null; }
    _notifications = [];
    _open = false;
    // KHÔNG reset _wired — DOM listeners được giữ; chỉ cần re-fetch khi init lại
  }

  // ── Escape HTML ───────────────────────────────────────────────────────────
  function escHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  // ── Public API ────────────────────────────────────────────────────────────
  window.initNotifications    = initNotifications;
  window.destroyNotifications = destroyNotifications;
  window.refreshNotifications = fetchNotifications;

})();
