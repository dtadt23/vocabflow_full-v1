/**
 * api.js — VocabFlow Frontend
 * Hàm fetch trung tâm: tự động gắn JWT, xử lý lỗi chung.
 * Mọi file khác gọi window.Api thay vì dùng fetch trực tiếp.
 */

// Tự động xác định base URL: cùng origin với frontend (production),
// hoặc fallback về localhost:5000 khi mở file trực tiếp (file://)
const BACKEND_API_URL = (() => {
  const { protocol, hostname, port } = window.location;
  if (protocol === 'file:') return 'http://127.0.0.1:5000/api';
  // Flask serve cả frontend lẫn API trên cùng port → dùng relative path
  return `${protocol}//${hostname}${port ? ':' + port : ''}/api`;
})();
window.BACKEND_API_URL = BACKEND_API_URL;

// Ngày theo giờ máy người học (toISOString cho ngày UTC, trước 7 giờ sáng bị tính là hôm qua).
window.localDay = (d = new Date()) =>
  new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);

const Api = (() => {
  'use strict';

  // Nhiều chỗ gọi fetch trực tiếp: bọc fetch để token hết hạn (60 phút) thì tự gia hạn.
  const _fetch = window.fetch.bind(window);
  window.fetch = async function (input, init) {
    const res = await _fetch(input, init);
    if (res.status === 503 && typeof input === 'string' && input.startsWith(BACKEND_API_URL)) {
      res.clone().json().then(d => { if (d.maintenance) _showMaintenance(d); }).catch(() => {});
    }
    if (res.status !== 401 || typeof input !== 'string' || !input.startsWith(BACKEND_API_URL)
        || input.includes('/auth/') || input.endsWith('/login')) return res;
    const headers = new Headers(init && init.headers);
    if (!headers.has('Authorization') || !getRefreshToken()) return res;
    try { await _tryRefresh(); } catch { return res; }
    headers.set('Authorization', 'Bearer ' + getToken());
    if (window.currentUser) window.currentUser.token = getToken();
    return _fetch(input, { ...init, headers });
  };

  function _showMaintenance(d) {
    let bar = document.getElementById('maintenance-bar');
    if (!bar) {
      bar = document.createElement('div');
      bar.id = 'maintenance-bar';
      bar.style.cssText = 'position:fixed;top:0;left:0;right:0;z-index:20000;padding:.7rem 1rem;text-align:center;background:#b45309;color:#fff;font-weight:600';
      document.body.appendChild(bar);
    }
    bar.textContent = d.msg + (d.eta ? ' (dự kiến xong: ' + d.eta + ')' : '');
  }

  // Chữ do người dùng nhập (tên, từ, nghĩa…) phải đi qua đây trước khi ghép vào HTML
  window.escHtml = s => String(s ?? '').replace(/[&<>"']/g,
    c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  function getToken() {
    return localStorage.getItem('vocabflow_authToken') || '';
  }

  function getRefreshToken() {
    return localStorage.getItem('vocabflow_refreshToken') || '';
  }

  let _refreshing = null; // Promise singleton — tránh nhiều request cùng refresh

  async function _tryRefresh() {
    if (_refreshing) return _refreshing;
    _refreshing = (async () => {
      const rt = getRefreshToken();
      if (!rt) throw new Error('no_refresh_token');
      const res = await fetch(BACKEND_API_URL + '/auth/refresh', {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${rt}` },
      });
      if (!res.ok) throw new Error('refresh_failed');
      const data = await res.json();
      localStorage.setItem('vocabflow_authToken', data.access_token);
    })();
    try { await _refreshing; } finally { _refreshing = null; }
  }

  /**
   * Hàm fetch lõi — tự gắn Content-Type và Authorization.
   * Tự động thử refresh token 1 lần nếu nhận 401.
   * @param {string} path   — ví dụ: '/groups', '/ai/chat'
   * @param {object} opts   — options như fetch() + thêm `isFormData`
   * @param {boolean} _retry — internal flag, không truyền từ ngoài
   */
  async function request(path, opts = {}, _retry = false) {
    const { headers: extraHeaders, isFormData, ...rest } = opts;

    const headers = {};
    if (!isFormData) headers['Content-Type'] = 'application/json';
    const token = getToken();
    if (token) headers['Authorization'] = `Bearer ${token}`;
    Object.assign(headers, extraHeaders || {});

    const res = await fetch(BACKEND_API_URL + path, { headers, ...rest });
    const data = await res.json().catch(() => ({}));

    if (res.status === 401) {
      if (!_retry && getRefreshToken()) {
        try {
          await _tryRefresh();
          return request(path, opts, true); // retry với token mới
        } catch {
          // refresh thất bại — đăng xuất
        }
      }
      window.dispatchEvent(new CustomEvent('vocabflow:auth:expired'));
      throw new Error(data.msg || 'Phiên đăng nhập hết hạn');
    }
    if (!res.ok) throw new Error(data.msg || `HTTP ${res.status}`);
    return data;
  }

  return {
    /** GET /api{path} */
    get: (path) => request(path),

    /** POST /api{path} với JSON body */
    post: (path, body) =>
      request(path, { method: 'POST', body: JSON.stringify(body) }),

    /** PUT /api{path} với JSON body */
    put: (path, body) =>
      request(path, { method: 'PUT', body: JSON.stringify(body) }),

    /** DELETE /api{path} */
    delete: (path) => request(path, { method: 'DELETE' }),

    /** POST /api{path} với FormData (file upload) */
    postForm: (path, formData) =>
      request(path, { method: 'POST', body: formData, isFormData: true }),

    /** Expose raw request nếu cần dùng trực tiếp */
    request,
    getToken,
  };
})();

window.Api = Api;
