import { useState } from "react";
import { searchPapers } from "../api";

export default function SearchView() {
  const [query, setQuery] = useState("");
  const [papers, setPapers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const results = await searchPapers(query, 5);
      setPapers(results);
    } catch (err) {
      setError(err.message || String(err));
      setPapers([]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="search-view">
      <form onSubmit={handleSubmit} className="search-form">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search stored papers, e.g. graph neural networks"
          className="search-input"
          aria-label="Search query"
        />
        <button type="submit" disabled={loading} className="search-button">
          {loading ? "Searching…" : "Search"}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      {!loading && papers.length === 0 && !error && (
        <p className="hint">Search over papers already stored locally.</p>
      )}

      {papers.length > 0 && (
        <ul className="paper-list">
          {papers.map((p) => (
            <li key={p.scholar_id} className="paper">
              <a
                href={p.url}
                target="_blank"
                rel="noreferrer"
                className="paper-title"
              >
                {p.title}
              </a>
              <div className="paper-meta">
                {p.authors?.slice(0, 3).join(", ")}
                {p.authors && p.authors.length > 3 ? ", …" : ""}
                {p.year ? ` · ${p.year}` : ""}
                {typeof p.citation_count === "number"
                  ? ` · ${p.citation_count} citations`
                  : ""}
                {typeof p.similarity_score === "number"
                  ? ` · score ${p.similarity_score.toFixed(2)}`
                  : ""}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
