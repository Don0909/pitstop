import { useIndex } from "../api/reports";
import { RepoCard } from "../components/RepoCard";
import {
  EmptyMessage,
  ErrorMessage,
  LoadingMessage,
} from "../components/StatusMessage";
import { useDocumentTitle } from "../hooks/useDocumentTitle";

export function OverviewPage() {
  useDocumentTitle("Pitstop · Where your CI time goes");
  const index = useIndex();

  return (
    <>
      <h1 className="text-3xl font-semibold text-ink">Overview</h1>
      <p className="mt-1 text-fg">
        How long CI makes you wait in each repository, and the one step worth
        speeding up first.
      </p>
      <div className="mt-8">
        {index.isPending ? (
          <LoadingMessage />
        ) : index.isError ? (
          <ErrorMessage error={index.error} onRetry={() => index.refetch()} />
        ) : index.data.repos.length === 0 ? (
          <EmptyMessage>
            No repositories yet. Add one to pitstop.toml and run the collector.
          </EmptyMessage>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {index.data.repos.map((repo) => (
              <RepoCard key={repo.name} repo={repo} />
            ))}
          </div>
        )}
      </div>
      <p className="mt-6 text-sm text-muted">
        Typical is the median wait (p50); slow is the wait 9 runs in 10 stay
        under (p90).
      </p>
    </>
  );
}
