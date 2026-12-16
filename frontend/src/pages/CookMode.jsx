import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";

import { fetchRecipe } from "../api.js";
import { scaleLine } from "../cooking/scale.js";
import { formatDuration } from "../cooking/timers.js";
import { useTimers } from "../cooking/useTimers.js";
import { useWakeLock } from "../cooking/useWakeLock.js";

export default function CookMode() {
    const { slug } = useParams();
    const [searchParams] = useSearchParams();
    const navigate = useNavigate();
    const [recipe, setRecipe] = useState(null);
    const [error, setError] = useState(null);
    const [index, setIndex] = useState(0);
    const [showIngredients, setShowIngredients] = useState(false);
    const timers = useTimers();
    const screenAwake = useWakeLock();

    useEffect(() => {
        let ignore = false;
        fetchRecipe(slug)
            .then((json) => !ignore && setRecipe(json))
            .catch((err) => !ignore && setError(err.message));
        return () => {
            ignore = true;
        };
    }, [slug]);

    const stepCount = recipe?.steps.length ?? 0;

    // Keyboard: ← → move between steps, Esc leaves cook mode
    useEffect(() => {
        function onKey(e) {
            if (e.key === "ArrowRight") setIndex((i) => Math.min(i + 1, stepCount - 1));
            else if (e.key === "ArrowLeft") setIndex((i) => Math.max(i - 1, 0));
            else if (e.key === "Escape") navigate(`/recipes/${slug}`);
        }
        window.addEventListener("keydown", onKey);
        return () => window.removeEventListener("keydown", onKey);
    }, [stepCount, navigate, slug]);

    if (error) return <p className="status">Couldn't load recipe: {error}</p>;
    if (!recipe) return <p className="status">Loading…</p>;
    if (stepCount === 0) {
        return (
            <div className="status">
                <p>This recipe has no steps yet.</p>
                <Link to={`/recipes/${slug}`}>← Back to the recipe</Link>
            </div>
        );
    }

    const baseServings = recipe.servings || 1;
    const servings = Number(searchParams.get("servings")) || baseServings;
    const factor = servings / baseServings;

    const step = recipe.steps[index];
    const timerKey = String(step.id);
    const timer = timers.get(timerKey);
    const isLast = index === stepCount - 1;
    const otherTimers = timers.list.filter(([key]) => key !== timerKey);

    return (
        <div className="cook-mode">
            <header className="cook-top">
                <Link to={`/recipes/${slug}`} className="cook-exit">✕ Exit</Link>
                <span className="cook-title">{recipe.title}</span>
                <span className="muted cook-awake">{screenAwake ? "☀ Screen stays on" : ""}</span>
            </header>

            <div className="cook-progress" aria-hidden="true">
                <div style={{ width: `${((index + 1) / stepCount) * 100}%` }} />
            </div>

            <main className="cook-step">
                <p className="cook-step-count">Step {index + 1} of {stepCount}</p>
                <p className="cook-step-text">{step.text}</p>

                {step.timer_seconds > 0 && (
                    <div className={`cook-timer${timer?.done ? " done" : ""}`}>
                        <span className="cook-timer-clock">
                            {formatDuration(timer ? timers.remaining(timerKey) : step.timer_seconds * 1000)}
                        </span>
                        {!timer && (
                            <button type="button" className="cook-button" onClick={() => timers.start(timerKey, step.timer_seconds * 1000, `Step ${index + 1}`)}>
                                Start timer
                            </button>
                        )}
                        {timer?.running && (
                            <button type="button" className="cook-button secondary" onClick={() => timers.pause(timerKey)}>Pause</button>
                        )}
                        {timer && !timer.running && !timer.done && (
                            <button type="button" className="cook-button" onClick={() => timers.resume(timerKey)}>Resume</button>
                        )}
                        {timer && (
                            <button type="button" className="link-button" onClick={() => timers.reset(timerKey)}>Reset</button>
                        )}
                        {timer?.done && <p className="cook-alert" role="alert">Time's up!</p>}
                    </div>
                )}
            </main>

            {otherTimers.length > 0 && (
                <div className="cook-running" aria-label="Other timers">
                    {otherTimers.map(([key, t]) => (
                        <button
                            key={key}
                            type="button"
                            className={`timer-chip${t.done ? " done" : ""}`}
                            onClick={() => setIndex(recipe.steps.findIndex((s) => String(s.id) === key))}
                        >
                            {t.label} · {t.done ? "done!" : formatDuration(timers.remaining(key))}
                        </button>
                    ))}
                </div>
            )}

            <nav className="cook-nav">
                <button type="button" className="cook-button secondary" disabled={index === 0} onClick={() => setIndex(index - 1)}>
                    ← Back
                </button>
                <button type="button" className="cook-button secondary" aria-expanded={showIngredients} onClick={() => setShowIngredients((s) => !s)}>
                    Ingredients
                </button>
                {isLast ? (
                    <Link to={`/recipes/${slug}`} className="cook-button">Finish ✓</Link>
                ) : (
                    <button type="button" className="cook-button" onClick={() => setIndex(index + 1)}>Next →</button>
                )}
            </nav>

            {showIngredients && (
                <aside className="cook-ingredients">
                    <div className="cook-ingredients-top">
                        <h2>Ingredients{factor !== 1 && ` (serves ${servings})`}</h2>
                        <button type="button" className="link-button" onClick={() => setShowIngredients(false)}>Close</button>
                    </div>
                    <ul className="ingredients">
                        {recipe.ingredients.map((line) => (
                            <li key={line.id}>{scaleLine(line, factor)}</li>
                        ))}
                    </ul>
                </aside>
            )}
        </div>
    );
}