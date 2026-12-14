import { useEffect, useState } from "react";

import * as api from "../api.js";
import { AuthContext } from "./authContext.js";

export default function AuthProvider({ children }) {
    const [user, setUser] = useState(null);
    // Only "loading" when there's a saved token to check; a first-time visitor isn't
    const [loading, setLoading] = useState(() => Boolean(api.tokens.access));

    // On page load: "I have a saved token. Who does it belong to?"
    useEffect(() => {
        if (!api.tokens.access) return;
        api
            .fetchMe()
            .then(setUser)
            .catch(() => api.tokens.clear())
            .finally(() => setLoading(false));
    }, []);

    async function login(username, password) {
        api.tokens.save(await api.login(username, password));
        setUser(await api.fetchMe());
    }

    async function register(data) {
        await api.register(data);
        await login(data.username, data.password); // sign them straight in after signing up
    }

    function logout() {
        api.tokens.clear();
        setUser(null);
    }

    return (
        <AuthContext.Provider value={{ user, loading, login, register, logout }}>
            {children}
        </AuthContext.Provider>
    );
}