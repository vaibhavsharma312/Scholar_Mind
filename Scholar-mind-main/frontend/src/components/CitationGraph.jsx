import { useEffect, useRef, useState } from "react";
import * as d3 from "d3";
import { fetchCitationGraph, searchPapers } from "../api";

function radius(d) {
  return d.seed ? 18 : 8 + Math.min(10, Math.sqrt(d.citations || 0) / 4);
}

function truncate(s, n = 32) {
  return s && s.length > n ? s.slice(0, n) + "…" : s || "";
}

export default function CitationGraph() {
  const [query, setQuery] = useState("");
  const [graph, setGraph] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const svgRef = useRef(null);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!query.trim() || loading) return;
    setLoading(true);
    setError(null);
    setGraph(null);
    try {
      const papers = await searchPapers(query, 1);
      if (!papers || papers.length === 0) {
        throw new Error("No paper matched that query.");
      }
      const g = await fetchCitationGraph(papers[0].scholar_id, 8);
      setGraph(g);
    } catch (err) {
      setError(err.message || String(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!graph || !svgRef.current) return;

    const nodes = graph.nodes.map((d) => ({ ...d }));
    const links = graph.links.map((d) => ({ ...d }));

    const svg = d3.select(svgRef.current);
    svg.selectAll("*").remove();

    const simulation = d3
      .forceSimulation(nodes)
      .force(
        "link",
        d3
          .forceLink(links)
          .id((d) => d.id)
          .distance(110)
      )
      .force("charge", d3.forceManyBody().strength(-320))
      .force("center", d3.forceCenter(360, 240))
      .force(
        "collide",
        d3.forceCollide().radius((d) => radius(d) + 6)
      );

    const linkGroup = svg
      .append("g")
      .attr("stroke", "#cbd5e1")
      .attr("stroke-width", 1.5);
    const line = linkGroup
      .selectAll("line")
      .data(links)
      .join("line");

    const nodeGroup = svg.append("g");
    const circle = nodeGroup
      .selectAll("circle")
      .data(nodes)
      .join("circle")
      .attr("r", (d) => radius(d))
      .attr("fill", (d) => (d.seed ? "#0b63ce" : "#94a3b8"))
      .attr("stroke", "white")
      .attr("stroke-width", 1.5)
      .call(
        d3
          .drag()
          .on("start", (event, d) => {
            if (!event.active) simulation.alphaTarget(0.3).restart();
            d.fx = d.x;
            d.fy = d.y;
          })
          .on("drag", (event, d) => {
            d.fx = event.x;
            d.fy = event.y;
          })
          .on("end", (event, d) => {
            if (!event.active) simulation.alphaTarget(0);
            d.fx = null;
            d.fy = null;
          })
      );

    circle
      .append("title")
      .text((d) => `${d.title}\n${d.citations} citations`);

    const labelGroup = svg.append("g");
    const label = labelGroup
      .selectAll("text")
      .data(nodes)
      .join("text")
      .text((d) => truncate(d.title, 32))
      .attr("font-size", 10)
      .attr("text-anchor", "middle");

    simulation.on("tick", () => {
      line
        .attr("x1", (d) => d.source.x)
        .attr("y1", (d) => d.source.y)
        .attr("x2", (d) => d.target.x)
        .attr("y2", (d) => d.target.y);
      circle.attr("cx", (d) => d.x).attr("cy", (d) => d.y);
      label.attr("x", (d) => d.x).attr("y", (d) => d.y + radius(d) + 12);
    });

    return () => simulation.stop();
  }, [graph]);

  return (
    <section className="citation-graph">
      <form onSubmit={handleSubmit} className="search-form">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Find a paper to explore its citations"
          className="search-input"
          aria-label="Citation graph seed query"
        />
        <button type="submit" disabled={loading} className="search-button">
          {loading ? "Loading…" : "Explore"}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      {graph && (
        <p className="summary">
          {graph.nodes.length - 1} papers cite this one · drag nodes to explore
        </p>
      )}

      <svg
        ref={svgRef}
        width={720}
        height={480}
        className="graph-svg"
      />
    </section>
  );
}
