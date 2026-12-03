import Link from "next/link";

export default function NotFound() {
  return (
    <main id="main" className="wrap page">
      <section className="section">
        <div className="section-head">
          <p className="eyebrow">404</p>
          <h1>Nothing here.</h1>
          <p className="lead">This page does not exist. The playground has two views.</p>
        </div>
        <div className="chips">
          <Link className="btn" href="/">
            Ask the docs
          </Link>
          <Link className="btn outline" href="/gate">
            The gate on a pull request
          </Link>
        </div>
      </section>
    </main>
  );
}
