"use client";

import { useState } from "react";
import { Alert, SectionHead } from "../../components/ui";
import { errorText, request, spacePath } from "../../lib/api";

export default function InvitePanel({ space }: { space: string }) {
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("viewer");
  const [link, setLink] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  return (
    <section className="card card-pad stack">
      <SectionHead
        title="Invite a member"
        hint="The link expires in 24 hours and can be used once by the invited email."
      />
      <form
        className="invite-form"
        onSubmit={(event) => {
          event.preventDefault();
          setBusy(true);
          setError("");
          setLink("");
          setCopied(false);
          void request<{ code: string }>(spacePath(space, "/invites"), {
            method: "POST",
            body: { email, role },
          })
            .then((result) =>
              setLink(
                `${window.location.origin}/console?auth=signup#invite=${result.code}`,
              ),
            )
            .catch((cause) =>
              setError(errorText(cause, "Could not create the invitation.")),
            )
            .finally(() => setBusy(false));
        }}
      >
        <label className="field">
          Email
          <input
            className="input"
            required
            disabled={busy}
            type="email"
            maxLength={254}
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </label>
        <label className="field">
          Workspace role
          <select
            className="select"
            value={role}
            disabled={busy}
            onChange={(event) => setRole(event.target.value)}
          >
            <option value="viewer">Viewer</option>
            <option value="analyst">Analyst</option>
            <option value="operator">Operator</option>
            <option value="administrator">Administrator</option>
          </select>
        </label>
        <button type="submit" className="btn btn-primary" disabled={busy}>
          {busy ? "Creating…" : "Create invitation"}
        </button>
      </form>
      {link && (
        <div className="row">
          <input
            className="input"
            aria-label="Invitation link"
            value={link}
            readOnly
          />
          <button
            className="btn btn-secondary"
            type="button"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(link);
                setCopied(true);
                setError("");
              } catch {
                setError("Select the link and copy it manually.");
              }
            }}
          >
            {copied ? "Copied" : "Copy link"}
          </button>
        </div>
      )}
      {error && <Alert tone="bad">{error}</Alert>}
    </section>
  );
}
