"use client";
import { useCallback, useEffect, useState } from "react";

type Kind = "conversation" | "episodic" | "semantic" | "procedural";
type Entry = {
  id: string;
  kind: Kind;
  content: string;
  provenance: string;
  shared: boolean;
  expires_at: string;
  invalidated_at: string | null;
  verification: string;
};
type Report = {
  id: string;
  objective: string;
  claims?: { finding: string; status: string }[];
};
type Result = {
  items: { id: string; kind: string; text: string }[];
  estimated_tokens: number;
  budget: number;
};

export default function MemoryPanel({
  space,
  token,
  admin,
}: {
  space: string;
  token: string;
  admin: boolean;
}) {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [reports, setReports] = useState<Report[]>([]);
  const [templates, setTemplates] = useState<Record<string, string>>({});
  const [report, setReport] = useState<Report | null>(null);
  const [kind, setKind] = useState<Kind>("conversation");
  const [draft, setDraft] = useState("");
  const [template, setTemplate] = useState("");
  const [claim, setClaim] = useState("");
  const [shared, setShared] = useState(false);
  const [days, setDays] = useState(30);
  const [editing, setEditing] = useState<string | null>(null);
  const [objective, setObjective] = useState("");
  const [budget, setBudget] = useState(768);
  const [result, setResult] = useState<Result | null>(null);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const prefix = `/api/v1/workspaces/${space}`;
  const request = useCallback(
    async (path: string, init?: RequestInit) => {
      const r = await fetch(prefix + path, {
        ...init,
        cache: "no-store",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
      });
      if (!r.ok) {
        const detail = (await r.json().catch(() => ({}))).detail;
        throw Error(
          typeof detail === "string"
            ? detail
            : `Request failed (HTTP ${r.status}).`,
        );
      }
      return r.status === 204 ? null : r.json();
    },
    [prefix, token],
  );
  useEffect(() => {
    let live = true;
    Promise.all([request("/memory"), request("/memory/templates")])
      .then(([list, approved]) => {
        if (live) {
          setEntries(list);
          setTemplates(approved);
        }
      })
      .catch(() => {
        if (live) setStatus("Saved memory could not be loaded.");
      });
    return () => {
      live = false;
    };
  }, [request]);

  async function act(task: () => Promise<void>) {
    setBusy(true);
    setStatus("");
    try {
      await task();
    } catch (error) {
      setStatus(
        error instanceof Error ? error.message : "Memory request failed.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <section>
      <h2>Workspace memory</h2>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void act(async () => {
            await request(editing ? `/memory/${editing}` : "/memory", {
              method: editing ? "PUT" : "POST",
              body: JSON.stringify({
                kind,
                note: draft,
                template,
                report_id: report?.id,
                claim_index: Number(claim),
                days,
                shared: kind === "procedural" && shared,
              }),
            });
            setEntries(await request("/memory"));
            setEditing(null);
            setDraft("");
            setResult(null);
            setStatus("Memory saved.");
          });
        }}
      >
        <label>
          Memory type
          <select
            value={kind}
            onChange={(e) => {
              const type = e.target.value as Kind;
              setKind(type);
              setReport(null);
              setClaim("");
              if (type === "episodic" || type === "semantic")
                void act(async () => setReports(await request("/research")));
            }}
          >
            <option value="conversation">Conversation note</option>
            <option value="episodic">Research outcome</option>
            <option value="semantic">Supported research claim</option>
            <option value="procedural">Approved procedure</option>
          </select>
        </label>
        {kind === "conversation" && (
          <label>
            Conversation note
            <textarea
              required
              maxLength={1800}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
            />
          </label>
        )}
        {kind === "procedural" && (
          <>
            <label>
              Procedure
              <select
                required
                value={template}
                onChange={(e) => setTemplate(e.target.value)}
              >
                <option value="">Choose a procedure</option>
                {Object.entries(templates).map(([key, value]) => (
                  <option key={key} value={key}>
                    {value}
                  </option>
                ))}
              </select>
            </label>
            {admin && (
              <label>
                <input
                  type="checkbox"
                  checked={shared}
                  onChange={(e) => setShared(e.target.checked)}
                />{" "}
                Share with workspace analysts
              </label>
            )}
          </>
        )}
        {(kind === "episodic" || kind === "semantic") && (
          <label>
            Research report
            <select
              required
              value={report?.id ?? ""}
              onChange={(e) => {
                const id = e.target.value;
                setClaim("");
                void act(async () =>
                  setReport(await request(`/research/${id}`)),
                );
              }}
            >
              <option value="">Choose a saved report</option>
              {reports.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.objective}
                </option>
              ))}
            </select>
          </label>
        )}
        {kind === "semantic" && report && (
          <label>
            Supported claim
            <select
              required
              value={claim}
              onChange={(e) => setClaim(e.target.value)}
            >
              <option value="">Choose a claim</option>
              {report.claims?.map(
                (c, i) =>
                  c.status === "supported" && (
                    <option key={c.finding} value={String(i)}>
                      {c.finding}
                    </option>
                  ),
              )}
            </select>
          </label>
        )}
        <label>
          Expires after (days)
          <input
            type="number"
            min={1}
            max={365}
            required
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
          />
        </label>
        <button type="submit" disabled={busy}>
          {editing ? "Save replacement" : "Save memory"}
        </button>
        {editing && (
          <button type="button" onClick={() => setEditing(null)}>
            Cancel replacement
          </button>
        )}
      </form>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void act(async () =>
            setResult(
              await request("/memory/recall", {
                method: "POST",
                body: JSON.stringify({ objective, budget }),
              }),
            ),
          );
        }}
      >
        <label>
          Recall objective
          <input
            required
            minLength={3}
            maxLength={700}
            value={objective}
            onChange={(e) => setObjective(e.target.value)}
          />
        </label>
        <label>
          Estimated token budget
          <input
            required
            type="number"
            min={2}
            max={2400}
            value={budget}
            onChange={(e) => setBudget(Number(e.target.value))}
          />
        </label>
        <button type="submit" disabled={busy}>
          Preview recalled context
        </button>
      </form>
      {result && (
        <>
          <p>
            {result.estimated_tokens} / {result.budget} estimated tokens ·{" "}
            {result.items.length} recalled
          </p>
          <ul>
            {result.items.map((item) => (
              <li key={item.id}>
                {item.kind} · {item.text}
              </li>
            ))}
          </ul>
        </>
      )}
      <p role="status">{busy ? "Working…" : status}</p>
      {entries.length > 0 && (
        <details>
          <summary>Manage saved entries ({entries.length})</summary>
          <ul>
            {entries.map((entry) => (
              <li key={entry.id}>
                <strong>{entry.kind}</strong> · {entry.verification} ·{" "}
                {entry.shared ? "Workspace" : "Private"}
                <p>{entry.content}</p>
                <small>
                  {entry.provenance} ·{" "}
                  {entry.invalidated_at
                    ? "Invalidated"
                    : `Expires ${new Date(entry.expires_at).toLocaleDateString()}`}
                </small>
                <div>
                  {(!entry.shared || admin) && (
                    <>
                      {!entry.invalidated_at && (
                        <>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => {
                              setEditing(entry.id);
                              setKind("conversation");
                              setDraft(
                                entry.kind === "conversation"
                                  ? entry.content
                                  : "",
                              );
                              setShared(entry.shared);
                              setReport(null);
                              setClaim("");
                            }}
                          >
                            Replace
                          </button>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() =>
                              void act(async () => {
                                await request(
                                  `/memory/${entry.id}/invalidate`,
                                  { method: "POST" },
                                );
                                setEntries(await request("/memory"));
                                setResult(null);
                              })
                            }
                          >
                            Invalidate
                          </button>
                        </>
                      )}
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => {
                          if (window.confirm("Delete this memory permanently?"))
                            void act(async () => {
                              await request(`/memory/${entry.id}`, {
                                method: "DELETE",
                              });
                              setEntries(await request("/memory"));
                              setResult(null);
                            });
                        }}
                      >
                        Delete
                      </button>
                    </>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}
