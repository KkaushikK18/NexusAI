"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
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
import { dateTime } from "../../lib/format";
import { canGenerate } from "../../lib/permissions";
import { useActiveWorkspace } from "../../lib/session";
import type { Workflow } from "../../lib/types";

const MODES = [
  { value: "auto", label: "Auto — let the planner choose" },
  { value: "knowledge", label: "Knowledge — documents only" },
  { value: "single", label: "Single — one worker" },
  { value: "parallel", label: "Parallel — independent steps" },
];

const TERMINAL = new Set(["completed", "failed", "partial", "cancelled"]);

function stepStatus(run: Workflow, id: string): string {
  const result = run.state.results[id];
  if (!result) return "pending";
  return result.status;
}

export default function TasksPage() {
  const active = useActiveWorkspace();
  const [runs, setRuns] = useState<Workflow[] | null>(null);
  const [selected, setSelected] = useState<Workflow | null>(null);
  const [objective, setObjective] = useState("");
  const [mode, setMode] = useState("auto");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const allowed = active ? canGenerate(active.space.role) : false;

  const loadRuns = useCallback(async () => {
    if (!active || !allowed) return;
    try {
      const list = await request<Workflow[]>(
        spacePath(active.space.id, "/workflows"),
        { token: active.token },
      );
      setRuns(list);
      const wanted =
        typeof window === "undefined"
          ? null
          : new URLSearchParams(window.location.search).get("run");
      if (wanted) {
        const found = list.find((run) => run.id === wanted);
        if (found) setSelected(found);
      }
    } catch (cause) {
      setError(errorText(cause, "Could not load saved runs."));
      setRuns([]);
    }
  }, [active, allowed]);

  useEffect(() => {
    void loadRuns();
  }, [loadRuns]);

  const counts = useMemo(() => {
    if (!runs) return { open: 0, done: 0 };
    return {
      open: runs.filter((run) => !TERMINAL.has(run.status)).length,
      done: runs.filter((run) => run.status === "completed").length,
    };
  }, [runs]);

  if (active && !allowed)
    return (
      <div className="page">
        <PageHeader title="Tasks" />
        <EmptyState icon="tasks" title="Analyst access required">
          Choose a workspace where you can run investigations.
        </EmptyState>
      </div>
    );

  function select(run: Workflow) {
    setSelected(run);
    setNotice("");
    setError("");
    window.history.replaceState(null, "", `/console/tasks?run=${run.id}`);
  }

  async function create() {
    if (!active || objective.trim().length < 3) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const created = await request<Workflow>(
        spacePath(active.space.id, "/workflows"),
        {
          token: active.token,
          method: "POST",
          body: {
            objective: objective.trim(),
            mode,
            run_id: crypto.randomUUID(),
          },
        },
      );
      setObjective("");
      setNotice("Plan created. Advance it one step at a time.");
      await loadRuns();
      select(created);
    } catch (cause) {
      setError(errorText(cause, "Could not create the plan."));
    } finally {
      setBusy(false);
    }
  }

  async function advance() {
    if (!active || !selected) return;
    setBusy(true);
    setError("");
    try {
      const updated = await request<Workflow>(
        spacePath(active.space.id, `/workflows/${selected.id}/advance`),
        {
          token: active.token,
          method: "POST",
          body: { revision: selected.revision },
        },
      );
      setSelected(updated);
      setRuns(
        (current) =>
          current?.map((run) => (run.id === updated.id ? updated : run)) ??
          null,
      );
    } catch (cause) {
      setError(errorText(cause, "Could not advance the plan."));
    } finally {
      setBusy(false);
    }
  }

  async function cancel() {
    if (!active || !selected) return;
    setBusy(true);
    setError("");
    try {
      const updated = await request<Workflow>(
        spacePath(active.space.id, `/workflows/${selected.id}/cancel`),
        { token: active.token, method: "POST", body: {} },
      );
      setSelected(updated);
      await loadRuns();
    } catch (cause) {
      setError(errorText(cause, "Could not cancel the plan."));
    } finally {
      setBusy(false);
    }
  }

  if (!active) {
    return (
      <div className="page">
        <PageHeader eyebrow="Console" title="Tasks" />
        <EmptyState icon="tasks" title="Select a workspace">
          Saved plans belong to a workspace.
        </EmptyState>
      </div>
    );
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Operate"
        title="Tasks"
        description="Multi-step objectives saved as plans. Each advance runs one step and keeps the evidence."
        actions={
          <span className="small dim">
            {counts.open} open · {counts.done} completed
          </span>
        }
      />

      {allowed ? (
        <form
          className="card card-pad stack"
          onSubmit={(event) => {
            event.preventDefault();
            void create();
          }}
        >
          <SectionHead
            title="New plan"
            hint="The planner splits the objective into ordered steps."
          />
          <div className="field">
            <label htmlFor="task-objective">Objective</label>
            <textarea
              id="task-objective"
              className="textarea"
              maxLength={400}
              placeholder="e.g. Compare refund volume with documented policy and flag gaps"
              value={objective}
              onChange={(event) => setObjective(event.target.value)}
            />
          </div>
          <div className="row">
            <div className="field" style={{ minWidth: "16rem" }}>
              <label htmlFor="task-mode">Mode</label>
              <select
                id="task-mode"
                className="select"
                value={mode}
                onChange={(event) => setMode(event.target.value)}
              >
                {MODES.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </div>
            <div style={{ marginLeft: "auto" }}>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={busy || objective.trim().length < 3}
              >
                <Icon name="plus" />
                Create plan
              </button>
            </div>
          </div>
        </form>
      ) : (
        <Alert tone="warn">
          The viewer role cannot create or advance plans.
        </Alert>
      )}

      {error ? <Alert tone="bad">{error}</Alert> : null}
      {notice ? <Alert tone="ok">{notice}</Alert> : null}

      <div
        className="grid"
        style={{ gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1.4fr)" }}
      >
        <section>
          <SectionHead title="Saved runs" />
          {runs === null ? (
            <Loading label="Loading runs" />
          ) : runs.length === 0 ? (
            <EmptyState icon="tasks" title="No saved runs">
              Create a plan to keep an investigation that can resume later.
            </EmptyState>
          ) : (
            <ul
              className="stack-sm"
              style={{ listStyle: "none", margin: 0, padding: 0 }}
            >
              {runs.map((run) => (
                <li key={run.id}>
                  <button
                    type="button"
                    className="card"
                    onClick={() => select(run)}
                    aria-pressed={selected?.id === run.id}
                    style={{
                      width: "100%",
                      textAlign: "left",
                      padding: "0.75rem 1rem",
                      cursor: "pointer",
                      borderColor:
                        selected?.id === run.id ? "var(--accent)" : undefined,
                    }}
                  >
                    <span className="row-between">
                      <span className="truncate" style={{ maxWidth: "70%" }}>
                        {run.state.objective}
                      </span>
                      <StatusBadge status={run.status} />
                    </span>
                    <span className="small dim">
                      {run.state.plan.length} steps · revision {run.revision}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section>
          <SectionHead
            title={selected ? "Plan detail" : "Nothing selected"}
            action={
              selected ? (
                <div className="row">
                  {!TERMINAL.has(selected.status) && allowed ? (
                    <>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => void advance()}
                        disabled={busy}
                      >
                        {busy ? (
                          <Icon name="spinner" className="spin" />
                        ) : (
                          <Icon name="arrow" />
                        )}
                        Advance one step
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger btn-sm"
                        onClick={() => void cancel()}
                        disabled={busy}
                      >
                        Cancel
                      </button>
                    </>
                  ) : null}
                </div>
              ) : null
            }
          />
          {!selected ? (
            <EmptyState icon="tasks" title="Choose a run">
              Select a saved run to see its plan, step statuses and evidence.
            </EmptyState>
          ) : (
            <div className="stack">
              <div className="card card-pad stack-sm">
                <div className="row-between">
                  <p style={{ fontWeight: 500 }}>{selected.state.objective}</p>
                  <StatusBadge status={selected.status} />
                </div>
                <p className="small dim">
                  Mode {selected.state.mode} · revision {selected.revision}
                  {selected.state.replanned ? " · replanned once" : ""}
                </p>
              </div>

              <div className="card card-pad">
                <ol className="plan">
                  {selected.state.plan.map((step, index) => {
                    const status = stepStatus(selected, step.id);
                    const result = selected.state.results[step.id];
                    return (
                      <li className="plan-item" key={step.id}>
                        <span className="plan-index">{index + 1}</span>
                        <div>
                          <p className="plan-title">{step.objective}</p>
                          <p className="plan-meta">
                            {step.worker}
                            {step.depends_on.length > 0
                              ? ` · after ${step.depends_on.join(", ")}`
                              : ""}
                            {result?.rows
                              ? ` · ${result.rows.length} rows`
                              : ""}
                          </p>
                          {result?.rows && result.rows.length > 0 ? (
                            <details
                              className="evidence"
                              style={{ marginTop: "0.5rem" }}
                            >
                              <summary>
                                <Icon name="chevron" size={12} />
                                Evidence
                              </summary>
                              <div className="evidence-body">
                                <pre className="code">
                                  {JSON.stringify(
                                    result.rows.slice(0, 6),
                                    null,
                                    2,
                                  )}
                                </pre>
                              </div>
                            </details>
                          ) : null}
                        </div>
                        <StatusBadge status={status} />
                      </li>
                    );
                  })}
                </ol>
              </div>

              <div className="panel">
                <dl className="kv">
                  <dt>Run id</dt>
                  <dd className="mono">{selected.id}</dd>
                  <dt>Last saved</dt>
                  <dd>
                    {dateTime(selected.updated_at ?? selected.created_at)}
                  </dd>
                </dl>
                <p className="small dim" style={{ marginTop: "0.5rem" }}>
                  Every advance saves a checkpoint; cancelling keeps the
                  evidence already gathered.
                </p>
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
