import { useEffect, useState } from "react";
import { useSearchParams } from "react-router";

import { fetchRecipes } from "../api.js";
import { useAuth } from "../auth/useAuth.js";
import RecipeCard from "../components/RecipeCard.jsx";
import SearchPanel from "../components/SearchPanel.jsx";
import { ForYou } from "../components/RecipeShelves.jsx";

const PAGE_SIZE = 12; // matches PAGE_SIZE in Django settings

export default function RecipeList() {
    const { user } = useAuth();
    const [searchParams, setSearchParams] = useSearchParams();
    const [data, setData] = useState(null);
    const [error, setError] = useState(null);

    // A plain string, so the effect re-runs only when the URL's query actually changes
    const query = searchParams.toString();

    useEffect(() => {
        let ignore = false;
        fetchRecipes(query)
            .then((json) => {
                if (ignore) return;
                setData(json);
                setError(null);
            })
            .catch((err) => {
                if (ignore) return;
                // DRF validation errors, e.g. {"have": "List up to 10 ingredients."}
                setError(err.data ? Object.values(err.data).flat().join(" ") : err.message);
            });
        return () => {
            ignore = true;
        };
    }, [query, user]);

    const page = Number(searchParams.get("page") || 1);
    const isFiltered = [...searchParams.keys()].some((key) => key !== "page");

    function goToPage(n) {
        const next = new URLSearchParams(searchParams);
        if (n > 1) next.set("page", String(n));
        else next.delete("page");
        setSearchParams(next);
        window.scrollTo({ top: 0, behavior: "smooth" });
    }

    return (
        <>
            <h1 className="page-title">Recipes</h1>
            {/* The key resets the text boxes when the URL's q/have change (Clear all, back button) */}
            <SearchPanel key={`${searchParams.get("q") ?? ""}|${searchParams.get("have") ?? ""}`} />
            {!isFiltered && <ForYou />}

            {error && <p className="form-error">{error}</p>}
            {!data && !error && <p className="status">Loading recipes…</p>}

            {data && (
                <>
                    <p className="muted">
                        {data.count} {data.count === 1 ? "recipe" : "recipes"}
                        {isFiltered && " match"}
                    </p>

                    {data.results.length === 0 ? (
                        <p className="status">No recipes match. Try fewer filters or different ingredients.</p>
                    ) : (
                        <div className="recipe-grid">
                            {data.results.map((recipe) => (
                                <RecipeCard key={recipe.slug} recipe={recipe} />
                            ))}
                        </div>
                    )}

                    {(data.previous || data.next) && (
                        <nav className="pager" aria-label="Pages">
                            <button type="button" className="add-row" disabled={!data.previous} onClick={() => goToPage(page - 1)}>
                                ← Previous
                            </button>
                            <span className="muted">
                                Page {page} of {Math.ceil(data.count / PAGE_SIZE)}
                            </span>
                            <button type="button" className="add-row" disabled={!data.next} onClick={() => goToPage(page + 1)}>
                                Next →
                            </button>
                        </nav>
                    )}
                </>
            )}
        </>
    );
}