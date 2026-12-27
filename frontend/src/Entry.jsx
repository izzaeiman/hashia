import { useId, useState } from "react";

/** One question with its answer. The passages it cites sit in the margin beside it. */
export default function Entry({ entry, t }) {
  const [active, setActive] = useState(null);
  const prefix = useId();
  const { question, status, result, error } = entry;

  function show(number) {
    setActive(number);
    document.getElementById(`${prefix}-${number}`)?.scrollIntoView({ block: "nearest" });
  }

  const cite = (number) => {
    const source = result.sources[number - 1];
    return (
      <button
        type="button"
        className="cite"
        aria-pressed={active === number}
        aria-label={`${t.page} ${source.page}, ${source.title}`}
        onClick={() => show(number)}
      >
        {number}
      </button>
    );
  };

  // Turn "word [1]" into the word and a button for the passage, kept on the same line.
  const parts = (result?.answer ?? "").split(/(\S*\s*\[\d+\])/).map((part, i) => {
    const [, word, number] = part.match(/^(\S*)\s*\[(\d+)\]$/) ?? [];
    if (!number) return part;
    return (
      <span key={i} className="nobreak">
        {word}
        {cite(Number(number))}
      </span>
    );
  });

  const urdu = result?.language === "ur";
  return (
    <article className="entry" dir={result ? (urdu ? "rtl" : "ltr") : undefined}>
      <div className="body">
        <h2 dir="auto" lang={/[؀-ۿ]/.test(question) ? "ur" : "en"}>
          {question}
        </h2>
        {status === "waiting" && <p className="waiting">{t.looking}</p>}
        {status === "error" && (
          <p className="error" role="alert">
            {error === "network" ? t.network : error}
          </p>
        )}
        {result && (
          <p lang={result.language} className={result.found ? "answer" : "answer missing"}>
            {parts}
          </p>
        )}
      </div>

      {result?.found && (
        <ol className="margin">
          {result.sources.map((source) => {
            const sourceUrdu = /[؀-ۿ]/.test(source.text.slice(0, 80));
            return (
              <li
                key={source.number}
                id={`${prefix}-${source.number}`}
                className={active === source.number ? "active" : undefined}
              >
                <span className="number">{source.number}</span>
                <p className="where">
                  <bdi>{source.title}</bdi>
                  <br />
                  {t.page} {source.page}
                </p>
                <p className="passage" dir={sourceUrdu ? "rtl" : "ltr"} lang={sourceUrdu ? "ur" : "en"}>
                  {source.text}
                </p>
                <a href={source.url} target="_blank" rel="noreferrer">
                  {source.url.includes("#page=") ? t.openPage : t.openFile}
                </a>
              </li>
            );
          })}
        </ol>
      )}
    </article>
  );
}
