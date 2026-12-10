"use client";

import { useEffect, useState } from "react";
import { Icon } from "../../components/icons";
import { Alert, KeyValue, PageHeader, SectionHead } from "../../components/ui";
import { request } from "../../lib/api";
import { useTheme } from "../../components/theme";
import { canGenerate } from "../../lib/permissions";
import ModelPanel from "./model-panel";
import { useSession } from "../../lib/session";

type Checks = { postgres: boolean; redis: boolean };

export default function SettingsPage() {
  const { token, space, spaces, disconnect, error } = useSession();
  const { theme, set, followSystem } = useTheme();
  const [identity, setIdentity] = useState<string | null>(null);
  const [checks, setChecks] = useState<Checks | "error" | null>(null);

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    request<{ user_id: string }>("/api/v1/me", {
      token,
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
  }, [token]);

  return (
    <div className="page">
      <PageHeader
        eyebrow="Platform"
        title="Settings"
        description="The session in this tab, the workspace it is scoped to, and the services behind it."
      />

      {error ? <Alert tone="bad">{error}</Alert> : null}

      <div className="grid grid-2">
        <section className="card card-pad stack">
          <SectionHead
            title="Session"
            hint="Access is token-based; there is no password login."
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
                "Token",
                <span className="mono" key="token">
                  {token ? `${token.slice(0, 4)}••••${token.slice(-4)}` : "—"}
                </span>,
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
              Sign out of this tab
            </button>
          </div>
        </section>

        <section className="card card-pad stack">
          <SectionHead
            title="Appearance"
            hint="The choice is stored in this browser."
          />
          <div className="row">
            <button
              type="button"
              className={`btn ${theme === "light" ? "btn-secondary" : "btn-quiet"}`}
              onClick={() => set("light")}
              aria-pressed={theme === "light"}
            >
              <Icon name="sun" />
              Light
            </button>
            <button
              type="button"
              className={`btn ${theme === "dark" ? "btn-secondary" : "btn-quiet"}`}
              onClick={() => set("dark")}
              aria-pressed={theme === "dark"}
            >
              <Icon name="moon" />
              Dark
            </button>
            <button
              type="button"
              className="btn btn-quiet"
              onClick={followSystem}
            >
              Follow system
            </button>
          </div>
          <p className="small dim">
            Colours are defined once as tokens; both themes meet WCAG AA
            contrast for body text.
          </p>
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

      {token && space && canGenerate(space.role) && (
        <ModelPanel space={space.id} token={token} />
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
