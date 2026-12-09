"use client";

import { useState } from "react";

type Tool = {
  name: string;
  server: string;
  description: string;
  capability: string;
};

type Audit = {
  id: string;
  server: string;
  tool: string;
  status: string;
  row_count: number;
  started_at: string;
};

export default function ToolsPanel({
  space,
  token,
  canAudit,
}: {
  space: string;
  token: string;
  canAudit: boolean;
}) {
  const [tools, setTools] = useState<Tool[] | null>(null);
  const [audit, setAudit] = useState<Audit[] | null>(null);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  async function load() {
    setBusy(true);
    setStatus("Loading tools…");
    const base = `/api/v1/workspaces/${space}/tools`;
    const headers = { Authorization: `Bearer ${token}` };
    try {
      const listing = await fetch(base, { headers, cache: "no-store" });
      if (!listing.ok)
        throw new Error(
          "Could not load the tool catalog. Check workspace access.",
        );
      setTools(await listing.json());
      if (canAudit) {
        const events = await fetch(`${base}/audit`, {
          headers,
          cache: "no-store",
        });
        if (!events.ok)
          throw new Error("Could not load the workspace tool audit.");
        setAudit(await events.json());
      }
      setStatus("");
    } catch (error) {
      setStatus(
        error instanceof Error
          ? error.message
          : "Could not load workspace tools.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="knowledge">
      <details
        onToggle={(event) => {
          if (event.currentTarget.open && tools === null && !busy) void load();
        }}
      >
        <summary>MCP tools</summary>
        <button disabled={busy} type="button" onClick={() => void load()}>
          Refresh tools
        </button>
        <p aria-live="polite">{status}</p>
        {tools?.length === 0 && <p>Your role has no available tools.</p>}
        {tools && tools.length > 0 && (
          <ul className="document-list">
            {tools.map((tool) => (
              <li key={tool.name}>
                <div>
                  <strong>{tool.name.replaceAll("_", " ")}</strong>
                  <p>{tool.description}</p>
                </div>
                <small>{tool.server} · read only</small>
              </li>
            ))}
          </ul>
        )}
        {audit && (
          <>
            <h3>Recent tool calls</h3>
            {audit.length === 0 ? (
              <p>Tool calls from investigations appear here.</p>
            ) : (
              <ul className="document-list">
                {audit.slice(0, 10).map((call) => (
                  <li key={call.id}>
                    <div>
                      <strong>{call.tool.replaceAll("_", " ")}</strong>
                      <p>
                        {new Date(call.started_at).toLocaleString()} ·{" "}
                        {call.row_count} records
                      </p>
                    </div>
                    <small>{call.status.replaceAll("_", " ")}</small>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </details>
    </section>
  );
}
