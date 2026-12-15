import { useEffect, useState } from "react";

import { fetchRecipes } from "../api.js";
import RecipeCard from "../components/RecipeCard.jsx";
import { useAuth } from "../auth/useAuth.js";

export default function RecipeList() {
    const { user } = useAuth();
    const [data, setData] = useState(null);
    const [error, setError] = useState(null);

    useEffect(() => {
        let ignore = false;
        fetchRecipes()
            .then((json) => !ignore && setData(json))
            .catch((err) => !ignore && setError(err.message));
        return () => {
            ignore = true;
        };
    }, [user]);

    if (error) return <p className="status">Couldn't load recipes: {error}</p>;
    if (!data) return <p className="status">Loading recipes…</p>;
    if (data.results.length === 0) return <p className="status">No recipes yet.</p>;

    return (
        <>
            <h1 className="page-title">Recipes</h1>
            <p className="muted">{data.count} recipes</p>
            <div className="recipe-grid">
                {data.results.map((recipe) => (
                    <RecipeCard key={recipe.slug} recipe={recipe} />
                ))}
            </div>
        </>
    );
}