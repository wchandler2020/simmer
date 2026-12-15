import { useEffect, useState } from "react";
import { Link, Navigate } from "react-router";

import { fetchSavedRecipes } from "../api.js";
import { useAuth } from "../auth/useAuth.js";
import RecipeCard from "../components/RecipeCard.jsx";

export default function RecipeBox() {
    const { user, loading } = useAuth();
    const [data, setData] = useState(null);
    const [error, setError] = useState(null);

    useEffect(() => {
        if (!user) return;
        let ignore = false;
        fetchSavedRecipes()
            .then((json) => !ignore && setData(json))
            .catch((err) => !ignore && setError(err.message));
        return () => {
            ignore = true;
        };
    }, [user]);

    if (loading) return <p className="status">Loading…</p>;
    if (!user) return <Navigate to="/login" replace />;
    if (error) return <p className="status">Couldn't load your recipe box: {error}</p>;
    if (!data) return <p className="status">Loading your recipe box…</p>;

    return (
        <>
            <h1 className="page-title">Recipe box</h1>
            {data.results.length === 0 ? (
                <p className="status">
                    Nothing saved yet. Tap <strong>♡ Save</strong> on any recipe to keep it here. <Link to="/">Browse recipes</Link>
                </p>
            ) : (
                <>
                    <p className="muted">{data.count} saved</p>
                    <div className="recipe-grid">
                        {data.results.map((recipe) => (
                            <RecipeCard key={recipe.slug} recipe={recipe} />
                        ))}
                    </div>
                </>
            )}
        </>
    );
}