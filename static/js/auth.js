/**
 * StudentHub Authentication Frontend Logic
 */
(function () {
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
    const alertBox = document.getElementById("auth-alert");

    function showAlert(message, type = "error") {
        if (!alertBox) return;
        alertBox.textContent = message;
        alertBox.className = `alert ${type === "success" ? "alert-success" : "alert-error"}`;
    }

    function setLoading(button, isLoading, defaultLabel) {
        if (!button) return;
        button.disabled = isLoading;
        button.innerHTML = isLoading
            ? '<span class="spinner"></span><span>Please wait...</span>'
            : `<span>${defaultLabel}</span>`;
    }

    // Show / Hide password toggles
    document.querySelectorAll(".password-toggle").forEach((btn) => {
        btn.addEventListener("click", () => {
            const target = document.getElementById(btn.dataset.target);
            if (!target) return;
            const isPassword = target.type === "password";
            target.type = isPassword ? "text" : "password";
            btn.textContent = isPassword ? "Hide" : "Show";
        });
    });

    async function postJson(url, payload) {
        const res = await fetch(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": csrfToken,
            },
            body: JSON.stringify(payload),
        });
        const data = await res.json().catch(() => ({}));
        return { ok: res.ok, data };
    }

    // Login Form
    const loginForm = document.getElementById("login-form");
    if (loginForm) {
        loginForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const btn = document.getElementById("login-btn");
            const email = document.getElementById("email").value.trim();
            const password = document.getElementById("password").value;
            const remember_me = document.getElementById("remember_me").checked;

            if (!email || !password) {
                showAlert("Please enter your email address and password.");
                return;
            }
            setLoading(btn, true, "Sign In");
            try {
                const { ok, data } = await postJson("/api/auth/login", { email, password, remember_me });
                if (!ok) {
                    showAlert(data.error || "Login failed.");
                    setLoading(btn, false, "Sign In");
                    return;
                }
                showAlert("Login successful! Redirecting...", "success");
                window.location.href = data.redirect || "/";
            } catch {
                showAlert("Network error. Please try again.");
                setLoading(btn, false, "Sign In");
            }
        });
    }

    // Register Form
    const registerForm = document.getElementById("register-form");
    if (registerForm) {
        registerForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const btn = document.getElementById("register-btn");
            const student_number = document.getElementById("student_number").value.trim();
            const first_name = document.getElementById("first_name").value.trim();
            const last_name = document.getElementById("last_name").value.trim();
            const email = document.getElementById("email").value.trim();
            const course_id = document.getElementById("course_id")?.value || "";
            const year_level = Number(document.getElementById("year_level")?.value || 1);
            const password = document.getElementById("password").value;
            const confirm_password = document.getElementById("confirm_password").value;

            if (!student_number || !first_name || !last_name || !email || !password || !confirm_password) {
                showAlert("All fields are required.");
                return;
            }
            if (password !== confirm_password) {
                showAlert("Passwords do not match.");
                return;
            }

            setLoading(btn, true, "Register Student Account");
            try {
                const { ok, data } = await postJson("/api/auth/register", {
                    student_number,
                    first_name,
                    last_name,
                    email,
                    course_id,
                    year_level,
                    password,
                    confirm_password,
                });
                if (!ok) {
                    showAlert(data.error || "Registration failed.");
                    setLoading(btn, false, "Register Student Account");
                    return;
                }
                showAlert(data.message || "Registration successful! Redirecting to login...", "success");
                registerForm.reset();
                setTimeout(() => {
                    window.location.href = "/login";
                }, 1500);
            } catch {
                showAlert("Network error. Please try again.");
                setLoading(btn, false, "Register Student Account");
            }
        });
    }

    // Forgot Password Form
    const forgotForm = document.getElementById("forgot-form");
    if (forgotForm) {
        forgotForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const btn = document.getElementById("forgot-btn");
            const email = document.getElementById("email").value.trim();
            if (!email) {
                showAlert("Please enter your email address.");
                return;
            }
            setLoading(btn, true, "Send Reset Link");
            try {
                const { ok, data } = await postJson("/api/auth/forgot-password", { email });
                if (!ok) {
                    showAlert(data.error || "Could not process request.");
                } else {
                    showAlert(data.message, "success");
                    forgotForm.reset();
                }
            } catch {
                showAlert("Network error. Please try again.");
            } finally {
                setLoading(btn, false, "Send Reset Link");
            }
        });
    }

    // Reset Password Form (reads access_token from URL hash fragment)
    const resetForm = document.getElementById("reset-form");
    if (resetForm) {
        resetForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const btn = document.getElementById("reset-btn");
            const hashParams = new URLSearchParams(window.location.hash.replace(/^#/, ""));
            const access_token = hashParams.get("access_token") || "";
            const new_password = document.getElementById("new_password").value;
            const confirm_password = document.getElementById("confirm_password").value;

            if (!access_token) {
                showAlert("Missing recovery token. Please open the reset link from your email again.");
                return;
            }
            if (new_password !== confirm_password) {
                showAlert("Passwords do not match.");
                return;
            }

            setLoading(btn, true, "Update Password");
            try {
                const { ok, data } = await postJson("/api/auth/reset-password", {
                    access_token,
                    new_password,
                    confirm_password,
                });
                if (!ok) {
                    showAlert(data.error || "Could not reset password.");
                    setLoading(btn, false, "Update Password");
                    return;
                }
                showAlert(data.message, "success");
                setTimeout(() => {
                    window.location.href = "/login";
                }, 1500);
            } catch {
                showAlert("Network error. Please try again.");
                setLoading(btn, false, "Update Password");
            }
        });
    }
})();
