import { useState } from "react";
import SearchView from "./components/SearchView";
import ReviewView from "./components/ReviewView";
import CitationGraph from "./components/CitationGraph";
import "./App.css";

export default function App() {
  const [tab, setTab] = useState("search");

  return (
    <>
      <header className="site-header">
        <h1>ScholarMind</h1>
        <p className="tagline">
          Search and synthesise the academic literature.
        </p>
      </header>
      <nav className="tabs">
        <button
          type="button"
          className={tab === "search" ? "active" : ""}
          onClick={() => setTab("search")}
        >
          Search
        </button>
        <button
          type="button"
          className={tab === "review" ? "active" : ""}
          onClick={() => setTab("review")}
        >
          Literature review
        </button>
        <button
          type="button"
          className={tab === "graph" ? "active" : ""}
          onClick={() => setTab("graph")}
        >
          Citation graph
        </button>
      </nav>
      <main>
        {tab === "search" && <SearchView />}
        {tab === "review" && <ReviewView />}
        {tab === "graph" && <CitationGraph />}
      </main>
    </>
  );
}
