import type { Metadata } from "next";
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

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" data-theme="dark">
      <body>{children}</body>
    </html>
  );
}
