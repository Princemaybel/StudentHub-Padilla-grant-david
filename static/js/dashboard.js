/**
 * StudentHub — Shared Dashboard Shell, API Client, Modals, Toasts, and Navigation
 */
window.StudentHub = (function () {
    const role = document.body.dataset.role || "student";
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
    const sectionLoaders = {};

    function escapeHtml(str) {
        return String(str ?? "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function formatDate(iso) {
        if (!iso) return "-";
        const d = new Date(iso);
        if (Number.isNaN(d.getTime())) return iso;
        return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
    }

    function toast(message, type = "info") {
        const container = document.getElementById("toast-container");
        if (!container) return;
        const el = document.createElement("div");
        el.className = `toast ${type === "success" ? "toast-success" : type === "error" ? "toast-error" : ""}`;
        el.textContent = message;
        container.appendChild(el);
        setTimeout(() => el.remove(), 3800);
    }

    async function api(url, options = {}) {
        const method = (options.method || "GET").toUpperCase();
        const headers = { ...(options.headers || {}) };
        if (method !== "GET" && method !== "HEAD") {
            headers["X-CSRF-Token"] = csrfToken;
        }
        if (options.body && !(options.body instanceof FormData)) {
            headers["Content-Type"] = "application/json";
        }
        const res = await fetch(url, { ...options, method, headers });
        if (res.status === 401) {
            window.location.href = "/login";
            throw new Error("Session expired.");
        }
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
            throw new Error(data.error || "Request failed.");
        }
        return data;
    }

    function badge(status) {
        const s = String(status || "").toLowerCase();
        if (["active", "approved", "published", "read"].includes(s)) return `<span class="badge badge-success">${escapeHtml(status)}</span>`;
        if (["pending", "draft", "unread"].includes(s)) return `<span class="badge badge-warning">${escapeHtml(status)}</span>`;
        if (["suspended", "rejected"].includes(s)) return `<span class="badge badge-danger">${escapeHtml(status)}</span>`;
        return `<span class="badge badge-muted">${escapeHtml(status)}</span>`;
    }

    // Modal helpers
    const backdrop = document.getElementById("app-modal-backdrop");
    const modalTitle = document.getElementById("modal-title");
    const modalBody = document.getElementById("modal-body");
    const modalFooter = document.getElementById("modal-footer");

    function openModal({ title, bodyHtml, footerHtml = "" }) {
        modalTitle.textContent = title;
        modalBody.innerHTML = bodyHtml;
        modalFooter.innerHTML = footerHtml;
        backdrop.classList.add("open");
    }

    function closeModal() {
        backdrop.classList.remove("open");
    }

    function confirmDialog({ title = "Confirm Action", message, confirmText = "Confirm", danger = false, onConfirm }) {
        openModal({
            title,
            bodyHtml: `<p style="color:var(--text-secondary);">${escapeHtml(message)}</p>`,
            footerHtml: `
                <button type="button" class="btn btn-outline" id="modal-cancel-btn">Cancel</button>
                <button type="button" class="btn ${danger ? "btn-danger" : "btn-primary"}" id="modal-confirm-btn">${escapeHtml(confirmText)}</button>
            `,
        });
        document.getElementById("modal-cancel-btn").onclick = closeModal;
        document.getElementById("modal-confirm-btn").onclick = async () => {
            closeModal();
            if (onConfirm) await onConfirm();
        };
    }

    document.getElementById("modal-close")?.addEventListener("click", closeModal);
    backdrop?.addEventListener("click", (e) => {
        if (e.target === backdrop) closeModal();
    });

    // Sidebar mobile drawer
    const sidebar = document.getElementById("sidebar");
    const overlay = document.getElementById("sidebar-overlay");
    function closeSidebar() {
        sidebar?.classList.remove("open");
        overlay?.classList.remove("open");
    }
    document.getElementById("menu-toggle")?.addEventListener("click", () => {
        sidebar?.classList.add("open");
        overlay?.classList.add("open");
    });
    document.getElementById("sidebar-close")?.addEventListener("click", closeSidebar);
    overlay?.addEventListener("click", closeSidebar);

    // Section navigation
    const sectionTitles = {
        overview: role === "admin" ? "Admin Dashboard" : "Student Dashboard",
        students: "Student Management",
        courses: role === "admin" ? "Course Management" : "Available Courses",
        enrollments: role === "admin" ? "Enrollment Management" : "My Enrollments",
        notifications: "Notification Center",
        users: "User Management",
        reports: "Reports & Export",
        "activity-logs": "Activity Logs",
        settings: "Settings",
        profile: "My Profile",
    };

    function navigateTo(sectionName) {
        document.querySelectorAll(".app-section").forEach((sec) => sec.classList.add("hidden"));
        const target = document.getElementById(`section-${sectionName}`);
        if (target) target.classList.remove("hidden");

        document.querySelectorAll(".sidebar-nav .nav-item").forEach((btn) => {
            btn.classList.toggle("active", btn.dataset.section === sectionName);
        });
        const titleEl = document.getElementById("page-title");
        if (titleEl) titleEl.textContent = sectionTitles[sectionName] || "Dashboard";
        closeSidebar();

        if (sectionLoaders[sectionName]) {
            sectionLoaders[sectionName]();
        }
    }

    document.querySelectorAll(".sidebar-nav .nav-item").forEach((btn) => {
        btn.addEventListener("click", () => navigateTo(btn.dataset.section));
    });
    document.querySelectorAll("[data-goto]").forEach((btn) => {
        btn.addEventListener("click", () => navigateTo(btn.dataset.goto));
    });

    // Logout confirmation
    document.getElementById("logout-btn")?.addEventListener("click", () => {
        confirmDialog({
            title: "Confirm Logout",
            message: "Are you sure you want to sign out of StudentHub?",
            confirmText: "Logout",
            onConfirm: async () => {
                try {
                    const data = await api("/api/auth/logout", { method: "POST" });
                    window.location.href = data.redirect || "/login";
                } catch (err) {
                    toast(err.message, "error");
                }
            },
        });
    });

    // Shared Change Password form
    document.getElementById("change-password-form")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        const current_password = document.getElementById("cp-current").value;
        const new_password = document.getElementById("cp-new").value;
        const confirm_password = document.getElementById("cp-confirm").value;
        try {
            const res = await api("/api/auth/change-password", {
                method: "POST",
                body: JSON.stringify({ current_password, new_password, confirm_password }),
            });
            toast(res.message, "success");
            e.target.reset();
        } catch (err) {
            toast(err.message, "error");
        }
    });

    function registerSection(name, loaderFn) {
        sectionLoaders[name] = loaderFn;
    }

    function renderPagination(containerId, pagination, onPageChange) {
        const container = document.getElementById(containerId);
        if (!container || !pagination) return;
        const { page, total_pages, total } = pagination;
        container.innerHTML = `
            <span>Showing page ${page} of ${total_pages} (${total} total)</span>
            <div class="pagination-controls">
                <button class="btn btn-outline btn-sm" ${page <= 1 ? "disabled" : ""} id="${containerId}-prev">Previous</button>
                <button class="btn btn-outline btn-sm" ${page >= total_pages ? "disabled" : ""} id="${containerId}-next">Next</button>
            </div>
        `;
        document.getElementById(`${containerId}-prev`)?.addEventListener("click", () => onPageChange(page - 1));
        document.getElementById(`${containerId}-next`)?.addEventListener("click", () => onPageChange(page + 1));
    }

    return {
        role,
        api,
        toast,
        escapeHtml,
        formatDate,
        badge,
        openModal,
        closeModal,
        confirmDialog,
        navigateTo,
        registerSection,
        renderPagination,
    };
})();
