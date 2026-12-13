const API_URL = import.meta.env.VITE_API_URL;

async function getJson(path) {
    const res = await fetch(`${API_URL}${path}`);
    if (!res.ok) {
        const err = new Error(`Request failed: ${res.status}`);
        err.status = res.status;
        throw err;
    }
    return res.json();
}

export const fetchRecipes = (page = 1) => getJson(`/api/recipes/?page=${page}`);
export const fetchRecipe = (slug) => getJson(`/api/recipes/${slug}/`);