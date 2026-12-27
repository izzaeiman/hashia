import { useState } from "react";
import { addDocument, removeDocument } from "./api.js";

export default function Documents({ documents, refresh, t }) {
  const [password, setPassword] = useState("");
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  async function run(action) {
    setBusy(true);
    setMessage("");
    try {
      setMessage((await action()) ?? "");
      refresh();
    } catch (error) {
      setMessage(error.message === "network" ? t.network : error.message);
    } finally {
      setBusy(false);
    }
  }

  function add(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const file = form.elements.file.files[0];
    run(async () => {
      const result = await addDocument(file, password);
      form.elements.file.value = "";
      return result.is_new ? t.added : t.duplicate;
    });
  }

  function remove(document) {
    if (window.confirm(t.confirmRemove(document.title))) {
      run(() => removeDocument(document.id, password));
    }
  }

  return (
    <section className="documents">
      <h2>{t.documents}</h2>
      {documents?.length === 0 && <p>{t.none}</p>}
      <ul>
        {documents?.map((d) => (
          <li key={d.id}>
            <a href={`/api/documents/${d.id}/file`} target="_blank" rel="noreferrer">
              <bdi>{d.title}</bdi>
            </a>{" "}
            <span>
              {d.status === "ready" && t.pages(d.pages)}
              {d.status === "processing" && t.reading}
              {d.reader?.includes("no OCR") && `. ${t.noOcr}`}
              {d.status === "failed" && `${t.failed}: ${d.error}`}
            </span>
            {open && (
              <button
                type="button"
                className="plain"
                disabled={busy || !password}
                aria-label={`${t.remove} ${d.title}`}
                onClick={() => remove(d)}
              >
                {t.remove}
              </button>
            )}
          </li>
        ))}
      </ul>

      <details open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
        <summary>{t.manage}</summary>
        <form onSubmit={add}>
          <label>
            {t.password}
            <input
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </label>
          <label>
            {t.choose}
            <input type="file" name="file" required accept=".pdf,.txt,.md" />
          </label>
          <button type="submit" disabled={busy}>
            {busy ? t.adding : t.add}
          </button>
        </form>
        <p role="status">{message}</p>
      </details>
    </section>
  );
}
