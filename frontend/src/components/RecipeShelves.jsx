import { useEffect, useState } from "react";

import * as api from "../api.js";
import { useAuth } from "../auth/useAuth.js";
import RecipeCard from "./RecipeCard.jsx";

function Shelf({ title, recipes }) {
    if (!recipes || recipes.length === 0) return null; // nothing to show: no empty heading
    return (
        <section className="shelf">
            <h2 className="shelf-title">{title}</h2>
            <div className="shelf-row">
                {recipes.map((recipe) => (
                    <RecipeCard key={recipe.slug} recipe={recipe} />
                ))}
            </div>
        </section>
    );
}

export function MoreLikeThis({ slug }) {
    const [recipes, setRecipes] = useState(null);

    useEffect(() => {
        let ignore = false;
        api
            .fetchSimilar(slug)
            .then((data) => !ignore && setRecipes(data))
            .catch(() => !ignore && setRecipes([])); // a nice-to-have: on error, just hide the shelf
        return () => {
            ignore = true;
        };
    }, [slug]);

    return <Shelf title="More like this" recipes={recipes} />;
}

export function ForYou() {
    const { user, loading } = useAuth();
    const [recipes, setRecipes] = useState(null);

    useEffect(() => {
        if (loading) return; // wait until we know who's logged in
        let ignore = false;
        api
            .fetchForYou()
            .then((data) => !ignore && setRecipes(data))
            .catch(() => !ignore && setRecipes([]));
        return () => {
            ignore = true;
        };
    }, [user, loading]);

    return <Shelf title={user ? "Recommended for you" : "Popular on Simmer"} recipes={recipes} />;
}