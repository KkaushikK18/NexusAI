import type { Metadata } from "next";
import type { ReactNode } from "react";
import { ConsoleShell } from "../components/shell";
import { SessionProvider } from "../lib/session";

export const metadata: Metadata = {
  title: "Console",
  description:
    "The NexusAI console: investigations, knowledge, saved tasks, reports and tools.",
};

export default function ConsoleLayout({ children }: { children: ReactNode }) {
  return (
    <SessionProvider>
      <ConsoleShell>{children}</ConsoleShell>
    </SessionProvider>
  );
}
