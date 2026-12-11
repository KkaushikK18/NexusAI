"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Fragment, useEffect, useMemo, useState, type ReactNode } from "react";
import { AuthGate } from "./auth-gate";
import { Brand } from "./brand";
import { Icon, type IconName } from "./icons";
import { CommandPalette, type Command } from "./command-palette";
import { canAdmin, canWriteKnowledge } from "../lib/permissions";
import { useSession } from "../lib/session";

type NavItem = {
  href: string;
  label: string;
  icon: IconName;
  group: string;
};

const NAV: NavItem[] = [
  { href: "/console", label: "Overview", icon: "overview", group: "Operate" },
  {
    href: "/console/workspace",
    label: "Workspace",
    icon: "workspace",
    group: "Operate",
  },
  { href: "/console/tasks", label: "Tasks", icon: "tasks", group: "Operate" },
  {
    href: "/console/knowledge",
    label: "Knowledge",
    icon: "knowledge",
    group: "Knowledge and data",
  },
  {
    href: "/console/data",
    label: "Sales data",
    icon: "data",
    group: "Knowledge and data",
  },
  {
    href: "/console/reports",
    label: "Reports",
    icon: "reports",
    group: "Knowledge and data",
  },
  {
    href: "/console/memory",
    label: "Memory",
    icon: "memory",
    group: "Knowledge and data",
  },
  { href: "/console/tools", label: "Tools", icon: "tools", group: "Platform" },
  {
    href: "/console/settings",
    label: "Settings",
    icon: "settings",
    group: "Platform",
  },
  {
    href: "/console/actions",
    label: "Controlled actions",
    icon: "shield",
    group: "Operate",
  },
  {
    href: "/console/evaluation",
    label: "Evaluation",
    icon: "reports",
    group: "Platform",
  },
];

const GROUPS = ["Operate", "Knowledge and data", "Platform"];

export function ConsoleShell({ children }: { children: ReactNode }) {
  const {
    ready,
    authenticated,
    spaces,
    space,
    spaceId,
    selectSpace,
    disconnect,
    reloadSpaces,
  } = useSession();
  const pathname = usePathname();
  const router = useRouter();
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [menuPath, setMenuPath] = useState(pathname);

  if (menuPath !== pathname) {
    setMenuPath(pathname);
    setMenuOpen(false);
  }

  useEffect(() => {
    if (!menuOpen) return;
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setMenuOpen(false);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      const typing =
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable);
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((open) => !open);
      } else if (event.key === "/" && !typing) {
        event.preventDefault();
        setPaletteOpen(true);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const title = useMemo(() => {
    const match = [...NAV]
      .sort((a, b) => b.href.length - a.href.length)
      .find(
        (item) =>
          pathname === item.href || pathname.startsWith(`${item.href}/`),
      );
    return match?.label ?? "Console";
  }, [pathname]);

  const visibleNav = useMemo(
    () =>
      NAV.filter(
        (item) =>
          (item.href !== "/console/actions" ||
            (space && canWriteKnowledge(space.role))) &&
          (item.href !== "/console/evaluation" ||
            (space && canAdmin(space.role))),
      ),
    [space],
  );
  const commands = useMemo<Command[]>(() => {
    const nav: Command[] = visibleNav.map((item) => ({
      id: item.href,
      label: item.label,
      group: "Go to",
      icon: item.icon,
      hint: item.href,
      run: () => router.push(item.href),
    }));
    return [
      ...nav,
      {
        id: "sign-out",
        label: "Sign out",
        group: "Session",
        icon: "logout",
        run: () => disconnect(),
      },
    ];
  }, [disconnect, router, visibleNav]);

  if (!ready) {
    return (
      <main className="gate">
        <div className="gate-card" aria-busy="true">
          <div className="skeleton" style={{ width: "40%" }} />
          <div className="skeleton" style={{ width: "100%" }} />
          <div className="skeleton" style={{ width: "80%" }} />
        </div>
      </main>
    );
  }

  if (!authenticated) return <AuthGate />;

  return (
    <div className="app">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      {menuOpen ? (
        <button
          type="button"
          className="scrim"
          aria-label="Close navigation"
          onClick={() => setMenuOpen(false)}
        />
      ) : null}
      <aside className="sidebar" data-open={menuOpen} aria-label="Primary">
        <Brand href="/console" compact />

        <div className="side-workspace">
          <label className="eyebrow" htmlFor="workspace-select">
            Workspace
          </label>
          <select
            id="workspace-select"
            className="select"
            value={spaceId}
            title={space?.name}
            onChange={(event) => selectSpace(event.target.value)}
            disabled={spaces.length === 0}
          >
            {spaces.length === 0 ? (
              <option value="">No workspaces</option>
            ) : null}
            {spaces.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </div>

        <nav aria-label="Sections" className="stack-sm">
          {GROUPS.map((group) => (
            <div className="side-group" key={group}>
              <span className="side-group-label">{group}</span>
              {visibleNav
                .filter((item) => item.group === group)
                .map((item) => {
                  const active =
                    pathname === item.href ||
                    (item.href !== "/console" &&
                      pathname.startsWith(`${item.href}/`));
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className="side-link"
                      aria-current={active ? "page" : undefined}
                    >
                      <Icon name={item.icon} />
                      {item.label}
                    </Link>
                  );
                })}
            </div>
          ))}
        </nav>

        <div className="side-foot">
          <div className="stack-sm">
            <span className="eyebrow">
              {space ? `${space.role} session` : "Session"}
            </span>
            <span className="small dim truncate" title={space?.id}>
              {space?.name ?? "Signed in"}
            </span>
          </div>
          <button
            type="button"
            className="btn btn-quiet btn-sm"
            onClick={disconnect}
          >
            <Icon name="logout" />
            Sign out
          </button>
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <button
            type="button"
            className="btn btn-quiet btn-icon mobile-only"
            aria-label="Open navigation"
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen(true)}
          >
            <Icon name="menu" />
          </button>
          <span className="topbar-title">{title}</span>
          <span className="topbar-spacer" />
          <button
            type="button"
            className="palette-trigger"
            onClick={() => setPaletteOpen(true)}
            aria-label="Search pages and actions"
          >
            <Icon name="search" size={13} />
            <span>Search</span>
            <span className="kbd">⌘K</span>
          </button>
        </header>

        <main className="content" id="main" tabIndex={-1}>
          {spaces.length === 0 ? (
            <div className="empty">
              <h3>No workspaces available</h3>
              <p>
                You are signed in. Your account has no workspace memberships
                yet. Ask an administrator to add it to one, then reload.
              </p>
              <div className="row">
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => void reloadSpaces()}
                >
                  <Icon name="refresh" />
                  Reload workspaces
                </button>
                <button
                  type="button"
                  className="btn btn-quiet btn-sm"
                  onClick={disconnect}
                >
                  Sign out
                </button>
              </div>
            </div>
          ) : (
            <Fragment key={spaceId}>{children}</Fragment>
          )}
        </main>
      </div>

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        commands={commands}
      />
    </div>
  );
}
