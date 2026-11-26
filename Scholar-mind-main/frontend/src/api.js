const BASE = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8000";

export async function searchPapers(query, maxResults = 5) {
  const res = await fetch(`${BASE}/api/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, max_results: maxResults }),
  });
  if (!res.ok) {
    throw new Error(`Search failed: ${res.status} ${res.statusText}`);
  }
  return res.json();
}

export async function fetchCitationGraph(scholarId, maxResults = 8) {
  const res = await fetch(`${BASE}/api/citations`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scholar_id: scholarId, max_results: maxResults }),
  });
  if (!res.ok) {
    throw new Error(`Citations failed: ${res.status} ${res.statusText}`);
  }
  return res.json();
}

export function streamReview(topic, maxPapers, { onProgress, onComplete, onError }) {
  const url =
    `${BASE}/api/review/stream` +
    `?topic=${encodeURIComponent(topic)}` +
    `&max_papers=${maxPapers}`;
  const es = new EventSource(url);
  es.addEventListener("progress", (e) => onProgress(JSON.parse(e.data)));
  es.addEventListener("complete", (e) => {
    onComplete(JSON.parse(e.data));
    es.close();
  });
  es.addEventListener("error", (e) => {
    onError?.(e);
    es.close();
  });
  return es;
}
