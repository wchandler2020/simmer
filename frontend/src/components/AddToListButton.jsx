import { useState } from "react";
import { Link, useNavigate } from "react-router";

import * as api from "../api.js";
import { useAuth } from "../auth/useAuth.js";

export default function AddToListButton({ slug, servings }) {
    const { user } = useAuth();
    const navigate = useNavigate();
    const [state, setState] = useState("idle"); // idle | saving | added | error

    async function add() {
        if (!user) {
            navigate("/login");
            return;
        }
        setState("saving");
        try {
            await api.addToShoppingList(slug, servings);
            setState("added");
        } catch {
            setState("error");
        }
    }

    if (state === "added") {
        return <Link to="/shopping" className="save-button is-saved">✓ On your list · View</Link>;
    }
    return (
        <button type="button" className="save-button" onClick={add} disabled={state === "saving"}>
            {state === "error" ? "Couldn't add. Try again" : "🛒 Add to list"}
        </button>
    );
}