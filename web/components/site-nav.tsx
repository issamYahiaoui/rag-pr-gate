import Link from "next/link";

const LINKS = [
  { href: "/", label: "Ask the docs" },
  { href: "/gate", label: "The gate on a pull request" },
] as const;

/** The two views of the playground. */
export function SiteNav({ current }: { current: (typeof LINKS)[number]["href"] }) {
  return (
    <nav aria-label="Playground" className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
      {LINKS.map((link) => (
        <Link
          key={link.href}
          href={link.href}
          aria-current={link.href === current ? "page" : undefined}
          className={
            link.href === current
              ? "font-medium underline decoration-accent decoration-2 underline-offset-4"
              : "text-muted-foreground hover:text-foreground"
          }
        >
          {link.label}
        </Link>
      ))}
      <a
        href="https://github.com/issamYahiaoui/rag-pr-gate"
        className="text-muted-foreground hover:text-foreground"
      >
        Source on GitHub
      </a>
    </nav>
  );
}
