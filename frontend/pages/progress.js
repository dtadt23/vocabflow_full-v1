/* ==========================================================================
   VocabFlow — progress.js
   Progress view: charts, leaderboard, daily goal UI.
   Phụ thuộc globals: BACKEND_API_URL, currentUser, elements,
                      difficultyChart, dailyWordsChart (main.js)
   ========================================================================== */

// =========================================================
// PROGRESS VIEW
// =========================================================
async function loadProgressViewData() {
  try {
    if (difficultyChart) difficultyChart.destroy();
    if (dailyWordsChart) dailyWordsChart.destroy();
  } catch {}
  difficultyChart = null; dailyWordsChart = null;
  if (!currentUser) return;
  try {
    const res = await fetch(`${BACKEND_API_URL}/statistics`, { headers: { Authorization: `Bearer ${currentUser.token}` } });
    if (!res.ok) return;
    const stats = await res.json();
    if (elements.totalLearnedCount) elements.totalLearnedCount.textContent = stats.learned_words_count || 0;
    if (elements.currentStreakVal) elements.currentStreakVal.textContent = `${stats.streak_days || 0} Ngày 🔥`;
    if (elements.averageWeeklyWords) elements.averageWeeklyWords.textContent = stats.average_weekly_words || 0;
    if (elements.totalXpVal) elements.totalXpVal.textContent = `${stats.total_xp || 0} XP ⚡`;
    updateDailyGoalUI(stats.words_learned_today, stats.daily_goal);
    const canvasDiff = document.getElementById("difficultyDistributionChart");
    if (canvasDiff) {
      difficultyChart = new Chart(canvasDiff.getContext("2d"), {
        type: "doughnut",
        data: { labels: ["Đã nắm vững", "Đang ôn tập", "Chưa học"], datasets: [{ data: [stats.learned_words_count, stats.review_words_count, stats.pending_words_count], backgroundColor: ["#10b981", "#f59e0b", "#94a3b8"], hoverOffset: 4 }] },
        options: { responsive: true, maintainAspectRatio: false },
      });
    }
    const canvasDaily = document.getElementById("dailyLearnedWordsChart");
    if (canvasDaily) {
      const labels = (stats.words_learned_daily || []).map(item => new Date(item.date).toLocaleDateString("vi-VN", { day: "numeric", month: "numeric" }));
      const dataPoints = (stats.words_learned_daily || []).map(item => item.count);
      dailyWordsChart = new Chart(canvasDaily.getContext("2d"), {
        type: "line",
        data: { labels, datasets: [{ label: "Từ đã học", data: dataPoints, borderColor: "#6366f1", backgroundColor: "rgba(99,102,241,0.1)", fill: true, tension: 0.4 }] },
        options: { responsive: true, maintainAspectRatio: false },
      });
    }
    if (elements.activityList) {
      elements.activityList.innerHTML = "";
      if (stats.recent_activities && stats.recent_activities.length > 0) {
        stats.recent_activities.forEach(a => {
          const li = document.createElement("li");
          li.innerHTML = `<span class="activity-date">${escHtml(a.updated_at)}</span> ${a.status === "review" ? "Bạn đánh dấu cần xem lại" : "Bạn đã học"} từ "<strong>${escHtml(a.word)}</strong>"`;
          elements.activityList.appendChild(li);
        });
      } else elements.activityList.innerHTML = "<li>Chưa có hoạt động nào.</li>";
    }
    fetchLeaderboard();
  } catch { console.error("Lỗi xử lý dữ liệu tiến độ"); }
}

async function fetchLeaderboard() {
  try {
    const res = await fetch(`${BACKEND_API_URL}/leaderboard`, { headers: { Authorization: `Bearer ${currentUser.token}` } });
    if (res.ok) renderLeaderboard((await res.json()).leaderboard);
  } catch { console.error("Lỗi tải xếp hạng"); }
}

function renderLeaderboard(users) {
  // M4-FIX: runtime lookup thay vì dùng elements.leaderboardBody từ mapDOM()
  // (leaderboard-body nằm trong progress.html — inject động, null khi mapDOM chạy)
  const tbody = document.getElementById("leaderboard-body");
  if (!tbody) return;
  tbody.innerHTML = "";
  users.forEach((user, index) => {
    const tr = document.createElement("tr");
    let rankDisplay = index + 1;
    if (index === 0) rankDisplay = "🥇"; else if (index === 1) rankDisplay = "🥈"; else if (index === 2) rankDisplay = "🥉";
    tr.innerHTML = `
      <td style="font-weight:800;font-size:1.1rem;text-align:center">${rankDisplay}</td>
      <td><strong>${escHtml((user.username || "Ẩn danh").split("@")[0])}</strong></td>
      <td style="text-align:center">${user.streak || 0} 🔥</td>
      <td style="text-align:right;font-weight:700;color:var(--primary)">${(user.xp || 0).toLocaleString()} XP</td>`;
    tbody.appendChild(tr);
  });
}

function updateDailyGoalUI(current, goal) {
  if (!elements.dailyGoalText || !elements.dailyGoalProgress) return;
  elements.dailyGoalText.textContent = `${current || 0}/${goal || 5} từ`;
  elements.dailyGoalProgress.style.width = `${Math.min(Math.round(((current || 0) / (goal || 5)) * 100), 100)}%`;
}
