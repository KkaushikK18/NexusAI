const money = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});

export function usdFromCents(cents: number): string {
  return money.format(cents / 100);
}

export function usd(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  const number = typeof value === "string" ? Number(value) : value;
  return Number.isFinite(number) ? money.format(number) : "—";
}

export function count(value: number | null | undefined): string {
  return typeof value === "number" ? value.toLocaleString() : "—";
}

export function dateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      });
}

export function shortDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleDateString(undefined, {
        month: "short",
        day: "numeric",
      });
}

export function humanize(value: string): string {
  return value.replaceAll("_", " ");
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}
