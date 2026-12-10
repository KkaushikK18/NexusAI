"use client";

import { useCallback, useEffect, useState } from "react";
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
import { canAudit } from "../../lib/permissions";
import { useActiveWorkspace } from "../../lib/session";
import type { Audit, Tool } from "../../lib/types";

export default function ToolsPage() {
  const active = useActiveWorkspace();
  const [tools, setTools] = useState<Tool[] | null>(null);
  const [audit, setAudit] = useState<Audit[] | null>(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("");

  const auditVisible = active ? canAudit(active.space.role) : false;

  const load = useCallback(async () => {
    if (!active) return;
    const { token, space } = active;
    setError("");
    try {
      setTools(await request<Tool[]>(spacePath(space.id, "/tools"), { token }));
    } catch (cause) {
      setError(errorText(cause, "Could not load workspace tools."));
      setTools([]);
    }
    if (auditVisible) {
      try {
        setAudit(
          await request<Audit[]>(spacePath(space.id, "/tools/audit"), {
            token,
          }),
        );
      } catch {
        setAudit([]);
      }
    }
  }, [active, auditVisible]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!active) {
    return (
      <div className="page">
        <PageHeader eyebrow="Console" title="Tools" />
        <EmptyState icon="tools" title="Select a workspace">
          Tools are exposed per workspace.
        </EmptyState>
      </div>
    );
  }

  const needle = filter.trim().toLowerCase();
  const shown = (tools ?? []).filter((tool) =>
    `${tool.server} ${tool.name} ${tool.description} ${tool.capability}`
      .toLowerCase()
      .includes(needle),
  );
  const servers = [...new Set(shown.map((tool) => tool.server))];

  return (
    <div className="page">
      <PageHeader
        eyebrow="Platform"
        title="Tools"
        description="The read-only MCP tools the agent may call, and the audit records of every call made in this workspace."
        actions={
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => void load()}
          >
            <Icon name="refresh" />
            Refresh
          </button>
        }
      />

      {error ? <Alert tone="bad">{error}</Alert> : null}

      <div className="search" style={{ maxWidth: "22rem" }}>
        <Icon name="search" />
        <input
          className="input"
          placeholder="Filter tools"
          aria-label="Filter tools"
          value={filter}
          onChange={(event) => setFilter(event.target.value)}
        />
      </div>

      {tools === null ? (
        <Loading label="Discovering tools" />
      ) : shown.length === 0 ? (
        <EmptyState icon="tools" title="No tools match">
          {tools.length === 0
            ? "No MCP servers are configured for this workspace."
            : "Try another search term."}
        </EmptyState>
      ) : (
        <div className="stack-lg">
          {servers.map((server) => (
            <section key={server}>
              <SectionHead
                title={server}
                hint={`${shown.filter((tool) => tool.server === server).length} tools`}
              />
              <div className="grid grid-2">
                {shown
                  .filter((tool) => tool.server === server)
                  .map((tool) => (
                    <article
                      className="card card-pad stack-sm"
                      key={`${tool.server}-${tool.name}`}
                    >
                      <div className="row-between">
                        <span className="mono" style={{ fontWeight: 500 }}>
                          {tool.name}
                        </span>
                        <span className="badge badge-plain">
                          {tool.capability}
                        </span>
                      </div>
                      <p className="small muted">{tool.description}</p>
                    </article>
                  ))}
              </div>
            </section>
          ))}
        </div>
      )}

      <section>
        <SectionHead
          title="Audit trail"
          hint={
            auditVisible
              ? "Every call, including refused ones."
              : "Visible to administrators."
          }
        />
        {!auditVisible ? (
          <p className="small dim">
            Your role cannot read the tool audit. Ask an administrator for the
            record of a specific run.
          </p>
        ) : audit === null ? (
          <Loading label="Loading audit" />
        ) : audit.length === 0 ? (
          <EmptyState icon="shield" title="No tool calls recorded">
            Calls appear here as soon as an investigation uses a tool.
          </EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Started</th>
                  <th scope="col">Tool</th>
                  <th scope="col">Status</th>
                  <th scope="col" className="num">
                    Rows
                  </th>
                  <th scope="col">Actor</th>
                </tr>
              </thead>
              <tbody>
                {audit.slice(0, 40).map((call) => (
                  <tr key={call.id}>
                    <td className="small dim">{dateTime(call.started_at)}</td>
                    <td className="mono">
                      {call.server}.{call.tool}
                    </td>
                    <td>
                      <StatusBadge status={call.status} />
                    </td>
                    <td className="num">{call.row_count}</td>
                    <td className="small dim mono">
                      {call.actor_id.slice(0, 8)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="panel stack-sm">
        <p className="eyebrow">Policy</p>
        <p className="small muted measure">
          Tools are read-only and allow-listed. A call outside the list, or an
          argument that fails validation, is refused before it reaches the
          server and is still written to the audit trail.
        </p>
      </section>
    </div>
  );
}
