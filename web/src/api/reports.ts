import { QueryClient, useQuery } from "@tanstack/react-query";
import type { RepoReport, ReportIndex, Scenario } from "../types";

export class ReportError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ReportError";
    this.status = status;
  }
}

/** Reads one of the JSON files the collector exported into public/reports. */
export async function fetchReport<T>(path: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${import.meta.env.BASE_URL}reports/${path}`);
  } catch {
    throw new ReportError(
      0,
      "Could not reach the server. Check your connection and try again.",
    );
  }
  if (response.status === 404) throw new ReportError(404, "Not found.");
  if (!response.ok)
    throw new ReportError(response.status, "The report could not be loaded.");
  // Hosts that serve the app for unknown paths answer a missing file with the HTML page.
  if (!(response.headers.get("content-type") ?? "").includes("json")) {
    throw new ReportError(404, "Not found.");
  }
  try {
    return (await response.json()) as T;
  } catch {
    throw new ReportError(response.status, "The report file is damaged.");
  }
}

export function describeError(error: unknown): string {
  return error instanceof ReportError ? error.message : "Something went wrong.";
}

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // The files only change when the collector runs, never while the page is open.
        staleTime: Infinity,
        refetchOnWindowFocus: false,
        retry: (failures, error) =>
          !(error instanceof ReportError && error.status === 404) &&
          failures < 2,
      },
    },
  });
}

export function useIndex() {
  return useQuery({
    queryKey: ["index"],
    queryFn: () => fetchReport<ReportIndex>("index.json"),
  });
}

export function useRepo(file: string | undefined) {
  return useQuery({
    queryKey: ["repo", file],
    queryFn: () => fetchReport<RepoReport>(file!),
    enabled: Boolean(file),
  });
}

export function useScenarios() {
  return useQuery({
    queryKey: ["whatif"],
    queryFn: () => fetchReport<Scenario[]>("whatif.json"),
  });
}
