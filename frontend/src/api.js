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
    const isForm = body instanceof FormData;
    if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
    if (tokens.access) headers.Authorization = `Bearer ${tokens.access}`;

    const res = await fetch(`${API_URL}${path}`, {
        method,
        headers,
        body: body === undefined || isForm ? body : JSON.stringify(body),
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
// export const fetchRecipes = (page = 1) => request(`/api/recipes/?page=${page}`);
export const fetchRecipes = (query = "") => request(`/api/recipes/${query ? `?${query}` : ""}`);
export const fetchRecipe = (slug) => request(`/api/recipes/${slug}/`);

// Auth
export const login = (username, password) =>
    request("/api/auth/token/", { method: "POST", body: { username, password }, retry: false });
export const register = (data) =>
    request("/api/auth/register/", { method: "POST", body: data, retry: false });
export const fetchMe = () => request("/api/auth/me/");
export const createRecipe = (data) => request("/api/recipes/", { method: "POST", body: data });
export const updateRecipe = (slug, data) => request(`/api/recipes/${slug}/`, { method: "PUT", body: data });
export const deleteRecipe = (slug) => request(`/api/recipes/${slug}/`, { method: "DELETE" });
export const removeRecipePhoto = (slug) => request(`/api/recipes/${slug}/photo/`, { method: "DELETE" });

export function uploadRecipePhoto(slug, file) {
    const form = new FormData();
    form.append("hero_image", file); // same field name the backend serializer expects
    return request(`/api/recipes/${slug}/photo/`, { method: "POST", body: form });
}

export const saveRecipe = (slug) => request(`/api/recipes/${slug}/save/`, { method: "POST" });
export const unsaveRecipe = (slug) => request(`/api/recipes/${slug}/save/`, { method: "DELETE" });
export const fetchSavedRecipes = (page = 1) => request(`/api/recipes/?saved=true&page=${page}`);
export const fetchReviews = (slug, page = 1) => request(`/api/recipes/${slug}/reviews/?page=${page}`);
export const saveReview = (slug, data) => request(`/api/recipes/${slug}/reviews/`, { method: "PUT", body: data });
export const deleteReview = (slug) => request(`/api/recipes/${slug}/reviews/`, { method: "DELETE" });
export const fetchFilterOptions = () => request("/api/filters/");
export const fetchShoppingList = () => request("/api/shopping-list/");
export const addToShoppingList = (slug, servings) =>
    request("/api/shopping-list/recipes/", { method: "POST", body: { slug, servings } });
export const removeFromShoppingList = (slug) => request(`/api/shopping-list/recipes/${slug}/`, { method: "DELETE" });
export const setItemChecked = (ingredientId, checked) =>
    request("/api/shopping-list/check/", { method: "POST", body: { ingredient_id: ingredientId, checked } });
export const clearShoppingList = () => request("/api/shopping-list/", { method: "DELETE" });
export const importRecipe = (url) => request("/api/recipes/import/", { method: "POST", body: { url } });
export const fetchSimilar = (slug) => request(`/api/recipes/${slug}/similar/`);
export const fetchForYou = () => request("/api/recipes/for-you/");