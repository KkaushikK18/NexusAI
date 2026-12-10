"use client";

import { useCallback, useEffect, useState } from "react";

type Theme = "light" | "dark";

const COOKIE = "nexus.theme";

function stored(): Theme | null {
  const value = document.documentElement.dataset.theme;
  if (value === "dark" || value === "light") return value;
  return null;
}

function preferred(): Theme {
  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

function write(next: Theme | null): void {
  // biome-ignore lint/suspicious/noDocumentCookie: the server layout reads this cookie to render the theme before paint
  document.cookie =
    next === null
      ? `${COOKIE}=; path=/; max-age=0; samesite=lax`
      : `${COOKIE}=${next}; path=/; max-age=31536000; samesite=lax`;
}

export function useTheme() {
  const [theme, setTheme] = useState<Theme>("light");
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setTheme(stored() ?? preferred());
    setMounted(true);
  }, []);

  const set = useCallback((next: Theme) => {
    document.documentElement.dataset.theme = next;
    write(next);
    setTheme(next);
  }, []);

  const followSystem = useCallback(() => {
    document.documentElement.removeAttribute("data-theme");
    write(null);
    setTheme(preferred());
  }, []);

  const toggle = useCallback(() => {
    set((stored() ?? preferred()) === "dark" ? "light" : "dark");
  }, [set]);

  return { theme, mounted, set, followSystem, toggle };
}
