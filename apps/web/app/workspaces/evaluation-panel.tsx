"use client";
import { sessionFetch } from "../lib/api";
import { useState } from "react";

type Run = {
  dataset: string;
  commit: string;
  created_at: string;
  case_count: number;
  trials: number;
  configuration: { variant: string; provider: string; split: string };
};
type Metric = {
  suite: string;
  split: string;
  arm: string;
  metric: string;
  value: number;
  samples: number;
  baseline: number | null;
  delta: number | null;
};
type Score = {
  case: string;
  suite: string;
  split: string;
  arm: string;
  elapsed_ms: number;
  trial: number;
  metrics: Record<string, number>;
};
type Report = {
  current: Run | null;
  baseline: Run | null;
  showing_baseline_only: boolean;
  comparable: boolean;
  metrics: Metric[];
  cases: Score[];
};
const display = (value: number | null) =>
  value === null
    ? "—"
    : value.toLocaleString(undefined, { maximumFractionDigits: 4 });

export default function EvaluationPanel({ space }: { space: string }) {
  const [report, setReport] = useState<Report | null>(null);
  const [suite, setSuite] = useState("retrieval");
  const [split, setSplit] = useState("held-out");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const rows =
    report?.metrics.filter(
      (row) => row.suite === suite && row.split === split,
    ) ?? [];
  const suites = [...new Set(report?.metrics.map((row) => row.suite))];
  async function load() {
    setBusy(true);
    setError("");
    try {
      const response = await sessionFetch(
        `/api/v1/workspaces/${space}/evaluation`,
        {
          cache: "no-store",
        },
      );
      if (!response.ok) throw Error("Could not load evaluation results.");
      setReport(await response.json());
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Could not load evaluation results.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="card card-pad stack">
      <div className="row-between">
        <h2>Benchmark results</h2>
        <button
          className="btn btn-primary"
          type="button"
          disabled={busy}
          onClick={() => void load()}
        >
          {busy
            ? "Loading…"
            : report
              ? "Refresh evaluation results"
              : "Load evaluation results"}
        </button>
      </div>
      {error && (
        <p className="alert alert-bad" role="alert">
          {error}
        </p>
      )}
      {report && !report.current && (
        <p>No local evaluation artifacts are available.</p>
      )}
      {report?.current && (
        <>
          <p>
            {report.current.dataset} · {report.current.case_count} cases ·{" "}
            {report.current.configuration.variant} ·{" "}
            {report.current.configuration.provider} provider ·{" "}
            {new Date(report.current.created_at).toLocaleString()}
          </p>
          {report.showing_baseline_only ? (
            <p>
              Showing the checked-in baseline. A local replay adds comparison
              deltas.
            </p>
          ) : report.comparable ? (
            <p>
              Baseline · {report.baseline?.configuration.variant} ·{" "}
              {report.baseline?.commit.slice(0, 12)}
            </p>
          ) : (
            <p>
              Comparison requires a baseline with the same dataset fingerprint.
            </p>
          )}
          <div className="grid grid-2">
            <label className="field">
              Suite
              <select
                className="select"
                value={suite}
                onChange={(e) => setSuite(e.target.value)}
              >
                {suites.map((name) => (
                  <option key={name}>{name}</option>
                ))}
              </select>
            </label>
            <label className="field">
              Data split
              <select
                className="select"
                value={split}
                onChange={(e) => setSplit(e.target.value)}
              >
                <option value="held-out">Held out</option>
                <option value="development">Development</option>
              </select>
            </label>
          </div>
          {rows.length ? (
            <section className="table-wrap" aria-label="Evaluation metrics">
              <table>
                <caption>Evaluation metrics</caption>
                <thead>
                  <tr>
                    <th scope="col">Architecture</th>
                    <th scope="col">Metric</th>
                    <th scope="col">Current</th>
                    <th scope="col">Baseline</th>
                    <th scope="col">Delta</th>
                    <th scope="col">Samples</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={`${row.arm}-${row.metric}`}>
                      <td>{row.arm}</td>
                      <th scope="row">{row.metric.replaceAll("_", " ")}</th>
                      <td>{display(row.value)}</td>
                      <td>{display(row.baseline)}</td>
                      <td>
                        {row.delta && row.delta > 0 ? "+" : ""}
                        {display(row.delta)}
                      </td>
                      <td>{row.samples}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          ) : (
            <p>No results for this suite and split.</p>
          )}
          <details>
            <summary>Case measurements</summary>
            <ul>
              {report.cases
                .filter((item) => item.suite === suite && item.split === split)
                .map((item) => (
                  <li key={`${item.case}-${item.arm}-${item.trial}`}>
                    <strong>
                      {item.case} · {item.arm} · Trial {item.trial}
                    </strong>{" "}
                    · {display(item.elapsed_ms)} ms
                    <ul>
                      {Object.entries(item.metrics).map(([metric, value]) => (
                        <li key={metric}>
                          {metric.replaceAll("_", " ")} · {display(value)}
                        </li>
                      ))}
                    </ul>
                  </li>
                ))}
            </ul>
          </details>
        </>
      )}
    </section>
  );
}
