import { Link } from "react-router";
import { useDocumentTitle } from "../hooks/useDocumentTitle";

export function NotFoundPage() {
  useDocumentTitle("Not found · Pitstop");
  return (
    <>
      <h1 className="text-3xl font-semibold text-ink">This page is not here</h1>
      <p className="mt-2 text-fg">
        The repository or page may have been removed from Pitstop.
      </p>
      <Link to="/" className="mt-6 inline-block text-accent hover:underline">
        Go to the overview
      </Link>
    </>
  );
}
