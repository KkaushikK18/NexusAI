"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { request, errorText } from "../lib/api";
import { useSession } from "../lib/session";
import { Brand } from "./brand";
import { Icon } from "./icons";
import { Alert } from "./ui";

export function AuthGate() {
  const { connect, connecting, error, mode, reloadSpaces } = useSession();
  const params = useSearchParams();
  const signup = params.get("auth") === "signup";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [invitation, setInvitation] = useState("");
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  useEffect(() => {
    if (!signup) return;
    const fragment = new URLSearchParams(window.location.hash.slice(1)).get(
      "invite",
    );
    if (fragment) {
      setInvitation(fragment);
      window.history.replaceState(
        null,
        "",
        window.location.pathname + window.location.search,
      );
    }
  }, [signup]);
  const pending = busy || connecting;
  return (
    <main className="access-layout">
      <aside className="access-context">
        <Brand />
        <div className="access-story">
          <p className="eyebrow">NexusAI workspace</p>
          <h2>
            The evidence
            <br /> behind the answer.
          </h2>
          <div className="access-evidence">
            <span>
              <Icon name="knowledge" /> Source passages
            </span>
            <span>
              <Icon name="data" /> Reconciled metrics
            </span>
            <span>
              <Icon name="shield" /> Approved actions
            </span>
          </div>
        </div>
        <Link href="/" className="link access-back">
          Back to home
        </Link>
      </aside>
      <section className="access-form">
        <div className="access-card">
          <h1>{signup ? "Create your account" : "Sign in to NexusAI"}</h1>
          <p>
            {signup
              ? "Use the email and invitation provided by your workspace administrator."
              : "Access your investigations, sources, and reports."}
          </p>
          {(failure || error) && <Alert tone="bad">{failure || error}</Alert>}
          {mode === "password" && (
            <form
              className="stack"
              onSubmit={(event) => {
                event.preventDefault();
                setFailure("");
                if (!signup) {
                  void connect({ email, password }).finally(() =>
                    setPassword(""),
                  );
                  return;
                }
                setBusy(true);
                void request("/api/v1/session/signup", {
                  method: "POST",
                  body: { email, password, invitation: invitation.trim() },
                })
                  .then(() => {
                    window.history.replaceState(null, "", "/console");
                    return reloadSpaces();
                  })
                  .catch((cause) =>
                    setFailure(
                      errorText(cause, "Could not create your account."),
                    ),
                  )
                  .finally(() => {
                    setBusy(false);
                    setPassword("");
                  });
              }}
            >
              <div className="field">
                <label htmlFor="access-email">Email</label>
                <input
                  className="input"
                  id="access-email"
                  type="email"
                  autoComplete="username"
                  required
                  maxLength={254}
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  disabled={pending}
                />
              </div>
              {signup && (
                <div className="field">
                  <label htmlFor="access-invite">Invitation code</label>
                  <input
                    className="input"
                    id="access-invite"
                    value={invitation}
                    onChange={(event) => setInvitation(event.target.value)}
                    autoComplete="off"
                    spellCheck={false}
                    required
                    minLength={43}
                    maxLength={43}
                    disabled={pending}
                  />
                </div>
              )}
              <div className="field">
                <label htmlFor="access-password">Password</label>
                <div className="access-password">
                  <input
                    className="input"
                    id="access-password"
                    type={visible ? "text" : "password"}
                    autoComplete={signup ? "new-password" : "current-password"}
                    required
                    minLength={signup ? 14 : 1}
                    maxLength={256}
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    disabled={pending}
                    aria-describedby={signup ? "password-hint" : undefined}
                  />
                  <button
                    type="button"
                    className="btn btn-quiet btn-sm"
                    aria-pressed={visible}
                    onClick={() => setVisible((current) => !current)}
                  >
                    {visible ? "Hide" : "Show"}
                  </button>
                </div>
                {signup && (
                  <small id="password-hint" className="field-hint">
                    At least 14 characters.
                  </small>
                )}
              </div>
              <button
                type="submit"
                className="btn btn-primary btn-block"
                disabled={pending}
              >
                {pending
                  ? "Please wait…"
                  : signup
                    ? "Create account"
                    : "Sign in"}
                <Icon name="arrow" />
              </button>
            </form>
          )}
          {mode === "oidc" && (
            <button
              type="button"
              className="btn btn-primary btn-block"
              onClick={() => void connect()}
            >
              Sign in with your organization
            </button>
          )}
          {mode === "unavailable" && (
            <Alert tone="warn">
              Browser sign-in is unavailable on this installation.
            </Alert>
          )}
          {mode === "password" && (
            <p className="access-alternate">
              {signup ? (
                <>
                  Already have an account?{" "}
                  <Link className="link" href="/login">
                    Sign in
                  </Link>
                </>
              ) : (
                <>
                  Have a workspace invitation?{" "}
                  <Link className="link" href="/signup">
                    Create an account
                  </Link>
                </>
              )}
            </p>
          )}
        </div>
      </section>
    </main>
  );
}
