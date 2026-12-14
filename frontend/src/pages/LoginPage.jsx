import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router";

import { useAuth } from "../auth/useAuth.js";

export default function LoginPage() {
    const { user, login } = useAuth();
    const navigate = useNavigate();
    const [form, setForm] = useState({ username: "", password: "" });
    const [error, setError] = useState(null);
    const [submitting, setSubmitting] = useState(false);

    if (user) return <Navigate to="/" replace />; // already logged in

    const update = (e) => setForm({ ...form, [e.target.name]: e.target.value });

    async function handleSubmit(e) {
        e.preventDefault();
        setSubmitting(true);
        setError(null);
        try {
            await login(form.username, form.password);
            navigate("/");
        } catch (err) {
            setError(err.status === 401 ? "Wrong username or password." : "Something went wrong. Try again.");
            setSubmitting(false);
        }
    }

    return (
        <form className="auth-form" onSubmit={handleSubmit}>
            <h1 className="page-title">Log in</h1>
            {error && <p className="form-error">{error}</p>}

            <label>
                Username
                <input name="username" value={form.username} onChange={update} autoComplete="username" required />
            </label>
            <label>
                Password
                <input name="password" type="password" value={form.password} onChange={update} autoComplete="current-password" required />
            </label>

            <button type="submit" disabled={submitting}>
                {submitting ? "Logging in…" : "Log in"}
            </button>
            <p className="muted">
                New to Simmer? <Link to="/register">Create an account</Link>
            </p>
        </form>
    );
}