export const dynamic = "force-dynamic";

async function readChecks(): Promise<Record<string, boolean> | null> {
  try {
    const response = await fetch(
      new URL("/ready", process.env.NEXUS_API_URL ?? "http://127.0.0.1:8001"),
      { cache: "no-store", signal: AbortSignal.timeout(3500) },
    );
    if (![200, 503].includes(response.status)) return null;
    const { checks } = await response.json();
    if (
      typeof checks?.postgres !== "boolean" ||
      typeof checks?.redis !== "boolean"
    )
      return null;
    return checks;
  } catch {
    return null;
  }
}

export default async function Status() {
  const checks = await readChecks();
  return (
    <main>
      <header>NexusAI</header>
      <section>
        <h1>System status</h1>
        <p>Local development environment</p>
        <dl>
          {[
            ["API", checks ? "Reachable" : "Unavailable"],
            ...[
              ["postgres", "PostgreSQL"],
              ["redis", "Redis"],
            ].map(([key, label]) => [
              label,
              checks ? (checks[key] ? "Ready" : "Unavailable") : "Unknown",
            ]),
          ].map(([name, status]) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd data-ready={["Reachable", "Ready"].includes(status)}>
                {status}
              </dd>
            </div>
          ))}
        </dl>
        <nav>
          <a href="/">Refresh status</a> · <a href="/workspaces">Workspaces</a>
        </nav>
      </section>
    </main>
  );
}
