"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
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
import { canGenerate, canWriteKnowledge } from "../../lib/permissions";
import { useActiveWorkspace } from "../../lib/session";
import PagePreview from "../../workspaces/page-preview";
import type { Document } from "../../lib/types";

const ACCEPT = ".pdf,.png,.jpg,.jpeg,.md,.txt,.csv";

export default function KnowledgePage() {
  const active = useActiveWorkspace();
  const [preview, setPreview] = useState<{
    doc: string;
    page: number;
    pages: number[];
  } | null>(null);
  const [documents, setDocuments] = useState<Document[] | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const write = active ? canWriteKnowledge(active.space.role) : false;

  const load = useCallback(async () => {
    if (!active) return;
    try {
      setDocuments(
        await request<Document[]>(
          spacePath(active.space.id, "/knowledge/documents"),
          { token: active.token },
        ),
      );
    } catch (cause) {
      setError(errorText(cause, "Could not load documents."));
      setDocuments([]);
    }
  }, [active]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    const queued = documents?.some((item) => item.state === "queued");
    if (!queued) return;
    const timer = window.setTimeout(() => void load(), 4000);
    return () => window.clearTimeout(timer);
  }, [documents, load]);

  if (!active) {
    return (
      <div className="page">
        <PageHeader eyebrow="Console" title="Knowledge" />
        <EmptyState icon="knowledge" title="Select a workspace">
          Documents are indexed per workspace.
        </EmptyState>
      </div>
    );
  }

  async function upload(file: File) {
    if (!active || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const form = new FormData();
      form.append("file", file);
      const response = await fetch(
        spacePath(active.space.id, "/knowledge/documents"),
        {
          method: "POST",
          headers: { Authorization: `Bearer ${active.token}` },
          body: form,
        },
      );
      if (!response.ok) {
        const payload = (await response.json().catch(() => null)) as {
          detail?: unknown;
        } | null;
        throw new Error(
          typeof payload?.detail === "string"
            ? payload.detail
            : `Upload failed (HTTP ${response.status}).`,
        );
      }
      setNotice(`${file.name} queued for indexing.`);
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not upload the file."));
    } finally {
      setBusy(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  async function remove(doc: Document) {
    if (!active) return;
    if (
      !window.confirm(
        `Delete “${doc.name}”? Its chunks and citations stop being retrievable.`,
      )
    )
      return;
    setError("");
    try {
      const response = await fetch(
        spacePath(active.space.id, `/knowledge/documents/${doc.id}`),
        {
          method: "DELETE",
          headers: { Authorization: `Bearer ${active.token}` },
        },
      );
      if (!response.ok && response.status !== 204) {
        throw new Error(`Delete failed (HTTP ${response.status}).`);
      }
      if (preview?.doc === doc.id) setPreview(null);
      setDocuments(
        (current) => current?.filter((item) => item.id !== doc.id) ?? null,
      );
    } catch (cause) {
      setError(errorText(cause, "Could not delete the document."));
    }
  }

  async function openPages(doc: Document) {
    if (!active) return;
    setError("");
    try {
      const pages = await request<number[]>(
        spacePath(active.space.id, `/knowledge/documents/${doc.id}/pages`),
        { token: active.token },
      );
      if (!pages.length)
        throw Error(
          "No previews are available. Reindex this document to generate them.",
        );
      setPreview({ doc: doc.id, page: pages[0], pages });
    } catch (error) {
      setError(errorText(error, "Could not load page previews."));
    }
  }
  async function reindex(doc: Document) {
    if (!active || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await request(
        spacePath(active.space.id, `/knowledge/documents/${doc.id}/reindex`),
        { token: active.token, method: "POST" },
      );
      if (preview?.doc === doc.id) setPreview(null);
      setNotice(`${doc.name} queued for reindexing.`);
      await load();
    } catch (error) {
      setError(errorText(error, "Could not reindex the document."));
    } finally {
      setBusy(false);
    }
  }

  const ready = documents?.filter((item) => item.state === "ready").length ?? 0;
  const queued =
    documents?.filter((item) => item.state === "queued").length ?? 0;
  const failed =
    documents?.filter((item) => item.state === "failed").length ?? 0;

  return (
    <div className="page">
      <PageHeader
        eyebrow="Knowledge and data"
        title="Knowledge"
        description="PDF, PNG, JPEG, Markdown, TXT and CSV files, up to 2 MiB. Chunks are indexed for hybrid retrieval and cited by answers."
        actions={
          <>
            <Link
              className="btn btn-secondary"
              href="/console/workspace?tab=ask"
            >
              <Icon name="workspace" />
              Ask documents
            </Link>
            {write ? (
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => inputRef.current?.click()}
                disabled={busy}
              >
                {busy ? (
                  <Icon name="spinner" className="spin" />
                ) : (
                  <Icon name="upload" />
                )}
                Add document
              </button>
            ) : null}
          </>
        }
      />

      {error ? <Alert tone="bad">{error}</Alert> : null}
      {notice ? <Alert tone="ok">{notice}</Alert> : null}

      {write ? (
        <button
          type="button"
          className="empty"
          aria-label="Upload a document"
          onClick={() => inputRef.current?.click()}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            const file = event.dataTransfer.files[0];
            if (file) void upload(file);
          }}
          style={{
            width: "100%",
            cursor: "pointer",
            background: dragging ? "var(--accent-soft)" : "transparent",
            borderColor: dragging ? "var(--accent)" : undefined,
          }}
        >
          <Icon name="upload" size={18} className="dim" />
          <h3>Drop a file here, or choose one</h3>
          <p>
            PDF, PNG, JPEG, Markdown, TXT or CSV · up to 2 MiB · duplicates are
            ignored
          </p>
        </button>
      ) : (
        <Alert tone="warn">
          The {active.space.role} role can read and cite documents but cannot
          add or delete them. Operators and administrators can.
        </Alert>
      )}

      <input
        ref={inputRef}
        type="file"
        accept={ACCEPT}
        className="sr-only"
        tabIndex={-1}
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) void upload(file);
        }}
      />

      <section>
        <SectionHead
          title="Indexed documents"
          hint={
            documents === null
              ? "Loading"
              : `${ready} ready · ${queued} queued · ${failed} failed`
          }
          action={
            <button
              type="button"
              className="btn btn-quiet btn-sm"
              onClick={() => void load()}
            >
              <Icon name="refresh" />
              Refresh
            </button>
          }
        />
        {documents === null ? (
          <Loading label="Loading documents" />
        ) : documents.length === 0 ? (
          <EmptyState icon="knowledge" title="No documents yet">
            Add a policy, a review or an export. Answers can only cite what is
            indexed here.
          </EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Document</th>
                  <th scope="col">State</th>
                  <th scope="col">Added</th>
                  <th scope="col">Actions</th>
                </tr>
              </thead>
              <tbody>
                {documents.map((doc) => (
                  <tr key={doc.id}>
                    <td>
                      <span className="row" style={{ gap: "0.5rem" }}>
                        <Icon name="reports" size={14} className="dim" />
                        <span>{doc.name}</span>
                      </span>
                      {doc.state === "failed" && doc.error ? (
                        <span
                          className="small"
                          style={{ color: "var(--danger)" }}
                        >
                          {doc.error}
                        </span>
                      ) : null}
                    </td>
                    <td>
                      <StatusBadge status={doc.state} />
                    </td>
                    <td className="mono dim">{dateTime(doc.uploaded_at)}</td>
                    <td>
                      <div className="row">
                        {doc.state === "ready" &&
                          /\.(pdf|png|jpe?g)$/i.test(doc.name) && (
                            <button
                              type="button"
                              className="btn btn-quiet btn-sm"
                              onClick={() => void openPages(doc)}
                            >
                              View pages
                            </button>
                          )}
                        {write && doc.state !== "queued" && (
                          <button
                            type="button"
                            className="btn btn-quiet btn-sm"
                            disabled={busy}
                            onClick={() => void reindex(doc)}
                          >
                            Reindex
                          </button>
                        )}
                        {write && (
                          <button
                            type="button"
                            className="btn btn-quiet btn-sm"
                            disabled={busy}
                            onClick={() => void remove(doc)}
                          >
                            Delete
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {preview && (
        <section className="panel stack-sm">
          <div className="row">
            <button
              type="button"
              className="btn btn-quiet"
              onClick={() => setPreview(null)}
            >
              Close preview
            </button>
            {preview.pages.length > 1 && (
              <label>
                Page{" "}
                <select
                  className="select"
                  value={preview.page}
                  onChange={(e) =>
                    setPreview({ ...preview, page: Number(e.target.value) })
                  }
                >
                  {preview.pages.map((page) => (
                    <option key={page} value={page}>
                      {page}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
          <PagePreview
            key={`${preview.doc}-${preview.page}`}
            base={spacePath(active.space.id, "/knowledge")}
            token={active.token}
            doc={preview.doc}
            page={preview.page}
            ask={canGenerate(active.space.role)}
          />
        </section>
      )}
      <section className="panel stack-sm">
        <p className="eyebrow">How retrieval works</p>
        <p className="small muted measure">
          Questions run a hybrid search — keyword matching plus embedding
          similarity — reranked and, when the first pass misses, retried with a
          corrective query. Answers may cite only passages from ready documents;
          if nothing supports an answer, NexusAI says so instead of guessing.
        </p>
      </section>
    </div>
  );
}
