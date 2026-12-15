import { useState } from "react";
import { useNavigate } from "react-router";

import * as api from "../api.js";
import { useAuth } from "../auth/useAuth.js";

export default function SaveButton({ slug, initialSaved, compact = false }) {
    const { user } = useAuth();
    const navigate = useNavigate();
    const [saved, setSaved] = useState(initialSaved);
    const [busy, setBusy] = useState(false);

    async function toggle() {
        if (!user) {
            navigate("/login"); // saving needs an account
            return;
        }
        const next = !saved;
        setSaved(next); // optimistic: flip the button right away
        setBusy(true);
        try {
            await (next ? api.saveRecipe(slug) : api.unsaveRecipe(slug));
        } catch {
            setSaved(!next); // the server refused, so put it back
        } finally {
            setBusy(false);
        }
    }

    return (
        <button
            type="button"
            className={`save-button${saved ? " is-saved" : ""}${compact ? " compact" : ""}`}
            onClick={toggle}
            disabled={busy}
            aria-pressed={saved}
        >
            {saved ? "♥ Saved" : "♡ Save"}
        </button>
    );
}