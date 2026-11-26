import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import { streamReview } from "../api";

export default function ReviewView() {
  const [topic, setTopic] = useState("");
  const [steps, setSteps] = useState([]);
  const [result, setResult] = useState(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState(null);
  const esRef = useRef(null);

  useEffect(() => {
    return () => {
      esRef.current?.close();
    };
  }, []);

  function handleSubmit(e) {
    e.preventDefault();
    if (!topic.trim() || running) return;
    setSteps([]);
    setResult(null);
    setError(null);
    setRunning(true);
    esRef.current = streamReview(topic, 10, {
      onProgress: (data) => setSteps((prev) => [...prev, data]),
      onComplete: (data) => {
        setResult(data);
        setRunning(false);
      },
      onError: () => {
        setError("Stream failed. Is the backend running?");
        setRunning(false);
      },
    });
  }

  return (
    <section className="review-view">
      <form onSubmit={handleSubmit} className="search-form">
        <input
          type="text"
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
          placeholder="Review topic, e.g. graph neural networks"
          className="search-input"
          aria-label="Review topic"
        />
        <button
          type="submit"
          disabled={running}
          className="search-button"
        >
          {running ? "Researching…" : "Generate review"}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      {steps.length > 0 && (
        <ol className="progress">
          {steps.map((s, i) => (
            <li
              key={i}
              className={s.node === "refine" ? "step refine" : "step"}
            >
              <span className="label">{s.label}</span>
              <span className="detail">
                {s.papers > 0 ? `${s.papers} papers` : ""}
                {s.iteration > 0 ? ` · pass ${s.iteration}` : ""}
              </span>
            </li>
          ))}
        </ol>
      )}

      {result && (
        <section className="result">
          <p className="summary">
            {result.papers_used} papers · {result.iterations} refinement pass
            {result.iterations === 1 ? "" : "es"}
          </p>
          <article className="markdown">
            <ReactMarkdown>{result.review_markdown}</ReactMarkdown>
          </article>
          {result.gaps_identified && result.gaps_identified.length > 0 && (
            <div className="gaps">
              <h3>Remaining gaps</h3>
              <ul>
                {result.gaps_identified.map((g, i) => (
                  <li key={i}>{g}</li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}
    </section>
  );
}
