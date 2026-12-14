import { Link } from "react-router";

export default function RecipeCard({ recipe }) {
    return (
        <Link to={`/recipes/${recipe.slug}`} className="recipe-card">
            {/* Placeholder until real photos arrive in Phase 3 */}
            {/* <div className="card-photo" aria-hidden="true">
                {recipe.hero_thumbnail ? (
                    <img className="card-photo" src={recipe.hero_thumbnail} alt="" loading="lazy" />
                ) : (
                    <div className="card-photo" aria-hidden="true">
                        {recipe.title.charAt(0)}
                    </div>
                )}
            </div> */}
            <div className="card-photo">
                {recipe.hero_thumbnail ? (
                    <img src={recipe.hero_thumbnail} alt="" loading="lazy" />
                ) : (
                    <span aria-hidden="true">{recipe.title.charAt(0)}</span>
                )}
            </div>
            <div className="card-body">
                <p className="eyebrow">
                    {recipe.course}
                    {recipe.cuisine && ` · ${recipe.cuisine}`}
                </p>
                <h2 className="card-title">{recipe.title}</h2>
                <p className="muted">
                    {recipe.total_minutes} min · Serves {recipe.servings}
                </p>
                <ul className="tags">
                    {recipe.tags.map((tag) => (
                        <li key={tag}>{tag}</li>
                    ))}
                </ul>
            </div>
        </Link>
    );
}