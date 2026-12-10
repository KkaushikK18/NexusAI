"use client";
import { useEffect, useState } from "react";
import PagePreview from "./page-preview";

type Doc = {
  id: string;
  name: string;
  state: "queued" | "ready" | "failed";
  error: string | null;
};
type Citation = {
  source: number;
  name: string;
  excerpt: string;
  location: string;
  ordinal: number;
  document_id: string;
  page: number | null;
  modality: string;
};
type Answer = {
  answer: string;
  citations: Citation[];
  provider?: string;
  retrieval?: { variant: string; reranker: string; corrective_pass: boolean };
};

export default function KnowledgePanel({
  space,
  token,
  write,
  ask,
}: {
  space: string;
  token: string;
  write: boolean;
  ask: boolean;
}) {
  const base = `/api/v1/workspaces/${space}/knowledge`;
  const [tab, setTab] = useState<"ask" | "documents">(
    ask ? "ask" : "documents",
  );
  const [docs, setDocs] = useState<Doc[]>([]);
  const [question, setQuestion] = useState("");
  const [variant, setVariant] = useState("hybrid");
  const [documentId, setDocumentId] = useState("");
  const [preview, setPreview] = useState<{
    doc: string;
    page: number;
    pages: number[];
  } | null>(null);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [loadError, setLoadError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const r = await fetch(`${base}/documents`, {
          headers: { Authorization: `Bearer ${token}` },
          signal: controller.signal,
        });
        if (!r.ok)
          throw new Error(
            "Could not load documents. Check your workspace access.",
          );
        const list: Doc[] = await r.json();
        if (!controller.signal.aborted) {
          setDocs(list);
          setLoadError("");
        }
      } catch {
        if (!controller.signal.aborted)
          setLoadError(
            "Could not load documents. Check your workspace access.",
          );
      }
    }
    void load();
    const timer = setInterval(() => void load(), 2500);
    return () => {
      clearInterval(timer);
      controller.abort();
    };
  }, [base, token]);
  async function request(path: string, method: string, body?: BodyInit) {
    const r = await fetch(base + path, {
      method,
      body,
      headers: {
        Authorization: `Bearer ${token}`,
        ...(typeof body === "string"
          ? { "Content-Type": "application/json" }
          : {}),
      },
    });
    if (!r.ok) {
      const data = await r.json().catch(() => null);
      throw new Error(
        typeof data?.detail === "string"
          ? data.detail
          : "Workspace request failed.",
      );
    }
    return r;
  }
  async function submit(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Workspace request failed.");
    } finally {
      setBusy(false);
    }
  }
  const ready = docs.filter((d) => d.state === "ready").length;
  return (
    <section className="knowledge">
      <div className="knowledge-heading">
        <h2>Workspace knowledge</h2>
        <span>{ready} ready</span>
      </div>
      <nav aria-label="Knowledge">
        {ask && (
          <button
            type="button"
            aria-pressed={tab === "ask"}
            disabled={busy}
            onClick={() => {
              setTab("ask");
              setError("");
            }}
          >
            Ask
          </button>
        )}
        <button
          type="button"
          aria-pressed={tab === "documents"}
          disabled={busy}
          onClick={() => {
            setTab("documents");
            setError("");
          }}
        >
          Documents
        </button>
      </nav>
      {loadError && <p role="alert">{loadError}</p>}
      {tab === "documents" ? (
        <>
          {write && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const form = e.currentTarget;
                const data = new FormData(form);
                void submit(async () => {
                  await request("/documents", "POST", data);
                  form.reset();
                });
              }}
            >
              <label>
                Upload document
                <input
                  name="file"
                  type="file"
                  accept=".pdf,.md,.txt,.csv,.jpg,.jpeg,.png"
                  required
                  disabled={busy}
                  aria-describedby="formats"
                />
              </label>
              <small id="formats">
                PDF, PNG, JPEG, Markdown, TXT or CSV · up to 2 MiB
              </small>
              <button type="submit" disabled={busy}>
                Upload
              </button>
            </form>
          )}
          {docs.length === 0 ? (
            <p>No documents in this workspace yet.</p>
          ) : (
            <ul className="document-list">
              {docs.map((d) => (
                <li key={d.id}>
                  <div>
                    <strong>{d.name}</strong>
                    <p>
                      {d.state === "queued"
                        ? "Queued for indexing"
                        : d.state === "ready"
                          ? "Ready to ask"
                          : (d.error ?? "Indexing failed")}
                    </p>
                  </div>
                  {d.state === "ready" &&
                    /\.(pdf|jpe?g|png)$/i.test(d.name) && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() =>
                          void submit(async () => {
                            const pages: number[] = await (
                              await request(`/documents/${d.id}/pages`, "GET")
                            ).json();
                            if (!pages.length)
                              throw Error(
                                "This document has no page previews. Reindex to generate them.",
                              );
                            setPreview({ doc: d.id, page: pages[0], pages });
                          })
                        }
                      >
                        View pages
                      </button>
                    )}
                  {write && d.state !== "queued" && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        void submit(async () => {
                          await request(`/documents/${d.id}/reindex`, "POST");
                          setPreview(null);
                          setAnswer(null);
                        })
                      }
                    >
                      Reindex
                    </button>
                  )}
                  {write && (
                    <button
                      type="button"
                      disabled={busy}
                      aria-label={`Remove ${d.name}`}
                      onClick={() =>
                        void submit(async () => {
                          await request(`/documents/${d.id}`, "DELETE");
                          setAnswer(null);
                          if (preview?.doc === d.id) setPreview(null);
                        })
                      }
                    >
                      Remove
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </>
      ) : (
        <>
          {ready === 0 && (
            <p>Upload a document and wait until it is ready to ask.</p>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setAnswer(null);
              const submitter = (e.nativeEvent as SubmitEvent)
                .submitter as HTMLButtonElement | null;
              const local = submitter?.value === "local";
              void submit(async () => {
                setAnswer(
                  await (
                    await request(
                      local ? "/search" : "/ask",
                      "POST",
                      JSON.stringify({
                        question,
                        variant,
                        document_id: documentId || null,
                      }),
                    )
                  ).json(),
                );
              });
            }}
          >
            <label>
              Ask about your documents
              <textarea
                rows={3}
                required
                minLength={3}
                maxLength={500}
                value={question}
                disabled={busy}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="What caused the West warehouse delay?"
              />
            </label>
            <label>
              Search in
              <select
                value={documentId}
                onChange={(e) => setDocumentId(e.target.value)}
                disabled={busy}
              >
                <option value="">All ready documents</option>
                {docs
                  .filter((d) => d.state === "ready")
                  .map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
              </select>
            </label>
            <details>
              <summary>Retrieval settings</summary>
              <label>
                Search method
                <select
                  value={variant}
                  onChange={(e) => setVariant(e.target.value)}
                  disabled={busy}
                >
                  <option value="hybrid">Hybrid</option>
                  <option value="dense">Vector baseline</option>
                  <option value="lexical">Full-text</option>
                  <option value="reranked">Hybrid with reranking</option>
                  <option value="expanded">Expanded query</option>
                  <option value="corrective">
                    Corrective search and context
                  </option>
                </select>
              </label>
            </details>
            <button
              type="submit"
              disabled={busy || !ready || question.trim().length < 3}
            >
              {busy ? "Looking for evidence…" : "Ask question"}
            </button>
            <button
              type="submit"
              value="local"
              disabled={busy || !ready || question.trim().length < 3}
            >
              Find evidence locally
            </button>
          </form>
          {answer && (
            <article className="knowledge-answer" aria-live="polite">
              <h3>
                {answer.provider === "mock" || !answer.answer
                  ? "Retrieved evidence"
                  : "Answer"}
              </h3>
              {answer.answer && <p>{answer.answer}</p>}
              {!answer.answer && !answer.citations.length && (
                <p>No matching evidence.</p>
              )}
              {answer.retrieval && (
                <small>
                  Search: {answer.retrieval.variant}
                  {answer.retrieval.reranker !== "none"
                    ? ` · ${answer.retrieval.reranker}`
                    : ""}
                  {answer.retrieval.corrective_pass ? " · Broadened query" : ""}
                </small>
              )}
              {answer.citations.map((c) => (
                <details key={c.source}>
                  <summary>
                    [{c.source}] {c.name} · {c.location}, passage {c.ordinal}
                  </summary>
                  <blockquote>{c.excerpt}</blockquote>
                  {c.page !== null && (
                    <button
                      type="button"
                      onClick={() =>
                        setPreview({
                          doc: c.document_id,
                          page: c.page as number,
                          pages: [c.page as number],
                        })
                      }
                    >
                      Inspect {c.modality} on page {c.page}
                    </button>
                  )}
                </details>
              ))}
            </article>
          )}
        </>
      )}
      {preview && (
        <section>
          <button type="button" onClick={() => setPreview(null)}>
            Close page preview
          </button>
          {preview.pages.length > 1 && (
            <label>
              Page
              <select
                value={preview.page}
                onChange={(e) =>
                  setPreview({ ...preview, page: Number(e.target.value) })
                }
              >
                {preview.pages.map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
          )}
          <PagePreview
            key={`${preview.doc}-${preview.page}`}
            base={base}
            token={token}
            doc={preview.doc}
            page={preview.page}
            ask={ask}
          />
        </section>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
