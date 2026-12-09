import { NavLink, Outlet } from "react-router";
import { useIndex } from "../api/reports";
import { formatDate, repoPath } from "../lib/format";

const navLink = ({ isActive }: { isActive: boolean }) =>
  `block rounded-md px-3 py-1.5 text-sm ${
    isActive
      ? "bg-surface-2 text-accent"
      : "text-fg hover:bg-surface hover:text-ink"
  }`;

export function Layout() {
  const index = useIndex();
  return (
    <div className="min-h-screen md:grid md:grid-cols-[15rem_1fr]">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-10 focus:rounded-md focus:bg-surface-2 focus:px-3 focus:py-2 focus:text-ink"
      >
        Skip to content
      </a>
      <aside className="border-line px-4 py-6 md:border-r">
        <NavLink to="/" className="flex items-center gap-2 px-3 text-ink">
          <svg viewBox="0 0 32 32" className="size-6" aria-hidden="true">
            <rect width="32" height="32" rx="7" fill="var(--surface-2)" />
            <rect x="7" y="17" width="4" height="8" rx="1" fill="var(--fg)" />
            <rect x="14" y="12" width="4" height="13" rx="1" fill="var(--fg)" />
            <rect
              x="21"
              y="7"
              width="4"
              height="18"
              rx="1"
              fill="var(--slow)"
            />
          </svg>
          <span className="text-lg font-semibold">Pitstop</span>
        </NavLink>
        <p className="mt-1 px-3 text-xs text-muted">Where your CI time goes</p>
        <nav aria-label="Main" className="mt-6 space-y-1">
          <NavLink to="/" end className={navLink}>
            Overview
          </NavLink>
          <NavLink to="/what-if" className={navLink}>
            What if
          </NavLink>
        </nav>
        {index.data && index.data.repos.length > 0 && (
          <nav aria-label="Repositories" className="mt-6">
            <h2 className="px-3 text-xs font-medium text-muted">
              Repositories
            </h2>
            <ul className="mt-2 space-y-1">
              {index.data.repos.map((repo) => (
                <li key={repo.name}>
                  <NavLink to={repoPath(repo.name)} className={navLink}>
                    {repo.title}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
        )}
        {index.data && (
          <p className="mt-8 px-3 text-xs text-muted">
            Collected {formatDate(index.data.generated_at)} from GitHub Actions.{" "}
            <a
              className="underline hover:text-ink"
              href="https://github.com/Don0909/pitstop"
            >
              Source on GitHub
            </a>
          </p>
        )}
      </aside>
      <main id="main" className="min-w-0 px-5 py-8 md:px-10">
        <div className="mx-auto max-w-5xl">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
