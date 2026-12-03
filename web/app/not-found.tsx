import Link from "next/link";

export default function NotFound() {
  return (
    <main id="main" className="wrap flex flex-1 flex-col items-start justify-center gap-4 py-16">
      <p className="eyebrow">404</p>
      <h1>Nothing here.</h1>
      <p className="lead">This page does not exist. The playground has two views.</p>
      <div className="flex flex-wrap gap-2">
        <Link className="btn" href="/">
          Ask the docs
        </Link>
        <Link className="btn outline" href="/gate">
          The gate on a pull request
        </Link>
      </div>
    </main>
  );
}
