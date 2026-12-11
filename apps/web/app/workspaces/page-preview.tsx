"use client";
import { sessionFetch } from "../lib/api";
import { useEffect, useState } from "react";

type Region = {
  text: string;
  confidence: number;
  box: [number, number, number, number];
};
type Page = { name: string; regions: Region[]; width: number; height: number };

export default function PagePreview({
  base,

  doc,
  page,
  ask,
}: {
  base: string;

  doc: string;
  page: number;
  ask: boolean;
}) {
  const [src, setSrc] = useState("");
  const [metadata, setMetadata] = useState<Page | null>(null);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [highlight, setHighlight] = useState<number | null>(null);
  const path = `${base}/documents/${doc}/pages/${page}`;
  useEffect(() => {
    const controller = new AbortController();
    const options = {
      signal: controller.signal,
    };
    let objectUrl = "";
    Promise.all([
      sessionFetch(path, options),
      sessionFetch(`${path}/preview`, options),
    ])
      .then(async ([meta, preview]) => {
        if (!meta.ok || !preview.ok)
          throw Error("Page preview is unavailable.");
        const [data, blob] = await Promise.all([meta.json(), preview.blob()]);
        if (!controller.signal.aborted) {
          objectUrl = URL.createObjectURL(blob);
          setMetadata(data);
          setSrc(objectUrl);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setError("Could not load page evidence.");
      });
    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [path]);
  const region = highlight === null ? undefined : metadata?.regions[highlight];
  return (
    <article>
      <h3>
        {metadata?.name ?? "Document"} · Page {page}
      </h3>
      {src && (
        <figure
          style={{
            margin: 0,
            position: "relative",
            width: "fit-content",
            maxWidth: "100%",
          }}
        >
          {/* The preview is an authenticated raster stored as a local blob URL. */}
          {/* biome-ignore lint/performance/noImgElement: blob URL cannot use remote image optimization */}
          <img
            src={src}
            alt={`Page ${page} of ${metadata?.name ?? "the document"}`}
            style={{ display: "block", maxWidth: "100%", height: "auto" }}
          />
          {region && (
            <span
              aria-hidden="true"
              style={{
                position: "absolute",
                border: "2px solid white",
                boxShadow: "0 0 0 1px black, inset 0 0 0 1px black",
                pointerEvents: "none",
                left: `${100 * region.box[0]}%`,
                top: `${100 * region.box[1]}%`,
                width: `${100 * (region.box[2] - region.box[0])}%`,
                height: `${100 * (region.box[3] - region.box[1])}%`,
              }}
            />
          )}
        </figure>
      )}
      {!!metadata?.regions.length && (
        <details>
          <summary>OCR text and locations</summary>
          <ul>
            {metadata.regions.map((line, i) => (
              <li key={`${line.box.join(",")}-${line.text}`}>
                <button
                  type="button"
                  aria-pressed={highlight === i}
                  onClick={() => setHighlight(i)}
                >
                  {line.text} · {Math.round(line.confidence * 100)}%
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}
      {ask && metadata && (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            setBusy(true);
            setError("");
            setAnswer("");
            void sessionFetch(`${path}/interpret`, {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
              },
              body: JSON.stringify({ question, send_to_gemini: true }),
            })
              .then(async (response) => {
                const data = await response.json();
                if (!response.ok)
                  throw Error(
                    typeof data.detail === "string"
                      ? data.detail
                      : "Vision request failed.",
                  );
                setAnswer(data.answer);
              })
              .catch((e) => setError(e.message))
              .finally(() => setBusy(false));
          }}
        >
          <label>
            Question about this page
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              minLength={3}
              maxLength={500}
              required
            />
          </label>
          <button type="submit" disabled={busy}>
            Send this page to Gemini
          </button>
        </form>
      )}
      {answer && (
        <p role="status">
          {answer}{" "}
          <small>Model interpretation · verify against page {page}</small>
        </p>
      )}
      {error && <p role="alert">{error}</p>}
    </article>
  );
}
