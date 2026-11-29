/**
 * StudentHub — Student Portal Overview, Profile, and Settings
 */
(function () {
    const SH = window.StudentHub;
    if (!SH || SH.role !== "student") return;

    async function loadStudentOverview() {
        try {
            const data = await SH.api("/api/dashboard/stats");
            const st = data.student;
            const s = data.summary || {};

            if (st) {
                const course = st.courses ? `${st.courses.course_code} — ${st.courses.course_name}` : "No Course Assigned";
                document.getElementById("student-welcome").textContent = `Welcome, ${st.first_name} ${st.last_name}!`;
                document.getElementById("student-subtitle").textContent = `Student #${st.student_number} • ${course} • Year ${st.year_level}`;
            }

            document.getElementById("st-stat-total").textContent = s.total_enrollments ?? 0;
            document.getElementById("st-stat-pending").textContent = s.pending_enrollments ?? 0;
            document.getElementById("st-stat-approved").textContent = s.approved_enrollments ?? 0;
            document.getElementById("st-stat-unread").textContent = s.unread_notifications ?? 0;

            const reEl = document.getElementById("student-recent-enrollments");
            const recentEnr = data.recent_enrollments || [];
            reEl.innerHTML = recentEnr.length
                ? recentEnr.map((e) => `
                    <div class="feed-item" style="display:flex;justify-content:space-between;align-items:center;">
                        <div>
                            <div class="feed-item-title">${SH.escapeHtml((e.courses || {}).course_code || "-")} — ${SH.escapeHtml((e.courses || {}).course_name || "")}</div>
                            <div class="feed-item-meta">${SH.escapeHtml(e.semester)} (${SH.escapeHtml(e.academic_year)})</div>
                        </div>
                        ${SH.badge(e.status)}
                    </div>`).join("")
                : '<div class="empty-state"><p>No enrollment requests yet. Browse courses to get started.</p></div>';

            const rnEl = document.getElementById("student-recent-notifications");
            const recentNotif = data.recent_notifications || [];
            rnEl.innerHTML = recentNotif.length
                ? recentNotif.map((n) => `
                    <div class="feed-item">
                        <div class="feed-item-title">${SH.escapeHtml(n.title)} ${SH.badge(n.is_read ? "Read" : "Unread")}</div>
                        <div class="feed-item-meta">${SH.formatDate(n.created_at)}</div>
                    </div>`).join("")
                : '<div class="empty-state"><p>No announcements at this time.</p></div>';
        } catch (err) {
            SH.toast(err.message, "error");
        }
    }
    SH.registerSection("overview", loadStudentOverview);

    async function loadProfile() {
        try {
            const res = await SH.api("/api/students/me");
            const st = res.student;
            const course = st.courses ? `${st.courses.course_code} - ${st.courses.course_name}` : "Unassigned";
            document.getElementById("student-profile-details").innerHTML = `
                <div class="detail-item"><label>Student Number</label><span>${SH.escapeHtml(st.student_number)}</span></div>
                <div class="detail-item"><label>Email Address</label><span>${SH.escapeHtml(st.email)}</span></div>
                <div class="detail-item"><label>Current Course</label><span>${SH.escapeHtml(course)}</span></div>
                <div class="detail-item"><label>Year Level</label><span>Year ${SH.escapeHtml(st.year_level)}</span></div>
                <div class="detail-item"><label>Account Status</label><span>${SH.badge(st.account_status)}</span></div>
                <div class="detail-item"><label>Date Registered</label><span>${SH.formatDate(st.created_at)}</span></div>
            `;
            document.getElementById("prof-first-name").value = st.first_name || "";
            document.getElementById("prof-last-name").value = st.last_name || "";
        } catch (err) {
            SH.toast(err.message, "error");
        }
    }
    document.getElementById("student-profile-form")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
            const first_name = document.getElementById("prof-first-name").value.trim();
            const last_name = document.getElementById("prof-last-name").value.trim();
            const res = await SH.api("/api/students/me", {
                method: "PUT",
                body: JSON.stringify({ first_name, last_name }),
            });
            SH.toast(res.message, "success");
            document.getElementById("topbar-user-name").textContent = `${first_name} ${last_name}`;
            loadProfile();
        } catch (err) {
            SH.toast(err.message, "error");
        }
    });
    SH.registerSection("profile", loadProfile);

    async function loadStudentSettings() {
        try {
            const res = await SH.api("/api/settings");
            const prefs = res.user?.notification_preferences || {};
            document.getElementById("pref-email-notif").checked = prefs.email_notifications !== false;
            document.getElementById("pref-inapp-notif").checked = prefs.in_app_notifications !== false;
        } catch (err) {
            SH.toast(err.message, "error");
        }
    }
    document.getElementById("student-settings-form")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
            const res = await SH.api("/api/settings", {
                method: "PUT",
                body: JSON.stringify({
                    notification_preferences: {
                        email_notifications: document.getElementById("pref-email-notif").checked,
                        in_app_notifications: document.getElementById("pref-inapp-notif").checked,
                    },
                }),
            });
            SH.toast(res.message, "success");
        } catch (err) {
            SH.toast(err.message, "error");
        }
    });
    SH.registerSection("settings", loadStudentSettings);

    // Initial load
    loadStudentOverview();
})();
