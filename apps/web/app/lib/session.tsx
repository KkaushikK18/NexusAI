"use client";

import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { ApiError, errorText, request, SESSION_EXPIRED } from "./api";
import type { Space } from "./types";

type Mode = "password" | "oidc" | "unavailable";
type SessionValue = {
  ready: boolean;
  authenticated: boolean;
  mode: Mode;
  spaces: Space[];
  spaceId: string;
  space: Space | null;
  connecting: boolean;
  error: string;
  connect: (credentials?: { email: string; password: string }) => Promise<void>;
  disconnect: () => Promise<void>;
  selectSpace: (id: string) => void;
  reloadSpaces: () => Promise<void>;
};

const SessionContext = createContext<SessionValue | null>(null);
const SELECTED = "nexus.workspace.selected";
const SIGNOUT_KEY = "nexus.session.changed";

function savedWorkspace() {
  try {
    return sessionStorage.getItem(SELECTED) ?? "";
  } catch {
    return "";
  }
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [authenticated, setAuthenticated] = useState(false);
  const [mode, setMode] = useState<Mode>("unavailable");
  const [spaces, setSpaces] = useState<Space[]>([]);
  const [spaceId, setSpaceId] = useState("");
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState("");
  const revision = useRef(0);
  const active = useRef(false);

  const clear = useCallback((message = "") => {
    revision.current += 1;
    active.current = false;
    setAuthenticated(false);
    setSpaces([]);
    setSpaceId("");
    setError(message);
  }, []);

  const reloadSpaces = useCallback(async () => {
    const version = revision.current;
    try {
      const rows = await request<Space[]>("/api/v1/workspaces");
      if (version !== revision.current) return;
      active.current = true;
      setAuthenticated(true);
      setSpaces(rows);
      setSpaceId((current) => {
        const wanted = current || savedWorkspace();
        return rows.some((row) => row.id === wanted)
          ? wanted
          : (rows[0]?.id ?? "");
      });
    } catch (cause) {
      if (version !== revision.current) return;
      if (cause instanceof ApiError && cause.status === 401) {
        if (active.current) clear("Your session expired. Sign in again.");
      } else {
        setError(errorText(cause, "Could not reach the NexusAI API."));
      }
    }
  }, [clear]);

  useEffect(() => {
    const controller = new AbortController();
    // Remove legacy tab-stored bearer credentials during migration.
    try {
      sessionStorage.removeItem("nexus.session.v1");
    } catch {}
    if (new URLSearchParams(window.location.search).get("signin") === "failed")
      setError("Sign-in could not be completed. Please try again.");
    void Promise.all([
      request<{ mode: Mode }>("/api/v1/session/options", {
        signal: controller.signal,
      })
        .then((value) => setMode(value.mode))
        .catch(() => {
          if (!controller.signal.aborted)
            setError("Could not load sign-in options.");
        }),
      reloadSpaces(),
    ]).finally(() => {
      if (!controller.signal.aborted) setReady(true);
    });
    const expire = () => {
      if (active.current) clear("Your session expired. Sign in again.");
    };
    const sync = (event: StorageEvent) => {
      if (event.key === SIGNOUT_KEY) {
        clear();
        void reloadSpaces();
      }
    };
    const focus = () => void reloadSpaces();
    window.addEventListener(SESSION_EXPIRED, expire);
    window.addEventListener("storage", sync);
    window.addEventListener("focus", focus);
    return () => {
      controller.abort();
      revision.current += 1;
      window.removeEventListener(SESSION_EXPIRED, expire);
      window.removeEventListener("storage", sync);
      window.removeEventListener("focus", focus);
    };
  }, [clear, reloadSpaces]);

  useEffect(() => {
    if (!spaceId) return;
    try {
      sessionStorage.setItem(SELECTED, spaceId);
    } catch {}
  }, [spaceId]);

  const connect = useCallback(
    async (credentials?: { email: string; password: string }) => {
      if (mode === "oidc") {
        window.location.assign("/api/v1/session/login");
        return;
      }
      if (mode !== "password" || !credentials) return;
      setConnecting(true);
      setError("");
      try {
        await request("/api/v1/session/login", {
          method: "POST",
          body: credentials,
        });
        try {
          localStorage.setItem(SIGNOUT_KEY, crypto.randomUUID());
        } catch {}
        await reloadSpaces();
      } catch (cause) {
        setError(errorText(cause, "Could not sign in."));
      } finally {
        setConnecting(false);
      }
    },
    [mode, reloadSpaces],
  );

  const disconnect = useCallback(async () => {
    try {
      await request("/api/v1/session/logout", { method: "POST" });
      clear();
      try {
        localStorage.setItem(SIGNOUT_KEY, crypto.randomUUID());
      } catch {}
    } catch (cause) {
      setError(errorText(cause, "Could not sign out."));
    }
  }, [clear]);

  const value = useMemo<SessionValue>(
    () => ({
      ready,
      authenticated,
      mode,
      spaces,
      spaceId,
      space: spaces.find((item) => item.id === spaceId) ?? null,
      connecting,
      error,
      connect,
      disconnect,
      selectSpace: setSpaceId,
      reloadSpaces,
    }),
    [
      ready,
      authenticated,
      mode,
      spaces,
      spaceId,
      connecting,
      error,
      connect,
      disconnect,
      reloadSpaces,
    ],
  );
  return (
    <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
  );
}

export function useSession(): SessionValue {
  const value = useContext(SessionContext);
  if (!value) throw Error("useSession must be used inside SessionProvider.");
  return value;
}

export function useActiveWorkspace(): { space: Space } | null {
  const { authenticated, space } = useSession();
  return useMemo(
    () => (authenticated && space ? { space } : null),
    [authenticated, space],
  );
}
