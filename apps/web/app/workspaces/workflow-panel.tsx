"use client";

import { useEffect, useState } from "react";

type Step = {
  id: string;
  worker: string;
  objective: string;
  depends_on: string[];
};
type Observation = {
  status: string;
  rows: Record<string, unknown>[];
  audit_id: string | null;
};
type Workflow = {
  id: string;
  revision: number;
  status: string;
  state: {
    objective: string;
    mode: string;
    plan: Step[];
    results: Record<string, Observation>;
    replanned: boolean;
  };
};
const labels: Record<string, string> = {
  monthly_sales: "Monthly sales",
  inventory_summary: "Warehouse inventory",
  search_documents: "Document evidence",
  knowledge_retry: "Focused document search",
  report: "Verified report",
};

const money = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});

function valueText(name: string, value: unknown): string {
  if (typeof value === "number" && name.endsWith("_cents"))
    return money.format(value / 100);
  if (Array.isArray(value))
    return (
      value.map((item) => labels[String(item)] ?? String(item)).join(", ") ||
      "None"
    );
  return String(value);
}

export default function WorkflowPanel({
  space,
  token,
}: {
  space: string;
  token: string;
}) {
  const path = `/api/v1/workspaces/${space}/workflows`;
  const [objective, setObjective] = useState("");
  const [mode, setMode] = useState("auto");
  const [runs, setRuns] = useState<Workflow[]>([]);
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const run = runs.find((item) => item.id === selected);
  useEffect(() => {
    const abort = new AbortController();
    async function load() {
      try {
        const response = await fetch(path, {
          headers: { Authorization: `Bearer ${token}` },
          signal: abort.signal,
        });
        if (!response.ok)
          throw new Error("Could not load saved investigations.");
        const items: Workflow[] = await response.json();
        if (!abort.signal.aborted) {
          setRuns(items);
          setSelected(items[0]?.id ?? "");
        }
      } catch (e) {
        if (!abort.signal.aborted)
          setError(
            e instanceof Error ? e.message : "Could not load investigations.",
          );
      }
    }
    void load();
    return () => abort.abort();
  }, [path, token]);

  async function submit(suffix: string, body?: object) {
    setPending(true);
    setError("");
    try {
      const response = await fetch(path + suffix, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: body ? JSON.stringify(body) : undefined,
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => null);
        throw new Error(
          typeof payload?.detail === "string"
            ? payload.detail
            : "Investigation request failed.",
        );
      }
      const saved: Workflow = await response.json();
      setRuns((previous) => [
        saved,
        ...previous.filter((item) => item.id !== saved.id),
      ]);
      setSelected(saved.id);
      if (!suffix) setObjective("");
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Investigation request failed.",
      );
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="knowledge">
      <h2>Saved investigations</h2>
      <p>
        Create an evidence plan, then run each group of ready steps. Progress is
        saved between groups.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void submit("", { objective, mode, run_id: crypto.randomUUID() });
        }}
      >
        <label>
          Objective
          <textarea
            rows={3}
            required
            minLength={3}
            maxLength={400}
            value={objective}
            disabled={pending}
            onChange={(e) => setObjective(e.target.value)}
            placeholder="Compare gross sales and check the West warehouse report."
          />
        </label>
        <label>
          Plan mode
          <select
            disabled={pending}
            value={mode}
            onChange={(e) => setMode(e.target.value)}
          >
            <option value="auto">Choose automatically</option>
            <option value="knowledge">Document evidence</option>
            <option value="single">One evidence tool</option>
            <option value="parallel">Parallel evidence tools</option>
          </select>
        </label>
        <button type="submit" disabled={pending || objective.trim().length < 3}>
          Create investigation
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
      {runs.length > 0 && (
        <label>
          Saved investigation
          <select
            value={selected}
            disabled={pending}
            onChange={(e) => setSelected(e.target.value)}
          >
            {runs.map((item) => (
              <option key={item.id} value={item.id}>
                {item.state.objective}
              </option>
            ))}
          </select>
        </label>
      )}
      {run && (
        <article>
          <p aria-live="polite">
            {pending
              ? "Saving…"
              : `Status: ${run.status} · Checkpoint ${run.revision}`}
          </p>
          {run.state.replanned && (
            <p>
              The plan added one focused search after the first document step
              found no usable evidence.
            </p>
          )}
          <ol>
            {run.state.plan.map((step) => {
              const result = run.state.results[step.id];
              return (
                <li key={step.id}>
                  <strong>{labels[step.id] ?? labels[step.worker]}</strong> ·{" "}
                  {result?.status.replaceAll("_", " ") ?? "Pending"}
                  {step.depends_on.length > 0 && (
                    <p>
                      After{" "}
                      {step.depends_on.map((id) => labels[id] ?? id).join(", ")}
                    </p>
                  )}
                  {result && result.rows.length > 0 && (
                    <details open={step.worker === "report" || undefined}>
                      <summary>
                        {step.worker === "report"
                          ? "View findings"
                          : "View evidence"}
                      </summary>
                      <ul>
                        {result.rows.map((row) => (
                          <li key={JSON.stringify(row)}>
                            <dl>
                              {Object.entries(row)
                                .flatMap<[string, unknown]>(([name, value]) => {
                                  if (name === "document_id") return [];
                                  if (
                                    name === "sales_comparison" &&
                                    value &&
                                    typeof value === "object"
                                  )
                                    return Object.entries(value);
                                  return [[name, value]];
                                })
                                .map(([name, value]) => (
                                  <div key={name}>
                                    <dt>{name.replaceAll("_", " ")}</dt>
                                    <dd>{valueText(name, value)}</dd>
                                  </div>
                                ))}
                            </dl>
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </li>
              );
            })}
          </ol>
          {(run.status === "ready" || run.status === "running") && (
            <nav aria-label="Investigation actions">
              <button
                disabled={pending}
                type="button"
                onClick={() =>
                  void submit(`/${run.id}/advance`, { revision: run.revision })
                }
              >
                Run next steps
              </button>
              <button
                disabled={pending}
                type="button"
                onClick={() => void submit(`/${run.id}/cancel`)}
              >
                Cancel investigation
              </button>
            </nav>
          )}
        </article>
      )}
    </section>
  );
}
