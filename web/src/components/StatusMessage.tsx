import type { ReactNode } from "react";
import { describeError } from "../api/reports";

export function LoadingMessage({ text = "Loading…" }: { text?: string }) {
  return (
    <p role="status" className="py-10 text-muted">
      {text}
    </p>
  );
}

export function ErrorMessage({
  error,
  onRetry,
}: {
  error: unknown;
  onRetry?: () => void;
}) {
  return (
    <div role="alert" className="rounded-lg border border-line bg-surface p-5">
      <p className="text-ink">{describeError(error)}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 rounded-md border border-line px-3 py-1.5 text-sm text-fg hover:bg-surface-2 hover:text-ink"
        >
          Try again
        </button>
      )}
    </div>
  );
}

export function EmptyMessage({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-lg border border-line bg-surface p-5 text-fg">
      {children}
    </p>
  );
}
