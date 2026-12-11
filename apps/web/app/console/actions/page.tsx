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
      <PageHeader
        eyebrow="Operate"
        title="Controlled actions"
        description="Propose a workspace ticket and track it through approval and execution."
      />
      <ActionsPanel space={active.space.id} />
    </div>
  );
}
