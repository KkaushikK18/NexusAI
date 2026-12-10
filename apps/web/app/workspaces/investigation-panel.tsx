"use client";
import { useEffect, useRef, useState } from "react";

type Observation = {
  id: number;
  tool: string;
  rows: Record<string, string | number>[];
};
type Progress = {
  event: "tool";
  step: number;
  tool: string;
  status: string;
  records: number;
};
type Result = {
  event: "done";
  status: string;
  reason: string;
  answer: string | null;
  sources: Observation[];
  reserved_tokens: number;
  estimated_reserved_usd: string;
};
const labels: Record<string, string> = {
  inventory_summary: "Read warehouse inventory",
  monthly_sales: "Read monthly sales",
  search_documents: "Search workspace documents",
  unavailable_tool: "Rejected unavailable tool",
};
const reasons: Record<string, string> = {
  turn_limit: "The investigation reached its turn limit.",
  token_budget: "The investigation reached its token budget.",
  cost_budget: "The investigation reached its estimated cost budget.",
  insufficient_evidence: "The tools did not return enough evidence to answer.",
  time_limit: "The investigation timed out.",
  pricing_unavailable: "Model pricing is required for investigation budgets.",
  access_changed: "Workspace access changed during the investigation.",
};

export default function InvestigationPanel({
  space,
  token,
}: {
  space: string;
  token: string;
}) {
  const [useMemory, setUseMemory] = useState(false);
  const [objective, setObjective] = useState("");
  const [steps, setSteps] = useState<Progress[]>([]);
  const [result, setResult] = useState<Result | null>(null);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  async function run() {
    const controller = new AbortController();
    active.current = controller;
    setBusy(true);
    setSteps([]);
    setResult(null);
    setStatus("Investigating…");
    try {
      const response = await fetch(
        `/api/v1/workspaces/${space}/agents/investigate`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ objective, use_memory: useMemory }),
          signal: controller.signal,
        },
      );
      if (!response.ok || !response.body)
        throw new Error(
          "Could not start the investigation. Check workspace access.",
        );
      const reader = response.body
        .pipeThrough(new TextDecoderStream())
        .getReader();
      let buffer = "";
      let completed = false;
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += value;
        let boundary = buffer.indexOf("\n\n");
        while (boundary >= 0) {
          const frame = buffer.slice(0, boundary);
          buffer = buffer.slice(boundary + 2);
          const data = frame
            .split("\n")
            .find((line) => line.startsWith("data: "));
          if (data) {
            const event: Progress | Result = JSON.parse(data.slice(6));
            if (event.event === "tool")
              setSteps((previous) => [...previous, event]);
            if (event.event === "done") {
              completed = true;
              setResult(event);
              setStatus(
                event.status === "completed"
                  ? "Investigation complete."
                  : (reasons[event.reason] ??
                      `Investigation stopped (${event.reason.replaceAll("_", " ")}).`),
              );
            }
          }
          boundary = buffer.indexOf("\n\n");
        }
      }
      if (!completed)
        throw new Error("Connection closed before the investigation finished.");
    } catch (error) {
      setStatus(
        controller.signal.aborted
          ? "Investigation cancelled."
          : error instanceof Error
            ? error.message
            : "Investigation failed.",
      );
    } finally {
      controller.abort();
      active.current = null;
      setBusy(false);
    }
  }

  return (
    <section className="knowledge">
      <h2>Investigate</h2>
      <p>
        Combine approved sales figures with evidence from workspace documents.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void run();
        }}
      >
        <label>
          Investigation objective
          <textarea
            rows={3}
            required
            minLength={3}
            maxLength={700}
            value={objective}
            disabled={busy}
            onChange={(e) => setObjective(e.target.value)}
            placeholder="Compare March and April sales and check the West warehouse report."
          />
        </label>
        <label>
          <input
            type="checkbox"
            checked={useMemory}
            onChange={(event) => setUseMemory(event.target.checked)}
          />{" "}
          Use saved memory as background
        </label>
        {busy ? (
          <button type="button" onClick={() => active.current?.abort()}>
            Cancel investigation
          </button>
        ) : (
          <button type="submit" disabled={objective.trim().length < 3}>
            Start investigation
          </button>
        )}
      </form>
      <p aria-live="polite">{status}</p>
      {steps.length > 0 && (
        <ol>
          {steps.map((step) => (
            <li key={step.step}>
              {labels[step.tool] ?? step.tool} ·{" "}
              {step.status === "ok"
                ? `${step.records} records`
                : step.status.replaceAll("_", " ")}
            </li>
          ))}
        </ol>
      )}
      {result && (
        <article className="knowledge-answer">
          {result.answer && <p>{result.answer}</p>}
          {result.sources.map((source) => (
            <details key={source.id}>
              <summary>
                [{source.id}] {labels[source.tool]}
              </summary>
              {source.rows.map((row) => (
                <dl
                  key={`${row.month ?? row.document_id}-${row.passage ?? ""}`}
                >
                  {Object.entries(row)
                    .filter(([name]) => name !== "document_id")
                    .map(([name, value]) => (
                      <div key={name}>
                        <dt>{name.replaceAll("_", " ")}</dt>
                        <dd>
                          {name === "gross_cents"
                            ? new Intl.NumberFormat("en-US", {
                                style: "currency",
                                currency: "USD",
                              }).format(Number(value) / 100)
                            : value}
                        </dd>
                      </div>
                    ))}
                </dl>
              ))}
            </details>
          ))}
          <small>
            {result.reserved_tokens} budget units reserved · estimated ceiling
            USD {Number(result.estimated_reserved_usd).toFixed(4)}
          </small>
        </article>
      )}
    </section>
  );
}
