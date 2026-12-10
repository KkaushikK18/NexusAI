"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Icon } from "../../components/icons";
import {
  Alert,
  EmptyState,
  Loading,
  PageHeader,
  SectionHead,
  StatusBadge,
} from "../../components/ui";
import { errorText, request, spacePath } from "../../lib/api";
import { dateTime, usdFromCents } from "../../lib/format";
import { canGenerate } from "../../lib/permissions";
import { useActiveWorkspace } from "../../lib/session";
import type { ResearchReport } from "../../lib/types";

type Entry = { id: string; objective: string };

export default function ReportsPage() {
  const active = useActiveWorkspace();
  const [entries, setEntries] = useState<Entry[] | null>(null);
  const [report, setReport] = useState<ResearchReport | null>(null);
  const [objective, setObjective] = useState("");
  const [busy, setBusy] = useState(false);
  const [loadingReport, setLoadingReport] = useState(false);
  const [error, setError] = useState("");

  const loadHistory = useCallback(async () => {
    if (!active || !canGenerate(active.space.role)) return;
    try {
      const list = await request<Entry[]>(
        spacePath(active.space.id, "/research"),
        { token: active.token },
      );
      setEntries(list);
    } catch (cause) {
      setError(errorText(cause, "Could not load reports."));
      setEntries([]);
    }
  }, [active]);

  const open = useCallback(
    async (id: string) => {
      if (!active) return;
      setLoadingReport(true);
      setError("");
      try {
        setReport(
          await request<ResearchReport>(
            spacePath(active.space.id, `/research/${id}`),
            { token: active.token },
          ),
        );
        window.history.replaceState(null, "", `/console/reports?id=${id}`);
      } catch (cause) {
        setError(errorText(cause, "Could not open the report."));
      } finally {
        setLoadingReport(false);
      }
    },
    [active],
  );

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  useEffect(() => {
    if (!active || entries === null) return;
    const wanted = new URLSearchParams(window.location.search).get("id");
    if (wanted && !report && entries.some((entry) => entry.id === wanted))
      void open(wanted);
  }, [active, entries, open, report]);

  if (!active) {
    return (
      <div className="page">
        <PageHeader eyebrow="Console" title="Reports" />
        <EmptyState icon="reports" title="Select a workspace">
          Reports are saved per workspace.
        </EmptyState>
      </div>
    );
  }

  if (!canGenerate(active.space.role))
    return (
      <div className="page">
        <PageHeader title="Reports" />
        <EmptyState icon="reports" title="Analyst access required">
          Choose a workspace where you can run and view research.
        </EmptyState>
      </div>
    );

  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!active || objective.trim().length < 3) return;
    setBusy(true);
    setError("");
    try {
      const created = await request<ResearchReport>(
        spacePath(active.space.id, "/research"),
        {
          token: active.token,
          method: "POST",
          body: { objective: objective.trim() },
        },
      );
      setObjective("");
      setReport(created);
      window.history.replaceState(
        null,
        "",
        `/console/reports?id=${created.id}`,
      );
      await loadHistory();
    } catch (cause) {
      setError(errorText(cause, "Could not generate the report."));
    } finally {
      setBusy(false);
    }
  }

  async function download(format: "markdown" | "pdf") {
    if (!active || !report) return;
    setError("");
    try {
      const response = await fetch(
        spacePath(active.space.id, `/research/${report.id}/export/${format}`),
        { headers: { Authorization: `Bearer ${active.token}` } },
      );
      if (!response.ok)
        throw new Error(`Export failed (HTTP ${response.status}).`);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `nexusai-report.${format === "pdf" ? "pdf" : "md"}`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (cause) {
      setError(errorText(cause, "Could not export the report."));
    }
  }

  const months = report ? Object.entries(report.monthly_gross_cents) : [];
  const maximum = Math.max(1, ...months.map(([, value]) => value));

  return (
    <div className="page">
      <PageHeader
        eyebrow="Knowledge and data"
        title="Reports"
        description="Objectives researched across documents and warehouse data. Claims are checked against registered evidence before they are published."
      />

      <form className="card card-pad" onSubmit={generate}>
        <div className="row" style={{ flexWrap: "nowrap" }}>
          <div className="field" style={{ flex: 1 }}>
            <label htmlFor="report-objective">New report objective</label>
            <input
              id="report-objective"
              className="input"
              maxLength={400}
              placeholder="e.g. Explain the revenue change and the documented causes"
              value={objective}
              onChange={(event) => setObjective(event.target.value)}
            />
          </div>
          <button
            type="submit"
            className="btn btn-primary"
            style={{ alignSelf: "flex-end" }}
            disabled={busy || objective.trim().length < 3}
          >
            {busy ? (
              <Icon name="spinner" className="spin" />
            ) : (
              <Icon name="plus" />
            )}
            {busy ? "Researching" : "Generate"}
          </button>
        </div>
        <p className="field-hint" style={{ marginTop: "0.5rem" }}>
          Generation can take a minute: it retrieves documents, queries sales by
          month, and verifies each claim.
        </p>
      </form>

      {error ? <Alert tone="bad">{error}</Alert> : null}
      {busy ? (
        <Loading label="Collecting evidence and verifying claims" />
      ) : null}

      <div
        className="grid"
        style={{ gridTemplateColumns: "16rem minmax(0, 1fr)" }}
      >
        <section>
          <SectionHead title="History" />
          {entries === null ? (
            <Loading label="Loading" />
          ) : entries.length === 0 ? (
            <p className="small dim">No reports yet.</p>
          ) : (
            <ul
              className="stack-sm"
              style={{ listStyle: "none", margin: 0, padding: 0 }}
            >
              {entries.map((entry) => (
                <li key={entry.id}>
                  <button
                    type="button"
                    className="card"
                    onClick={() => void open(entry.id)}
                    aria-pressed={report?.id === entry.id}
                    style={{
                      width: "100%",
                      textAlign: "left",
                      padding: "0.625rem 0.75rem",
                      cursor: "pointer",
                      borderColor:
                        report?.id === entry.id ? "var(--accent)" : undefined,
                    }}
                  >
                    <span
                      className="small truncate"
                      style={{ display: "block" }}
                    >
                      {entry.objective}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section>
          {loadingReport ? (
            <Loading label="Opening report" />
          ) : !report ? (
            <EmptyState icon="reports" title="No report selected">
              Choose a report from the history, or generate a new one.
            </EmptyState>
          ) : (
            <article className="stack-lg">
              <header className="stack-sm">
                <div className="row-between">
                  <span className="eyebrow">Report</span>
                  <div className="row">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => void download("markdown")}
                    >
                      <Icon name="reports" />
                      Markdown
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => void download("pdf")}
                    >
                      <Icon name="reports" />
                      PDF
                    </button>
                  </div>
                </div>
                <h2 className="serif" style={{ fontSize: "1.75rem" }}>
                  {report.objective}
                </h2>
                <p className="muted measure">{report.summary}</p>
              </header>

              <section>
                <SectionHead
                  title="Claims"
                  hint={`${report.claims.length} statements, each checked against evidence`}
                />
                <div className="table-wrap">
                  <table className="table">
                    <thead>
                      <tr>
                        <th scope="col">Finding</th>
                        <th scope="col">Status</th>
                        <th scope="col">Evidence</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.claims.map((claim) => (
                        <tr key={`${claim.status}:${claim.finding}`}>
                          <td>{claim.finding}</td>
                          <td>
                            <StatusBadge status={claim.status} />
                          </td>
                          <td className="mono dim">
                            {claim.citations.join(", ") || "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              {months.length > 0 ? (
                <section>
                  <SectionHead
                    title="Monthly gross"
                    hint="Warehouse totals carried into the report."
                  />
                  <div className="card card-pad">
                    <div
                      className="bars"
                      role="img"
                      aria-label={`Monthly gross sales across ${months.length} months`}
                    >
                      {months.map(([month, cents]) => (
                        <span
                          key={month}
                          className="bar"
                          style={{
                            height: `${Math.max(2, (cents / maximum) * 100)}%`,
                          }}
                          title={`${month}: ${usdFromCents(cents)}`}
                        />
                      ))}
                    </div>
                    <div className="chart-axis">
                      <span>{months[0]?.[0]}</span>
                      <span>{months[months.length - 1]?.[0]}</span>
                    </div>
                  </div>
                </section>
              ) : null}

              <section>
                <SectionHead
                  title="Evidence"
                  hint="Registered sources behind the claims."
                />
                <div className="evidence-list">
                  {report.evidence.map((item) => (
                    <details className="evidence" key={item.id}>
                      <summary>
                        <span className="mono">{item.id}</span>
                        <span className="truncate">{item.source}</span>
                        <span className="dim">{item.kind}</span>
                        <Icon name="chevron" size={12} />
                      </summary>
                      <div className="evidence-body stack-sm">
                        <p>{item.content}</p>
                        <p className="small dim">
                          {item.location} · quality {item.quality} · retrieved{" "}
                          {dateTime(item.retrieved_at)}
                        </p>
                      </div>
                    </details>
                  ))}
                </div>
              </section>

              <div className="grid grid-2">
                <section className="panel stack-sm">
                  <p className="eyebrow">Limitations</p>
                  {report.limitations.length === 0 ? (
                    <p className="small dim">None recorded.</p>
                  ) : (
                    <ul className="small muted">
                      {report.limitations.map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  )}
                </section>
                <section className="panel stack-sm">
                  <p className="eyebrow">Recommendations</p>
                  {report.recommendations.length === 0 ? (
                    <p className="small dim">None recorded.</p>
                  ) : (
                    <ul className="small muted">
                      {report.recommendations.map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  )}
                </section>
              </div>
            </article>
          )}
        </section>
      </div>
    </div>
  );
}
