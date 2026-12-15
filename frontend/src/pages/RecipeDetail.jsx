import { useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import { fetchRecipe } from "../api.js";
import { useAuth } from "../auth/useAuth.js";

export default function RecipeDetail() {
    const { user } = useAuth();
    const { slug } = useParams();
    const [recipe, setRecipe] = useState(null);
    const [error, setError] = useState(null);

    useEffect(() => {
        let ignore = false;
        fetchRecipe(slug)
            .then((json) => !ignore && setRecipe(json))
            .catch((err) => !ignore && setError(err.status === 404 ? "notfound" : err.message));
        return () => {
            ignore = true;
        };
    }, [slug]);

    if (error === "notfound") {
        return (
            <div className="status">
                <p>We couldn't find that recipe.</p>
                <Link to="/">← Back to recipes</Link>
            </div>
        );
    }
    if (error) return <p className="status">Couldn't load recipe: {error}</p>;
    if (!recipe) return <p className="status">Loading…</p>;

    return (
        <article>
            <div className="detail-top">
                <Link to="/" className="back-link">← All recipes</Link>
                {user && user.username === recipe.author && (
                    <Link to={`/recipes/${recipe.slug}/edit`} className="button-link">Edit recipe</Link>
                )}
            </div>
            {recipe.hero_image && (
                <img className="hero-photo" src={recipe.hero_image} alt={recipe.title} />
            )}
            <p className="eyebrow">
                {recipe.course}
                {recipe.cuisine && ` · ${recipe.cuisine}`}
            </p>
            <h1 className="page-title">{recipe.title}</h1>
            {recipe.description && <p className="lede">{recipe.description}</p>}

            <dl className="meta">
                <div><dt>Prep</dt><dd>{recipe.prep_minutes} min</dd></div>
                <div><dt>Cook</dt><dd>{recipe.cook_minutes} min</dd></div>
                <div><dt>Total</dt><dd>{recipe.total_minutes} min</dd></div>
                <div><dt>Serves</dt><dd>{recipe.servings}</dd></div>
            </dl>

            <div className="recipe-columns">
                <section>
                    <h2>Ingredients</h2>
                    <ul className="ingredients">
                        {recipe.ingredients.map((line) => (
                            <li key={line.id}>{line.display}</li>
                        ))}
                    </ul>
                </section>
                <section>
                    <h2>Steps</h2>
                    <ol className="steps">
                        {recipe.steps.map((step) => (
                            <li key={step.id}>
                                <p>{step.text}</p>
                                {step.timer_seconds > 0 && (
                                    <span className="timer">⏱ {Math.round(step.timer_seconds / 60)} min</span>
                                )}
                            </li>
                        ))}
                    </ol>
                </section>
            </div>
        </article>
    );
}