const API_URL = import.meta.env.VITE_API_URL;
const ACCESS_KEY = "simmer.access";
const REFRESH_KEY = "simmer.refresh";

export const tokens = {
    get access() {
        return localStorage.getItem(ACCESS_KEY);
    },
    get refresh() {
        return localStorage.getItem(REFRESH_KEY);
    },
    save({ access, refresh }) {
        if (access) localStorage.setItem(ACCESS_KEY, access);
        if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
    },
    clear() {
        localStorage.removeItem(ACCESS_KEY);
        localStorage.removeItem(REFRESH_KEY);
    },
};

async function refreshAccess() {
    if (!tokens.refresh) return false;
    const res = await fetch(`${API_URL}/api/auth/token/refresh/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh: tokens.refresh }),
    });
    if (!res.ok) {
        tokens.clear(); // refresh token expired too, so the user must log in again
        return false;
    }
    tokens.save(await res.json());
    return true;
}

async function request(path, { method = "GET", body, retry = true } = {}) {
    const headers = {};
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (tokens.access) headers.Authorization = `Bearer ${tokens.access}`;

    const res = await fetch(`${API_URL}${path}`, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined,
    });

    // We sent a token and it was rejected (usually expired): refresh once, then retry
    if (res.status === 401 && retry && tokens.access) {
        await refreshAccess();
        return request(path, { method, body, retry: false });
    }

    const data = res.status === 204 ? null : await res.json().catch(() => null);
    if (!res.ok) {
        const err = new Error(`Request failed: ${res.status}`);
        err.status = res.status;
        err.data = data; // DRF field errors, e.g. { password: ["This password is too common."] }
        throw err;
    }
    return data;
}

// Recipes
export const fetchRecipes = (page = 1) => request(`/api/recipes/?page=${page}`);
export const fetchRecipe = (slug) => request(`/api/recipes/${slug}/`);

// Auth
export const login = (username, password) =>
    request("/api/auth/token/", { method: "POST", body: { username, password }, retry: false });
export const register = (data) =>
    request("/api/auth/register/", { method: "POST", body: data, retry: false });
export const fetchMe = () => request("/api/auth/me/");