"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Fragment,
  useEffect,
  useMemo,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import { Icon, type IconName } from "./icons";
import { CommandPalette, type Command } from "./command-palette";
import { useTheme } from "./theme";
import { canAdmin, canWriteKnowledge } from "../lib/permissions";
import { useSession } from "../lib/session";
import { Alert } from "./ui";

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

function SignIn({ error }: { error: string }) {
  const { connect, connecting } = useSession();
  const [token, setToken] = useState("");
  const [localError, setLocalError] = useState("");

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token.trim()) {
      setLocalError("Enter the access token issued for your account.");
      return;
    }
    setLocalError("");
    await connect(token);
  }

  const shown = localError || error;

  return (
    <main className="gate">
      <form className="gate-card" onSubmit={onSubmit}>
        <div className="row">
          <span className="brand-mark" aria-hidden="true">
            N
          </span>
          <span className="brand-name">NexusAI</span>
        </div>
        <div className="stack-sm">
          <h1>Open the console</h1>
          <p>
            NexusAI authenticates with workspace access tokens. Paste the token
            your administrator issued for this workspace. It stays in this tab
            and is sent only to the NexusAI API.
          </p>
        </div>
        <div className="field">
          <label htmlFor="token">Access token</label>
          <input
            id="token"
            className="input"
            type="password"
            autoComplete="off"
            spellCheck={false}
            placeholder="nx_…"
            value={token}
            onChange={(event) => setToken(event.target.value)}
            aria-describedby="token-hint"
          />
          <span className="field-hint" id="token-hint">
            Tokens are created by an administrator. Never share a token.
          </span>
        </div>
        {shown ? <Alert tone="bad">{shown}</Alert> : null}
        <button
          type="submit"
          className="btn btn-primary btn-block"
          disabled={connecting}
        >
          {connecting ? (
            <Icon name="spinner" className="spin" />
          ) : (
            <Icon name="arrow" />
          )}
          {connecting ? "Checking token" : "Continue"}
        </button>
        <p className="small dim">
          No token yet?{" "}
          <Link className="link" href="/">
            Read how NexusAI access works
          </Link>
          .
        </p>
      </form>
    </main>
  );
}

export function ConsoleShell({ children }: { children: ReactNode }) {
  const {
    ready,
    token,
    spaces,
    space,
    spaceId,
    error,
    selectSpace,
    disconnect,
    reloadSpaces,
  } = useSession();
  const { theme, mounted, toggle } = useTheme();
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
        id: "theme",
        label: `Use ${theme === "dark" ? "light" : "dark"} theme`,
        group: "Preferences",
        icon: theme === "dark" ? "sun" : "moon",
        run: () => toggle(),
      },
      {
        id: "sign-out",
        label: "Sign out of this tab",
        group: "Session",
        icon: "logout",
        run: () => disconnect(),
      },
    ];
  }, [disconnect, router, theme, toggle, visibleNav]);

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

  if (!token) return <SignIn error={error} />;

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
        <Link className="side-brand" href="/console">
          <span className="brand-mark" aria-hidden="true">
            N
          </span>
          <span className="brand-name">NexusAI</span>
        </Link>

        <div className="side-workspace">
          <label className="eyebrow" htmlFor="workspace-select">
            Workspace
          </label>
          <select
            id="workspace-select"
            className="select"
            value={spaceId}
            onChange={(event) => selectSpace(event.target.value)}
            disabled={spaces.length === 0}
          >
            {spaces.length === 0 ? (
              <option value="">No workspaces</option>
            ) : null}
            {spaces.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name} · {item.role}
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
              {token ? `${token.slice(0, 4)}••••${token.slice(-4)}` : ""}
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
          <button
            type="button"
            className="btn btn-quiet btn-icon"
            onClick={toggle}
            aria-label={
              theme === "dark"
                ? "Switch to light theme"
                : "Switch to dark theme"
            }
          >
            {mounted ? (
              <Icon name={theme === "dark" ? "sun" : "moon"} />
            ) : (
              <Icon name="moon" />
            )}
          </button>
        </header>

        <main className="content" id="main" tabIndex={-1}>
          {spaces.length === 0 ? (
            <div className="empty">
              <h3>No workspaces available</h3>
              <p>
                This token is valid, but it is not a member of any workspace.
                Ask an administrator to add it to one, then reload.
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
                  Use a different token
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
