export default function Stars({ value, count }) {
    if (!value) return <span className="stars muted">No ratings yet</span>;
    const filled = Math.round(value);
    return (
        <span className="stars" aria-label={`${value} out of 5 stars`}>
            <span aria-hidden="true">
                {"★".repeat(filled)}
                {"☆".repeat(5 - filled)}
            </span>{" "}
            {value.toFixed(1)}
            {count !== undefined && ` (${count})`}
        </span>
    );
}