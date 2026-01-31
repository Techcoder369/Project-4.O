/**
 * Profile Page Script
 * Handles profile details, daily statistics, subject statistics,
 * and weekly activity visualization
 */

document.addEventListener('DOMContentLoaded', initProfilePage);

async function initProfilePage() {
    if (!requireAuth()) return;

    await Promise.all([
        loadProfile(),
        loadDailyStats(),
        loadSubjectStats()
    ]);

    createRankingModal(); // HTML already exists → safe no-op
}

/* ================================
   PROFILE
================================ */

async function loadProfile() {
    const result = await StudentAPI.getProfile();
    if (!result?.success) return;

    const user = result.user || {};

    setText('profileName', user.full_name || 'Student');

    const regEl = document.getElementById('profileRegNo');
    if (regEl) {
        regEl.textContent = user.dcet_reg_number
            ? `DCET No: ${user.dcet_reg_number}`
            : '';
    }

    setValue('fullName', user.full_name || '');
    setValue('displayMobile', user.mobile_number || '');
    setValue('collegeName', user.college_name || '');
    setValue('branch', user.branch || '');
    setValue('semester', user.semester || '');
    setValue('targetYear', user.target_dcet_year || '');
}

/* ================================
   DAILY STATS
================================ */

async function loadDailyStats() {
    const result = await StudentAPI.getDailyStats();
    if (!result?.success || !Array.isArray(result.stats)) return;

    renderWeeklyChart(result.stats);
    updateTodayStats(result.stats[0]);
}

function updateTodayStats(stats) {
    if (!stats) return;

    setText('todayQuizzes', stats.quizzes_taken ?? 0);
    setText('todayFlashcards', stats.flashcards_reviewed ?? 0);
    setText('todayAccuracy', `${stats.accuracy ?? 0}%`);
    setText('todayTime', `${stats.time_spent_minutes ?? 0}m`);
}

/* ================================
   SUBJECT STATS
================================ */

async function loadSubjectStats() {
    const result = await StudentAPI.getStatsBySubject();
    if (!result?.success) return;

    const container = document.getElementById('subjectStats');
    if (!container) return;

    if (!result.stats?.length) {
        container.innerHTML = `
            <p class="text-muted">
                No subject statistics yet. Start taking quizzes!
            </p>`;
        return;
    }

    container.innerHTML = result.stats.map(renderSubjectCard).join('');
}

function renderSubjectCard(stat) {
    return `
        <div class="stat-card clickable"
             onclick="openSubjectRanking(${stat.subject_id}, '${stat.subject_name}')">
            <div class="stat-value">${stat.accuracy ?? 0}%</div>
            <div class="stat-label">${stat.short_name || stat.subject_name}</div>
            <div class="stat-subtext">
                ${stat.quizzes_taken ?? 0} quizzes
            </div>
        </div>
    `;
}

/* ================================
   WEEKLY CHART
================================ */

function renderWeeklyChart(stats) {
    const canvas = document.getElementById('weeklyChart');
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    const data = [...stats].reverse();

    const width = canvas.width;
    const height = canvas.height;

    const paddingLeft = 60;
    const paddingBottom = 40;
    const paddingTop = 40;
    const paddingRight = 20;

    const chartWidth = width - paddingLeft - paddingRight;
    const chartHeight = height - paddingTop - paddingBottom;

    ctx.clearRect(0, 0, width, height);

    const maxValue = Math.max(...data.map(d => d.quizzes_taken), 5);
    const steps = 5;
    const stepValue = Math.ceil(maxValue / steps);

    ctx.strokeStyle = '#374151';
    ctx.fillStyle = '#9ca3af';
    ctx.font = '12px sans-serif';
    ctx.textAlign = 'right';

    for (let i = 0; i <= steps; i++) {
        const value = i * stepValue;
        const y = paddingTop + chartHeight - (value / (stepValue * steps)) * chartHeight;

        ctx.beginPath();
        ctx.moveTo(paddingLeft, y);
        ctx.lineTo(width - paddingRight, y);
        ctx.stroke();

        ctx.fillText(value, paddingLeft - 10, y + 4);
    }

    const barWidth = chartWidth / (data.length * 2);

    data.forEach((item, index) => {
        const barHeight = (item.quizzes_taken / (stepValue * steps)) * chartHeight;
        const x = paddingLeft + (chartWidth / data.length) * index + barWidth / 2;
        const y = paddingTop + chartHeight - barHeight;

        const gradient = ctx.createLinearGradient(0, y, 0, paddingTop + chartHeight);
        gradient.addColorStop(0, '#6366f1');
        gradient.addColorStop(1, '#818cf8');

        ctx.fillStyle = gradient;
        ctx.beginPath();
        ctx.roundRect(x, y, barWidth, barHeight, 6);
        ctx.fill();

        ctx.fillStyle = '#9ca3af';
        ctx.textAlign = 'center';
        const day = new Date(item.date).toLocaleDateString('en-US', { weekday: 'short' });
        ctx.fillText(day, x + barWidth / 2, height - 12);
    });

    ctx.fillStyle = '#e5e7eb';
    ctx.font = 'bold 14px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('Quizzes per Day (Last 7 Days)', width / 2, 22);
}

/* ================================
   PROFILE UPDATE
================================ */

document.getElementById('profileForm')?.addEventListener('submit', async (e) => {
    e.preventDefault();

    const data = {
        full_name: getValue('fullName'),
        college_name: getValue('collegeName'),
        branch: getValue('branch'),
        semester: getValue('semester'),
        target_dcet_year: getValue('targetYear')
    };

    const btn = e.target.querySelector('button[type="submit"]');
    toggleButton(btn, true, 'Saving...');

    const result = await StudentAPI.updateProfile(data);

    toggleButton(btn, false, 'Save Changes');

    if (result?.success) {
        showAlert('Profile updated successfully!', 'success');
    } else {
        showAlert(result?.message || 'Failed to update profile', 'error');
    }
});

/* ================================
   LOGOUT
================================ */

document.getElementById('logoutBtn')?.addEventListener('click', () => {
    if (confirm('Are you sure you want to logout?')) {
        logout();
    }
});

/* ================================
   UTILITIES
================================ */

function setText(id, value = '') {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
}

function setValue(id, value = '') {
    const el = document.getElementById(id);
    if (el) el.value = value;
}

function getValue(id) {
    return document.getElementById(id)?.value || '';
}

function toggleButton(btn, disabled, text) {
    if (!btn) return;
    btn.disabled = disabled;
    btn.textContent = text;
}

function showAlert(message, type) {
    const alert = document.createElement('div');
    alert.className = `alert alert-${type}`;
    alert.textContent = message;

    Object.assign(alert.style, {
        position: 'fixed',
        top: '20px',
        right: '20px',
        zIndex: 1000
    });

    document.body.appendChild(alert);
    setTimeout(() => alert.remove(), 3000);
}

/* =====================================================
   SUBJECT RANKING + TOPPER COMPARISON
===================================================== */

async function openSubjectRanking(subjectId, subjectName) {
    const result = await StudentAPI.getSubjectRanking(subjectId);

    if (!result?.success) {
        showAlert('No ranking data available', 'error');
        return;
    }

    renderRankingModal(subjectName, result);
}

function createRankingModal() {
    // Modal already exists in HTML → no action required
    return;
}

function renderRankingModal(subjectName, r) {
    const modal = document.getElementById('rankingModal');
    if (!modal) return;

    /* ✅ ADDED — FORCE VISIBILITY */
    modal.style.display = 'flex';
    modal.style.opacity = '1';
    modal.style.visibility = 'visible';

    document.getElementById('rankingTitle').textContent = subjectName;

    document.getElementById('myRank').textContent =
        `${r.my_rank.rank}/${r.my_rank.total_students}`;

    document.getElementById('myPercentile').textContent =
        r.my_rank.percentile;

    document.getElementById('avgScore').textContent =
        r.my_performance.average;

    document.getElementById('highScore').textContent =
        r.my_performance.highest;

    document.getElementById('lowScore').textContent =
        r.my_performance.lowest;

    const list = document.getElementById('leaderboardList');
    list.innerHTML = r.leaderboard.map(item => {
        let medal =
            item.rank === 1 ? '🥇' :
            item.rank === 2 ? '🥈' :
            item.rank === 3 ? '🥉' : '👤';

        return `
            <div class="leaderboard-row">
                ${medal} <strong>${item.name}</strong>
                <span>${item.avg_score}%</span>
            </div>
        `;
    }).join('');

    modal.classList.remove('hidden');
}

function closeRankingModal() {
    const modal = document.getElementById('rankingModal');
    if (modal) {
        modal.classList.add('hidden');

        /* ✅ ADDED — HIDE PROPERLY */
        modal.style.display = 'none';
        modal.style.opacity = '0';
        modal.style.visibility = 'hidden';
    }
}
