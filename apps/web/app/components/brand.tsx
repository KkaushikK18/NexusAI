import Link from "next/link";

export function Brand({
  href = "/",
  compact = false,
}: {
  href?: string;
  compact?: boolean;
}) {
  return (
    <Link className="nexus-brand" href={href} aria-label="NexusAI home">
      <span className="nexus-symbol" aria-hidden="true">
        <span />
      </span>
      <span>
        Nexus<span className="nexus-ai">AI</span>
        {compact && <small>Workspace console</small>}
      </span>
    </Link>
  );
}
