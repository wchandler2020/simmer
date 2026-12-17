import { useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate, useParams } from "react-router";

import * as api from "../api.js";
import { useAuth } from "../auth/useAuth.js";
import {
    COURSES,
    MAX_PHOTO_MB,
    PHOTO_TYPES,
    UNITS,
    blankIngredient,
    blankStep,
    emptyForm,
    fromRecipe,
    listErrors,
    toPayload,
} from "../recipeForm.js";

function RowActions({ index, count, onMove, onRemove }) {
    return (
        <div className="row-actions">
            <button type="button" className="icon-button" onClick={() => onMove(-1)} disabled={index === 0} aria-label="Move up">↑</button>
            <button type="button" className="icon-button" onClick={() => onMove(1)} disabled={index === count - 1} aria-label="Move down">↓</button>
            <button type="button" className="icon-button" onClick={onRemove} disabled={count === 1} aria-label="Remove">✕</button>
        </div>
    );
}

export default function RecipeFormPage() {
    const { slug } = useParams(); // undefined on /recipes/new
    const isEdit = Boolean(slug);
    const { user, loading: authLoading } = useAuth();
    const navigate = useNavigate();
    const location = useLocation();

    const [form, setForm] = useState(emptyForm);
    const [recipe, setRecipe] = useState(null); // the saved version, in edit mode
    const [loadError, setLoadError] = useState(null);
    const [errors, setErrors] = useState(() =>
        location.state?.photoError ? { hero_image: [location.state.photoError] } : {},
    );
    const [saving, setSaving] = useState(false);
    const [photoFile, setPhotoFile] = useState(null);
    const [preview, setPreview] = useState(null);
    const [removePhoto, setRemovePhoto] = useState(false);
    const [importUrl, setImportUrl] = useState("");
    const [importing, setImporting] = useState(false);
    const [importError, setImportError] = useState(null);
    const [imported, setImported] = useState(null); // { imageUrl } after a successful import
    const [referenceBroken, setReferenceBroken] = useState(false);

    // Edit mode: load the recipe and fill the form with it
    useEffect(() => {
        if (!slug) return;
        let ignore = false;
        api
            .fetchRecipe(slug)
            .then((data) => {
                if (ignore) return;
                setRecipe(data);
                setForm(fromRecipe(data));
            })
            .catch((err) => !ignore && setLoadError(err.status === 404 ? "We couldn't find that recipe." : err.message));
        return () => {
            ignore = true;
        };
    }, [slug]);

    // Free the old preview image from memory when it's replaced, and when leaving the page
    useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview]);

    if (authLoading) return <p className="status">Loading…</p>;
    if (!user) return <Navigate to="/login" replace />;
    if (loadError) return <p className="status">{loadError}</p>;
    if (isEdit && !recipe) return <p className="status">Loading recipe…</p>;
    if (isEdit && recipe.author !== user.username) {
        return (
            <div className="status">
                <p>You can only edit your own recipes.</p>
                <Link to={`/recipes/${slug}`}>← Back to the recipe</Link>
            </div>
        );
    }

    const fieldError = (name) => errors[name]?.[0];
    const setField = (e) => setForm({ ...form, [e.target.name]: e.target.value });

    function updateRow(list, key, field, value) {
        setForm((f) => ({ ...f, [list]: f[list].map((row) => (row.key === key ? { ...row, [field]: value } : row)) }));
    }
    function addRow(list, makeBlank) {
        setForm((f) => ({ ...f, [list]: [...f[list], makeBlank()] }));
    }
    function removeRow(list, key) {
        setForm((f) => ({ ...f, [list]: f[list].filter((row) => row.key !== key) }));
    }
    function moveRow(list, index, direction) {
        setForm((f) => {
            const rows = [...f[list]];
            const target = index + direction;
            if (target < 0 || target >= rows.length) return f;
            [rows[index], rows[target]] = [rows[target], rows[index]]; // swap
            return { ...f, [list]: rows };
        });
    }

    function choosePhoto(e) {
        const file = e.target.files[0];
        if (!file) return;
        // Check quickly in the browser; the server still validates either way
        let problem = null;
        if (!PHOTO_TYPES.includes(file.type)) problem = "Please choose a JPEG, PNG, or WebP photo.";
        else if (file.size > MAX_PHOTO_MB * 1024 * 1024) problem = `Photos must be ${MAX_PHOTO_MB} MB or smaller.`;
        if (problem) {
            setErrors((prev) => ({ ...prev, hero_image: [problem] }));
            e.target.value = "";
            return;
        }
        setErrors((prev) => {
            const next = { ...prev };
            delete next.hero_image;
            return next;
        });
        setPhotoFile(file);
        setPreview(URL.createObjectURL(file));
        setRemovePhoto(false);
    }

    async function handleImport(e) {
        e.preventDefault();
        if (form.title && !window.confirm("Replace what you've entered with the imported recipe?")) return;
        setImporting(true);
        setImportError(null);
        try {
            const draft = await api.importRecipe(importUrl.trim());
            setForm(fromRecipe(draft)); // the same converter Edit mode uses
            setImported({ imageUrl: draft.image_url });
            setReferenceBroken(false);
        } catch (err) {
            setImportError(err.data?.detail ?? "Couldn't import that link.");
        } finally {
            setImporting(false);
        }
    }

    async function handleSubmit(e) {
        e.preventDefault();
        setSaving(true);
        setErrors({});

        let saved;
        try {
            const payload = toPayload(form);
            saved = isEdit ? await api.updateRecipe(slug, payload) : await api.createRecipe(payload);
        } catch (err) {
            setErrors(err.status === 400 && err.data ? err.data : { form: ["Couldn't save the recipe. Try again."] });
            setSaving(false);
            return;
        }

        try {
            if (photoFile) await api.uploadRecipePhoto(saved.slug, photoFile);
            else if (removePhoto) await api.removeRecipePhoto(saved.slug);
        } catch (err) {
            // The recipe IS saved; only the photo failed. Stay in edit mode so a retry can't create a duplicate.
            const message = err.data?.hero_image?.[0] ?? "The recipe saved, but the photo didn't upload.";
            if (isEdit) {
                setErrors({ hero_image: [message] });
                setSaving(false);
            } else {
                navigate(`/recipes/${saved.slug}/edit`, { replace: true, state: { photoError: message } });
            }
            return;
        }

        navigate(`/recipes/${saved.slug}`);
    }

    async function handleDelete() {
        if (!window.confirm(`Delete "${recipe.title}"? This can't be undone.`)) return;
        await api.deleteRecipe(slug);
        navigate("/", { replace: true });
    }

    const currentPhoto = preview || (!removePhoto && recipe?.hero_image) || null;

    return (
        <>
            <h1 className="page-title">{isEdit ? `Edit ${recipe.title}` : "New recipe"}</h1>

            {!isEdit && (
                <form className="import-box" onSubmit={handleImport}>
                    <label htmlFor="import-url">
                        Import from a link
                        <span className="hint">Paste a recipe page from another site. You'll review everything before saving.</span>
                    </label>
                    <div className="import-row">
                        <input
                            id="import-url"
                            type="url"
                            value={importUrl}
                            onChange={(e) => setImportUrl(e.target.value)}
                            placeholder="https://…"
                            required
                        />
                        <button type="submit" disabled={importing}>
                            {importing ? "Importing…" : "Import"}
                        </button>
                    </div>
                    {importError && <p className="form-error">{importError}</p>}
                    {imported && <p className="import-success">✓ Imported. Check each section below, then save.</p>}
                </form>
            )}

            <form className="recipe-form" onSubmit={handleSubmit}>
                {fieldError("form") && <p className="form-error">{fieldError("form")}</p>}

                <fieldset>
                    <legend>Basics</legend>
                    <label>
                        Title
                        <input name="title" value={form.title} onChange={setField} maxLength={200} required />
                        {fieldError("title") && <span className="field-error">{fieldError("title")}</span>}
                    </label>
                    <label>
                        Description
                        <textarea name="description" value={form.description} onChange={setField} />
                    </label>
                    <div className="field-row">
                        <label>
                            Course
                            <select name="course" value={form.course} onChange={setField}>
                                {COURSES.map(([value, label]) => (
                                    <option key={value} value={value}>{label}</option>
                                ))}
                            </select>
                        </label>
                        <label>
                            Cuisine
                            <input name="cuisine" value={form.cuisine} onChange={setField} placeholder="e.g. Italian" />
                        </label>
                    </div>
                    <div className="field-row">
                        <label>
                            Prep (min)
                            <input name="prep_minutes" type="number" min="0" value={form.prep_minutes} onChange={setField} />
                        </label>
                        <label>
                            Cook (min)
                            <input name="cook_minutes" type="number" min="0" value={form.cook_minutes} onChange={setField} />
                        </label>
                        <label>
                            Servings
                            <input name="servings" type="number" min="1" value={form.servings} onChange={setField} required />
                        </label>
                    </div>
                    <label>
                        Tags
                        <input name="tags" value={form.tags} onChange={setField} placeholder="Weeknight, Vegetarian" />
                        <span className="hint">Separate tags with commas.</span>
                    </label>
                </fieldset>

                <fieldset>
                    <legend>Photo</legend>
                    {imported?.imageUrl && !photoFile && !referenceBroken && (
                        <figure className="reference-photo">
                            <img src={imported.imageUrl} alt="" onError={() => setReferenceBroken(true)} />
                            <figcaption>
                                Photo from the original page, shown for reference only. It won't be saved. Add your own once you've made it!
                            </figcaption>
                        </figure>
                    )}
                    {currentPhoto && <img className="photo-preview" src={currentPhoto} alt="" />}
                    <label>
                        {currentPhoto ? "Replace photo" : "Add a photo"}
                        <input type="file" accept={PHOTO_TYPES.join(",")} onChange={choosePhoto} />
                        <span className="hint">JPEG, PNG, or WebP, up to {MAX_PHOTO_MB} MB.</span>
                        {fieldError("hero_image") && <span className="field-error">{fieldError("hero_image")}</span>}
                    </label>
                    {isEdit && recipe.hero_image && !photoFile && (
                        <label className="checkbox">
                            <input type="checkbox" checked={removePhoto} onChange={(e) => setRemovePhoto(e.target.checked)} />
                            Remove the current photo
                        </label>
                    )}
                </fieldset>

                <fieldset>
                    <legend>Ingredients</legend>
                    {listErrors(errors.ingredients).map((msg) => (
                        <p key={msg} className="field-error">{msg}</p>
                    ))}
                    {form.ingredients.map((row, i) => (
                        <div className="ingredient-row" key={row.key}>
                            <input
                                aria-label={`Quantity ${i + 1}`}
                                type="number"
                                min="0"
                                step="any"
                                placeholder="Qty"
                                value={row.quantity}
                                onChange={(e) => updateRow("ingredients", row.key, "quantity", e.target.value)}
                            />
                            <select
                                aria-label={`Unit ${i + 1}`}
                                value={row.unit}
                                onChange={(e) => updateRow("ingredients", row.key, "unit", e.target.value)}
                            >
                                {UNITS.map((u) => (
                                    <option key={u} value={u}>{u || "(none)"}</option>
                                ))}
                            </select>
                            <input
                                className="ingredient-name"
                                aria-label={`Ingredient ${i + 1}`}
                                placeholder="Ingredient"
                                value={row.ingredient}
                                onChange={(e) => updateRow("ingredients", row.key, "ingredient", e.target.value)}
                            />
                            <input
                                className="ingredient-note"
                                aria-label={`Note ${i + 1}`}
                                placeholder="Note (optional)"
                                value={row.note}
                                onChange={(e) => updateRow("ingredients", row.key, "note", e.target.value)}
                            />
                            <RowActions
                                index={i}
                                count={form.ingredients.length}
                                onMove={(dir) => moveRow("ingredients", i, dir)}
                                onRemove={() => removeRow("ingredients", row.key)}
                            />
                        </div>
                    ))}
                    <button type="button" className="add-row" onClick={() => addRow("ingredients", blankIngredient)}>
                        + Add ingredient
                    </button>
                </fieldset>

                <fieldset>
                    <legend>Steps</legend>
                    {listErrors(errors.steps).map((msg) => (
                        <p key={msg} className="field-error">{msg}</p>
                    ))}
                    {form.steps.map((row, i) => (
                        <div className="step-row" key={row.key}>
                            <span className="step-number">{i + 1}</span>
                            <textarea
                                aria-label={`Step ${i + 1}`}
                                placeholder="Describe this step"
                                value={row.text}
                                onChange={(e) => updateRow("steps", row.key, "text", e.target.value)}
                            />
                            <input
                                aria-label={`Timer for step ${i + 1}, in minutes`}
                                type="number"
                                min="0"
                                step="any"
                                placeholder="Timer (min)"
                                value={row.timer_minutes}
                                onChange={(e) => updateRow("steps", row.key, "timer_minutes", e.target.value)}
                            />
                            <RowActions
                                index={i}
                                count={form.steps.length}
                                onMove={(dir) => moveRow("steps", i, dir)}
                                onRemove={() => removeRow("steps", row.key)}
                            />
                        </div>
                    ))}
                    <button type="button" className="add-row" onClick={() => addRow("steps", blankStep)}>
                        + Add step
                    </button>
                </fieldset>

                <div className="form-actions">
                    <button type="submit" disabled={saving}>
                        {saving ? "Saving…" : isEdit ? "Save changes" : "Create recipe"}
                    </button>
                    <Link to={isEdit ? `/recipes/${slug}` : "/"}>Cancel</Link>
                    {isEdit && (
                        <button type="button" className="danger-button" onClick={handleDelete}>
                            Delete recipe
                        </button>
                    )}
                </div>
            </form>
        </>
    );
}