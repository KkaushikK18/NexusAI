"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { ApiError, errorText, request } from "./api";
import type { Space } from "./types";

const STORAGE_KEY = "nexus.session.v1";

type Stored = { token: string; spaceId: string };

type SessionValue = {
  ready: boolean;
  token: string | null;
  spaces: Space[];
  spaceId: string;
  space: Space | null;
  connecting: boolean;
  error: string;
  connect: (token: string) => Promise<boolean>;
  disconnect: () => void;
  selectSpace: (id: string) => void;
  reloadSpaces: () => Promise<void>;
};

const SessionContext = createContext<SessionValue | null>(null);

function readStored(): Stored | null {
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<Stored>;
    return typeof parsed.token === "string" && parsed.token
      ? { token: parsed.token, spaceId: parsed.spaceId ?? "" }
      : null;
  } catch {
    return null;
  }
}

function writeStored(value: Stored | null): void {
  try {
    if (value)
      window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(value));
    else window.sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Private browsing can refuse storage; the session still works in memory.
  }
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [token, setToken] = useState<string | null>(null);
  const [spaces, setSpaces] = useState<Space[]>([]);
  const [spaceId, setSpaceId] = useState("");
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState("");

  const loadSpaces = useCallback(
    async (nextToken: string): Promise<Space[]> => {
      const list = await request<Space[]>("/api/v1/workspaces", {
        token: nextToken,
      });
      setSpaces(list);
      setSpaceId((current) =>
        list.some((item) => item.id === current)
          ? current
          : (list[0]?.id ?? ""),
      );
      return list;
    },
    [],
  );

  useEffect(() => {
    const stored = readStored();
    if (!stored) {
      setReady(true);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const list = await loadSpaces(stored.token);
        if (cancelled) return;
        setToken(stored.token);
        setSpaceId(
          list.some((item) => item.id === stored.spaceId)
            ? stored.spaceId
            : (list[0]?.id ?? ""),
        );
      } catch (cause) {
        if (cancelled) return;
        setError(
          cause instanceof ApiError && cause.status === 401
            ? "That access token is no longer accepted. Enter a current token."
            : errorText(cause, "Could not reach the NexusAI API."),
        );
        writeStored(null);
      } finally {
        if (!cancelled) setReady(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [loadSpaces]);

  useEffect(() => {
    if (ready && token) writeStored({ token, spaceId });
  }, [ready, token, spaceId]);

  const connect = useCallback(
    async (nextToken: string) => {
      setConnecting(true);
      setError("");
      try {
        const list = await loadSpaces(nextToken.trim());
        setToken(nextToken.trim());
        setSpaceId(list[0]?.id ?? "");
        return true;
      } catch (cause) {
        setError(
          cause instanceof ApiError && cause.status === 401
            ? "The API rejected that token."
            : errorText(cause, "Could not reach the NexusAI API."),
        );
        return false;
      } finally {
        setConnecting(false);
      }
    },
    [loadSpaces],
  );

  const disconnect = useCallback(() => {
    writeStored(null);
    setToken(null);
    setSpaces([]);
    setSpaceId("");
    setError("");
  }, []);

  const selectSpace = useCallback((id: string) => setSpaceId(id), []);

  const reloadSpaces = useCallback(async () => {
    if (!token) return;
    try {
      await loadSpaces(token);
    } catch (cause) {
      setError(errorText(cause, "Could not reload workspaces."));
    }
  }, [loadSpaces, token]);

  const value = useMemo<SessionValue>(() => {
    const space = spaces.find((item) => item.id === spaceId) ?? null;
    return {
      ready,
      token,
      spaces,
      spaceId,
      space,
      connecting,
      error,
      connect,
      disconnect,
      selectSpace,
      reloadSpaces,
    };
  }, [
    ready,
    token,
    spaces,
    spaceId,
    connecting,
    error,
    connect,
    disconnect,
    selectSpace,
    reloadSpaces,
  ]);

  return (
    <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
  );
}

export function useSession(): SessionValue {
  const value = useContext(SessionContext);
  if (!value)
    throw new Error("useSession must be used inside SessionProvider.");
  return value;
}

/** The active workspace and token, or null while connecting. */
export function useActiveWorkspace(): {
  token: string;
  space: Space;
} | null {
  const { token, space } = useSession();
  return useMemo(
    () => (token && space ? { token, space } : null),
    [token, space],
  );
}
