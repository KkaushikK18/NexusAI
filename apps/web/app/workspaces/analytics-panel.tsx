"use client";
import { useState } from "react";

type Result = {
  metric: string;
  dimension: string;
  rows: { label: string; value: number }[];
  unit: string;
  total: number;
  median: number | null;
  statistics: {
    mean: number | null;
    min: number | null;
    max: number | null;
    outlier_labels: string[];
    time_correlation: number | null;
  };
  latest_change_percent: number | null;
  sql: string;
  as_of: string;
  query_id: string;
};

export default function AnalyticsPanel({
  space,
  token,
}: {
  space: string;
  token: string;
}) {
  const [question, setQuestion] = useState("Daily gross sales");
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const money = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
  });
  const format = (n: number) =>
    result?.unit === "USD cents" ? money.format(n / 100) : n.toLocaleString();
  const maximum = Math.max(1, ...(result?.rows.map((row) => row.value) ?? []));
  return (
    <section>
      <h2>Sales analytics</h2>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          setBusy(true);
          setError("");
          setResult(null);
          try {
            const response = await fetch(
              `/api/v1/workspaces/${space}/analytics`,
              {
                method: "POST",
                headers: {
                  "Content-Type": "application/json",
                  Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify({ question }),
              },
            );
            const data = await response.json();
            if (!response.ok)
              throw new Error(
                typeof data.detail === "string"
                  ? data.detail
                  : "Analysis failed.",
              );
            setResult(data);
          } catch (e) {
            setError(e instanceof Error ? e.message : "Analysis failed.");
          } finally {
            setBusy(false);
          }
        }}
      >
        <label>
          Analysis question
          <input
            required
            maxLength={240}
            list="analytics-questions"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
        </label>
        <datalist id="analytics-questions">
          {[
            "Daily gross sales",
            "Weekly orders",
            "Monthly gross sales",
            "Gross sales by category",
            "Units by product",
          ].map((q) => (
            <option key={q} value={q} />
          ))}
        </datalist>
        <button type="submit" disabled={busy}>
          {busy ? "Running…" : "Run analysis"}
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
      {result && (
        <>
          <h3>
            {result.metric} by {result.dimension}
          </h3>
          {result.rows.length ? (
            <>
              <p>
                Verified total · {format(result.total)} across{" "}
                {result.rows.length} groups
              </p>
              {result.latest_change_percent !== null && (
                <p>
                  Latest period vs. previous observed period ·{" "}
                  {result.latest_change_percent}%
                </p>
              )}
              <table>
                <thead>
                  <tr>
                    <th>{result.dimension}</th>
                    <th>{result.metric}</th>
                    <th>Relative size</th>
                  </tr>
                </thead>
                <tbody>
                  {result.rows.map((row) => (
                    <tr key={row.label}>
                      <th scope="row">{row.label}</th>
                      <td>{format(row.value)}</td>
                      <td>
                        <meter
                          aria-label={row.label}
                          min={0}
                          max={maximum}
                          value={row.value}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          ) : (
            <p>No matching records in this workspace.</p>
          )}
          {result.rows.length > 0 && (
            <details>
              <summary>Distribution and trend</summary>
              <p>
                Minimum {format(result.statistics.min ?? 0)} · Median{" "}
                {format(result.median ?? 0)} · Mean{" "}
                {format(result.statistics.mean ?? 0)} · Maximum{" "}
                {format(result.statistics.max ?? 0)}
              </p>
              {result.rows.length >= 4 && (
                <p>
                  Outliers beyond 1.5 interquartile ranges ·{" "}
                  {result.statistics.outlier_labels.join(", ") || "None"}
                </p>
              )}
              {result.statistics.time_correlation !== null && (
                <p>
                  Pearson correlation between date and observed value ·{" "}
                  {result.statistics.time_correlation}
                </p>
              )}
            </details>
          )}
          <details>
            <summary>Calculation and source</summary>
            <p>
              Checked the sum of all groups against the source total in the same
              database snapshot.
            </p>
            <pre>{result.sql}</pre>
            <small>
              {result.query_id} · {new Date(result.as_of).toLocaleString()}
            </small>
          </details>
        </>
      )}
    </section>
  );
}
