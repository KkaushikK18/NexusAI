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
      <PageHeader
        eyebrow="Platform"
        title="Evaluation laboratory"
        description="Review benchmark results and compare them with the project baseline."
      />
      <EvaluationPanel space={active.space.id} />
    </div>
  );
}
