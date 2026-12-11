import type { Metadata } from "next";
import Link from "next/link";
import { Brand } from "./components/brand";
import { Icon, type IconName } from "./components/icons";

export const metadata: Metadata = {
  title: "NexusAI | Evidence for every decision",
  description:
    "Investigate questions across documents, approved tools and business data in an evidence-first workspace.",
};

async function health(): Promise<"online" | "degraded" | "unknown"> {
  try {
    const response = await fetch(
      new URL("/ready", process.env.NEXUS_API_URL ?? "http://127.0.0.1:8001"),
      { cache: "no-store", signal: AbortSignal.timeout(2500) },
    );
    if (response.ok) return "online";
    if (response.status === 503) return "degraded";
  } catch {}
  return "unknown";
}

const features: { icon: IconName; title: string; description: string }[] = [
  {
    icon: "knowledge",
    title: "Search your evidence",
    description:
      "Find the original passage, open the source page, and inspect the citation in context.",
  },
  {
    icon: "data",
    title: "Verify the numbers",
    description:
      "Compare sales periods with reconciled results and the SQL behind each figure.",
  },
  {
    icon: "shield",
    title: "Control what runs",
    description:
      "Set investigation budgets, review tool activity, and approve actions before they execute.",
  },
];

export default async function Landing() {
  const status = await health();
  return (
    <div className="nexus-landing">
      <header className="nexus-public-nav">
        <Brand />
        <nav aria-label="Explore NexusAI">
          <a href="#capabilities">Capabilities</a>
          <a href="#status">Status</a>
        </nav>
        <Link href="/login" className="btn btn-secondary">
          Sign in <Icon name="arrow" size={15} />
        </Link>
      </header>

      <main className="nexus-public-main">
        <section className="nexus-hero">
          <div className="hero-copy">
            <p className="eyebrow hero-kicker">
              <Icon name="workspace" size={14} /> Evidence-first AI workspace
            </p>
            <h1>
              Trace every answer
              <br className="hero-break" /> <em>to its source.</em>
            </h1>
            <p className="nexus-lead">
              Investigate business questions across documents, warehouse data,
              and approved tools. See the evidence behind each finding before
              you act.
            </p>
            <div className="hero-actions">
              <Link href="/login" className="btn btn-primary btn-lg">
                Open workspace <Icon name="arrow" />
              </Link>
              <Link href="/signup" className="btn btn-quiet btn-lg">
                Accept an invitation
              </Link>
            </div>
          </div>
          <figure className="trace-preview" aria-label="Example investigation">
            <div className="trace-head">
              <span className="trace-indicator" />
              <strong>Investigation preview</strong>
              <span className="trace-sample">Sample</span>
            </div>
            <div className="trace-content">
              <p className="eyebrow">Meridian Commerce</p>
              <h2>What changed in April sales?</h2>
              <dl className="trace-values">
                <div>
                  <dt>March</dt>
                  <dd>$48,453.10</dd>
                </div>
                <div>
                  <dt>April</dt>
                  <dd>$41,164.86</dd>
                </div>
              </dl>
              <div className="trace-chart" aria-hidden="true">
                <span />
                <span />
              </div>
              <div className="trace-outcome">
                <Icon name="check" size={17} />
                <span>Reconciled against monthly sales records</span>
              </div>
            </div>
            <figcaption className="trace-footer">
              <Icon name="data" size={14} /> Source · Monthly gross sales
            </figcaption>
          </figure>
        </section>

        <section className="public-capabilities" id="capabilities">
          <div className="public-section-head">
            <h2>From question to evidence</h2>
            <p>
              Review the source, verify the result, and decide what happens
              next.
            </p>
          </div>
          <div className="public-feature-grid">
            {features.map((item) => (
              <article key={item.title}>
                <span className="feature-icon">
                  <Icon name={item.icon} />
                </span>
                <h3>{item.title}</h3>
                <p>{item.description}</p>
              </article>
            ))}
          </div>
        </section>
      </main>

      <footer className="nexus-public-footer" id="status">
        <Brand />
        <p className="service-status">
          <span className="dot" data-service={status} />
          {status === "online"
            ? "Workspace services ready"
            : status === "degraded"
              ? "Workspace services degraded"
              : "Service status unavailable"}
        </p>
        <Link className="link" href="/login">
          Open console
        </Link>
      </footer>
    </div>
  );
}
