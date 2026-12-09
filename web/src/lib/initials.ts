/** Shortest distinct prefixes: ["API", "Web", "Guide app"] -> A, W, G; "Web", "Website" -> Web, Webs. */
export function initials(names: string[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const name of names) {
    let length = 1;
    const clash = () =>
      names.some(
        (other) =>
          other !== name &&
          other.slice(0, length).toUpperCase() ===
            name.slice(0, length).toUpperCase(),
      );
    while (length < name.length && clash()) length += 1;
    const prefix = name.slice(0, length);
    out[name] = length === 1 ? prefix.toUpperCase() : prefix;
  }
  return out;
}
