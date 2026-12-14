import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router";

import { useAuth } from "../auth/useAuth.js";

export default function RegisterPage() {
    const { user, register } = useAuth();
    const navigate = useNavigate();
    const [form, setForm] = useState({ username: "", email: "", password: "" });
    const [errors, setErrors] = useState({});
    const [submitting, setSubmitting] = useState(false);

    if (user) return <Navigate to="/" replace />;

    const update = (e) => setForm({ ...form, [e.target.name]: e.target.value });
    const fieldError = (name) => errors[name]?.[0]; // DRF sends a list per field; show the first

    async function handleSubmit(e) {
        e.preventDefault();
        setSubmitting(true);
        setErrors({});
        try {
            await register(form);
            navigate("/");
        } catch (err) {
            setErrors(err.status === 400 && err.data ? err.data : { form: ["Something went wrong. Try again."] });
            setSubmitting(false);
        }
    }

    return (
        <form className="auth-form" onSubmit={handleSubmit}>
            <h1 className="page-title">Create an account</h1>
            {fieldError("form") && <p className="form-error">{fieldError("form")}</p>}

            <label>
                Username
                <input name="username" value={form.username} onChange={update} autoComplete="username" required />
                {fieldError("username") && <span className="field-error">{fieldError("username")}</span>}
            </label>
            <label>
                Email
                <input name="email" type="email" value={form.email} onChange={update} autoComplete="email" required />
                {fieldError("email") && <span className="field-error">{fieldError("email")}</span>}
            </label>
            <label>
                Password
                <input name="password" type="password" value={form.password} onChange={update} autoComplete="new-password" required />
                {fieldError("password") && <span className="field-error">{fieldError("password")}</span>}
            </label>

            <button type="submit" disabled={submitting}>
                {submitting ? "Creating account…" : "Sign up"}
            </button>
            <p className="muted">
                Already have an account? <Link to="/login">Log in</Link>
            </p>
        </form>
    );
}