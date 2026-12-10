"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import PagePreview from "../../workspaces/page-preview";
import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import { Icon } from "../../components/icons";
import {
  Alert,
  EmptyState,
  Loading,
  PageHeader,
  StatusBadge,
  Tabs,
} from "../../components/ui";
import { errorText, request, spacePath, streamJson } from "../../lib/api";
import { usd } from "../../lib/format";
import { canGenerate } from "../../lib/permissions";
import { useActiveWorkspace } from "../../lib/session";
import type {
  Document,
  InvestigationProgress,
  InvestigationResult,
  KnowledgeAnswer,
  Observation,
  Workflow,
} from "../../lib/types";

type Frame = InvestigationProgress | InvestigationResult;

const SUGGESTIONS = [
  "Compare monthly gross sales and explain what changed",
  "Find what the workspace documents say about refunds",
  "Check which warehouse locations had stockouts",
];

function cited(text: string): ReactNode[] {
  const seen = new Map<string, number>();
  return text.split(/(\[\d+\])/g).map((part) => {
    const occurrence = (seen.get(part) ?? 0) + 1;
    seen.set(part, occurrence);
    const key = `${part}#${occurrence}`;
    const match = part.match(/^\[(\d+)\]$/);
    if (!match) return <span key={key}>{part}</span>;
    return (
      <span className="cite" key={key} title={`Source ${match[1]}`}>
        {match[1]}
      </span>
    );
  });
}

function ObservationTable({ source }: { source: Observation }) {
  const columns =
    source.rows.length > 0 ? Object.keys(source.rows[0]).slice(0, 6) : [];
  const seen = new Map<string, number>();
  return (
    <div className="table-wrap" style={{ marginTop: "0.5rem" }}>
      <table className="table">
        <caption>
          {source.tool} · {source.rows.length} row
          {source.rows.length === 1 ? "" : "s"}
        </caption>
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column} scope="col">
                {column.replaceAll("_", " ")}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {source.rows.slice(0, 12).map((row) => {
            const serialized = JSON.stringify(row);
            const occurrence = (seen.get(serialized) ?? 0) + 1;
            seen.set(serialized, occurrence);
            return (
              <tr key={`${serialized}#${occurrence}`}>
                {columns.map((column) => (
                  <td key={column}>{String(row[column] ?? "—")}</td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function InvestigationView() {
  const active = useActiveWorkspace();
  const [objective, setObjective] = useState("");
  const [useMemory, setUseMemory] = useState(false);
  const [running, setRunning] = useState(false);
  const [events, setEvents] = useState<InvestigationProgress[]>([]);
  const [result, setResult] = useState<InvestigationResult | null>(null);
  const [error, setError] = useState("");
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => () => abortRef.current?.abort(), []);

  if (!active) return null;
  const { token, space } = active;
  const allowed = canGenerate(space.role);

  async function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!allowed || running || objective.trim().length < 3) return;
    setRunning(true);
    setError("");
    setEvents([]);
    setResult(null);
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      let completed = false;
      await streamJson<Frame>(spacePath(space.id, "/agents/investigate"), {
        token,
        body: { objective: objective.trim(), use_memory: useMemory },
        signal: controller.signal,
        onEvent: (frame) => {
          if (frame.event === "done") {
            completed = true;
            setResult(frame);
          } else setEvents((current) => [...current, frame]);
        },
      });
      if (!completed && !controller.signal.aborted)
        throw Error(
          "The investigation stream ended before producing a result.",
        );
    } catch (cause) {
      if (!controller.signal.aborted) {
        setError(errorText(cause, "The investigation could not finish."));
      }
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setRunning(false);
    }
  }

  const seenSteps = new Map<string, number>();

  return (
    <div className="stack">
      <form className="composer" onSubmit={run}>
        <label className="sr-only" htmlFor="objective">
          Investigation objective
        </label>
        <textarea
          id="objective"
          value={objective}
          maxLength={700}
          minLength={3}
          placeholder="Ask a question the workspace can answer with evidence…"
          onChange={(event) => setObjective(event.target.value)}
          disabled={running || !allowed}
        />
        <div className="composer-bar">
          <label className="check">
            <input
              type="checkbox"
              checked={useMemory}
              onChange={(event) => setUseMemory(event.target.checked)}
              disabled={running || !allowed}
            />
            Use workspace memory
          </label>
          <span className="spacer" />
          <span className="small dim">Budget 16k tokens</span>
          {running ? (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => abortRef.current?.abort()}
            >
              <Icon name="stop" />
              Stop
            </button>
          ) : (
            <button
              type="submit"
              className="btn btn-primary"
              disabled={!allowed || objective.trim().length < 3}
            >
              <Icon name="arrow" />
              Investigate
            </button>
          )}
        </div>
      </form>

      {!allowed ? (
        <Alert tone="warn">
          This session has the viewer role, which can read results but cannot
          start investigations. Ask an administrator for analyst access.
        </Alert>
      ) : null}

      {objective.trim() === "" && events.length === 0 && !result && !running ? (
        <div className="stack-sm">
          <p className="small dim">Try an objective</p>
          <div className="suggestions">
            {SUGGESTIONS.map((suggestion) => (
              <button
                type="button"
                key={suggestion}
                className="suggestion"
                onClick={() => setObjective(suggestion)}
              >
                {suggestion}
              </button>
            ))}
          </div>
        </div>
      ) : null}

      {error ? <Alert tone="bad">{error}</Alert> : null}

      {running && events.length === 0 ? (
        <Loading label="Planning the investigation" />
      ) : null}

      {events.length > 0 ? (
        <section aria-label="Investigation steps">
          <ol className="timeline">
            {events.map((step) => {
              const raw = `${step.tool}:${step.step}:${step.status}`;
              const occurrence = (seenSteps.get(raw) ?? 0) + 1;
              seenSteps.set(raw, occurrence);
              return (
                <li className="timeline-item" key={`${raw}#${occurrence}`}>
                  <span
                    className="timeline-dot"
                    data-status={step.status === "denied" ? "denied" : "ok"}
                  >
                    <Icon
                      name={step.status === "denied" ? "alert" : "check"}
                      size={12}
                    />
                  </span>
                  <div className="timeline-body">
                    <p className="timeline-title">
                      <span className="mono">{step.tool}</span>
                      <StatusBadge status={step.status} />
                    </p>
                    <p className="timeline-meta">
                      Step {step.step}
                      {typeof step.records === "number"
                        ? ` · ${step.records} record${step.records === 1 ? "" : "s"}`
                        : ""}
                    </p>
                  </div>
                </li>
              );
            })}
            {running ? (
              <li className="timeline-item">
                <span className="timeline-dot" data-status="running">
                  <Icon name="spinner" className="spin" size={12} />
                </span>
                <div className="timeline-body">
                  <p className="timeline-title dim">Working…</p>
                </div>
              </li>
            ) : null}
          </ol>
        </section>
      ) : null}

      {result ? (
        <section className="answer" aria-label="Investigation result">
          <div className="row-between" style={{ marginBottom: "0.75rem" }}>
            <div className="row">
              <StatusBadge status={result.status} />
              <span className="small dim">
                {result.sources.length} source
                {result.sources.length === 1 ? "" : "s"}
              </span>
            </div>
            <span className="small dim">
              Reserved {result.reserved_tokens.toLocaleString()} tokens ·{" "}
              {usd(result.estimated_reserved_usd)}
            </span>
          </div>
          {result.answer ? (
            <p className="answer-text">{cited(result.answer)}</p>
          ) : (
            <p className="muted">
              The run ended without an answer.
              {result.reason ? ` Reason: ${result.reason}.` : ""}
            </p>
          )}
          {result.sources.length > 0 ? (
            <div className="evidence-list" style={{ marginTop: "1rem" }}>
              {result.sources.map((source) => (
                <details className="evidence" key={source.id}>
                  <summary>
                    <span className="cite">{source.id}</span>
                    <span className="mono">{source.tool}</span>
                    <span className="dim">
                      {source.rows.length} row
                      {source.rows.length === 1 ? "" : "s"}
                    </span>
                    <Icon name="chevron" size={12} />
                  </summary>
                  <div className="evidence-body">
                    <ObservationTable source={source} />
                  </div>
                </details>
              ))}
            </div>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}

function AskView() {
  const active = useActiveWorkspace();
  const [question, setQuestion] = useState("");
  const [variant, setVariant] = useState("hybrid");
  const [document, setDocument] = useState("");
  const [documents, setDocuments] = useState<Document[] | null>(null);
  const [answer, setAnswer] = useState<KnowledgeAnswer | null>(null);
  const [preview, setPreview] = useState<{ doc: string; page: number } | null>(
    null,
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    request<Document[]>(spacePath(active.space.id, "/knowledge/documents"), {
      token: active.token,
      signal: controller.signal,
    })
      .then(setDocuments)
      .catch(() => setDocuments([]));
    return () => controller.abort();
  }, [active]);

  if (!active) return null;
  const { token, space } = active;
  const ready = (documents ?? []).filter((item) => item.state === "ready");

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || question.trim().length < 3) return;
    const button = (event.nativeEvent as SubmitEvent)
      .submitter as HTMLButtonElement | null;
    const local = !canGenerate(space.role) || button?.value === "local";
    setPreview(null);
    setBusy(true);
    setError("");
    setAnswer(null);
    try {
      const payload: Record<string, string> = {
        question: question.trim(),
        variant,
      };
      if (document) payload.document_id = document;
      setAnswer(
        await request<KnowledgeAnswer>(
          spacePath(space.id, local ? "/knowledge/search" : "/knowledge/ask"),
          {
            token,
            method: "POST",
            body: payload,
          },
        ),
      );
    } catch (cause) {
      setError(errorText(cause, "The question could not be answered."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack">
      <form className="composer" onSubmit={ask}>
        <label className="sr-only" htmlFor="question">
          Question for the knowledge base
        </label>
        <textarea
          id="question"
          value={question}
          maxLength={500}
          placeholder="Ask your documents a question. Answers cite the passages they used."
          onChange={(event) => setQuestion(event.target.value)}
        />
        <div className="composer-bar">
          <select
            className="select"
            style={{ width: "auto" }}
            aria-label="Retrieval method"
            value={variant}
            onChange={(event) => setVariant(event.target.value)}
          >
            <option value="hybrid">Hybrid retrieval</option>
            <option value="lexical">Keyword only</option>
            <option value="reranked">Hybrid with reranking</option>
            <option value="corrective">Corrective retrieval</option>
            <option value="dense">Semantic only</option>
          </select>
          <select
            className="select"
            style={{ width: "auto", maxWidth: "16rem" }}
            aria-label="Limit to a document"
            value={document}
            onChange={(event) => setDocument(event.target.value)}
          >
            <option value="">All ready documents</option>
            {ready.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
          <span className="spacer" />
          {canGenerate(space.role) && (
            <button
              type="submit"
              className="btn btn-primary"
              disabled={busy || question.trim().length < 3}
            >
              {busy ? (
                <Icon name="spinner" className="spin" />
              ) : (
                <Icon name="arrow" />
              )}
              {busy ? "Reading" : "Ask"}
            </button>
          )}
          <button
            type="submit"
            value="local"
            className="btn btn-secondary"
            disabled={busy || question.trim().length < 3}
          >
            Find evidence locally
          </button>
        </div>
      </form>

      {error ? <Alert tone="bad">{error}</Alert> : null}

      {answer ? (
        <section className="answer" aria-label="Answer">
          <div className="row" style={{ marginBottom: "0.75rem" }}>
            <span className="badge badge-accent">
              {answer.citations.length} citation
              {answer.citations.length === 1 ? "" : "s"}
            </span>
            {answer.provider ? (
              <span className="small dim mono">{answer.provider}</span>
            ) : null}
            {answer.retrieval ? (
              <span className="small dim">
                {answer.retrieval.variant} retrieval
                {answer.retrieval.corrective_pass ? " · corrective pass" : ""}
              </span>
            ) : null}
          </div>
          {answer.answer ? (
            <p className="answer-text">{cited(answer.answer)}</p>
          ) : (
            <p className="muted">
              {answer.citations.length
                ? "Retrieved passages"
                : "No matching evidence. Try a narrower question or another retrieval method."}
            </p>
          )}
          {answer.citations.length > 0 ? (
            <div className="evidence-list" style={{ marginTop: "1rem" }}>
              {answer.citations.map((citation) => (
                <details className="evidence" key={citation.source}>
                  <summary>
                    <span className="cite">{citation.source}</span>
                    <span className="truncate">{citation.name}</span>
                    <span className="dim mono">{citation.location}</span>
                    <Icon name="chevron" size={12} />
                  </summary>
                  <div className="evidence-body">
                    {citation.excerpt}
                    {citation.page !== null && (
                      <button
                        type="button"
                        className="btn btn-quiet btn-sm"
                        onClick={() => {
                          if (citation.page !== null)
                            setPreview({
                              doc: citation.document_id,
                              page: citation.page,
                            });
                        }}
                      >
                        Inspect page {citation.page}
                      </button>
                    )}
                  </div>
                </details>
              ))}
            </div>
          ) : null}
        </section>
      ) : null}

      {preview && (
        <section className="panel">
          <button
            type="button"
            className="btn btn-quiet"
            onClick={() => setPreview(null)}
          >
            Close preview
          </button>
          <PagePreview
            key={`${preview.doc}-${preview.page}`}
            base={spacePath(space.id, "/knowledge")}
            token={token}
            doc={preview.doc}
            page={preview.page}
            ask={canGenerate(space.role)}
          />
        </section>
      )}
      {!answer && !busy && !error ? (
        <EmptyState icon="knowledge" title="Answers stay close to the source">
          Ask a question and NexusAI returns the passages it used, with their
          retrieval scores, or states that the documents do not support an
          answer.
        </EmptyState>
      ) : null}
    </div>
  );
}

function WorkspaceAside() {
  const active = useActiveWorkspace();
  const [documents, setDocuments] = useState<Document[] | null>(null);
  const [runs, setRuns] = useState<Workflow[] | null>(null);

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    const { token, space } = active;
    request<Document[]>(spacePath(space.id, "/knowledge/documents"), {
      token,
      signal: controller.signal,
    })
      .then(setDocuments)
      .catch(() => setDocuments([]));
    if (canGenerate(space.role)) {
      request<Workflow[]>(spacePath(space.id, "/workflows"), {
        token,
        signal: controller.signal,
      })
        .then((list) => setRuns(list.slice(0, 3)))
        .catch(() => setRuns([]));
    }
    return () => controller.abort();
  }, [active]);

  if (!active) return null;
  const ready = (documents ?? []).filter(
    (item) => item.state === "ready",
  ).length;

  return (
    <aside className="workspace-aside stack">
      <div className="panel stack-sm">
        <p className="eyebrow">Workspace</p>
        <p style={{ fontWeight: 500 }}>{active.space.name}</p>
        <p className="small dim">
          {documents === null
            ? "Reading index…"
            : `${ready} of ${documents.length} document${documents.length === 1 ? "" : "s"} indexed`}
        </p>
        <Link className="link small" href="/console/knowledge">
          Manage knowledge
        </Link>
      </div>

      <div className="panel stack-sm">
        <p className="eyebrow">Run settings</p>
        <dl className="kv">
          <dt>Turns</dt>
          <dd>Up to 4</dd>
          <dt>Token budget</dt>
          <dd>16,000</dd>
          <dt>Tools</dt>
          <dd>Allow-listed only</dd>
        </dl>
      </div>

      <div className="panel stack-sm">
        <div className="row-between">
          <p className="eyebrow">Saved runs</p>
          <Link className="link small" href="/console/tasks">
            All
          </Link>
        </div>
        {runs === null ? (
          <Loading label="Loading" />
        ) : runs.length === 0 ? (
          <p className="small dim">No saved runs yet.</p>
        ) : (
          <ul
            className="stack-sm"
            style={{ listStyle: "none", padding: 0, margin: 0 }}
          >
            {runs.map((run) => (
              <li key={run.id}>
                <Link className="small" href={`/console/tasks?run=${run.id}`}>
                  <span className="truncate" style={{ display: "block" }}>
                    {run.state.objective}
                  </span>
                  <span className="dim mono">{run.status}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </aside>
  );
}

export default function WorkspacePage() {
  const params = useSearchParams();
  const [mode, setTab] = useState<string | null>(null);
  const active = useActiveWorkspace();

  if (!active) {
    return (
      <div className="page">
        <PageHeader
          eyebrow="Console"
          title="Workspace"
          description="Investigations and document questions for the selected workspace."
        />
        <EmptyState icon="workspace" title="Select a workspace to begin">
          Use the workspace switcher in the sidebar.
        </EmptyState>
      </div>
    );
  }

  const tab = !canGenerate(active.space.role)
    ? "ask"
    : (mode ?? (params.get("tab") === "ask" ? "ask" : "investigate"));

  return (
    <div className="page">
      <PageHeader
        eyebrow="Console"
        title="Workspace"
        description="Ask a question, watch each tool call, and read the evidence behind the answer."
        actions={<span className="badge badge-plain">{active.space.role}</span>}
      />

      <div className="workspace">
        <div className="stack">
          <Tabs
            label="Workspace mode"
            value={tab}
            onChange={setTab}
            items={[
              ...(canGenerate(active.space.role)
                ? [{ id: "investigate", label: "Ask the agent" }]
                : []),
              { id: "ask", label: "Ask documents" },
            ]}
          />
          <div role="tabpanel" aria-live="polite">
            {tab === "investigate" ? <InvestigationView /> : <AskView />}
          </div>
        </div>
        <WorkspaceAside />
      </div>
    </div>
  );
}
