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
import { canWriteKnowledge } from "../../lib/permissions";
import { useActiveWorkspace } from "../../lib/session";
import type { Document } from "../../lib/types";

const ACCEPT = ".pdf,.md,.markdown,.txt,.csv";

export default function KnowledgePage() {
  const active = useActiveWorkspace();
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
    if (!active) return;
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
      setDocuments(
        (current) => current?.filter((item) => item.id !== doc.id) ?? null,
      );
    } catch (cause) {
      setError(errorText(cause, "Could not delete the document."));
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
        description="PDF, Markdown, TXT and CSV files, up to 2 MiB. Chunks are indexed for hybrid retrieval and cited by answers."
        actions={
          <>
            <Link className="btn btn-secondary" href="/console/workspace">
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
            PDF, Markdown, TXT or CSV · up to 2 MiB · duplicates are ignored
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
                  {write ? <th scope="col" /> : null}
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
                    <td className="mono dim">
                      {dateTime(
                        (doc as Document & { uploaded_at?: string })
                          .uploaded_at,
                      )}
                    </td>
                    {write ? (
                      <td style={{ textAlign: "right" }}>
                        <button
                          type="button"
                          className="btn btn-quiet btn-sm"
                          onClick={() => void remove(doc)}
                        >
                          Delete
                        </button>
                      </td>
                    ) : null}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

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
