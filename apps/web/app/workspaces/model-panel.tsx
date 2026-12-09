"use client";
import { useEffect, useRef, useState } from "react";

export default function ModelPanel({
  space,
  token,
}: {
  space: string;
  token: string;
}) {
  const [objective, setObjective] = useState("");
  const [prompt, setPrompt] = useState("classify");
  const [result, setResult] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const current = useRef<AbortController | null>(null);
  useEffect(() => () => current.current?.abort(), []);
  async function run() {
    const controller = new AbortController();
    current.current = controller;
    setBusy(true);
    setResult("");
    setStatus("Generating…");
    try {
      const response = await fetch(`/api/v1/workspaces/${space}/llm/stream`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ prompt, objective, max_output_tokens: 512 }),
        signal: controller.signal,
      });
      if (!response.ok)
        throw new Error((await response.json()).detail ?? "Request failed");
      if (!response.body) throw new Error("Stream unavailable");
      const reader = response.body
        .pipeThrough(new TextDecoderStream())
        .getReader();
      let buffer = "";
      let complete = false;
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += value;
        let boundary = buffer.indexOf("\n\n");
        while (boundary >= 0) {
          const frame = buffer.slice(0, boundary);
          buffer = buffer.slice(boundary + 2);
          const data = frame
            .split("\n")
            .find((line) => line.startsWith("data: "));
          if (data) {
            const event = JSON.parse(data.slice(6));
            if (event.event === "delta")
              setResult((previous) => previous + event.text);
            if (event.event === "error") {
              const errors: Record<string, string> = {
                provider_busy: "The model is busy. Try again shortly.",
                provider_connection:
                  "The API could not reach the model. Try again shortly.",
                timeout: "The model took too long to respond. Try again.",
              };
              throw new Error(errors[event.code] ?? event.code);
            }
            if (event.event === "done") {
              setResult(
                typeof event.result === "string"
                  ? event.result
                  : event.result.intent,
              );
              setStatus(
                `${event.provider} · ${event.model} · ${event.usage.inputs} input / ${event.usage.outputs} output (${event.usage.source})`,
              );
              complete = true;
            }
          }
          boundary = buffer.indexOf("\n\n");
        }
      }
      if (!complete) throw new Error("Stream ended before completion");
    } catch (error) {
      if (!controller.signal.aborted)
        setStatus(error instanceof Error ? error.message : "Request failed");
    } finally {
      controller.abort();
      setBusy(false);
    }
  }
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        void run();
      }}
    >
      <h2>Model gateway</h2>
      <label>
        Task
        <select
          value={prompt}
          disabled={busy}
          onChange={(e) => setPrompt(e.target.value)}
        >
          <option value="classify">Classify objective</option>
          <option value="brief">Draft investigation brief</option>
        </select>
      </label>
      <label>
        Objective
        <textarea
          required
          maxLength={4000}
          value={objective}
          disabled={busy}
          onChange={(e) => setObjective(e.target.value)}
        />
      </label>
      <button type="submit" disabled={busy || !objective.trim()}>
        Generate
      </button>
      {result && <pre style={{ whiteSpace: "pre-wrap" }}>{result}</pre>}
      <p aria-live="polite">{status}</p>
    </form>
  );
}
