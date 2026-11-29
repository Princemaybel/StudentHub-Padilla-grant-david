/**
 * StudentHub — Course Management Module (Admin CRUD & Student Course Browser)
 */
(function () {
    const SH = window.StudentHub;
    if (!SH) return;

    async function loadCourses() {
        const container = document.getElementById("courses-table-container");
        if (!container) return;
        container.innerHTML = '<div class="empty-state"><span class="spinner spinner-dark"></span></div>';

        const search = encodeURIComponent(document.getElementById("course-search")?.value.trim() || "");
        const dept = encodeURIComponent(document.getElementById("course-filter-dept")?.value || "");
        const status = encodeURIComponent(document.getElementById("course-filter-status")?.value || "");

        try {
            const res = await SH.api(`/api/courses?search=${search}&department=${dept}&status=${status}&per_page=100`);
            const courses = res.courses || [];

            // Populate department filter dynamically
            const deptSelect = document.getElementById("course-filter-dept");
            if (deptSelect && deptSelect.options.length <= 1) {
                const depts = [...new Set(courses.map((c) => c.department).filter(Boolean))].sort();
                deptSelect.innerHTML = '<option value="">All Departments</option>' +
                    depts.map((d) => `<option value="${SH.escapeHtml(d)}">${SH.escapeHtml(d)}</option>`).join("");
            }

            if (!courses.length) {
                container.innerHTML = `
                    <div class="empty-state">
                        <h4>No Courses Found</h4>
                        <p>No courses match your search or filter criteria.</p>
                        ${SH.role === "admin" ? '<button class="btn btn-primary btn-sm" id="empty-add-course">+ Add First Course</button>' : ""}
                    </div>`;
                document.getElementById("empty-add-course")?.addEventListener("click", () => openCourseModal());
                return;
            }

            container.innerHTML = `
                <div class="table-responsive">
                    <table>
                        <thead>
                            <tr>
                                <th>Course Code</th>
                                <th>Course Name</th>
                                <th>Department</th>
                                <th>Status</th>
                                <th>Created</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${courses.map((c) => `
                                <tr>
                                    <td><strong>${SH.escapeHtml(c.course_code)}</strong></td>
                                    <td>${SH.escapeHtml(c.course_name)}</td>
                                    <td>${SH.escapeHtml(c.department)}</td>
                                    <td>${SH.badge(c.status)}</td>
                                    <td>${SH.formatDate(c.created_at)}</td>
                                    <td class="actions-cell">
                                        <button class="btn btn-outline btn-sm" data-view-course="${c.id}">View</button>
                                        ${SH.role === "admin" ? `
                                            <button class="btn btn-primary btn-sm" data-edit-course="${c.id}">Edit</button>
                                            <button class="btn btn-danger btn-sm" data-del-course="${c.id}" data-code="${SH.escapeHtml(c.course_code)}">Delete</button>
                                        ` : `
                                            <button class="btn btn-gold btn-sm" data-enroll-course="${c.id}">Enroll</button>
                                        `}
                                    </td>
                                </tr>
                            `).join("")}
                        </tbody>
                    </table>
                </div>`;

            container.querySelectorAll("[data-view-course]").forEach((b) => {
                b.addEventListener("click", () => viewCourse(b.dataset.viewCourse));
            });
            container.querySelectorAll("[data-edit-course]").forEach((b) => {
                b.addEventListener("click", () => editCourse(b.dataset.editCourse));
            });
            container.querySelectorAll("[data-del-course]").forEach((b) => {
                b.addEventListener("click", () => deleteCourse(b.dataset.delCourse, b.dataset.code));
            });
            container.querySelectorAll("[data-enroll-course]").forEach((b) => {
                b.addEventListener("click", () => {
                    if (window.StudentHubEnrollments?.openStudentRequestModal) {
                        window.StudentHubEnrollments.openStudentRequestModal(b.dataset.enrollCourse);
                    }
                });
            });
        } catch (err) {
            container.innerHTML = `<div class="alert alert-error">${SH.escapeHtml(err.message)}</div>`;
        }
    }

    async function viewCourse(id) {
        try {
            const res = await SH.api(`/api/courses/${id}`);
            const c = res.course;
            SH.openModal({
                title: `${c.course_code} — ${c.course_name}`,
                bodyHtml: `
                    <div class="detail-grid" style="margin-bottom:14px;">
                        <div class="detail-item"><label>Course ID</label><span>${SH.escapeHtml(c.id)}</span></div>
                        <div class="detail-item"><label>Course Code</label><span>${SH.escapeHtml(c.course_code)}</span></div>
                        <div class="detail-item"><label>Department</label><span>${SH.escapeHtml(c.department)}</span></div>
                        <div class="detail-item"><label>Status</label><span>${SH.badge(c.status)}</span></div>
                    </div>
                    <div class="detail-item">
                        <label>Description</label>
                        <p style="margin-top:4px;color:var(--text-secondary);">${SH.escapeHtml(c.description || "No description provided.")}</p>
                    </div>`,
                footerHtml: `<button class="btn btn-outline" id="close-view-course">Close</button>`,
            });
            document.getElementById("close-view-course").onclick = SH.closeModal;
        } catch (err) {
            SH.toast(err.message, "error");
        }
    }

    function openCourseModal(course = null) {
        const isEdit = Boolean(course);
        SH.openModal({
            title: isEdit ? "Edit Course" : "Add New Course",
            bodyHtml: `
                <form id="course-modal-form">
                    <div class="form-row">
                        <div class="form-group">
                            <label>Course Code</label>
                            <input type="text" id="c-code" class="form-control" placeholder="e.g. BSCS-101" value="${SH.escapeHtml(course?.course_code || "")}" required>
                        </div>
                        <div class="form-group">
                            <label>Status</label>
                            <select id="c-status" class="form-control">
                                ${["active", "inactive", "archived"].map((s) => `<option value="${s}" ${(course?.status || "active") === s ? "selected" : ""}>${s}</option>`).join("")}
                            </select>
                        </div>
                    </div>
                    <div class="form-group">
                        <label>Course Name</label>
                        <input type="text" id="c-name" class="form-control" placeholder="e.g. Bachelor of Science in Computer Science" value="${SH.escapeHtml(course?.course_name || "")}" required>
                    </div>
                    <div class="form-group">
                        <label>Department</label>
                        <input type="text" id="c-dept" class="form-control" placeholder="e.g. College of Computing" value="${SH.escapeHtml(course?.department || "")}" required>
                    </div>
                    <div class="form-group">
                        <label>Description</label>
                        <textarea id="c-desc" class="form-control" placeholder="Course overview...">${SH.escapeHtml(course?.description || "")}</textarea>
                    </div>
                </form>`,
            footerHtml: `
                <button type="button" class="btn btn-outline" id="c-cancel-btn">Cancel</button>
                <button type="button" class="btn btn-primary" id="c-save-btn">${isEdit ? "Save Changes" : "Add Course"}</button>
            `,
        });

        document.getElementById("c-cancel-btn").onclick = SH.closeModal;
        document.getElementById("c-save-btn").onclick = async () => {
            const payload = {
                course_code: document.getElementById("c-code").value.trim(),
                course_name: document.getElementById("c-name").value.trim(),
                department: document.getElementById("c-dept").value.trim(),
                description: document.getElementById("c-desc").value.trim(),
                status: document.getElementById("c-status").value,
            };
            try {
                const res = isEdit
                    ? await SH.api(`/api/courses/${course.id}`, { method: "PUT", body: JSON.stringify(payload) })
                    : await SH.api("/api/courses", { method: "POST", body: JSON.stringify(payload) });
                SH.toast(res.message, "success");
                SH.closeModal();
                loadCourses();
            } catch (err) {
                SH.toast(err.message, "error");
            }
        };
    }

    async function editCourse(id) {
        try {
            const res = await SH.api(`/api/courses/${id}`);
            openCourseModal(res.course);
        } catch (err) {
            SH.toast(err.message, "error");
        }
    }

    function deleteCourse(id, code) {
        SH.confirmDialog({
            title: "Delete Course",
            message: `Delete course ${code}? Courses with existing enrollment records cannot be deleted.`,
            confirmText: "Delete Course",
            danger: true,
            onConfirm: async () => {
                try {
                    const res = await SH.api(`/api/courses/${id}`, { method: "DELETE" });
                    SH.toast(res.message, "success");
                    loadCourses();
                } catch (err) {
                    SH.toast(err.message, "error");
                }
            },
        });
    }

    document.getElementById("btn-add-course")?.addEventListener("click", () => openCourseModal());
    document.getElementById("course-search")?.addEventListener("input", loadCourses);
    document.getElementById("course-filter-dept")?.addEventListener("change", loadCourses);
    document.getElementById("course-filter-status")?.addEventListener("change", loadCourses);

    SH.registerSection("courses", loadCourses);
})();
