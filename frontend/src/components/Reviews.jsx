import { useEffect, useState } from "react";
import { Link } from "react-router";

import * as api from "../api.js";
import { useAuth } from "../auth/useAuth.js";
import StarInput from "./StarInput.jsx";
import Stars from "./Stars.jsx";

export default function Reviews({ slug, recipeAuthor, onChange }) {
    const { user } = useAuth();
    const [data, setData] = useState(null);
    const [rating, setRating] = useState(0);
    const [comment, setComment] = useState("");
    const [error, setError] = useState(null);
    const [saving, setSaving] = useState(false);
    const [reloadKey, setReloadKey] = useState(0);

    useEffect(() => {
        let ignore = false;
        api
            .fetchReviews(slug)
            .then((json) => {
                if (ignore) return;
                setData(json);
                setRating(json.mine?.rating ?? 0); // pre-fill the form with my existing review
                setComment(json.mine?.comment ?? "");
            })
            .catch(() => !ignore && setError("Couldn't load reviews."));
        return () => {
            ignore = true;
        };
    }, [slug, user, reloadKey]);

    const isAuthor = user && user.username === recipeAuthor;
    const mine = data?.mine;

    async function handleSubmit(e) {
        e.preventDefault();
        if (!rating) {
            setError("Pick a star rating first.");
            return;
        }
        setSaving(true);
        setError(null);
        try {
            await api.saveReview(slug, { rating, comment });
            setReloadKey((k) => k + 1); // reload the review list
            onChange(); // tell the recipe page to refresh its average
        } catch (err) {
            setError(err.data?.rating?.[0] ?? err.data?.detail ?? "Couldn't save your review.");
        } finally {
            setSaving(false);
        }
    }

    async function handleDelete() {
        if (!window.confirm("Delete your review?")) return;
        await api.deleteReview(slug);
        setReloadKey((k) => k + 1);
        onChange();
    }

    return (
        <section className="reviews">
            <h2>Reviews</h2>

            {!user && (
                <p className="muted">
                    <Link to="/login">Log in</Link> to rate this recipe.
                </p>
            )}
            {isAuthor && <p className="muted">You can't review your own recipe.</p>}

            {user && !isAuthor && (
                <form className="review-form" onSubmit={handleSubmit}>
                    <p className="review-form-title">{mine ? "Your review" : "Rate this recipe"}</p>
                    <StarInput value={rating} onChange={setRating} />
                    <textarea
                        aria-label="Your review (optional)"
                        placeholder="How did it turn out? (optional)"
                        value={comment}
                        onChange={(e) => setComment(e.target.value)}
                        maxLength={2000}
                    />
                    {error && <p className="field-error">{error}</p>}
                    <div className="form-actions">
                        <button type="submit" disabled={saving}>
                            {saving ? "Saving…" : mine ? "Update review" : "Post review"}
                        </button>
                        {mine && (
                            <button type="button" className="link-button" onClick={handleDelete}>
                                Delete review
                            </button>
                        )}
                    </div>
                </form>
            )}

            {!data ? (
                <p className="muted">{error ?? "Loading reviews…"}</p>
            ) : data.results.length === 0 ? (
                <p className="muted">No reviews yet. Be the first!</p>
            ) : (
                <ul className="review-list">
                    {data.results.map((r) => (
                        <li key={r.id}>
                            <div className="review-head">
                                <strong>
                                    {r.user}
                                    {r.is_mine && " (you)"}
                                </strong>
                                <Stars value={r.rating} />
                            </div>
                            {r.comment && <p>{r.comment}</p>}
                            <time className="muted" dateTime={r.created_at}>
                                {new Date(r.created_at).toLocaleDateString()}
                            </time>
                        </li>
                    ))}
                </ul>
            )}
        </section>
    );
}