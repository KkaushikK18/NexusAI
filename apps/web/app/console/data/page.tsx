"use client";

import { useState, type FormEvent } from "react";
import { Icon } from "../../components/icons";
import {
  Alert,
  EmptyState,
  Loading,
  PageHeader,
  SectionHead,
} from "../../components/ui";
import { errorText, request, spacePath } from "../../lib/api";
import { count, dateTime, usdFromCents } from "../../lib/format";
import { useActiveWorkspace } from "../../lib/session";
import type { AnalyticsResult } from "../../lib/types";

const QUESTIONS = [
  "Monthly gross sales",
  "Daily orders",
  "Weekly units sold",
  "Gross sales by category",
  "Units by product",
];

function formatValue(unit: string, value: number | null): string {
  if (value === null) return "—";
  return unit === "USD cents" ? usdFromCents(value) : value.toLocaleString();
}

function percent(value: number | null): string {
  if (value === null) return "—";
  return `${value > 0 ? "+" : ""}${value.toFixed(1)}%`;
}

export default function SalesDataPage() {
  const active = useActiveWorkspace();
  const [question, setQuestion] = useState("Monthly gross sales");
  const [result, setResult] = useState<AnalyticsResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (!active) {
    return (
      <div className="page">
        <PageHeader eyebrow="Console" title="Sales data" />
        <EmptyState icon="data" title="Select a workspace">
          Warehouse questions run against the selected workspace.
        </EmptyState>
      </div>
    );
  }

  if (active.space.role === "viewer") {
    return (
      <div className="page">
        <PageHeader title="Sales data" />
        <EmptyState icon="data" title="Analyst access required">
          Ask a workspace administrator for sales reporting access.
        </EmptyState>
      </div>
    );
  }

  async function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!active) return;
    setBusy(true);
    setError("");
    try {
      setResult(
        await request<AnalyticsResult>(
          spacePath(active.space.id, "/analytics"),
          {
            token: active.token,
            method: "POST",
            body: { question: question.trim() },
          },
        ),
      );
    } catch (cause) {
      setResult(null);
      setError(errorText(cause, "The analysis could not run."));
    } finally {
      setBusy(false);
    }
  }

  const maximum = result
    ? Math.max(1, ...result.rows.map((row) => row.value))
    : 1;
  const formatter = result
    ? (value: number | null) => formatValue(result.unit, value)
    : () => "—";

  return (
    <div className="page">
      <PageHeader
        eyebrow="Knowledge and data"
        title="Sales data"
        description="Ask in plain language; the answer is a defined metric over the warehouse, with the SQL and statistics that produced it."
      />

      <form className="card card-pad stack" onSubmit={run}>
        <div className="field">
          <label htmlFor="analytics-question">Analysis question</label>
          <div className="row" style={{ flexWrap: "nowrap" }}>
            <input
              id="analytics-question"
              className="input"
              list="analytics-questions"
              maxLength={240}
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="Monthly gross sales"
            />
            <datalist id="analytics-questions">
              {QUESTIONS.map((item) => (
                <option key={item} value={item} />
              ))}
            </datalist>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={busy || question.trim().length === 0}
            >
              {busy ? (
                <Icon name="spinner" className="spin" />
              ) : (
                <Icon name="data" />
              )}
              Run
            </button>
          </div>
          <span className="field-hint">
            Grouped values must reconcile with the source total, or the request
            is refused.
          </span>
        </div>
        <div className="suggestions">
          {QUESTIONS.slice(0, 4).map((item) => (
            <button
              key={item}
              type="button"
              className="suggestion"
              onClick={() => setQuestion(item)}
            >
              {item}
            </button>
          ))}
        </div>
      </form>

      {error ? <Alert tone="bad">{error}</Alert> : null}
      {busy ? <Loading label="Querying the warehouse" /> : null}

      {!result && !busy ? (
        <EmptyState icon="data" title="No analysis yet">
          Run a question to see the metric, its distribution, the SQL behind it
          and the data timestamp.
        </EmptyState>
      ) : null}

      {result ? (
        <div className="stack-lg">
          <div className="grid grid-4">
            <div className="stat">
              <p className="stat-label">Total · {result.metric}</p>
              <p className="stat-value">{formatter(result.total)}</p>
              <p className="stat-meta">
                by {result.dimension} · {result.rows.length} groups
              </p>
            </div>
            <div className="stat">
              <p className="stat-label">Latest change</p>
              <p className="stat-value">
                {percent(result.latest_change_percent)}
              </p>
              <p className="stat-meta">against the previous period</p>
            </div>
            <div className="stat">
              <p className="stat-label">Median</p>
              <p className="stat-value">{formatter(result.median)}</p>
              <p className="stat-meta">
                mean {formatter(result.statistics.mean)}
              </p>
            </div>
            <div className="stat">
              <p className="stat-label">Spread</p>
              <p className="stat-value">
                {formatter(result.statistics.population_sd)}
              </p>
              <p className="stat-meta">population standard deviation</p>
            </div>
          </div>

          <section>
            <SectionHead
              title="Distribution"
              hint={`${result.source} · verified against source total`}
              action={<span className="badge badge-ok">verified</span>}
            />
            <div className="card card-pad">
              <div
                className="bars"
                role="img"
                aria-label={`${result.metric} by ${result.dimension}, ${result.rows.length} groups, total ${formatter(result.total)}`}
              >
                {result.rows.map((row) => (
                  <span
                    key={row.label}
                    className="bar"
                    style={{
                      height: `${Math.max(2, (row.value / maximum) * 100)}%`,
                    }}
                    title={`${row.label}: ${formatter(row.value)}`}
                  />
                ))}
              </div>
              <div className="chart-axis">
                <span>{result.rows[0]?.label ?? ""}</span>
                <span>{result.rows[result.rows.length - 1]?.label ?? ""}</span>
              </div>
            </div>
          </section>

          <div className="grid grid-2">
            <section>
              <SectionHead title="Rows" />
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{result.dimension}</th>
                      <th scope="col" className="num">
                        {result.metric}
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.rows.map((row) => (
                      <tr key={row.label}>
                        <th scope="row" className="mono">
                          {row.label}
                        </th>
                        <td className="num">{formatter(row.value)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="stack">
              <div className="panel">
                <dl className="kv">
                  <dt>Metric</dt>
                  <dd>{result.metric}</dd>
                  <dt>Dimension</dt>
                  <dd>{result.dimension}</dd>
                  <dt>Minimum</dt>
                  <dd>{formatter(result.statistics.min)}</dd>
                  <dt>Maximum</dt>
                  <dd>{formatter(result.statistics.max)}</dd>
                  <dt>Outliers</dt>
                  <dd>
                    {result.statistics.outlier_labels.length === 0
                      ? "None"
                      : result.statistics.outlier_labels.join(", ")}
                  </dd>
                  <dt>Time correlation</dt>
                  <dd>
                    {result.statistics.time_correlation === null
                      ? "—"
                      : result.statistics.time_correlation.toFixed(3)}
                  </dd>
                  <dt>As of</dt>
                  <dd>{dateTime(result.as_of)}</dd>
                  <dt>Query id</dt>
                  <dd className="mono">{result.query_id}</dd>
                </dl>
              </div>
              <details className="evidence">
                <summary>
                  <Icon name="chevron" size={12} />
                  SQL used for this query
                </summary>
                <div className="evidence-body">
                  <pre className="code">{result.sql}</pre>
                </div>
              </details>
              <p className="small dim">
                {count(result.rows.length)} groups returned.
              </p>
            </section>
          </div>
        </div>
      ) : null}
    </div>
  );
}
