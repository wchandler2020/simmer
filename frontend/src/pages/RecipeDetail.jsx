import { useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import { fetchRecipe } from "../api.js";
import { useAuth } from "../auth/useAuth.js";
import SaveButton from "../components/SaveButton.jsx";
import Reviews from "../components/Reviews.jsx";
import Stars from "../components/Stars.jsx";
import { scaleLine } from "../cooking/scale.js";
import AddToListButton from "../components/AddToListButton.jsx";
import { MoreLikeThis } from "../components/RecipeShelves.jsx";

export default function RecipeDetail() {
    const { user } = useAuth();
    const { slug } = useParams();
    const [recipe, setRecipe] = useState(null);
    const [error, setError] = useState(null);
    const [reloadKey, setReloadKey] = useState(0);
    const [servings, setServings] = useState(null); // null = the recipe's own serving count

    useEffect(() => {
        let ignore = false;
        fetchRecipe(slug)
            .then((json) => !ignore && setRecipe(json))
            .catch((err) => !ignore && setError(err.status === 404 ? "notfound" : err.message));
        return () => {
            ignore = true;
        };
    }, [slug, user, reloadKey]);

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
    const baseServings = recipe.servings || 1;
    const shownServings = servings ?? baseServings;
    const factor = shownServings / baseServings;


    return (
        <article>
            {/* <div className="detail-top">
                <Link to="/" className="back-link">← All recipes</Link>
                {user && user.username === recipe.author && (
                    <Link to={`/recipes/${recipe.slug}/edit`} className="button-link">Edit recipe</Link>
                )}
            </div> */}
            <div className="detail-top">
                <Link to="/" className="back-link">← All recipes</Link>
                <div className="detail-actions">
                    <Link
                        to={`/recipes/${recipe.slug}/cook${factor !== 1 ? `?servings=${shownServings}` : ""}`}
                        className="button-link"
                    >
                        Start cooking
                    </Link>
                    <AddToListButton key={shownServings} slug={recipe.slug} servings={shownServings} />
                    <SaveButton key={String(recipe.is_saved)} slug={recipe.slug} initialSaved={recipe.is_saved} />
                    {user && user.username === recipe.author && (
                        <Link to={`/recipes/${recipe.slug}/edit`} className="button-link">Edit recipe</Link>
                    )}
                </div>
            </div>
            {recipe.hero_image && (
                <img className="hero-photo" src={recipe.hero_image} alt={recipe.title} />
            )}
            <p className="eyebrow">
                {recipe.course}
                {recipe.cuisine && ` · ${recipe.cuisine}`}
            </p>
            <h1 className="page-title">{recipe.title}</h1>
            <Stars value={recipe.avg_rating} count={recipe.review_count} />
            {recipe.description && <p className="lede">{recipe.description}</p>}
            {recipe.source_url && (
                <p className="source-credit">
                    Adapted from{" "}
                    <a href={recipe.source_url} target="_blank" rel="noopener noreferrer">
                        {new URL(recipe.source_url).hostname.replace(/^www\./, "")}
                    </a>
                </p>
            )}

            <dl className="meta">
                <div><dt>Prep</dt><dd>{recipe.prep_minutes} min</dd></div>
                <div><dt>Cook</dt><dd>{recipe.cook_minutes} min</dd></div>
                <div><dt>Total</dt><dd>{recipe.total_minutes} min</dd></div>
                {/* <div><dt>Serves</dt><dd>{recipe.servings}</dd></div> */}
                <div>
                    <dt>Serves</dt>
                    <dd className="servings-stepper">
                        <button type="button" aria-label="Fewer servings" disabled={shownServings <= 1}
                            onClick={() => setServings(shownServings - 1)}>−</button>
                        <span aria-live="polite">{shownServings}</span>
                        <button type="button" aria-label="More servings" disabled={shownServings >= 99}
                            onClick={() => setServings(shownServings + 1)}>+</button>
                    </dd>
                </div>
            </dl>

            <div className="recipe-columns">
                <section>
                    <h2>Ingredients</h2>
                    {/* <ul className="ingredients">
                        {recipe.ingredients.map((line) => (
                            <li key={line.id}>{line.display}</li>
                        ))}
                    </ul> */}
                    {factor !== 1 && (
                        <p className="scale-note">
                            Scaled from {baseServings} servings. Amounts in the steps aren't adjusted.{" "}
                            <button type="button" className="link-button" onClick={() => setServings(null)}>Reset</button>
                        </p>
                    )}
                    <ul className="ingredients">
                        {recipe.ingredients.map((line) => (
                            <li key={line.id}>{scaleLine(line, factor)}</li>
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
            <MoreLikeThis slug={recipe.slug} />
            <Reviews slug={recipe.slug} recipeAuthor={recipe.author} onChange={() => setReloadKey((k) => k + 1)} />
        </article>
    );
}