/** "38 s" under two minutes, "2 min 15 s" above. */
export function formatSeconds(value: number): string {
  const rounded = Math.round(value);
  if (rounded < 120) return `${rounded} s`;
  const minutes = Math.floor(rounded / 60);
  const rest = rounded % 60;
  return rest ? `${minutes} min ${rest} s` : `${minutes} min`;
}

/** For tight spaces: "38 s", "2m 15s". */
export function formatSecondsCompact(value: number): string {
  const rounded = Math.round(value);
  if (rounded < 120) return `${rounded} s`;
  const rest = rounded % 60;
  return rest ? `${Math.floor(rounded / 60)}m ${rest}s` : `${rounded / 60}m`;
}

const DAY = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  timeZone: "UTC",
});
const DAY_YEAR = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

/** "9 Dec" from an ISO date or timestamp. */
export function formatDay(iso: string): string {
  return DAY.format(new Date(iso));
}

/** "9 Dec 2026". */
export function formatDate(iso: string): string {
  return DAY_YEAR.format(new Date(iso));
}

/** 0.32 -> "32%". */
export function formatShare(share: number): string {
  return `${Math.round(share * 100)}%`;
}

/** "36% less", "12% more", or "no change". */
export function formatChange(before: number, after: number): string {
  if (!before) return "no change";
  const pct = Math.round(((before - after) / before) * 100);
  if (pct === 0) return "no change";
  return pct > 0 ? `${pct}% less` : `${-pct}% more`;
}

export function shortSha(sha: string): string {
  return sha.slice(0, 7);
}

/** "Don0909/reservas" -> "/repos/Don0909/reservas". */
export function repoPath(name: string): string {
  return `/repos/${name}`;
}
