/**
 * StudentHub — Student Management Module (Admin CRUD)
 */
(function () {
    const SH = window.StudentHub;
    if (!SH || SH.role !== "admin") return;

    let currentPage = 1;
    let cachedCourses = [];

    async function loadCourseOptions() {
        try {
            const res = await SH.api("/api/courses?per_page=200");
            cachedCourses = res.courses || [];
            const filterSelect = document.getElementById("student-filter-course");
            if (filterSelect) {
                const currentVal = filterSelect.value;
                filterSelect.innerHTML = '<option value="">All Courses</option>' +
                    cachedCourses.map((c) => `<option value="${c.id}">${SH.escapeHtml(c.course_code)} - ${SH.escapeHtml(c.course_name)}</option>`).join("");
                filterSelect.value = currentVal;
            }
        } catch {
            // ignore
        }
    }

    async function loadStudents(page = 1) {
        currentPage = page;
        const container = document.getElementById("students-table-container");
        if (!container) return;
        container.innerHTML = '<div class="empty-state"><span class="spinner spinner-dark"></span></div>';

        const search = encodeURIComponent(document.getElementById("student-search")?.value.trim() || "");
        const courseId = encodeURIComponent(document.getElementById("student-filter-course")?.value || "");
        const yearLevel = encodeURIComponent(document.getElementById("student-filter-year")?.value || "");

        try {
            await loadCourseOptions();
            const res = await SH.api(`/api/students?page=${page}&per_page=10&search=${search}&course_id=${courseId}&year_level=${yearLevel}`);
            const students = res.students || [];

            if (!students.length) {
                container.innerHTML = `
                    <div class="empty-state">
                        <h4>No Students Found</h4>
                        <p>No student records match your current search or filters.</p>
                        <button class="btn btn-primary btn-sm" id="empty-add-student">+ Add First Student</button>
                    </div>`;
                document.getElementById("empty-add-student")?.addEventListener("click", () => openStudentFormModal());
                document.getElementById("students-pagination").innerHTML = "";
                return;
            }

            container.innerHTML = `
                <div class="table-responsive">
                    <table>
                        <thead>
                            <tr>
                                <th>Student #</th>
                                <th>Full Name</th>
                                <th>Email</th>
                                <th>Course</th>
                                <th>Year</th>
                                <th>Status</th>
                                <th>Registered</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${students.map((s) => {
                                const course = s.courses ? `${s.courses.course_code}` : "Unassigned";
                                return `
                                    <tr>
                                        <td><strong>${SH.escapeHtml(s.student_number)}</strong></td>
                                        <td>${SH.escapeHtml(s.first_name)} ${SH.escapeHtml(s.last_name)}</td>
                                        <td>${SH.escapeHtml(s.email)}</td>
                                        <td>${SH.escapeHtml(course)}</td>
                                        <td>Year ${SH.escapeHtml(s.year_level)}</td>
                                        <td>${SH.badge(s.account_status)}</td>
                                        <td>${SH.formatDate(s.created_at)}</td>
                                        <td class="actions-cell">
                                            <button class="btn btn-outline btn-sm" data-view-student="${s.id}">View</button>
                                            <button class="btn btn-primary btn-sm" data-edit-student="${s.id}">Edit</button>
                                            <button class="btn btn-danger btn-sm" data-del-student="${s.id}" data-name="${SH.escapeHtml(s.first_name)} ${SH.escapeHtml(s.last_name)}">Delete</button>
                                        </td>
                                    </tr>`;
                            }).join("")}
                        </tbody>
                    </table>
                </div>`;

            container.querySelectorAll("[data-view-student]").forEach((btn) => {
                btn.addEventListener("click", () => viewStudent(btn.dataset.viewStudent));
            });
            container.querySelectorAll("[data-edit-student]").forEach((btn) => {
                btn.addEventListener("click", () => editStudent(btn.dataset.editStudent));
            });
            container.querySelectorAll("[data-del-student]").forEach((btn) => {
                btn.addEventListener("click", () => deleteStudent(btn.dataset.delStudent, btn.dataset.name));
            });

            SH.renderPagination("students-pagination", res.pagination, loadStudents);
        } catch (err) {
            container.innerHTML = `<div class="alert alert-error">${SH.escapeHtml(err.message)}</div>`;
        }
    }

    async function viewStudent(id) {
        try {
            const res = await SH.api(`/api/students/${id}`);
            const s = res.student;
            const course = s.courses ? `${s.courses.course_code} - ${s.courses.course_name}` : "Unassigned";
            SH.openModal({
                title: `Student Details — ${s.student_number}`,
                bodyHtml: `
                    <div class="detail-grid">
                        <div class="detail-item"><label>Student ID</label><span>${SH.escapeHtml(s.id)}</span></div>
                        <div class="detail-item"><label>Student Number</label><span>${SH.escapeHtml(s.student_number)}</span></div>
                        <div class="detail-item"><label>Full Name</label><span>${SH.escapeHtml(s.first_name)} ${SH.escapeHtml(s.last_name)}</span></div>
                        <div class="detail-item"><label>Email</label><span>${SH.escapeHtml(s.email)}</span></div>
                        <div class="detail-item"><label>Course</label><span>${SH.escapeHtml(course)}</span></div>
                        <div class="detail-item"><label>Year Level</label><span>Year ${SH.escapeHtml(s.year_level)}</span></div>
                        <div class="detail-item"><label>Account Status</label><span>${SH.badge(s.account_status)}</span></div>
                        <div class="detail-item"><label>Date Registered</label><span>${SH.formatDate(s.created_at)}</span></div>
                    </div>`,
                footerHtml: `<button class="btn btn-outline" id="close-view-student">Close</button>`,
            });
            document.getElementById("close-view-student").onclick = SH.closeModal;
        } catch (err) {
            SH.toast(err.message, "error");
        }
    }

    function openStudentFormModal(student = null) {
        const isEdit = Boolean(student);
        const courseOpts = '<option value="">-- Unassigned --</option>' +
            cachedCourses.map((c) => `<option value="${c.id}" ${student?.course_id === c.id ? "selected" : ""}>${SH.escapeHtml(c.course_code)} - ${SH.escapeHtml(c.course_name)}</option>`).join("");

        SH.openModal({
            title: isEdit ? "Edit Student" : "Add New Student",
            bodyHtml: `
                <form id="student-modal-form">
                    <div class="form-row">
                        <div class="form-group">
                            <label>Student Number</label>
                            <input type="text" id="st-number" class="form-control" value="${SH.escapeHtml(student?.student_number || "")}" required>
                        </div>
                        <div class="form-group">
                            <label>Year Level</label>
                            <select id="st-year" class="form-control">
                                ${[1, 2, 3, 4].map((y) => `<option value="${y}" ${Number(student?.year_level || 1) === y ? "selected" : ""}>Year ${y}</option>`).join("")}
                            </select>
                        </div>
                    </div>
                    <div class="form-row">
                        <div class="form-group">
                            <label>First Name</label>
                            <input type="text" id="st-first" class="form-control" value="${SH.escapeHtml(student?.first_name || "")}" required>
                        </div>
                        <div class="form-group">
                            <label>Last Name</label>
                            <input type="text" id="st-last" class="form-control" value="${SH.escapeHtml(student?.last_name || "")}" required>
                        </div>
                    </div>
                    <div class="form-group">
                        <label>Email Address</label>
                        <input type="email" id="st-email" class="form-control" value="${SH.escapeHtml(student?.email || "")}" required>
                    </div>
                    <div class="form-row">
                        <div class="form-group">
                            <label>Course</label>
                            <select id="st-course" class="form-control">${courseOpts}</select>
                        </div>
                        <div class="form-group">
                            <label>Account Status</label>
                            <select id="st-status" class="form-control">
                                ${["active", "suspended", "inactive"].map((st) => `<option value="${st}" ${(student?.account_status || "active") === st ? "selected" : ""}>${st}</option>`).join("")}
                            </select>
                        </div>
                    </div>
                </form>`,
            footerHtml: `
                <button type="button" class="btn btn-outline" id="st-cancel-btn">Cancel</button>
                <button type="button" class="btn btn-primary" id="st-save-btn">${isEdit ? "Save Changes" : "Add Student"}</button>
            `,
        });

        document.getElementById("st-cancel-btn").onclick = SH.closeModal;
        document.getElementById("st-save-btn").onclick = async () => {
            const payload = {
                student_number: document.getElementById("st-number").value.trim(),
                first_name: document.getElementById("st-first").value.trim(),
                last_name: document.getElementById("st-last").value.trim(),
                email: document.getElementById("st-email").value.trim(),
                course_id: document.getElementById("st-course").value || null,
                year_level: Number(document.getElementById("st-year").value),
                account_status: document.getElementById("st-status").value,
            };
            try {
                const res = isEdit
                    ? await SH.api(`/api/students/${student.id}`, { method: "PUT", body: JSON.stringify(payload) })
                    : await SH.api("/api/students", { method: "POST", body: JSON.stringify(payload) });
                SH.toast(res.message, "success");
                SH.closeModal();
                loadStudents(currentPage);
            } catch (err) {
                SH.toast(err.message, "error");
            }
        };
    }

    async function editStudent(id) {
        try {
            await loadCourseOptions();
            const res = await SH.api(`/api/students/${id}`);
            openStudentFormModal(res.student);
        } catch (err) {
            SH.toast(err.message, "error");
        }
    }

    function deleteStudent(id, name) {
        SH.confirmDialog({
            title: "Delete Student",
            message: `Are you sure you want to delete ${name}? Any related enrollment records for this student will also be removed.`,
            confirmText: "Delete Student",
            danger: true,
            onConfirm: async () => {
                try {
                    const res = await SH.api(`/api/students/${id}`, { method: "DELETE" });
                    SH.toast(res.message, "success");
                    loadStudents(currentPage);
                } catch (err) {
                    SH.toast(err.message, "error");
                }
            },
        });
    }

    document.getElementById("btn-add-student")?.addEventListener("click", async () => {
        await loadCourseOptions();
        openStudentFormModal();
    });
    document.getElementById("student-search")?.addEventListener("input", () => loadStudents(1));
    document.getElementById("student-filter-course")?.addEventListener("change", () => loadStudents(1));
    document.getElementById("student-filter-year")?.addEventListener("change", () => loadStudents(1));

    SH.registerSection("students", () => loadStudents(1));
})();
