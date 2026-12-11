"use client";
import { sessionFetch } from "../lib/api";
import { useCallback, useEffect, useState } from "react";

type Action = {
  id: string;
  digest: string;
  status: string;
  expires_at: string;
  arguments: {
    title: string;
    department: string;
    description: string;
    priority: string;
  };
  evidence_ids: string[];
  receipt?: { ticket_id: string; recorded_at: string } | null;
  approval?: { approver: string; expires_at: string } | null;
};
type Event = { seq: number; status: string; happened_at: string };
const finalStates = new Set(["succeeded", "rejected", "expired", "failed"]);
const label = (status: string) => status.replaceAll("_", " ");

export default function ActionsPanel({ space }: { space: string }) {
  const [actions, setActions] = useState<Action[]>([]);
  const [selected, setSelected] = useState<Action | null>(null);
  const [updates, setUpdates] = useState<Event[]>([]);
  const [admin, setAdmin] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [streamError, setStreamError] = useState("");
  const path = `/api/v1/workspaces/${space}/actions`;
  const request = useCallback(
    async (suffix = "", init?: RequestInit) => {
      const response = await sessionFetch(path + suffix, {
        ...init,
        cache: "no-store",
        headers: {
          "Content-Type": "application/json",
        },
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw Error(
          typeof data.detail === "string"
            ? data.detail
            : `Action request failed (HTTP ${response.status}).`,
        );
      }
      return response.json();
    },
    [path],
  );

  const reload = useCallback(async () => {
    const list = await request();
    setActions(list.actions);
    setAdmin(list.can_approve);
  }, [request]);
  useEffect(() => {
    void reload().catch(() => setError("Could not load action proposals."));
  }, [reload]);

  const id = selected?.id;
  useEffect(() => {
    if (!id) return;
    const control = new AbortController();
    setUpdates([]);
    setStreamError("");
    async function subscribe(key: string) {
      let cursor = 0;
      while (!control.signal.aborted) {
        const response = await sessionFetch(
          `${path}/${key}/events?after=${cursor}`,
          {
            cache: "no-store",
            signal: control.signal,
          },
        );
        if (!response.ok || !response.body)
          throw Error("Could not load live action events.");
        const reader = response.body
          .pipeThrough(new TextDecoderStream())
          .getReader();
        let pending = "";
        try {
          while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            pending += value;
            let end = pending.indexOf("\n\n");
            while (end >= 0) {
              const data = pending
                .slice(0, end)
                .split("\n")
                .find((line) => line.startsWith("data: "));
              pending = pending.slice(end + 2);
              if (data) {
                const update: Event = JSON.parse(data.slice(6));
                cursor = update.seq;
                setUpdates((old) => [...old, update]);
                const fresh: Action = await request(`/${key}`, {
                  signal: control.signal,
                });
                setSelected((old) => (old?.id === key ? fresh : old));
                if (finalStates.has(update.status)) {
                  await reload();
                  return;
                }
              }
              end = pending.indexOf("\n\n");
            }
          }
        } finally {
          await reader.cancel().catch(() => {});
        }
        const fresh: Action = await request(`/${key}`, {
          signal: control.signal,
        });
        setSelected((old) => (old?.id === key ? fresh : old));
        if (finalStates.has(fresh.status)) return;
      }
    }
    void subscribe(id).catch((e) => {
      if (!control.signal.aborted) setStreamError(e.message);
    });
    return () => control.abort();
  }, [id, path, reload, request]);

  async function perform(task: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await task();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action request failed.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="grid grid-2">
      <form
        className="card card-pad stack"
        onSubmit={(event) => {
          event.preventDefault();
          const form = event.currentTarget;
          const fields = new FormData(form);
          const arguments_ = Object.fromEntries(fields.entries());
          void perform(async () => {
            const created = await request("", {
              method: "POST",
              body: JSON.stringify({
                tool: "create_business_ticket",
                arguments: arguments_,
              }),
            });
            setSelected(created);
            form.reset();
            await reload();
          });
        }}
      >
        <h2>Propose a workspace ticket</h2>
        <label className="field">
          Title
          <input
            className="input"
            name="title"
            required
            minLength={3}
            maxLength={120}
          />
        </label>
        <label className="field">
          Department
          <select className="select" name="department">
            <option value="inventory">Inventory</option>
            <option value="sales">Sales</option>
            <option value="support">Support</option>
            <option value="operations">Operations</option>
          </select>
        </label>
        <label className="field">
          Description
          <textarea
            className="textarea"
            name="description"
            required
            minLength={3}
            maxLength={1500}
          />
        </label>
        <label className="field">
          Priority
          <select className="select" name="priority" defaultValue="normal">
            <option value="low">Low</option>
            <option value="normal">Normal</option>
            <option value="high">High</option>
          </select>
        </label>
        <button type="submit" className="btn btn-primary" disabled={busy}>
          Submit for approval
        </button>
      </form>
      <section className="card card-pad stack">
        <h2>Review proposals</h2>
        {actions.length > 0 && (
          <label className="field">
            Recent proposals
            <select
              className="select"
              disabled={busy}
              value={selected?.id ?? ""}
              onChange={(event) => {
                const key = event.target.value;
                void perform(async () => setSelected(await request(`/${key}`)));
              }}
            >
              <option value="">Choose a proposal</option>
              {actions.map((action) => (
                <option key={action.id} value={action.id}>
                  {action.arguments.title} · {label(action.status)}
                </option>
              ))}
            </select>
          </label>
        )}
        {actions.length === 0 && <p className="dim">No proposals to review.</p>}
        {error && (
          <p className="alert alert-bad" role="alert">
            {error}
          </p>
        )}
        {selected && (
          <article className="stack-sm">
            <h3>{selected.arguments.title}</h3>
            <p aria-live="polite">Status · {label(selected.status)}</p>
            <p>
              {selected.arguments.department} · {selected.arguments.priority}{" "}
              priority
            </p>
            <p>{selected.arguments.description}</p>
            <p>
              Approval deadline ·{" "}
              {new Date(selected.expires_at).toLocaleString()}
            </p>
            <details>
              <summary>Proposal binding</summary>
              <code>{selected.digest}</code>
              {selected.evidence_ids.length > 0 && (
                <ul>
                  {selected.evidence_ids.map((ref) => (
                    <li key={ref}>{ref}</li>
                  ))}
                </ul>
              )}
            </details>
            {selected.approval && (
              <p>Approved by {selected.approval.approver}</p>
            )}
            {selected.status === "pending_approval" &&
              admin &&
              (["approve", "reject"] as const).map((decision) => (
                <button
                  type="button"
                  className={
                    decision === "approve"
                      ? "btn btn-primary"
                      : "btn btn-danger"
                  }
                  key={decision}
                  disabled={busy}
                  onClick={() =>
                    void perform(async () => {
                      setSelected(
                        await request(`/${selected.id}/decision`, {
                          method: "POST",
                          body: JSON.stringify({
                            digest: selected.digest,
                            decision,
                          }),
                        }),
                      );
                      await reload();
                    })
                  }
                >
                  {decision === "approve"
                    ? "Approve this ticket"
                    : "Reject proposal"}
                </button>
              ))}
            {["approved", "executing", "unknown_outcome"].includes(
              selected.status,
            ) && (
              <button
                type="button"
                className="btn btn-primary"
                disabled={busy}
                onClick={() =>
                  void perform(async () => {
                    try {
                      setSelected(
                        await request(`/${selected.id}/execute`, {
                          method: "POST",
                        }),
                      );
                    } finally {
                      setSelected(await request(`/${selected.id}`));
                      await reload();
                    }
                  })
                }
              >
                {selected.status === "approved"
                  ? "Execute approved ticket"
                  : "Resume and reconcile"}
              </button>
            )}
            {selected.receipt && (
              <p>
                Ticket receipt · <code>{selected.receipt.ticket_id}</code> ·{" "}
                {new Date(selected.receipt.recorded_at).toLocaleString()}
              </p>
            )}
            {streamError && <p role="status">{streamError}</p>}
            {updates.length > 0 && (
              <details open>
                <summary>Execution events</summary>
                <ol>
                  {updates.map((event) => (
                    <li key={event.seq}>
                      {label(event.status)} ·{" "}
                      {new Date(event.happened_at).toLocaleTimeString()}
                    </li>
                  ))}
                </ol>
              </details>
            )}
          </article>
        )}
      </section>
    </section>
  );
}
