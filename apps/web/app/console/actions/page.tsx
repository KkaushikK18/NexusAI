"use client";

import { EmptyState, PageHeader } from "../../components/ui";
import { canWriteKnowledge } from "../../lib/permissions";
import { useActiveWorkspace } from "../../lib/session";
import ActionsPanel from "../../workspaces/actions-panel";

export default function Page() {
  const active = useActiveWorkspace();
  if (!active || !canWriteKnowledge(active.space.role)) {
    return (
      <div className="page">
        <PageHeader title="Controlled actions" />
        <EmptyState icon="shield" title="Workspace permission required">
          Select a workspace where your role has access.
        </EmptyState>
      </div>
    );
  }
  return (
    <div className="page">
      <div className="panel stack">
        <ActionsPanel space={active.space.id} token={active.token} />
      </div>
    </div>
  );
}
