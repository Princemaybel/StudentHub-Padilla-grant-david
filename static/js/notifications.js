/**
 * StudentHub — Notification Center Module (Admin & Student)
 */
(function () {
    const SH = window.StudentHub;
    if (!SH) return;

    async function loadNotifications() {
        const container = document.getElementById("notifications-container");
        if (!container) return;
        container.innerHTML = '<div class="empty-state"><span class="spinner spinner-dark"></span></div>';

        try {
            const res = await SH.api("/api/notifications");
            const items = res.notifications || [];

            if (!items.length) {
                container.innerHTML = `
                    <div class="empty-state">
                        <h4>No Announcements</h4>
                        <p>${SH.role === "admin" ? "Create an announcement to notify students." : "There are no published announcements right now."}</p>
                    </div>`;
                return;
            }

            container.innerHTML = `<div class="feed-list">${items.map((n) => `
                <div class="feed-item" style="${!n.is_read && SH.role === "student" ? "border-left:4px solid var(--gold-500);background:#FFFFFF;" : ""}">
                    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
                        <div>
                            <div class="feed-item-title">${SH.escapeHtml(n.title)}</div>
                            <p style="margin:6px 0;color:var(--text-secondary);font-size:0.92rem;">${SH.escapeHtml(n.message)}</p>
                            <div class="feed-item-meta">
                                Posted ${SH.formatDate(n.created_at)}
                                ${SH.role === "admin" ? ` &middot; ${SH.badge(n.is_published ? "Published" : "Draft")}` : ` &middot; ${SH.badge(n.is_read ? "Read" : "Unread")}`}
                            </div>
                        </div>
                        <div class="actions-cell">
                            ${SH.role === "admin" ? `
                                <button class="btn btn-primary btn-sm" data-edit-notif="${n.id}">Edit</button>
                                <button class="btn btn-danger btn-sm" data-del-notif="${n.id}">Delete</button>
                            ` : `
                                ${!n.is_read ? `<button class="btn btn-outline btn-sm" data-read-notif="${n.id}">Mark as Read</button>` : ""}
                            `}
                        </div>
                    </div>
                </div>`).join("")}</div>`;

            container.querySelectorAll("[data-edit-notif]").forEach((b) => {
                const item = items.find((x) => x.id === b.dataset.editNotif);
                b.addEventListener("click", () => openNotificationModal(item));
            });
            container.querySelectorAll("[data-del-notif]").forEach((b) => {
                b.addEventListener("click", () => deleteNotification(b.dataset.delNotif));
            });
            container.querySelectorAll("[data-read-notif]").forEach((b) => {
                b.addEventListener("click", () => markAsRead(b.dataset.readNotif));
            });
        } catch (err) {
            container.innerHTML = `<div class="alert alert-error">${SH.escapeHtml(err.message)}</div>`;
        }
    }

    function openNotificationModal(notif = null) {
        const isEdit = Boolean(notif);
        SH.openModal({
            title: isEdit ? "Edit Announcement" : "Create Announcement",
            bodyHtml: `
                <form id="notif-modal-form">
                    <div class="form-group">
                        <label>Title</label>
                        <input type="text" id="n-title" class="form-control" value="${SH.escapeHtml(notif?.title || "")}" required>
                    </div>
                    <div class="form-group">
                        <label>Message</label>
                        <textarea id="n-message" class="form-control" required>${SH.escapeHtml(notif?.message || "")}</textarea>
                    </div>
                    <div class="form-group">
                        <label class="checkbox-label">
                            <input type="checkbox" id="n-published" ${notif?.is_published !== false ? "checked" : ""}>
                            <span>Publish immediately to students</span>
                        </label>
                    </div>
                </form>`,
            footerHtml: `
                <button class="btn btn-outline" id="n-cancel">Cancel</button>
                <button class="btn btn-primary" id="n-save">${isEdit ? "Save Changes" : "Save Announcement"}</button>
            `,
        });

        document.getElementById("n-cancel").onclick = SH.closeModal;
        document.getElementById("n-save").onclick = async () => {
            const payload = {
                title: document.getElementById("n-title").value.trim(),
                message: document.getElementById("n-message").value.trim(),
                is_published: document.getElementById("n-published").checked,
            };
            try {
                const res = isEdit
                    ? await SH.api(`/api/notifications/${notif.id}`, { method: "PUT", body: JSON.stringify(payload) })
                    : await SH.api("/api/notifications", { method: "POST", body: JSON.stringify(payload) });
                SH.toast(res.message, "success");
                SH.closeModal();
                loadNotifications();
            } catch (err) {
                SH.toast(err.message, "error");
            }
        };
    }

    function deleteNotification(id) {
        SH.confirmDialog({
            title: "Delete Announcement",
            message: "Are you sure you want to delete this announcement?",
            confirmText: "Delete",
            danger: true,
            onConfirm: async () => {
                try {
                    const res = await SH.api(`/api/notifications/${id}`, { method: "DELETE" });
                    SH.toast(res.message, "success");
                    loadNotifications();
                } catch (err) {
                    SH.toast(err.message, "error");
                }
            },
        });
    }

    async function markAsRead(id) {
        try {
            await SH.api(`/api/notifications/${id}/read`, { method: "POST" });
            SH.toast("Marked as read.", "success");
            loadNotifications();
        } catch (err) {
            SH.toast(err.message, "error");
        }
    }

    document.getElementById("btn-add-notification")?.addEventListener("click", () => openNotificationModal());
    SH.registerSection("notifications", loadNotifications);
})();
