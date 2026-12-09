import { Link, useParams } from "react-router";
import { useIndex, useRepo } from "../api/reports";
import { ChangeVerdict } from "../components/ChangeVerdict";
import { FlakyRuns } from "../components/FlakyRuns";
import { StatTile } from "../components/StatTile";
import {
  EmptyMessage,
  ErrorMessage,
  LoadingMessage,
} from "../components/StatusMessage";
import { TimeBreakdown } from "../components/TimeBreakdown";
import { WaitTrend } from "../components/WaitTrend";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import { formatDate, formatSeconds } from "../lib/format";
import { NotFoundPage } from "./NotFoundPage";

export function RepoPage() {
  const { owner, name } = useParams();
  const fullName = `${owner}/${name}`;
  const index = useIndex();
  const summary = index.data?.repos.find((r) => r.name === fullName);
  const repo = useRepo(summary?.file);
  useDocumentTitle(`${summary?.title ?? fullName} · Pitstop`);

  if (index.isPending || (summary && repo.isPending)) return <LoadingMessage />;
  if (index.isError)
    return <ErrorMessage error={index.error} onRetry={() => index.refetch()} />;
  if (!summary) return <NotFoundPage />;
  if (repo.isError)
    return <ErrorMessage error={repo.error} onRetry={() => repo.refetch()} />;
  const report = repo.data!;

  return (
    <>
      <Link to="/" className="text-sm text-accent hover:underline">
        ← Overview
      </Link>
      <h1 className="mt-2 text-3xl font-semibold text-ink">{report.title}</h1>
      <p className="mt-1 font-mono text-xs text-muted">
        <a
          className="hover:text-ink hover:underline"
          href={`https://github.com/${report.name}/actions`}
        >
          {report.name}
        </a>
        {report.from && report.to && (
          <>
            {" · "}
            {report.runs} {report.workflow} runs, {formatDate(report.from)} to{" "}
            {formatDate(report.to)}
          </>
        )}
      </p>

      {!report.wait ? (
        <div className="mt-8">
          <EmptyMessage>
            No {report.workflow} runs collected yet. The next collection will
            fill this page.
          </EmptyMessage>
        </div>
      ) : (
        <>
          <dl className="mt-6 grid gap-3 sm:grid-cols-3">
            <StatTile
              label="Typical wait"
              hint="p50"
              value={formatSeconds(report.wait.p50)}
            />
            <StatTile
              label="Slow wait"
              hint="p90"
              value={formatSeconds(report.wait.p90)}
            />
            <StatTile label="Flaky runs" value={String(report.flaky.length)} />
          </dl>

          <section
            aria-labelledby="time"
            className="mt-10 rounded-lg border border-line bg-surface p-5"
          >
            <h2 id="time" className="text-lg font-semibold text-ink">
              Where the time goes
            </h2>
            <p className="mt-0.5 mb-5 text-sm text-fg">
              Each bar is a job, as long as its typical time, split into its
              steps in the order they run.
            </p>
            <TimeBreakdown
              jobs={report.jobs}
              opportunity={report.opportunity}
            />
          </section>

          <section aria-labelledby="worked" className="mt-10">
            <h2 id="worked" className="text-lg font-semibold text-ink">
              Did it work?
            </h2>
            <p className="mt-0.5 mb-4 text-sm text-fg">
              The typical wait week by week, with the changes made to the CI.
            </p>
            <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
              <div className="min-w-0 rounded-lg border border-line bg-surface p-4">
                <WaitTrend weeks={report.weekly} changes={report.changes} />
              </div>
              <div className="space-y-4">
                {report.changes.length > 0 ? (
                  report.changes.map((change) => (
                    <ChangeVerdict key={change.at} change={change} />
                  ))
                ) : (
                  <EmptyMessage>
                    No CI changes marked for this repository yet.
                  </EmptyMessage>
                )}
              </div>
            </div>
          </section>

          <section aria-labelledby="flaky" className="mt-10">
            <h2 id="flaky" className="mb-4 text-lg font-semibold text-ink">
              Flaky runs
            </h2>
            <FlakyRuns runs={report.flaky} />
          </section>
        </>
      )}
    </>
  );
}
