import { useScenarios } from "../api/reports";
import { ScenarioCard } from "../components/ScenarioCard";
import {
  EmptyMessage,
  ErrorMessage,
  LoadingMessage,
} from "../components/StatusMessage";
import { useDocumentTitle } from "../hooks/useDocumentTitle";

export function WhatIfPage() {
  useDocumentTitle("What if · Pitstop");
  const scenarios = useScenarios();
  return (
    <>
      <h1 className="text-3xl font-semibold text-ink">What if</h1>
      <p className="mt-1 text-fg">
        A CI change replayed over the real runs before shipping it: which jobs
        each run would skip, and the time it would save.
      </p>
      <div className="mt-8 space-y-6">
        {scenarios.isPending ? (
          <LoadingMessage />
        ) : scenarios.isError ? (
          <ErrorMessage
            error={scenarios.error}
            onRetry={() => scenarios.refetch()}
          />
        ) : scenarios.data.length === 0 ? (
          <EmptyMessage>
            No scenarios yet. Add one under scenarios/ and list it in
            pitstop.toml.
          </EmptyMessage>
        ) : (
          scenarios.data.map((s) => (
            <ScenarioCard key={`${s.repo}-${s.scenario}`} scenario={s} />
          ))
        )}
      </div>
    </>
  );
}
