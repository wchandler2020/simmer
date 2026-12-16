import { useEffect, useState } from "react";
import { useSearchParams } from "react-router";

import { fetchFilterOptions } from "../api.js";

const TIME_OPTIONS = [
    ["", "Any time"],
    ["15", "15 min or less"],
    ["30", "30 min or less"],
    ["45", "45 min or less"],
    ["60", "1 hour or less"],
];

export default function SearchPanel() {
    const [searchParams, setSearchParams] = useSearchParams();
    const [options, setOptions] = useState(null);
    // The two text boxes keep a draft until you press Search, so typing doesn't fire a request per keystroke
    const [q, setQ] = useState(searchParams.get("q") ?? "");
    const [have, setHave] = useState(searchParams.get("have") ?? "");

    useEffect(() => {
        let ignore = false;
        fetchFilterOptions()
            .then((json) => !ignore && setOptions(json))
            .catch(() => !ignore && setOptions({ courses: [], cuisines: [], tags: [] }));
        return () => {
            ignore = true;
        };
    }, []);

    const tags = searchParams.getAll("tag");
    const hasAny = [...searchParams.keys()].some((key) => key !== "page");

    // Write changes into the URL; RecipeList reacts to the new URL by fetching
    function update(changes) {
        const next = new URLSearchParams(searchParams);
        for (const [key, value] of Object.entries(changes)) {
            next.delete(key);
            const values = Array.isArray(value) ? value : [value];
            values.filter((v) => v !== "" && v != null).forEach((v) => next.append(key, v));
        }
        next.delete("page"); // any new search starts at page 1
        setSearchParams(next);
    }

    function toggleTag(slug) {
        update({ tag: tags.includes(slug) ? tags.filter((t) => t !== slug) : [...tags, slug] });
    }

    function handleSubmit(e) {
        e.preventDefault();
        update({ q: q.trim(), have: have.trim() });
    }

    return (
        <form className="search-panel" role="search" onSubmit={handleSubmit}>
            <div className="search-row">
                <label className="grow">
                    Search recipes
                    <input
                        type="search"
                        value={q}
                        onChange={(e) => setQ(e.target.value)}
                        placeholder='Try "garlic chicken" or "cookies -nuts"'
                    />
                </label>
                <label className="grow">
                    What's in your kitchen?
                    <input value={have} onChange={(e) => setHave(e.target.value)} placeholder="eggs, butter, flour" />
                </label>
                <button type="submit">Search</button>
            </div>

            {searchParams.get("have") && (
                <label className="checkbox">
                    <input
                        type="checkbox"
                        checked={searchParams.get("staples") !== "false"}
                        onChange={(e) => update({ staples: e.target.checked ? "" : "false" })}
                    />
                    Assume I have salt, pepper and oil
                </label>
            )}

            <div className="filter-row">
                <select aria-label="Total time" value={searchParams.get("max_time") ?? ""} onChange={(e) => update({ max_time: e.target.value })}>
                    {TIME_OPTIONS.map(([value, label]) => (
                        <option key={value} value={value}>{label}</option>
                    ))}
                </select>
                <select aria-label="Course" value={searchParams.get("course") ?? ""} onChange={(e) => update({ course: e.target.value })}>
                    <option value="">Any course</option>
                    {options?.courses.map((c) => (
                        <option key={c.value} value={c.value}>{c.label}</option>
                    ))}
                </select>
                <select aria-label="Cuisine" value={searchParams.get("cuisine") ?? ""} onChange={(e) => update({ cuisine: e.target.value })}>
                    <option value="">Any cuisine</option>
                    {options?.cuisines.map((c) => (
                        <option key={c} value={c}>{c}</option>
                    ))}
                </select>
                {hasAny && (
                    <button type="button" className="link-button" onClick={() => setSearchParams(new URLSearchParams())}>
                        Clear all
                    </button>
                )}
            </div>

            {options?.tags.length > 0 && (
                <div className="tag-filters" role="group" aria-label="Dietary and occasion tags">
                    {options.tags.map((t) => (
                        <button
                            key={t.slug}
                            type="button"
                            className={`tag-chip${tags.includes(t.slug) ? " active" : ""}`}
                            aria-pressed={tags.includes(t.slug)}
                            onClick={() => toggleTag(t.slug)}
                        >
                            {t.name}
                        </button>
                    ))}
                </div>
            )}
        </form>
    );
}