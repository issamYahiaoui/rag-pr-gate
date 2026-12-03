import Link from "next/link";

export const REPO_URL = "https://github.com/issamYahiaoui/rag-pr-gate";
export const ALL_PROJECTS_URL = "https://agent-stack.mr-issam-yahiaoui.workers.dev";

/** The bar at the top of every page: the project's name, its siblings, its source and the theme. */
export function SiteHeader() {
  return (
    <header className="top">
      <div className="wrap">
        <Link className="brand" href="/">
          Gatekeeper
        </Link>
        <nav aria-label="Project">
          <a href={ALL_PROJECTS_URL} data-keep>
            All projects
          </a>
          <a href={REPO_URL} data-keep>
            GitHub
          </a>
        </nav>
        {/* An icon, drawn by the stylesheet. Hidden until the design system's script binds it, so it
            never shows as a button that does nothing. */}
        <button className="theme" type="button" aria-label="Light theme" hidden />
      </div>
    </header>
  );
}
