"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Icon } from "../../components/icons";
import {
  Alert,
  EmptyState,
  Loading,
  PageHeader,
  SectionHead,
  Tabs,
} from "../../components/ui";
import { errorText, request, spacePath } from "../../lib/api";
import { count, dateTime } from "../../lib/format";
import { canAdmin, canGenerate } from "../../lib/permissions";
import { useActiveWorkspace } from "../../lib/session";
import type {
  MemoryEntry,
  MemoryKind,
  RecallSelection,
  ReportSummary,
  ResearchReport,
} from "../../lib/types";

const KINDS: { value: MemoryKind; label: string }[] = [
  { value: "conversation", label: "Conversation — a note you supply" },
  { value: "procedural", label: "Procedural — an approved template" },
  { value: "episodic", label: "Episodic — a past investigation outcome" },
  { value: "semantic", label: "Semantic — a supported claim" },
];

export default function MemoryPage() {
  const active = useActiveWorkspace();
  const [editing, setEditing] = useState<string | null>(null);
  const [tab, setTab] = useState("entries");
  const [entries, setEntries] = useState<MemoryEntry[] | null>(null);
  const [templates, setTemplates] = useState<Record<string, string>>({});
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [reportDetail, setReportDetail] = useState<ResearchReport | null>(null);
  const [kind, setKind] = useState<MemoryKind>("conversation");
  const [note, setNote] = useState("");
  const [template, setTemplate] = useState("");
  const [reportId, setReportId] = useState("");
  const [claimIndex, setClaimIndex] = useState(0);
  const [days, setDays] = useState(30);
  const [shared, setShared] = useState(false);
  const [objective, setObjective] = useState("");
  const [budget, setBudget] = useState(768);
  const [strategy, setStrategy] = useState("hybrid");
  const [recall, setRecall] = useState<RecallSelection | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const generate = active ? canGenerate(active.space.role) : false;
  const admin = active ? canAdmin(active.space.role) : false;

  const load = useCallback(async () => {
    if (!active || !generate) return;
    try {
      setEntries(
        await request<MemoryEntry[]>(spacePath(active.space.id, "/memory"), {
          token: active.token,
        }),
      );
    } catch (cause) {
      setError(errorText(cause, "Could not load memory entries."));
      setEntries([]);
    }
  }, [active, generate]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!active || !generate) return;
    const { token, space } = active;
    request<Record<string, string>>(spacePath(space.id, "/memory/templates"), {
      token,
    })
      .then((value) => {
        setTemplates(value);
        setTemplate((current) => current || Object.keys(value)[0] || "");
      })
      .catch(() => setTemplates({}));
    request<ReportSummary[]>(spacePath(space.id, "/research"), { token })
      .then((list) => setReports(list))
      .catch(() => setReports([]));
  }, [active, generate]);

  useEffect(() => {
    if (!active || !reportId) {
      setReportDetail(null);
      return;
    }
    const controller = new AbortController();
    request<ResearchReport>(
      spacePath(active.space.id, `/research/${reportId}`),
      {
        token: active.token,
        signal: controller.signal,
      },
    )
      .then(setReportDetail)
      .catch(() => setReportDetail(null));
    return () => controller.abort();
  }, [active, reportId]);

  if (!active) {
    return (
      <div className="page">
        <PageHeader eyebrow="Console" title="Memory" />
        <EmptyState icon="memory" title="Select a workspace">
          Memory is scoped to a workspace.
        </EmptyState>
      </div>
    );
  }

  const selectedReport =
    reportDetail && reportDetail.id === reportId ? reportDetail : null;
  const supportedClaims =
    selectedReport?.claims
      .map((claim, index) => ({ claim, index }))
      .filter((entry) => entry.claim.status === "supported") ?? [];

  if (!generate) {
    return (
      <div className="page">
        <PageHeader title="Memory" />
        <EmptyState icon="memory" title="Analyst access required">
          Workspace memory is available to analysts and operators.
        </EmptyState>
      </div>
    );
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!active) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const body: Record<string, unknown> = {
        kind,
        days,
        shared: admin && kind === "procedural" ? shared : false,
      };
      if (kind === "conversation") body.note = note.trim();
      if (kind === "procedural") body.template = template;
      if (kind === "episodic" || kind === "semantic") {
        body.report_id = reportId;
        body.claim_index = supportedClaims.some(
          (item) => item.index === claimIndex,
        )
          ? claimIndex
          : (supportedClaims[0]?.index ?? 0);
      }
      await request<{ id: string }>(
        spacePath(active.space.id, editing ? `/memory/${editing}` : "/memory"),
        {
          token: active.token,
          method: editing ? "PUT" : "POST",
          body,
        },
      );
      setNotice(editing ? "Memory replaced." : "Memory saved.");
      setEditing(null);
      setRecall(null);
      setNote("");
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not save memory."));
    } finally {
      setBusy(false);
    }
  }

  async function invalidate(entry: MemoryEntry) {
    if (!active) return;
    setError("");
    try {
      const response = await fetch(
        spacePath(active.space.id, `/memory/${entry.id}/invalidate`),
        {
          method: "POST",
          headers: { Authorization: `Bearer ${active.token}` },
        },
      );
      if (!response.ok)
        throw new Error(`Invalidate failed (HTTP ${response.status}).`);
      setRecall(null);
      setEntries(
        (current) =>
          current?.map((item) =>
            item.id === entry.id
              ? { ...item, invalidated_at: new Date().toISOString() }
              : item,
          ) ?? null,
      );
    } catch (cause) {
      setError(errorText(cause, "Could not invalidate the entry."));
    }
  }

  async function remove(entry: MemoryEntry) {
    if (!active || !window.confirm("Delete this memory permanently?")) return;
    setError("");
    try {
      await request(spacePath(active.space.id, `/memory/${entry.id}`), {
        token: active.token,
        method: "DELETE",
      });
      setRecall(null);
      await load();
    } catch (error) {
      setError(errorText(error, "Could not delete memory."));
    }
  }

  function edit(entry: MemoryEntry) {
    setEditing(entry.id);
    setKind(entry.kind);
    setNote(entry.kind === "conversation" ? entry.content : "");
    setShared(entry.shared);
    setReportId("");
    setClaimIndex(0);
    setTab("add");
  }

  async function recallItems(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!active) return;
    setBusy(true);
    setError("");
    setRecall(null);
    try {
      setRecall(
        await request<RecallSelection>(
          spacePath(active.space.id, "/memory/recall"),
          {
            token: active.token,
            method: "POST",
            body: { objective: objective.trim(), budget, strategy },
          },
        ),
      );
    } catch (cause) {
      setError(errorText(cause, "Could not select memory for that objective."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Knowledge and data"
        title="Memory"
        description="What the workspace carries between runs. Each entry records where it came from and when it expires."
      />

      {error ? <Alert tone="bad">{error}</Alert> : null}
      {notice ? <Alert tone="ok">{notice}</Alert> : null}

      <Tabs
        label="Memory sections"
        value={tab}
        onChange={setTab}
        items={[
          { id: "entries", label: "Entries" },
          { id: "add", label: "Add memory" },
          { id: "recall", label: "Recall preview" },
        ]}
      />

      {tab === "entries" ? (
        <section role="tabpanel">
          <SectionHead
            title="Stored entries"
            hint="Expired and invalidated entries are kept for audit but never recalled."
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
          {entries === null ? (
            <Loading label="Loading memory" />
          ) : entries.length === 0 ? (
            <EmptyState icon="memory" title="Memory is empty">
              Add a note, approve a procedure or capture a supported claim.
            </EmptyState>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">Kind</th>
                    <th scope="col">Content</th>
                    <th scope="col">Provenance</th>
                    <th scope="col">Expires</th>
                    <th scope="col">State</th>
                    <th scope="col" />
                  </tr>
                </thead>
                <tbody>
                  {entries.map((entry) => {
                    const expired = new Date(entry.expires_at) <= new Date();
                    const dead = Boolean(entry.invalidated_at) || expired;
                    return (
                      <tr key={entry.id}>
                        <td>
                          <span className="badge badge-plain">
                            {entry.kind}
                          </span>
                          {entry.shared ? (
                            <span
                              className="badge badge-accent"
                              style={{ marginLeft: "0.25rem" }}
                            >
                              shared
                            </span>
                          ) : null}
                        </td>
                        <td style={{ maxWidth: "26rem" }}>{entry.content}</td>
                        <td className="small dim mono">{entry.provenance}</td>
                        <td className="small dim">
                          {dateTime(entry.expires_at)}
                        </td>
                        <td className="small dim">
                          {entry.invalidated_at
                            ? "invalidated"
                            : expired
                              ? "expired"
                              : entry.verification}
                        </td>
                        <td style={{ textAlign: "right" }}>
                          {(!entry.shared || admin) && (
                            <div className="row">
                              {!entry.invalidated_at && (
                                <button
                                  type="button"
                                  className="btn btn-quiet btn-sm"
                                  onClick={() => edit(entry)}
                                >
                                  Replace
                                </button>
                              )}
                              {!dead && (
                                <button
                                  type="button"
                                  className="btn btn-quiet btn-sm"
                                  onClick={() => void invalidate(entry)}
                                >
                                  Invalidate
                                </button>
                              )}
                              <button
                                type="button"
                                className="btn btn-quiet btn-sm"
                                onClick={() => void remove(entry)}
                              >
                                Delete
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      ) : null}

      {tab === "add" ? (
        <section role="tabpanel">
          {generate ? (
            <form className="card card-pad stack" onSubmit={save}>
              {editing && (
                <button
                  type="button"
                  className="btn btn-quiet"
                  onClick={() => {
                    setEditing(null);
                    setNote("");
                  }}
                >
                  Cancel replacement
                </button>
              )}
              <SectionHead
                title={editing ? "Replace entry" : "New entry"}
                hint="Only approved procedures can be shared with the workspace."
              />
              <div className="grid grid-2">
                <div className="field">
                  <label htmlFor="memory-kind">Kind</label>
                  <select
                    id="memory-kind"
                    className="select"
                    value={kind}
                    onChange={(event) =>
                      setKind(event.target.value as MemoryKind)
                    }
                  >
                    {KINDS.map((item) => (
                      <option key={item.value} value={item.value}>
                        {item.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="memory-days">Retention (days)</label>
                  <input
                    id="memory-days"
                    className="input"
                    type="number"
                    min={1}
                    max={365}
                    value={days}
                    onChange={(event) => setDays(Number(event.target.value))}
                  />
                </div>
              </div>

              {kind === "conversation" ? (
                <div className="field">
                  <label htmlFor="memory-note">Note</label>
                  <textarea
                    id="memory-note"
                    className="textarea"
                    maxLength={1800}
                    value={note}
                    onChange={(event) => setNote(event.target.value)}
                    placeholder="A fact the next run should know, in your own words."
                  />
                </div>
              ) : null}

              {kind === "procedural" ? (
                <div className="field">
                  <label htmlFor="memory-template">Approved template</label>
                  <select
                    id="memory-template"
                    className="select"
                    value={template}
                    onChange={(event) => setTemplate(event.target.value)}
                  >
                    {Object.keys(templates).map((name) => (
                      <option key={name} value={name}>
                        {name}
                      </option>
                    ))}
                  </select>
                  {template && templates[template] ? (
                    <p className="field-hint">{templates[template]}</p>
                  ) : null}
                </div>
              ) : null}

              {kind === "episodic" || kind === "semantic" ? (
                <div className="field">
                  <label htmlFor="memory-report">Source report</label>
                  <select
                    id="memory-report"
                    className="select"
                    value={reportId}
                    onChange={(event) => {
                      setReportId(event.target.value);
                      setClaimIndex(0);
                    }}
                  >
                    <option value="">Select a saved report</option>
                    {reports.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.objective}
                      </option>
                    ))}
                  </select>
                  {kind === "semantic" ? (
                    supportedClaims.length > 0 ? (
                      <div className="field" style={{ marginTop: "0.5rem" }}>
                        <label htmlFor="memory-claim">Supported claim</label>
                        <select
                          id="memory-claim"
                          className="select"
                          value={
                            supportedClaims.some(
                              (item) => item.index === claimIndex,
                            )
                              ? claimIndex
                              : supportedClaims[0].index
                          }
                          onChange={(event) =>
                            setClaimIndex(Number(event.target.value))
                          }
                        >
                          {supportedClaims.map((entry) => (
                            <option key={entry.index} value={entry.index}>
                              {entry.claim.finding}
                            </option>
                          ))}
                        </select>
                      </div>
                    ) : (
                      <p className="field-hint">
                        {reportId
                          ? "This report has no supported claims to capture."
                          : "Select a report with a supported, cited claim."}
                      </p>
                    )
                  ) : null}
                </div>
              ) : null}

              {admin && kind === "procedural" ? (
                <label className="check">
                  <input
                    type="checkbox"
                    checked={shared}
                    onChange={(event) => setShared(event.target.checked)}
                  />
                  Share this procedure with eligible workspace members
                </label>
              ) : null}

              <div className="row">
                <span className="small dim">
                  {editing
                    ? "Saving invalidates the original entry."
                    : "This creates a new entry."}
                </span>
                <button
                  type="submit"
                  className="btn btn-primary"
                  style={{ marginLeft: "auto" }}
                  disabled={busy}
                >
                  <Icon name="plus" />
                  {editing ? "Save replacement" : "Save memory"}
                </button>
              </div>
            </form>
          ) : (
            <Alert tone="warn">The viewer role cannot write memory.</Alert>
          )}
        </section>
      ) : null}

      {tab === "recall" ? (
        <section role="tabpanel" className="stack">
          <form className="card card-pad stack" onSubmit={recallItems}>
            <SectionHead
              title="What would this objective recall?"
              hint="Runs the same selection the agent uses, without calling a model."
            />
            <div className="field">
              <label htmlFor="recall-objective">Objective</label>
              <input
                id="recall-objective"
                className="input"
                maxLength={700}
                value={objective}
                onChange={(event) => setObjective(event.target.value)}
                placeholder="e.g. Review inventory stockouts in the north"
              />
            </div>
            <div className="row">
              <div className="field">
                <label htmlFor="recall-budget">Token budget</label>
                <input
                  id="recall-budget"
                  className="input"
                  type="number"
                  min={2}
                  max={2400}
                  value={budget}
                  onChange={(event) => setBudget(Number(event.target.value))}
                />
              </div>
              <div className="field">
                <label htmlFor="recall-strategy">Strategy</label>
                <select
                  id="recall-strategy"
                  className="select"
                  value={strategy}
                  onChange={(event) => setStrategy(event.target.value)}
                >
                  <option value="hybrid">Hybrid</option>
                  <option value="retrieval">Relevant entries</option>
                  <option value="summary">Extractive summary</option>
                  <option value="recent">Recent entries</option>
                  <option value="full">Full entries</option>
                </select>
              </div>
              <button
                type="submit"
                className="btn btn-primary"
                style={{ alignSelf: "flex-end" }}
                disabled={busy || objective.trim().length < 3}
              >
                Preview
              </button>
            </div>
          </form>

          {recall ? (
            <div className="card card-pad stack-sm">
              <div className="row-between">
                <p className="eyebrow">Selection</p>
                <span className="small dim">
                  {count(recall.estimated_tokens)} of {count(recall.budget)}{" "}
                  tokens · {recall.strategy}
                </span>
              </div>
              {recall.items.length === 0 ? (
                <p className="small dim">
                  Nothing would be recalled: no entry is current and relevant
                  enough for this objective.
                </p>
              ) : (
                <ul
                  className="stack-sm"
                  style={{ listStyle: "none", padding: 0, margin: 0 }}
                >
                  {recall.items.map((item) => (
                    <li key={item.id} className="panel">
                      <span className="badge badge-plain">{item.kind}</span>
                      <p className="small" style={{ marginTop: "0.25rem" }}>
                        {item.text}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
