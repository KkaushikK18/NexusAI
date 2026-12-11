"use client";

import { useEffect, useState } from "react";
import { Icon } from "../../components/icons";
import { Alert, KeyValue, PageHeader, SectionHead } from "../../components/ui";
import { request } from "../../lib/api";
import { canGenerate } from "../../lib/permissions";
import InvitePanel from "./invite-panel";
import ModelPanel from "./model-panel";
import { useSession } from "../../lib/session";

type Checks = { postgres: boolean; redis: boolean };

export default function SettingsPage() {
  const { authenticated, mode, space, spaces, disconnect, error } =
    useSession();
  const [identity, setIdentity] = useState<string | null>(null);
  const [checks, setChecks] = useState<Checks | "error" | null>(null);

  useEffect(() => {
    if (!authenticated) return;
    const controller = new AbortController();
    request<{ user_id: string }>("/api/v1/me", {
      signal: controller.signal,
    })
      .then((value) => setIdentity(value.user_id))
      .catch(() => setIdentity(null));
    fetch("/ready", { cache: "no-store", signal: controller.signal })
      .then(async (response) => {
        if (![200, 503].includes(response.status)) throw new Error("probe");
        const body = (await response.json()) as { checks?: Checks };
        setChecks(body.checks ?? null);
      })
      .catch(() => {
        if (!controller.signal.aborted) setChecks("error");
      });
    return () => controller.abort();
  }, [authenticated]);

  return (
    <div className="page">
      <PageHeader
        eyebrow="Platform"
        title="Settings"
        description="The session in this tab, the workspace it is scoped to, and the services behind it."
      />

      {error ? <Alert tone="bad">{error}</Alert> : null}

      <div className="stack">
        <section className="card card-pad stack">
          <SectionHead
            title="Session"
            hint="This session is shared across tabs in this browser."
          />
          <KeyValue
            rows={[
              [
                "Identity",
                <span className="mono" key="identity">
                  {identity ?? "—"}
                </span>,
              ],
              [
                "Sign-in",
                mode === "password"
                  ? "Email and password"
                  : "Identity provider",
              ],
              [
                "Workspace",
                space ? (
                  <span key="workspace">
                    {space.name} <span className="dim">· {space.role}</span>
                  </span>
                ) : (
                  "—"
                ),
              ],
              [
                "Membership",
                `${spaces.length} workspace${spaces.length === 1 ? "" : "s"}`,
              ],
            ]}
          />
          <div>
            <button
              type="button"
              className="btn btn-danger"
              onClick={disconnect}
            >
              <Icon name="logout" />
              Sign out
            </button>
          </div>
        </section>
      </div>

      <section className="card card-pad stack">
        <SectionHead
          title="Services"
          hint="Read from the API readiness probe."
          action={
            <button
              type="button"
              className="btn btn-quiet btn-sm"
              onClick={() => window.location.reload()}
            >
              <Icon name="refresh" />
              Re-check
            </button>
          }
        />
        {checks === null ? (
          <p className="small dim">Checking…</p>
        ) : checks === "error" ? (
          <Alert tone="bad">
            The readiness probe did not answer. The API may be down; check the
            landing page status strip.
          </Alert>
        ) : (
          <div className="status-strip">
            <span className="item">
              <span
                className={`dot ${checks.postgres && checks.redis ? "dot-ok" : "dot-bad"}`}
                aria-hidden="true"
              />
              API {checks.postgres && checks.redis ? "ready" : "degraded"}
            </span>
            <span className="item">
              <span
                className={`dot ${checks.postgres ? "dot-ok" : "dot-bad"}`}
                aria-hidden="true"
              />
              PostgreSQL {checks.postgres ? "ready" : "unavailable"}
            </span>
            <span className="item">
              <span
                className={`dot ${checks.redis ? "dot-ok" : "dot-bad"}`}
                aria-hidden="true"
              />
              Redis {checks.redis ? "ready" : "unavailable"}
            </span>
          </div>
        )}
      </section>

      {mode === "password" && space?.role === "administrator" && (
        <InvitePanel key={space.id} space={space.id} />
      )}
      {authenticated && space && canGenerate(space.role) && (
        <ModelPanel space={space.id} />
      )}
      <section className="panel stack-sm">
        <p className="eyebrow">Keyboard</p>
        <p className="small muted">
          <span className="kbd">⌘K</span> or <span className="kbd">/</span>{" "}
          opens the command palette. Arrow keys move, Enter opens, Escape
          closes. Every control is reachable with Tab.
        </p>
      </section>
    </div>
  );
}
