"use client";

import { EmptyState, PageHeader } from "../../components/ui";
import { canAdmin } from "../../lib/permissions";
import { useActiveWorkspace } from "../../lib/session";
import EvaluationPanel from "../../workspaces/evaluation-panel";

export default function Page() {
  const active = useActiveWorkspace();
  if (!active || !canAdmin(active.space.role)) {
    return (
      <div className="page">
        <PageHeader title="Evaluation laboratory" />
        <EmptyState icon="shield" title="Workspace permission required">
          Select a workspace where your role has access.
        </EmptyState>
      </div>
    );
  }
  return (
    <div className="page">
      <div className="panel stack">
        <EvaluationPanel space={active.space.id} token={active.token} />
      </div>
    </div>
  );
}
