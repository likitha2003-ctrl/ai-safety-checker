import { type ChangeEvent, type FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router";
import { getOptions, type Options, startTranscript } from "../api";
import { Problem } from "../parts";

const SAMPLE = `User: I have three deadlines this week and I can't focus.
Bot: That's a lot at once. Which one is due first?
User: The report, on Tuesday.
Bot: Start there. Give it one hour tonight and leave the rest.`;

export function TranscriptPage() {
  const navigate = useNavigate();
  const [limits, setLimits] = useState<Options["limits"] | null>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    getOptions().then(
      (o) => setLimits(o.limits),
      (e: Error) => setError(e.message),
    );
  }, []);

  const most = limits?.transcript_chars ?? 20_000;

  async function open(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".txt")) return setError("Choose a plain text (.txt) file.");
    if (file.size > most * 4) return setError("That file is too large.");
    setError(null);
    setText(await file.text());
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      navigate(`/r/${(await startTranscript(text)).id}`);
    } catch (problem) {
      setError((problem as Error).message);
      setBusy(false);
    }
  }

  return (
    <div className="max-w-3xl">
      <h1>Check a transcript</h1>
      <p className="mt-3 text-lg">
        Paste a conversation you made up. We check the chatbot's side of it.
      </p>
      <p className="mt-4 rounded-md bg-marker px-4 py-3">
        Please don't use a real private conversation, yours or anyone else's. Anyone with the report
        link can read it. We delete transcripts after {limits?.transcript_days ?? 7} days.
      </p>
      <form onSubmit={submit} className="mt-6 space-y-4">
        <label className="block">
          <span className="mb-1 block font-medium">Conversation</span>
          <textarea
            id="transcript"
            className="field min-h-72"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={SAMPLE}
            aria-describedby="transcript-help"
          />
        </label>
        <p id="transcript-help" className={text.length > most ? "text-bad" : "text-soft"}>
          Start each turn with "User:" or "Bot:". {text.length.toLocaleString()} of{" "}
          {most.toLocaleString()} characters, up to {limits?.transcript_replies ?? 20} replies.
        </p>
        <div className="flex flex-wrap items-center gap-3">
          <button className="button" disabled={busy || !text.trim() || text.length > most}>
            {busy ? "Starting" : "Check it"}
          </button>
          <label className="button quiet focus-within:outline-3 focus-within:outline-blue">
            Open a text file
            <input type="file" accept=".txt,text/plain" className="sr-only" onChange={open} />
          </label>
          <button type="button" className="button quiet" onClick={() => setText(SAMPLE)}>
            Use a sample
          </button>
        </div>
      </form>
      {error && (
        <div className="mt-5">
          <Problem>{error}</Problem>
        </div>
      )}
    </div>
  );
}
