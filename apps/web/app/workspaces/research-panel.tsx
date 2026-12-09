"use client";
import { useEffect, useState } from "react";

type Evidence = {
  id: string;
  kind: string;
  source: string;
  content: string;
  location: string;
  quality: string;
  retrieved_at: string;
};
type Report = {
  id: string;
  objective: string;
  summary: string;
  questions: string[];
  claims: { status: string; finding: string; citations: string[] }[];
  evidence: Evidence[];
  limitations: string[];
  monthly_gross_cents: Record<string, number>;
  recommendations: string[];
};
type Entry = { id: string; objective: string };

export default function ResearchPanel({
  space,
  token,
}: {
  space: string;
  token: string;
}) {
  const base = `/api/v1/workspaces/${space}/research`;
  const [objective, setObjective] = useState(
    "Verify monthly gross sales against workspace documents",
  );
  const [entries, setEntries] = useState<Entry[]>([]);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const abort = new AbortController();
    fetch(base, {
      headers: { Authorization: `Bearer ${token}` },
      signal: abort.signal,
    })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then(setEntries)
      .catch(() => {
        if (!abort.signal.aborted)
          setError("Saved reports could not be loaded.");
      });
    return () => abort.abort();
  }, [base, token]);
  async function run(id?: string, format?: string) {
    setBusy(true);
    setError("");
    try {
      const r = await fetch(
        base + (id ? `/${id}` : "") + (format ? `/export/${format}` : ""),
        {
          method: id ? "GET" : "POST",
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json",
          },
          body: id ? undefined : JSON.stringify({ objective }),
        },
      );
      if (!r.ok) throw Error(`Research request failed (HTTP ${r.status}).`);
      if (format) {
        const url = URL.createObjectURL(await r.blob());
        const a = document.createElement("a");
        a.href = url;
        a.download = `research-${id}.${format}`;
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        return;
      }
      const data: Report = await r.json();
      setReport(data);
      if (!id)
        setEntries((old) =>
          [data, ...old.filter((x) => x.id !== data.id)].slice(0, 30),
        );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <section>
      <h2>Research reports</h2>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void run();
        }}
      >
        <label>
          Research objective
          <input
            minLength={3}
            maxLength={300}
            required
            value={objective}
            onChange={(e) => setObjective(e.target.value)}
          />
        </label>
        <button type="submit" disabled={busy}>
          Investigate workspace
        </button>
      </form>
      {entries.length > 0 && (
        <label>
          Saved reports
          <select
            value={report?.id ?? ""}
            disabled={busy}
            onChange={(e) => void run(e.target.value)}
          >
            <option value="" disabled>
              Choose a report
            </option>
            {entries.map((e) => (
              <option key={e.id} value={e.id}>
                {e.objective} · {e.id.slice(0, 8)}
              </option>
            ))}
          </select>
        </label>
      )}
      {busy && <p role="status">Working…</p>}
      {error && <p role="alert">{error}</p>}
      {report && (
        <article>
          <h3>{report.objective}</h3>
          <p>{report.summary}</p>
          <ul>
            {report.claims.map((c) => (
              <li key={c.finding}>
                <strong>{c.status}</strong> · {c.finding}{" "}
                {c.citations.map((id) => (
                  <a key={id} href={`#evidence-${id}`}>
                    [{report.evidence.findIndex((e) => e.id === id) + 1}]{" "}
                  </a>
                ))}
              </li>
            ))}
          </ul>
          {Object.keys(report.monthly_gross_cents).length > 0 && (
            <table>
              <caption>Recorded monthly gross sales</caption>
              <thead>
                <tr>
                  <th>Month</th>
                  <th>Gross sales</th>
                  <th>Relative size</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(report.monthly_gross_cents)
                  .sort(([a], [b]) => a.localeCompare(b))
                  .map(([month, cents]) => (
                    <tr key={month}>
                      <th scope="row">{month}</th>
                      <td>
                        {(cents / 100).toLocaleString("en-US", {
                          style: "currency",
                          currency: "USD",
                        })}
                      </td>
                      <td>
                        <meter
                          aria-label={month}
                          value={cents}
                          min={0}
                          max={Math.max(
                            1,
                            ...Object.values(report.monthly_gross_cents),
                          )}
                        />
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          )}
          <h4>Source records</h4>
          {report.evidence.map((e, i) => (
            <details id={`evidence-${e.id}`} key={e.id}>
              <summary>
                [{i + 1}] {e.kind} · {e.location}
              </summary>
              <p>{e.content}</p>
              <code>{e.source}</code>
              <p>
                {e.quality} Retrieved{" "}
                {new Date(e.retrieved_at).toLocaleString()}.
              </p>
            </details>
          ))}
          {report.recommendations.map((r) => (
            <p key={r}>{r}</p>
          ))}
          <p>{report.limitations.join(" ")}</p>
          <p>Research queries · {report.questions.join(" · ")}</p>
          {["md", "pdf", "csv", "json"].map((f) => (
            <button
              key={f}
              type="button"
              disabled={busy}
              onClick={() => void run(report.id, f)}
            >
              Download {f.toUpperCase()}
            </button>
          ))}
        </article>
      )}
    </section>
  );
}
