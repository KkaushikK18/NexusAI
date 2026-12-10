import Link from "next/link";
import type { Metadata } from "next";
import { Icon } from "./components/icons";

export const metadata: Metadata = {
  title: "NexusAI — Answers with evidence",
  description:
    "An AI workspace for enterprise questions: answers with citations, budgeted agent runs, approved tools and an audit trail.",
};

export const dynamic = "force-dynamic";

type Checks = { postgres: boolean; redis: boolean } | null;

async function readChecks(): Promise<Checks> {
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

const CAPABILITIES = [
  {
    title: "Answers with citations",
    body: "Documents are chunked, indexed and scored. Every answer returns the passages it used, with retrieval scores, or says it could not find support.",
  },
  {
    title: "Budgeted agent runs",
    body: "An investigation reserves tokens before each model call and records what was actually spent. Runs stop at the budget instead of overspending.",
  },
  {
    title: "Plans you can pause",
    body: "Multi-step objectives become a saved plan. Advance it one step at a time, inspect each step's evidence, and resume later.",
  },
  {
    title: "Approved tools only",
    body: "The agent can call only allow-listed MCP tools. Every invocation is written to an audit trail, including calls that were refused.",
  },
  {
    title: "Memory with provenance",
    body: "Conversation, episodic, semantic and procedural memories each carry their source, an expiry and a verification state you can invalidate.",
  },
  {
    title: "Checked analytics",
    body: "Warehouse questions run through defined metrics. Reports show the SQL, statistics, outliers and data timestamp behind each number.",
  },
];

export default async function Landing() {
  const checks = await readChecks();
  const apiUp = checks !== null;

  return (
    <div className="landing">
      <header className="landing-nav">
        <Link className="row" href="/" aria-label="NexusAI home">
          <span className="brand-mark" aria-hidden="true">
            N
          </span>
          <span className="brand-name">NexusAI</span>
        </Link>
        <nav className="links" aria-label="Landing">
          <a href="#how">How it works</a>
          <a href="#capabilities">Capabilities</a>
          <a href="#status">Status</a>
        </nav>
        <Link className="btn btn-primary" href="/console">
          Open console
          <Icon name="arrow" />
        </Link>
      </header>

      <main className="landing-main">
        <section className="hero">
          <div>
            <p className="eyebrow">Enterprise AI workspace</p>
            <h1>
              Answers you can <em>trace</em>.
            </h1>
            <p className="lead">
              NexusAI investigates a question across your documents, approved
              tools and warehouse data — then returns the answer with its
              sources, the steps it took and what they cost.
            </p>
            <div className="hero-actions">
              <Link className="btn btn-primary btn-lg" href="/console">
                Start an investigation
                <Icon name="arrow" />
              </Link>
              <a className="btn btn-secondary btn-lg" href="#how">
                Read the method
              </a>
            </div>
            <p className="hero-note">
              <Icon name="shield" size={13} />
              Runs on your infrastructure · Every run is audited
            </p>
          </div>

          <figure
            className="hero-figure"
            aria-label="An illustration of an investigation trace"
          >
            <div className="figure-bar">
              <span className="figure-dot" />
              <span className="figure-dot" />
              <span className="figure-dot" />
              <span style={{ marginLeft: "0.5rem" }}>
                workspace · investigate
              </span>
            </div>
            <div className="figure-body">
              <p className="figure-ask">
                “What changed in gross revenue this quarter, and what does the
                review say caused it?”
              </p>
              <ul className="timeline">
                <li className="timeline-item">
                  <span className="timeline-dot" data-status="ok">
                    <Icon name="check" />
                  </span>
                  <div className="timeline-body">
                    <p className="timeline-title">sales.by_month</p>
                    <p className="timeline-meta">queried · rows returned</p>
                  </div>
                </li>
                <li className="timeline-item">
                  <span className="timeline-dot" data-status="ok">
                    <Icon name="check" />
                  </span>
                  <div className="timeline-body">
                    <p className="timeline-title">knowledge.search</p>
                    <p className="timeline-meta">
                      4 passages · scores attached
                    </p>
                  </div>
                </li>
                <li className="timeline-item">
                  <span className="timeline-dot" data-status="running">
                    <Icon name="spinner" className="spin" />
                  </span>
                  <div className="timeline-body">
                    <p className="timeline-title">verify claims</p>
                    <p className="timeline-meta">
                      checking each statement against evidence
                    </p>
                  </div>
                </li>
              </ul>
              <div className="row">
                <span className="badge badge-accent">3 citations</span>
                <span className="badge badge-ok">supported</span>
                <span className="badge badge-warn">disputed</span>
              </div>
            </div>
            <figcaption className="sr-only">
              Illustration of an investigation trace, not a recorded run.
            </figcaption>
          </figure>
        </section>

        <section className="landing-section" id="how">
          <header>
            <div>
              <p className="eyebrow">The method</p>
              <h2>Three steps, one audit trail</h2>
            </div>
            <p className="small muted measure">
              The same path runs for a question, a saved plan and a scheduled
              report. Nothing in the answer is asserted without a step behind
              it.
            </p>
          </header>
          <div className="steps">
            <div className="step">
              <span className="num">01</span>
              <h3>Ask</h3>
              <p>
                State the objective in plain language. Choose whether workspace
                memory is used and which mode should plan the work.
              </p>
            </div>
            <div className="step">
              <span className="num">02</span>
              <h3>Watch it work</h3>
              <p>
                Tool calls stream as they happen, with row counts and status.
                Token budgets are reserved before each model call.
              </p>
            </div>
            <div className="step">
              <span className="num">03</span>
              <h3>Check the evidence</h3>
              <p>
                Open any citation to read the passage. Claims arrive marked as
                supported, disputed or contradicted — the trail stays on file.
              </p>
            </div>
          </div>
        </section>

        <section className="landing-section" id="capabilities">
          <header>
            <div>
              <p className="eyebrow">Capabilities</p>
              <h2>Built for the moment you have to prove it</h2>
            </div>
          </header>
          <div className="grid grid-3">
            {CAPABILITIES.map((capability, index) => (
              <article className="capability" key={capability.title}>
                <span className="num">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <h3>{capability.title}</h3>
                <p>{capability.body}</p>
              </article>
            ))}
          </div>
        </section>

        <section
          className="landing-section"
          id="status"
          aria-labelledby="status-title"
        >
          <header>
            <div>
              <p className="eyebrow">Live</p>
              <h2 id="status-title">System status</h2>
            </div>
            <a className="btn btn-secondary btn-sm" href="/#status">
              <Icon name="refresh" />
              Refresh
            </a>
          </header>
          <div className="status-strip">
            <span className="item">
              <span
                className={`dot ${apiUp ? "dot-ok" : "dot-bad"}`}
                aria-hidden="true"
              />
              API{" "}
              <strong style={{ fontWeight: 500 }}>
                {apiUp ? "reachable" : "unavailable"}
              </strong>
            </span>
            <span className="item">
              <span
                className={`dot ${checks?.postgres ? "dot-ok" : checks ? "dot-bad" : "dot-warn"}`}
                aria-hidden="true"
              />
              PostgreSQL{" "}
              <strong style={{ fontWeight: 500 }}>
                {checks
                  ? checks.postgres
                    ? "ready"
                    : "unavailable"
                  : "unknown"}
              </strong>
            </span>
            <span className="item">
              <span
                className={`dot ${checks?.redis ? "dot-ok" : checks ? "dot-bad" : "dot-warn"}`}
                aria-hidden="true"
              />
              Redis{" "}
              <strong style={{ fontWeight: 500 }}>
                {checks ? (checks.redis ? "ready" : "unavailable") : "unknown"}
              </strong>
            </span>
          </div>
          <p className="small dim">
            Read from the API readiness probe when this page renders. Refreshing
            re-checks it.
          </p>
        </section>
      </main>

      <footer className="landing-foot">
        <span>NexusAI · local development environment</span>
        <nav aria-label="Footer">
          <Link href="/console">Console</Link>
          <a href="#capabilities">Capabilities</a>
          <a href="#status">Status</a>
        </nav>
      </footer>
    </div>
  );
}
