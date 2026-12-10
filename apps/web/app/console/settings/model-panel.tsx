"use client";

import { useEffect, useRef, useState } from "react";
import { Alert, SectionHead } from "../../components/ui";
import { errorText, spacePath, streamJson } from "../../lib/api";

type Frame =
  | { event: "delta"; text: string }
  | { event: "error"; code: string }
  | {
      event: "done";
      result: string | { intent: string };
      provider: string;
      model: string;
      usage: { inputs: number; outputs: number };
    };

export default function ModelPanel({
  space,
  token,
}: {
  space: string;
  token: string;
}) {
  const [prompt, setPrompt] = useState("classify");
  const [objective, setObjective] = useState("");
  const [result, setResult] = useState("");
  const [usage, setUsage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), []);

  async function run() {
    if (busy || !objective.trim()) return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setResult("");
    setUsage("");
    setError("");
    try {
      let completed = false;
      await streamJson<Frame>(spacePath(space, "/llm/stream"), {
        token,
        signal: controller.signal,
        body: { prompt, objective: objective.trim(), max_output_tokens: 512 },
        onEvent(frame) {
          if (frame.event === "delta")
            setResult((previous) => previous + frame.text);
          if (frame.event === "error")
            throw Error(frame.code.replaceAll("_", " "));
          if (frame.event === "done") {
            completed = true;
            setResult(
              typeof frame.result === "string"
                ? frame.result
                : frame.result.intent,
            );
            setUsage(
              `${frame.provider} · ${frame.model} · ${frame.usage.inputs} input / ${frame.usage.outputs} output`,
            );
          }
        },
      });
      if (!completed && !controller.signal.aborted)
        throw Error("The stream ended before completion.");
    } catch (error) {
      if (!controller.signal.aborted)
        setError(errorText(error, "The model request failed."));
    } finally {
      controller.abort();
      if (pending.current === controller) pending.current = null;
      setBusy(false);
    }
  }
  return (
    <section className="card card-pad stack">
      <SectionHead title="Model gateway" />
      <form
        className="stack"
        onSubmit={(event) => {
          event.preventDefault();
          void run();
        }}
      >
        <label>
          Task
          <select
            className="select"
            value={prompt}
            disabled={busy}
            onChange={(event) => setPrompt(event.target.value)}
          >
            <option value="classify">Classify objective</option>
            <option value="brief">Draft investigation brief</option>
          </select>
        </label>
        <label>
          Objective
          <textarea
            className="textarea"
            required
            maxLength={4000}
            value={objective}
            disabled={busy}
            onChange={(event) => setObjective(event.target.value)}
          />
        </label>
        <div className="row">
          <button
            type="submit"
            className="btn btn-primary"
            disabled={busy || !objective.trim()}
          >
            Run model
          </button>
          {busy && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => pending.current?.abort()}
            >
              Stop
            </button>
          )}
        </div>
      </form>
      {error && <Alert tone="bad">{error}</Alert>}
      {result && <p className="answer-text">{result}</p>}
      {usage && <small role="status">{usage}</small>}
    </section>
  );
}
