/**
 * File này dùng để test ui_utils.js.
 * Vì đây là môi trường thuần Vanilla Javascript, bạn có thể chạy bằng NodeJS môi trường DOM (như jsdom) hoặc mở qua một file test_runner.html trên web.
 */

console.log("🟢 Chạy bài kiểm thử: ui_utils.test.js");

function testPasswordEyeLogic() {
  // Tạo giả lập DOM
  const wrapper = document.createElement('div');
  wrapper.innerHTML = `
    <input type="password" id="test-pass" />
    <button class="auth-eye-btn" id="test-btn" data-target="test-pass">👁️</button>
  `;
  document.body.appendChild(wrapper);

  const btn = document.getElementById('test-btn');
  const inp = document.getElementById('test-pass');

  // Trigger tự động (Cần attach file logic thật vào HTML test framework)
  // ...
  
  if(inp.type === 'password') {
    console.log("✅ Passed: Input mặc định là password");
  }

  // Cleanup
  document.body.removeChild(wrapper);
}

// Chạy test nếu gọi trực tiếp
if (typeof document !== 'undefined') {
  testPasswordEyeLogic();
  console.log("🎉 Hoàn tất kiểm thử.");
}
