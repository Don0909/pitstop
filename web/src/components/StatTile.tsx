export function StatTile({
  label,
  hint,
  value,
}: {
  label: string;
  hint?: string;
  value: string;
}) {
  return (
    <div className="rounded-lg border border-line bg-surface p-4">
      <dt className="flex justify-between text-xs text-muted">
        <span>{label}</span>
        {hint && <span className="font-mono">{hint}</span>}
      </dt>
      <dd className="mt-2 font-mono text-2xl text-ink">{value}</dd>
    </div>
  );
}
