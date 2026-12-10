"use client";
import { useState } from "react";
import ActionsPanel from "./actions-panel";
import AnalyticsPanel from "./analytics-panel";
import EvaluationPanel from "./evaluation-panel";
import InvestigationPanel from "./investigation-panel";
import KnowledgePanel from "./knowledge-panel";
import MemoryPanel from "./memory-panel";
import ModelPanel from "./model-panel";
import ResearchPanel from "./research-panel";
import ToolsPanel from "./tools-panel";
import WorkflowPanel from "./workflow-panel";
type Space = { id: string; name: string; role: string };
type Sales = { month: string; orders: number; gross_cents: number };

export default function Workspaces() {
  const [token, setToken] = useState("");
  const [spaces, setSpaces] = useState<Space[] | null>(null);
  const [selected, setSelected] = useState("");
  const [sales, setSales] = useState<Sales[]>([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  async function load(id?: string) {
    setBusy(true);
    setMessage("");
    setSales([]);
    setSelected(id ?? "");
    try {
      const response = await fetch(
        id ? `/api/v1/workspaces/${id}/sales` : "/api/v1/workspaces",
        { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
      );
      if (!response.ok) {
        if (response.status === 401) setSpaces(null);
        throw new Error(
          response.status === 401
            ? "Your token is invalid or expired."
            : response.status === 403
              ? "Your role can view this workspace. Sales reporting requires analyst access."
              : "Workspace request failed.",
        );
      }
      const rows = await response.json();
      if (id) {
        setSales(rows);
        if (!rows.length) setMessage("No sales records in this workspace.");
      } else {
        setSpaces(rows);
        if (!rows.length) setMessage("Your account has no workspaces yet.");
      }
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "Request failed.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <main>
      <header>NexusAI</header>
      <section>
        <h1>Workspaces</h1>
        {spaces === null ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void load();
            }}
          >
            <label>
              Access token
              <input
                required
                type="password"
                autoComplete="off"
                value={token}
                onChange={(e) => setToken(e.target.value)}
              />
            </label>
            <button disabled={busy} type="submit">
              Open workspaces
            </button>
          </form>
        ) : (
          <>
            <label>
              Workspace
              <select
                value={selected}
                disabled={busy}
                onChange={(e) => void load(e.target.value)}
              >
                <option value="" disabled>
                  Select a workspace
                </option>
                {spaces.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} · {s.role}
                  </option>
                ))}
              </select>
            </label>
            {spaces
              .filter((s) => s.id === selected)
              .map((s) => (
                <KnowledgePanel
                  key={s.id}
                  space={s.id}
                  token={token}
                  ask={s.role !== "viewer"}
                  write={["administrator", "operator"].includes(s.role)}
                />
              ))}
            {selected &&
              spaces.some((s) => s.id === selected && s.role !== "viewer") && (
                <InvestigationPanel
                  key={selected}
                  space={selected}
                  token={token}
                />
              )}
            {spaces
              .filter((s) => s.id === selected)
              .map((s) => (
                <ToolsPanel
                  key={s.id}
                  space={s.id}
                  token={token}
                  canAudit={s.role === "administrator"}
                />
              ))}
            {selected &&
              spaces.some((s) => s.id === selected && s.role !== "viewer") && (
                <WorkflowPanel key={selected} space={selected} token={token} />
              )}
            {selected &&
              spaces.some((s) => s.id === selected && s.role !== "viewer") && (
                <div key={selected}>
                  {spaces.some(
                    (s) =>
                      s.id === selected &&
                      ["operator", "administrator"].includes(s.role),
                  ) && <ActionsPanel space={selected} token={token} />}
                  {spaces.some(
                    (s) => s.id === selected && s.role === "administrator",
                  ) && <EvaluationPanel space={selected} token={token} />}
                  <MemoryPanel
                    space={selected}
                    token={token}
                    admin={spaces.some(
                      (s) => s.id === selected && s.role === "administrator",
                    )}
                  />
                  <ResearchPanel space={selected} token={token} />
                  <AnalyticsPanel space={selected} token={token} />
                </div>
              )}
            {sales.length > 0 && (
              <table>
                <caption>Monthly gross sales</caption>
                <thead>
                  <tr>
                    <th>Month</th>
                    <th>Orders</th>
                    <th>Gross sales</th>
                  </tr>
                </thead>
                <tbody>
                  {sales.map((row) => (
                    <tr key={row.month}>
                      <td>{row.month.slice(0, 7)}</td>
                      <td>{row.orders}</td>
                      <td>
                        {(row.gross_cents / 100).toLocaleString("en-US", {
                          style: "currency",
                          currency: "USD",
                        })}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {selected &&
              spaces.some((s) => s.id === selected && s.role !== "viewer") && (
                <ModelPanel key={selected} space={selected} token={token} />
              )}
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setToken("");
                setSpaces(null);
                setSelected("");
                setSales([]);
                setMessage("");
              }}
            >
              Sign out
            </button>
          </>
        )}
        <p aria-live="polite">{busy ? "Loading…" : message}</p>
      </section>
    </main>
  );
}
