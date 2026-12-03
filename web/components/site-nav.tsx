import Link from "next/link";

const LINKS = [
  { href: "/", label: "Ask the docs" },
  { href: "/gate", label: "The gate on a pull request" },
] as const;

/** The two views of the playground, as pills; the current one is filled. */
export function SiteNav({ current }: { current: (typeof LINKS)[number]["href"] }) {
  return (
    <nav aria-label="Playground" className="chips">
      {LINKS.map((link) => (
        <Link
          key={link.href}
          href={link.href}
          aria-current={link.href === current ? "page" : undefined}
          className={`chip inline-flex items-center no-underline ${link.href === current ? "bg-ink text-on-ink" : ""}`}
        >
          {link.label}
        </Link>
      ))}
    </nav>
  );
}
