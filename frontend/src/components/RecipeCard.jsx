import { Link } from "react-router";

import SaveButton from "./SaveButton.jsx";
import Stars from "./Stars.jsx";

export default function RecipeCard({ recipe }) {
    return (
        <div className="recipe-card">
            <Link to={`/recipes/${recipe.slug}`} className="card-link">
                <div className="card-photo">
                    {recipe.hero_thumbnail ? (
                        <img src={recipe.hero_thumbnail} alt="" loading="lazy" />
                    ) : (
                        <span aria-hidden="true">{recipe.title.charAt(0)}</span>
                    )}
                </div>
                <div className="card-body">
                    {recipe.reason && <p className="card-reason">{recipe.reason}</p>}
                    <p className="eyebrow">
                        {recipe.course}
                        {recipe.cuisine && ` · ${recipe.cuisine}`}
                    </p>
                    <h2 className="card-title">{recipe.title}</h2>
                    <p className="muted">
                        {recipe.total_minutes} min · Serves {recipe.servings}
                    </p>
                    <Stars value={recipe.avg_rating} count={recipe.review_count} />
                    {recipe.pantry && (
                        <p className="pantry-note">
                            Uses {recipe.pantry.have} of {recipe.pantry.total}
                            {recipe.pantry.missing.length > 0
                                ? ` · Need: ${recipe.pantry.missing.join(", ")}`
                                : " · You have everything!"}
                        </p>
                    )}
                    <ul className="tags">
                        {recipe.tags.map((tag) => (
                            <li key={tag}>{tag}</li>
                        ))}
                    </ul>
                </div>
            </Link>
            <SaveButton key={String(recipe.is_saved)} slug={recipe.slug} initialSaved={recipe.is_saved} compact />
        </div>
    );
}