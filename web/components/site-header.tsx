import Link from "next/link";

import { ThemeToggle } from "@/components/theme-toggle";

export const REPO_URL = "https://github.com/issamYahiaoui/rag-pr-gate";
export const ALL_PROJECTS_URL = "https://agent-stack.mr-issam-yahiaoui.workers.dev";

/** The bar at the top of every page: the project's name, its source, its siblings and the theme. */
export function SiteHeader() {
  return (
    <header className="top">
      <div className="wrap">
        <Link className="brand" href="/">
          Gatekeeper
        </Link>
        <nav aria-label="Project">
          <a href={REPO_URL} data-keep>
            GitHub
          </a>
          <a href={ALL_PROJECTS_URL} data-keep>
            All projects
          </a>
        </nav>
        <ThemeToggle />
      </div>
    </header>
  );
}
