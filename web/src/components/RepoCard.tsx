import { Link } from "react-router";
import {
  formatDay,
  formatSecondsCompact,
  formatShare,
  repoPath,
} from "../lib/format";
import type { RepoSummary } from "../types";
import { Sparkline } from "./Sparkline";

/** A step that takes half its job or more is worth a look first. */
const BIG_SHARE = 0.5;

export function RepoCard({ repo }: { repo: RepoSummary }) {
  const opportunity = repo.opportunity;
  return (
    <article className="flex flex-col rounded-lg border border-line bg-surface p-4">
      <h2 className="text-base font-semibold text-ink">
        <Link to={repoPath(repo.name)} className="hover:underline">
          {repo.title}
        </Link>
      </h2>
      <p className="truncate font-mono text-xs text-muted">{repo.name}</p>
      {repo.wait ? (
        <>
          <p className="mt-1 text-xs text-muted">
            {repo.runs} CI runs · last {formatDay(repo.last_run!)}
          </p>
          <div className="mt-4 flex items-end justify-between gap-3">
            <dl className="grid grid-cols-3 gap-4">
              <div>
                <dt className="text-xs text-muted">Typical</dt>
                <dd className="font-mono whitespace-nowrap text-ink">
                  {formatSecondsCompact(repo.wait.p50)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-muted">Slow</dt>
                <dd className="font-mono whitespace-nowrap text-ink">
                  {formatSecondsCompact(repo.wait.p90)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-muted">Flaky</dt>
                <dd className="font-mono whitespace-nowrap text-ink">
                  {repo.flaky}
                </dd>
              </div>
            </dl>
            <Sparkline weeks={repo.weekly} />
          </div>
          <div className="mt-4 border-t border-line pt-3">
            <p className="text-xs text-muted">Biggest opportunity</p>
            {opportunity ? (
              <p
                className={`mt-0.5 text-sm ${opportunity.share >= BIG_SHARE ? "text-slow-text" : "text-fg"}`}
              >
                {opportunity.job} / {opportunity.step},{" "}
                {formatShare(opportunity.share)} of its job
              </p>
            ) : (
              <p className="mt-0.5 text-sm text-good">Nothing slow yet</p>
            )}
          </div>
        </>
      ) : (
        <p className="mt-4 text-sm text-fg">No CI runs collected yet.</p>
      )}
    </article>
  );
}
