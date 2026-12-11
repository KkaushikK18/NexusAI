"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Icon } from "../components/icons";
import {
  EmptyState,
  Loading,
  PageHeader,
  SectionHead,
  StatusBadge,
} from "../components/ui";
import { request, spacePath } from "../lib/api";
import { count, shortDate, usd } from "../lib/format";
import { canAudit, canGenerate } from "../lib/permissions";
import { useActiveWorkspace } from "../lib/session";
import type {
  Document,
  ReportSummary,
  Tool,
  Usage,
  Workflow,
} from "../lib/types";

type Loadable<T> = { data: T | null; error: boolean };

function useOverview() {
  const active = useActiveWorkspace();
  const [documents, setDocuments] = useState<Loadable<Document[]>>({
    data: null,
    error: false,
  });
  const [tools, setTools] = useState<Loadable<Tool[]>>({
    data: null,
    error: false,
  });
  const [runs, setRuns] = useState<Loadable<Workflow[]>>({
    data: null,
    error: false,
  });
  const [reports, setReports] = useState<Loadable<ReportSummary[]>>({
    data: null,
    error: false,
  });
  const [usage, setUsage] = useState<Loadable<Usage>>({
    data: null,
    error: false,
  });

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    const { space } = active;

    const load = <T,>(path: string, apply: (value: Loadable<T>) => void) => {
      request<T>(spacePath(space.id, path), {
        signal: controller.signal,
      })
        .then((data) => apply({ data, error: false }))
        .catch(() => apply({ data: null, error: true }));
    };

    load<Document[]>("/knowledge/documents", setDocuments);
    load<Tool[]>("/tools", setTools);
    if (canGenerate(space.role)) {
      load<Workflow[]>("/workflows", setRuns);
      load<ReportSummary[]>("/research", setReports);
    } else {
      setRuns({ data: [], error: false });
      setReports({ data: [], error: false });
    }
    if (canAudit(space.role)) {
      load<Usage>("/llm/usage", setUsage);
    } else {
      setUsage({ data: null, error: true });
    }

    return () => controller.abort();
  }, [active]);

  return { active, documents, tools, runs, reports, usage };
}

export default function OverviewPage() {
  const { active, documents, tools, runs, reports, usage } = useOverview();

  if (!active) {
    return (
      <div className="page">
        <PageHeader eyebrow="Console" title="Overview" />
        <EmptyState icon="overview" title="Select a workspace">
          Choose a workspace in the sidebar to see its activity.
        </EmptyState>
      </div>
    );
  }

  const readyDocuments =
    documents.data?.filter((item) => item.state === "ready").length ?? null;
  const failedDocuments =
    documents.data?.filter((item) => item.state === "failed").length ?? 0;

  return (
    <div className="page">
      <PageHeader
        eyebrow={`${active.space.role} · ${shortDate(new Date().toISOString())}`}
        title={active.space.name}
        description="Review your sources, resume an investigation, or open a saved report."
        actions={
          <>
            <Link className="btn btn-secondary" href="/console/knowledge">
              <Icon name="knowledge" />
              Knowledge
            </Link>
            <Link className="btn btn-primary" href="/console/workspace">
              <Icon name="arrow" />
              {canGenerate(active.space.role)
                ? "New investigation"
                : "Search evidence"}
            </Link>
          </>
        }
      />

      <div className="grid grid-4 overview-metrics">
        <div className="stat">
          <div className="stat-top">
            <p className="stat-label">Documents ready</p>
            <span className="feature-icon">
              <Icon name="knowledge" size={15} />
            </span>
          </div>
          <p className="stat-value">
            {readyDocuments === null ? "—" : readyDocuments}
          </p>
          <p className="stat-meta">
            {documents.error
              ? "Could not load"
              : failedDocuments > 0
                ? `${failedDocuments} failed to index`
                : "Indexed for retrieval"}
          </p>
        </div>
        <div className="stat">
          <div className="stat-top">
            <p className="stat-label">Tools available</p>
            <span className="feature-icon">
              <Icon name="tools" size={15} />
            </span>
          </div>
          <p className="stat-value">
            {tools.data === null ? "—" : tools.data.length}
          </p>
          <p className="stat-meta">
            {tools.error ? "Could not load" : "Allow-listed, read only"}
          </p>
        </div>
        <div className="stat">
          <div className="stat-top">
            <p className="stat-label">Saved runs</p>
            <span className="feature-icon">
              <Icon name="tasks" size={15} />
            </span>
          </div>
          <p className="stat-value">
            {runs.data === null ? "—" : runs.data.length}
          </p>
          <p className="stat-meta">
            {runs.error ? "Could not load" : "Multi-step investigations"}
          </p>
        </div>
        <div className="stat">
          <div className="stat-top">
            <p className="stat-label">Reports</p>
            <span className="feature-icon">
              <Icon name="reports" size={15} />
            </span>
          </div>
          <p className="stat-value">
            {reports.data === null ? "—" : reports.data.length}
          </p>
          <p className="stat-meta">
            {reports.error ? "Could not load" : "With verified claims"}
          </p>
        </div>
      </div>

      <div className="overview-detail">
        <section className="card card-pad">
          <SectionHead
            title="Recent runs"
            hint="Continue a saved plan where it stopped."
            action={
              <Link className="link small" href="/console/tasks">
                All tasks
              </Link>
            }
          />
          {runs.data === null && !runs.error ? (
            <Loading label="Loading runs" />
          ) : runs.error ? (
            <p className="small dim">
              Runs are not available for this session.
            </p>
          ) : runs.data?.length === 0 ? (
            <EmptyState
              icon="tasks"
              title="No saved runs yet"
              action={
                <Link
                  className="btn btn-secondary btn-sm"
                  href="/console/tasks"
                >
                  Create a plan
                </Link>
              }
            >
              A saved run keeps its plan and evidence, and can be advanced one
              step at a time.
            </EmptyState>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">Objective</th>
                    <th scope="col">Status</th>
                    <th scope="col">Revision</th>
                  </tr>
                </thead>
                <tbody>
                  {runs.data?.slice(0, 5).map((run) => (
                    <tr key={run.id}>
                      <td>
                        <Link href={`/console/tasks?run=${run.id}`}>
                          {run.state.objective}
                        </Link>
                      </td>
                      <td>
                        <StatusBadge status={run.status} />
                      </td>
                      <td className="mono dim">r{run.revision}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <div className="stack">
          <section>
            <SectionHead
              title="Model usage"
              hint="Reserved and actual spend."
            />
            <div className="panel">
              {usage.data === null ? (
                <p className="small dim">
                  {usage.error
                    ? "Usage is visible to administrators."
                    : "Loading usage…"}
                </p>
              ) : (
                <dl className="kv">
                  <dt>Attempts</dt>
                  <dd>{count(usage.data.attempts)}</dd>
                  <dt>Provider tokens</dt>
                  <dd>{count(usage.data.provider_tokens)}</dd>
                  <dt>Budgeted tokens</dt>
                  <dd>{count(usage.data.budget_tokens)}</dd>
                  <dt>Unconfirmed</dt>
                  <dd>{count(usage.data.unconfirmed_attempts)}</dd>
                  <dt>Estimated cost</dt>
                  <dd>{usd(usage.data.estimated_usd_for_priced_attempts)}</dd>
                </dl>
              )}
            </div>
          </section>

          <section className="card card-pad">
            <SectionHead title="Recent reports" />
            {reports.data === null && !reports.error ? (
              <Loading label="Loading reports" />
            ) : reports.data && reports.data.length > 0 ? (
              <ul
                className="stack-sm"
                style={{ listStyle: "none", padding: 0, margin: 0 }}
              >
                {reports.data.slice(0, 3).map((report) => (
                  <li key={report.id}>
                    <Link
                      className="small"
                      href={`/console/reports?id=${report.id}`}
                    >
                      <span className="truncate" style={{ display: "block" }}>
                        {report.objective}
                      </span>
                      <span className="dim">Saved report</span>
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="small dim">
                {reports.error ? "Could not load reports." : "No reports yet."}
              </p>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
