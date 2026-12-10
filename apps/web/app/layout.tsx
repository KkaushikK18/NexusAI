import type { Metadata } from "next";
import { cookies } from "next/headers";
import type { ReactNode } from "react";
import "./style.css";

export const metadata: Metadata = {
  title: {
    default: "NexusAI — Answers with evidence",
    template: "%s · NexusAI",
  },
  description:
    "NexusAI investigates questions across your documents, tools and data and returns answers with citations, budgets and an audit trail.",
};

export default async function RootLayout({
  children,
}: {
  children: ReactNode;
}) {
  const stored = (await cookies()).get("nexus.theme")?.value;
  const theme = stored === "dark" || stored === "light" ? stored : undefined;

  return (
    <html lang="en" data-theme={theme} suppressHydrationWarning>
      <body>{children}</body>
    </html>
  );
}
