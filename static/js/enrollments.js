/**
 * StudentHub — Enrollment Management Module (Admin & Student)
 */
window.StudentHubEnrollments = (function () {
    const SH = window.StudentHub;
    if (!SH) return {};

    let currentPage = 1;

    async function loadEnrollments(page = 1) {
        currentPage = page;
        const container = document.getElementById("enrollments-table-container");
        if (!container) return;
        container.innerHTML = '<div class="empty-state"><span class="spinner spinner-dark"></span></div>';

        const search = encodeURIComponent(document.getElementById("enrollment-search")?.value.trim() || "");
        const status = encodeURIComponent(document.getElementById("enrollment-filter-status")?.value || "");
        const semester = encodeURIComponent(document.getElementById("enrollment-filter-semester")?.value || "");

        try {
            const res = await SH.api(`/api/enrollments?page=${page}&per_page=10&search=${search}&status=${status}&semester=${semester}`);
            const rows = res.enrollments || [];

            if (!rows.length) {
                container.innerHTML = `
                    <div class="empty-state">
                        <h4>No Enrollments Found</h4>
                        <p>${SH.role === "admin" ? "No enrollment records match your filters." : "You have not submitted any enrollment requests yet."}</p>
                    </div>`;
                if (SH.role === "admin") {
                    document.getElementById("enrollments-pagination").innerHTML = "";
                }
                return;
            }

            container.innerHTML = `
                <div class="table-responsive">
                    <table>
                        <thead>
                            <tr>
                                ${SH.role === "admin" ? "<th>Student</th>" : ""}
                                <th>Course</th>
                                <th>Semester</th>
                                <th>Academic Year</th>
                                <th>Date</th>
                                <th>Status</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${rows.map((e) => {
                                const st = e.students || {};
                                const c = e.courses || {};
                                return `
                                    <tr>
                                        ${SH.role === "admin" ? `<td><strong>${SH.escapeHtml(st.student_number || "-")}</strong><br><small style="color:var(--text-muted);">${SH.escapeHtml(st.first_name || "")} ${SH.escapeHtml(st.last_name || "")}</small></td>` : ""}
                                        <td><strong>${SH.escapeHtml(c.course_code || "-")}</strong> — ${SH.escapeHtml(c.course_name || "")}</td>
                                        <td>${SH.escapeHtml(e.semester)}</td>
                                        <td>${SH.escapeHtml(e.academic_year)}</td>
                                        <td>${SH.formatDate(e.enrollment_date)}</td>
                                        <td>${SH.badge(e.status)}</td>
                                        <td class="actions-cell">
                                            ${SH.role === "admin" ? `
                                                ${e.status === "Pending" ? `
                                                    <button class="btn btn-success btn-sm" data-enr-status="Approved" data-id="${e.id}">Approve</button>
                                                    <button class="btn btn-danger btn-sm" data-enr-status="Rejected" data-id="${e.id}">Reject</button>
                                                ` : ""}
                                                <button class="btn btn-outline btn-sm" data-edit-enr="${e.id}">Edit</button>
                                                <button class="btn btn-danger btn-sm" data-del-enr="${e.id}">Delete</button>
                                            ` : `
                                                ${e.status === "Pending" ? `<button class="btn btn-outline btn-sm" data-cancel-enr="${e.id}">Cancel Request</button>` : `<span style="color:var(--text-muted);font-size:0.82rem;">—</span>`}
                                            `}
                                        </td>
                                    </tr>`;
                            }).join("")}
                        </tbody>
                    </table>
                </div>`;

            container.querySelectorAll("[data-enr-status]").forEach((b) => {
                b.addEventListener("click", () => quickUpdateStatus(b.dataset.id, b.dataset.enrStatus));
            });
            container.querySelectorAll("[data-edit-enr]").forEach((b) => {
                b.addEventListener("click", () => openAdminEnrollmentModal(b.dataset.editEnr));
            });
            container.querySelectorAll("[data-del-enr]").forEach((b) => {
                b.addEventListener("click", () => deleteEnrollment(b.dataset.delEnr));
            });
            container.querySelectorAll("[data-cancel-enr]").forEach((b) => {
                b.addEventListener("click", () => cancelEnrollment(b.dataset.cancelEnr));
            });

            if (SH.role === "admin") {
                SH.renderPagination("enrollments-pagination", res.pagination, loadEnrollments);
            }
        } catch (err) {
            container.innerHTML = `<div class="alert alert-error">${SH.escapeHtml(err.message)}</div>`;
        }
    }

    async function quickUpdateStatus(id, status) {
        try {
            const res = await SH.api(`/api/enrollments/${id}`, {
                method: "PUT",
                body: JSON.stringify({ status }),
            });
            SH.toast(res.message, "success");
            loadEnrollments(currentPage);
        } catch (err) {
            SH.toast(err.message, "error");
        }
    }

    function cancelEnrollment(id) {
        SH.confirmDialog({
            title: "Cancel Enrollment Request",
            message: "Are you sure you want to cancel this pending enrollment request?",
            confirmText: "Cancel Request",
            danger: true,
            onConfirm: async () => quickUpdateStatus(id, "Cancelled"),
        });
    }

    function deleteEnrollment(id) {
        SH.confirmDialog({
            title: "Delete Enrollment",
            message: "Permanently delete this enrollment record?",
            confirmText: "Delete",
            danger: true,
            onConfirm: async () => {
                try {
                    const res = await SH.api(`/api/enrollments/${id}`, { method: "DELETE" });
                    SH.toast(res.message, "success");
                    loadEnrollments(currentPage);
                } catch (err) {
                    SH.toast(err.message, "error");
                }
            },
        });
    }

    async function openAdminEnrollmentModal(enrollmentId = null) {
        try {
            const [studentsRes, coursesRes, existingRes] = await Promise.all([
                SH.api("/api/students?per_page=100"),
                SH.api("/api/courses?per_page=200"),
                enrollmentId ? SH.api(`/api/enrollments/${enrollmentId}`) : Promise.resolve(null),
            ]);
            const enr = existingRes?.enrollment || null;
            const students = studentsRes.students || [];
            const courses = coursesRes.courses || [];

            SH.openModal({
                title: enr ? "Update Enrollment" : "Create Enrollment",
                bodyHtml: `
                    <form id="enr-admin-form">
                        ${!enr ? `
                            <div class="form-group">
                                <label>Student</label>
                                <select id="enr-student" class="form-control" required>
                                    <option value="">-- Select Student --</option>
                                    ${students.map((s) => `<option value="${s.id}">${SH.escapeHtml(s.student_number)} - ${SH.escapeHtml(s.first_name)} ${SH.escapeHtml(s.last_name)}</option>`).join("")}
                                </select>
                            </div>` : ""}
                        <div class="form-group">
                            <label>Course</label>
                            <select id="enr-course" class="form-control" required>
                                <option value="">-- Select Course --</option>
                                ${courses.map((c) => `<option value="${c.id}" ${enr?.course_id === c.id ? "selected" : ""}>${SH.escapeHtml(c.course_code)} - ${SH.escapeHtml(c.course_name)}</option>`).join("")}
                            </select>
                        </div>
                        <div class="form-row">
                            <div class="form-group">
                                <label>Semester</label>
                                <select id="enr-semester" class="form-control">
                                    ${["1st Semester", "2nd Semester", "Summer"].map((sem) => `<option value="${sem}" ${(enr?.semester || "1st Semester") === sem ? "selected" : ""}>${sem}</option>`).join("")}
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Academic Year</label>
                                <input type="text" id="enr-year" class="form-control" value="${SH.escapeHtml(enr?.academic_year || "2026-2027")}" required>
                            </div>
                        </div>
                        <div class="form-group">
                            <label>Status</label>
                            <select id="enr-status" class="form-control">
                                ${["Pending", "Approved", "Rejected", "Cancelled"].map((st) => `<option value="${st}" ${(enr?.status || "Pending") === st ? "selected" : ""}>${st}</option>`).join("")}
                            </select>
                        </div>
                    </form>`,
                footerHtml: `
                    <button class="btn btn-outline" id="enr-cancel">Cancel</button>
                    <button class="btn btn-primary" id="enr-save">${enr ? "Save Changes" : "Create Enrollment"}</button>
                `,
            });

            document.getElementById("enr-cancel").onclick = SH.closeModal;
            document.getElementById("enr-save").onclick = async () => {
                const payload = {
                    course_id: document.getElementById("enr-course").value,
                    semester: document.getElementById("enr-semester").value,
                    academic_year: document.getElementById("enr-year").value.trim(),
                    status: document.getElementById("enr-status").value,
                };
                if (!enr) payload.student_id = document.getElementById("enr-student").value;
                try {
                    const res = enr
                        ? await SH.api(`/api/enrollments/${enr.id}`, { method: "PUT", body: JSON.stringify(payload) })
                        : await SH.api("/api/enrollments", { method: "POST", body: JSON.stringify(payload) });
                    SH.toast(res.message, "success");
                    SH.closeModal();
                    loadEnrollments(currentPage);
                } catch (err) {
                    SH.toast(err.message, "error");
                }
            };
        } catch (err) {
            SH.toast(err.message, "error");
        }
    }

    async function openStudentRequestModal(preselectedCourseId = "") {
        try {
            const [coursesRes, settingsRes] = await Promise.all([
                SH.api("/api/courses?per_page=200"),
                SH.api("/api/settings"),
            ]);
            const courses = coursesRes.courses || [];
            const sys = settingsRes.system || {};

            SH.openModal({
                title: "Submit Enrollment Request",
                bodyHtml: `
                    <form id="enr-student-form">
                        <div class="form-group">
                            <label>Course</label>
                            <select id="st-enr-course" class="form-control" required>
                                <option value="">-- Select Course --</option>
                                ${courses.map((c) => `<option value="${c.id}" ${preselectedCourseId === c.id ? "selected" : ""}>${SH.escapeHtml(c.course_code)} - ${SH.escapeHtml(c.course_name)}</option>`).join("")}
                            </select>
                        </div>
                        <div class="form-row">
                            <div class="form-group">
                                <label>Semester</label>
                                <select id="st-enr-semester" class="form-control">
                                    ${["1st Semester", "2nd Semester", "Summer"].map((sem) => `<option value="${sem}" ${(sys.current_semester || "1st Semester") === sem ? "selected" : ""}>${sem}</option>`).join("")}
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Academic Year</label>
                                <input type="text" id="st-enr-year" class="form-control" value="${SH.escapeHtml(sys.academic_year || "2026-2027")}" required>
                            </div>
                        </div>
                    </form>`,
                footerHtml: `
                    <button class="btn btn-outline" id="st-enr-cancel">Cancel</button>
                    <button class="btn btn-primary" id="st-enr-save">Submit Request</button>
                `,
            });
            document.getElementById("st-enr-cancel").onclick = SH.closeModal;
            document.getElementById("st-enr-save").onclick = async () => {
                const payload = {
                    course_id: document.getElementById("st-enr-course").value,
                    semester: document.getElementById("st-enr-semester").value,
                    academic_year: document.getElementById("st-enr-year").value.trim(),
                };
                try {
                    const res = await SH.api("/api/enrollments", { method: "POST", body: JSON.stringify(payload) });
                    SH.toast(res.message, "success");
                    SH.closeModal();
                    SH.navigateTo("enrollments");
                } catch (err) {
                    SH.toast(err.message, "error");
                }
            };
        } catch (err) {
            SH.toast(err.message, "error");
        }
    }

    document.getElementById("btn-add-enrollment")?.addEventListener("click", () => openAdminEnrollmentModal());
    document.getElementById("btn-student-enroll")?.addEventListener("click", () => openStudentRequestModal());
    document.getElementById("enrollment-search")?.addEventListener("input", () => loadEnrollments(1));
    document.getElementById("enrollment-filter-status")?.addEventListener("change", () => loadEnrollments(1));
    document.getElementById("enrollment-filter-semester")?.addEventListener("change", () => loadEnrollments(1));

    SH.registerSection("enrollments", () => loadEnrollments(1));

    return { openStudentRequestModal };
})();
