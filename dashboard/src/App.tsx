import { useEffect, useState } from "react";
import { ClaimPage } from "./Claim";
import { Instructions } from "./Instructions";
import { Queue } from "./Queue";

function useHashPath(): string {
  const [path, setPath] = useState(() => window.location.hash.slice(1) || "/");

  useEffect(() => {
    const onHashChange = () => {
      setPath(window.location.hash.slice(1) || "/");
    };
    window.addEventListener("hashchange", onHashChange);
    return () => {
      window.removeEventListener("hashchange", onHashChange);
    };
  }, []);

  return path;
}

function route(path: string) {
  if (path === "/") return <Queue />;
  if (path === "/instructions") return <Instructions />;
  const claim = /^\/claims\/([^/]+)$/.exec(path);
  if (claim) return <ClaimPage key={claim[1]} claimId={claim[1]} />;
  return (
    <section className="panel">
      <h1>Not found</h1>
      <p>There is no page at this address.</p>
    </section>
  );
}

export function App() {
  const path = useHashPath();

  return (
    <div className="app">
      <header className="masthead">
        <a className="wordmark" href="#/">
          UnderCover
        </a>
        <nav aria-label="Pages">
          <a href="#/">Queue</a>
          <a href="#/instructions">Instructions</a>
        </nav>
      </header>
      <main>{route(path)}</main>
    </div>
  );
}
