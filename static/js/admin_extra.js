/**
 * StudentHub — Admin Overview, User Management, Reports, Activity Logs, and Settings
 */
(function () {
    const SH = window.StudentHub;
    if (!SH || SH.role !== "admin") return;

    // -------------------------------------------------------------------------
    // Admin Dashboard Overview
    // -------------------------------------------------------------------------
    async function loadAdminOverview() {
        try {
            const data = await SH.api("/api/dashboard/stats");
            const s = data.summary || {};
            document.getElementById("stat-total-students").textContent = s.total_students ?? 0;
            document.getElementById("stat-active-students").textContent = s.active_students ?? 0;
            document.getElementById("stat-total-courses").textContent = s.total_courses ?? 0;
            document.getElementById("stat-total-enrollments").textContent = s.total_enrollments ?? 0;
            document.getElementById("stat-pending-enrollments").textContent = s.pending_enrollments ?? 0;

            const rsEl = document.getElementById("overview-recent-students");
            const recentStudents = data.recent_students || [];
            rsEl.innerHTML = recentStudents.length
                ? recentStudents.map((st) => `
                    <div class="feed-item">
                        <div class="feed-item-title">${SH.escapeHtml(st.first_name)} ${SH.escapeHtml(st.last_name)} (${SH.escapeHtml(st.student_number)})</div>
                        <div class="feed-item-meta">${SH.escapeHtml(st.email)} &middot; Registered ${SH.formatDate(st.created_at)}</div>
                    </div>`).join("")
                : '<div class="empty-state"><p>No student registrations yet.</p></div>';

            const reEl = document.getElementById("overview-recent-enrollments");
            const recentEnr = data.recent_enrollments || [];
            reEl.innerHTML = recentEnr.length
                ? recentEnr.map((e) => `
                    <div class="feed-item" style="display:flex;justify-content:space-between;align-items:center;gap:10px;">
                        <div>
                            <div class="feed-item-title">${SH.escapeHtml((e.students || {}).student_number || "-")} &rarr; ${SH.escapeHtml((e.courses || {}).course_code || "-")}</div>
                            <div class="feed-item-meta">${SH.escapeHtml(e.semester)} (${SH.escapeHtml(e.academic_year)})</div>
                        </div>
                        ${SH.badge(e.status)}
                    </div>`).join("")
                : '<div class="empty-state"><p>No enrollment requests yet.</p></div>';

            const breakdown = data.enrollment_breakdown || {};
            document.getElementById("overview-enrollment-stats").innerHTML = Object.entries(breakdown)
                .map(([k, v]) => `
                    <div class="feed-item" style="display:flex;justify-content:space-between;align-items:center;">
                        <span>${SH.badge(k)}</span>
                        <strong>${v}</strong>
                    </div>`).join("");

            const acts = data.recent_activities || [];
            document.getElementById("overview-recent-activities").innerHTML = acts.length
                ? acts.map((a) => `
                    <div class="feed-item">
                        <div class="feed-item-title">${SH.escapeHtml(a.action)}</div>
                        <div class="feed-item-meta">${SH.escapeHtml(a.description)} &middot; ${SH.formatDate(a.created_at)}</div>
                    </div>`).join("")
                : '<div class="empty-state"><p>No activity recorded yet.</p></div>';
        } catch (err) {
            SH.toast(err.message, "error");
        }
    }
    SH.registerSection("overview", loadAdminOverview);

    // -------------------------------------------------------------------------
    // User Management
    // -------------------------------------------------------------------------
    async function loadUsers(page = 1) {
        const container = document.getElementById("users-table-container");
        if (!container) return;
        container.innerHTML = '<div class="empty-state"><span class="spinner spinner-dark"></span></div>';

        const search = encodeURIComponent(document.getElementById("user-search")?.value.trim() || "");
        const role = encodeURIComponent(document.getElementById("user-filter-role")?.value || "");
        const status = encodeURIComponent(document.getElementById("user-filter-status")?.value || "");

        try {
            const res = await SH.api(`/api/users?page=${page}&per_page=10&search=${search}&role=${role}&status=${status}`);
            const users = res.users || [];
            if (!users.length) {
                container.innerHTML = '<div class="empty-state"><h4>No Users Found</h4><p>Try adjusting your search filters.</p></div>';
                document.getElementById("users-pagination").innerHTML = "";
                return;
            }
            container.innerHTML = `
                <div class="table-responsive">
                    <table>
                        <thead>
                            <tr><th>Full Name</th><th>Email</th><th>Role</th><th>Status</th><th>Joined</th><th>Actions</th></tr>
                        </thead>
                        <tbody>
                            ${users.map((u) => `
                                <tr>
                                    <td><strong>${SH.escapeHtml(u.full_name)}</strong></td>
                                    <td>${SH.escapeHtml(u.email)}</td>
                                    <td>${SH.badge(u.role)}</td>
                                    <td>${SH.badge(u.account_status)}</td>
                                    <td>${SH.formatDate(u.created_at)}</td>
                                    <td class="actions-cell">
                                        ${u.account_status === "active"
                                            ? `<button class="btn btn-danger btn-sm" data-user-status="suspended" data-id="${u.id}">Suspend</button>`
                                            : `<button class="btn btn-success btn-sm" data-user-status="active" data-id="${u.id}">Activate</button>`}
                                    </td>
                                </tr>`).join("")}
                        </tbody>
                    </table>
                </div>`;
            container.querySelectorAll("[data-user-status]").forEach((b) => {
                b.addEventListener("click", async () => {
                    try {
                        const r = await SH.api(`/api/users/${b.dataset.id}/status`, {
                            method: "PUT",
                            body: JSON.stringify({ account_status: b.dataset.userStatus }),
                        });
                        SH.toast(r.message, "success");
                        loadUsers(page);
                    } catch (err) {
                        SH.toast(err.message, "error");
                    }
                });
            });
            SH.renderPagination("users-pagination", res.pagination, loadUsers);
        } catch (err) {
            container.innerHTML = `<div class="alert alert-error">${SH.escapeHtml(err.message)}</div>`;
        }
    }
    document.getElementById("user-search")?.addEventListener("input", () => loadUsers(1));
    document.getElementById("user-filter-role")?.addEventListener("change", () => loadUsers(1));
    document.getElementById("user-filter-status")?.addEventListener("change", () => loadUsers(1));
    SH.registerSection("users", () => loadUsers(1));

    // -------------------------------------------------------------------------
    // Reports & Export
    // -------------------------------------------------------------------------
    async function loadReport() {
        const output = document.getElementById("report-output");
        if (!output) return;
        const type = document.getElementById("report-type")?.value || "students";
        const search = encodeURIComponent(document.getElementById("report-search")?.value.trim() || "");
        output.innerHTML = '<div class="empty-state"><span class="spinner spinner-dark"></span></div>';

        try {
            const res = await SH.api(`/api/reports?type=${type}&search=${search}&format=json`);
            if (!res.rows?.length) {
                output.innerHTML = '<div class="empty-state"><h4>No Report Data</h4><p>No records found for this report.</p></div>';
                return;
            }
            output.innerHTML = `
                <h4 style="color:var(--navy-800);margin-bottom:10px;">${SH.escapeHtml(res.title)} (${res.total} records)</h4>
                <div class="table-responsive">
                    <table>
                        <thead><tr>${res.headers.map((h) => `<th>${SH.escapeHtml(h)}</th>`).join("")}</tr></thead>
                        <tbody>${res.rows.map((r) => `<tr>${r.map((c) => `<td>${SH.escapeHtml(c)}</td>`).join("")}</tr>`).join("")}</tbody>
                    </table>
                </div>`;
        } catch (err) {
            output.innerHTML = `<div class="alert alert-error">${SH.escapeHtml(err.message)}</div>`;
        }
    }
    document.getElementById("btn-run-report")?.addEventListener("click", loadReport);
    document.getElementById("report-type")?.addEventListener("change", loadReport);
    document.getElementById("btn-report-print")?.addEventListener("click", () => window.print());
    document.getElementById("btn-report-csv")?.addEventListener("click", () => {
        const type = document.getElementById("report-type")?.value || "students";
        const search = encodeURIComponent(document.getElementById("report-search")?.value.trim() || "");
        window.location.href = `/api/reports?type=${type}&search=${search}&format=csv`;
    });
    document.getElementById("btn-report-pdf")?.addEventListener("click", () => {
        const type = document.getElementById("report-type")?.value || "students";
        const search = encodeURIComponent(document.getElementById("report-search")?.value.trim() || "");
        window.location.href = `/api/reports?type=${type}&search=${search}&format=pdf`;
    });
    SH.registerSection("reports", loadReport);

    // -------------------------------------------------------------------------
    // Activity Logs
    // -------------------------------------------------------------------------
    async function loadActivityLogs(page = 1) {
        const container = document.getElementById("logs-table-container");
        if (!container) return;
        const search = encodeURIComponent(document.getElementById("logs-search")?.value.trim() || "");
        try {
            const res = await SH.api(`/api/activity-logs?page=${page}&per_page=15&search=${search}`);
            const logs = res.logs || [];
            if (!logs.length) {
                container.innerHTML = '<div class="empty-state"><h4>No Activity Logs</h4><p>No matching activity records found.</p></div>';
                document.getElementById("logs-pagination").innerHTML = "";
                return;
            }
            container.innerHTML = `
                <div class="table-responsive">
                    <table>
                        <thead><tr><th>Timestamp</th><th>User</th><th>Action</th><th>Description</th></tr></thead>
                        <tbody>
                            ${logs.map((l) => `
                                <tr>
                                    <td>${SH.formatDate(l.created_at)}</td>
                                    <td>${SH.escapeHtml((l.profiles || {}).email || "System")}</td>
                                    <td><strong>${SH.escapeHtml(l.action)}</strong></td>
                                    <td>${SH.escapeHtml(l.description)}</td>
                                </tr>`).join("")}
                        </tbody>
                    </table>
                </div>`;
            SH.renderPagination("logs-pagination", res.pagination, loadActivityLogs);
        } catch (err) {
            container.innerHTML = `<div class="alert alert-error">${SH.escapeHtml(err.message)}</div>`;
        }
    }
    document.getElementById("logs-search")?.addEventListener("input", () => loadActivityLogs(1));
    SH.registerSection("activity-logs", () => loadActivityLogs(1));

    // -------------------------------------------------------------------------
    // Admin Settings
    // -------------------------------------------------------------------------
    async function loadAdminSettings() {
        try {
            const res = await SH.api("/api/settings");
            document.getElementById("set-full-name").value = res.user?.full_name || "";
            document.getElementById("set-institution-name").value = res.system?.institution_name || "StudentHub University";
            document.getElementById("set-academic-year").value = res.system?.academic_year || "2026-2027";
            document.getElementById("set-semester").value = res.system?.current_semester || "1st Semester";
        } catch (err) {
            SH.toast(err.message, "error");
        }
    }
    document.getElementById("admin-settings-form")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
            const res = await SH.api("/api/settings", {
                method: "PUT",
                body: JSON.stringify({
                    full_name: document.getElementById("set-full-name").value.trim(),
                    institution_name: document.getElementById("set-institution-name").value.trim(),
                    academic_year: document.getElementById("set-academic-year").value.trim(),
                    current_semester: document.getElementById("set-semester").value,
                }),
            });
            SH.toast(res.message, "success");
            document.getElementById("topbar-user-name").textContent = document.getElementById("set-full-name").value.trim();
        } catch (err) {
            SH.toast(err.message, "error");
        }
    });
    SH.registerSection("settings", loadAdminSettings);

    // Initial load
    loadAdminOverview();
})();
