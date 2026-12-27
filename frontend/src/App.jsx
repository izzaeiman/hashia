import { useCallback, useEffect, useRef, useState } from "react";
import { ask, getDocuments, getHealth } from "./api.js";
import { examples, strings } from "./strings.js";
import Documents from "./Documents.jsx";
import Entry from "./Entry.jsx";

export default function App() {
  const [ui, setUi] = useState("en");
  const [entries, setEntries] = useState([]);
  const [question, setQuestion] = useState("");
  const [documents, setDocuments] = useState(null);
  const [offline, setOffline] = useState(false);
  const nextId = useRef(0);
  const latest = useRef(null);
  const t = strings[ui];
  const busy = entries.some((e) => e.status === "waiting");

  const refresh = useCallback(() => {
    getDocuments().then(setDocuments, () => {});
  }, []);

  useEffect(() => {
    refresh();
    getHealth().then((h) => setOffline(h.offline), () => {});
  }, [refresh]);

  // While a new document is being read, keep checking on it.
  const reading = documents?.some((d) => d.status === "processing");
  useEffect(() => {
    if (!reading) return;
    const timer = setInterval(refresh, 3000);
    return () => clearInterval(timer);
  }, [reading, refresh]);

  useEffect(() => {
    document.documentElement.lang = ui;
    document.documentElement.dir = ui === "ur" ? "rtl" : "ltr";
  }, [ui]);

  useEffect(() => {
    latest.current?.scrollIntoView({ block: "start" });
  }, [entries.length]);

  async function submit(text) {
    const asked = text.trim();
    if (asked.length < 2 || busy) return;
    const id = nextId.current++;
    const update = (change) =>
      setEntries((all) => all.map((e) => (e.id === id ? { ...e, ...change } : e)));
    // The last few answers let a follow-up like "and for hostel students?" make sense.
    const history = entries
      .filter((e) => e.status === "done")
      .slice(-3)
      .map((e) => ({ question: e.question, answer: e.result.answer.slice(0, 3000) }));
    setQuestion("");
    setEntries((all) => [...all, { id, question: asked, status: "waiting" }]);
    try {
      update({ status: "done", result: await ask(asked, history) });
    } catch (error) {
      update({ status: "error", error: error.message });
      setQuestion((current) => current || asked);
    }
  }

  return (
    <div className="page">
      <header>
        <h1>{t.title}</h1>
        <button
          type="button"
          className="plain"
          lang={ui === "en" ? "ur" : "en"}
          onClick={() => setUi(ui === "en" ? "ur" : "en")}
        >
          {t.other}
        </button>
      </header>

      <main>
        <p className="intro">{t.intro}</p>
        {offline && <p className="notice">{t.offline}</p>}

        {entries.length === 0 && documents?.length > 0 && (
          <ul className="examples">
            {examples.map((example) => (
              <li key={example}>
                <button type="button" dir="auto" lang={/[؀-ۿ]/.test(example) ? "ur" : "en"} onClick={() => submit(example)}>
                  {example}
                </button>
              </li>
            ))}
          </ul>
        )}

        <div aria-live="polite">
          {entries.map((entry, i) => (
            <div key={entry.id} ref={i === entries.length - 1 ? latest : null}>
              <Entry entry={entry} t={t} />
            </div>
          ))}
        </div>

        <form
          className="ask"
          onSubmit={(event) => {
            event.preventDefault();
            submit(question);
          }}
        >
          <input
            dir="auto"
            value={question}
            maxLength={500}
            placeholder={t.placeholder}
            aria-label={t.placeholder}
            onChange={(event) => setQuestion(event.target.value)}
          />
          <button type="submit" disabled={busy || question.trim().length < 2}>
            {t.ask}
          </button>
        </form>

        {entries.length > 0 && !busy && (
          <button type="button" className="plain restart" onClick={() => setEntries([])}>
            {t.restart}
          </button>
        )}

        <Documents documents={documents} refresh={refresh} t={t} />
      </main>
    </div>
  );
}
