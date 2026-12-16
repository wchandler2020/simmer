import { useEffect, useState } from "react";
import { Link, Navigate } from "react-router";

import * as api from "../api.js";
import { useAuth } from "../auth/useAuth.js";
import { buildShoppingItems } from "../cooking/shopping.js";

function ItemRow({ item, onToggle }) {
    return (
        <li className={item.checked ? "checked" : ""}>
            <label>
                <input type="checkbox" checked={item.checked} onChange={() => onToggle(item)} />
                <span>
                    <span className="item-text">{item.text}</span>
                    <span className="item-from">{item.recipes.join(", ")}</span>
                </span>
            </label>
        </li>
    );
}

export default function ShoppingList() {
    const { user, loading } = useAuth();
    const [data, setData] = useState(null);
    const [error, setError] = useState(null);

    useEffect(() => {
        if (!user) return;
        let ignore = false;
        api
            .fetchShoppingList()
            .then((json) => !ignore && setData(json))
            .catch((err) => !ignore && setError(err.message));
        return () => {
            ignore = true;
        };
    }, [user]);

    if (loading) return <p className="status">Loading…</p>;
    if (!user) return <Navigate to="/login" replace />;
    if (error) return <p className="status">Couldn't load your list: {error}</p>;
    if (!data) return <p className="status">Loading your list…</p>;

    const items = buildShoppingItems(data);
    const toBuy = items.filter((i) => !i.isStaple).sort((a, b) => a.checked - b.checked); // checked sink to the bottom
    const staples = items.filter((i) => i.isStaple);
    const remaining = toBuy.filter((i) => !i.checked).length;

    function setChecked(ingredientId, checked) {
        setData((d) => ({
            ...d,
            checked: checked ? [...d.checked, ingredientId] : d.checked.filter((id) => id !== ingredientId),
        }));
    }

    async function toggle(item) {
        const checked = !item.checked;
        setChecked(item.ingredientId, checked); // optimistic, like the Save button
        try {
            await api.setItemChecked(item.ingredientId, checked);
        } catch {
            setChecked(item.ingredientId, !checked);
        }
    }

    async function removeRecipe(slug) {
        setData(await api.removeFromShoppingList(slug));
    }

    async function clearAll() {
        if (!window.confirm("Clear the whole shopping list?")) return;
        await api.clearShoppingList();
        setData({ recipes: [], checked: [] });
    }

    return (
        <>
            <h1 className="page-title">Shopping list</h1>
            {data.recipes.length === 0 ? (
                <p className="status">
                    Your list is empty. Open a recipe and tap <strong>🛒 Add to list</strong>. <Link to="/">Browse recipes</Link>
                </p>
            ) : (
                <div className="shopping">
                    <section>
                        <h2>
                            To buy <span className="muted">({remaining} left)</span>
                        </h2>
                        <ul className="shopping-items">
                            {toBuy.map((item) => (
                                <ItemRow key={item.ingredientId} item={item} onToggle={toggle} />
                            ))}
                        </ul>
                        {staples.length > 0 && (
                            <details className="staples">
                                <summary>Pantry staples ({staples.length}): check you have these</summary>
                                <ul className="shopping-items">
                                    {staples.map((item) => (
                                        <ItemRow key={item.ingredientId} item={item} onToggle={toggle} />
                                    ))}
                                </ul>
                            </details>
                        )}
                    </section>

                    <aside>
                        <h2>Recipes</h2>
                        <ul className="shopping-recipes">
                            {data.recipes.map((r) => (
                                <li key={r.slug}>
                                    <Link to={`/recipes/${r.slug}`}>{r.title}</Link>
                                    <span className="muted">· serves {r.servings}</span>
                                    <button type="button" className="link-button" onClick={() => removeRecipe(r.slug)}>
                                        Remove
                                    </button>
                                </li>
                            ))}
                        </ul>
                        <button type="button" className="danger-button" onClick={clearAll}>
                            Clear list
                        </button>
                    </aside>
                </div>
            )}
        </>
    );
}