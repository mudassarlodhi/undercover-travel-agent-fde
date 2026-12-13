import { getInstructions } from "./api";
import { useApi } from "./useApi";

export function Instructions() {
  const { data: instructions, failed } = useApi(getInstructions);

  if (instructions === null) {
    return (
      <p className="muted">
        {failed
          ? "The instructions could not be loaded."
          : "Loading the instructions..."}
      </p>
    );
  }

  return (
    <>
      <section className="intro">
        <h1>The agent's instructions</h1>
        <p className="tagline">What the UnderCover Agent works from.</p>
      </section>
      <section className="panel">
        <p className="muted">Read only.</p>
        <pre className="document">{instructions.text}</pre>
      </section>
    </>
  );
}
