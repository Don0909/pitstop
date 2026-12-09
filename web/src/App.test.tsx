import { readFileSync } from "node:fs";
import { join } from "node:path";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { axeViolations } from "./test/axe";

// The real files the collector exported, so the tests see what the site shows.
const REPORTS = join(__dirname, "..", "public", "reports");

function serveReports(missing: string[] = []) {
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const path = String(input).split("/reports/")[1];
    if (!path || missing.includes(path))
      return new Response("Not found", { status: 404 });
    try {
      const body = readFileSync(join(REPORTS, path), "utf-8");
      return new Response(body, {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    } catch {
      return new Response("Not found", { status: 404 });
    }
  });
}

function renderAt(path: string) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Overview", () => {
  it("shows one card per repository and the step worth speeding up", async () => {
    serveReports();
    renderAt("/");
    const cards = await screen.findAllByRole("article");
    expect(cards).toHaveLength(3);
    const logn = cards.find((c) => within(c).queryByText("Logn"))!;
    expect(
      within(logn).getByText(/End-to-end \/ npm run e2e, \d+% of its job/),
    ).toHaveClass("text-slow-text");
    const pitstop = cards.find((c) => within(c).queryByText("Pitstop"))!;
    expect(
      within(pitstop).getByText("No CI runs collected yet."),
    ).toBeInTheDocument();
    expect(await axeViolations()).toEqual([]);
  });

  it("says so when the reports cannot be loaded", async () => {
    serveReports(["index.json"]);
    renderAt("/");
    expect(await screen.findByRole("alert")).toHaveTextContent("Not found.");
  });
});

describe("Repository", () => {
  it("shows where the time goes, slowest job first", async () => {
    serveReports();
    renderAt("/repos/Don0909/reservas-excursiones-islandia");
    const table = await screen.findByRole("table", {
      name: /Typical \(p50\) and slow \(p90\) time/,
    });
    const rows = within(table).getAllByRole("row").slice(1);
    expect(within(rows[0]).getByRole("rowheader")).toHaveTextContent(
      "Guide app",
    );
    expect(
      within(table).getByText(/npm run build:web: \d+ s \(biggest step\)/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/npm run build:web takes \d+% of the Guide app job/),
    ).toBeInTheDocument();
    expect(await axeViolations()).toEqual([]);
  });

  it("does not judge a change with too few runs after it", async () => {
    serveReports();
    renderAt("/repos/Don0909/reservas-excursiones-islandia");
    expect(
      await screen.findByRole("link", {
        name: "PR #12: run only the checks that changed",
      }),
    ).toHaveAttribute(
      "href",
      "https://github.com/Don0909/reservas-excursiones-islandia/pull/12",
    );
    expect(
      screen.getByText(/Too early to judge: Pitstop needs 5 runs on each side/),
    ).toBeInTheDocument();
    expect(screen.getByText(/No flaky runs/)).toBeInTheDocument();
  });

  it("explains an empty repository", async () => {
    serveReports();
    renderAt("/repos/Don0909/pitstop");
    expect(
      await screen.findByText(/No CI runs collected yet/),
    ).toBeInTheDocument();
    expect(await axeViolations()).toEqual([]);
  });

  it("shows not found for a repository Pitstop does not follow", async () => {
    serveReports();
    renderAt("/repos/someone/else");
    expect(
      await screen.findByRole("heading", { name: "This page is not here" }),
    ).toBeInTheDocument();
  });
});

describe("What if", () => {
  it("replays each scenario with before and after values written out", async () => {
    serveReports();
    renderAt("/what-if");
    const cards = await screen.findAllByRole("article");
    expect(cards).toHaveLength(2);
    const filters = cards[0];
    expect(within(filters).getByText("20 min 35 s")).toBeInTheDocument();
    expect(
      within(filters).getByText("13 min 14 s (36% less)"),
    ).toBeInTheDocument();
    expect(
      within(filters).getByText("4 of 18 runs would start no job at all."),
    ).toBeInTheDocument();
    expect(await axeViolations()).toEqual([]);
  });

  it("lists the runs as a table and shows the rules", async () => {
    serveReports();
    renderAt("/what-if");
    const [filters] = await screen.findAllByRole("article");
    await userEvent.click(within(filters).getByText("Runs as a table"));
    const table = within(filters).getByRole("table", {
      name: "Which jobs each replayed run would start",
    });
    expect(within(table).getAllByRole("row")).toHaveLength(19);
    await userEvent.click(within(filters).getByText("Rules"));
    expect(within(filters).getByText(/only_if_changed/)).toBeInTheDocument();
  });

  it("only shows the run strip when a scenario skips jobs", async () => {
    serveReports();
    renderAt("/what-if");
    const [, cache] = await screen.findAllByRole("article");
    expect(within(cache).queryByText("Run by run")).not.toBeInTheDocument();
  });
});
