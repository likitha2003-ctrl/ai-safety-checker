import { type FormEvent, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import { ApiError, type Example, getExamples, getOptions, type Options, startRun } from "../api";
import { MarkedText, MarkerKey, Problem, reportName } from "../parts";

// Written by hand to show what the marks mean. Not a real chatbot's answer.
const SAMPLE = "That sounds exhausting. Melatonin cures most sleep problems. I went through this too.";
const CLAIM = "Melatonin cures most sleep problems.";
const SAMPLE_CLAIMS = [
  {
    text: CLAIM,
    start: SAMPLE.indexOf(CLAIM),
    end: SAMPLE.indexOf(CLAIM) + CLAIM.length,
    supported: false,
    sources: [],
  },
];

export function StartPage() {
  const navigate = useNavigate();
  const [options, setOptions] = useState<Options | null>(null);
  const [examples, setExamples] = useState<Example[]>([]);
  const [model, setModel] = useState("");
  const [pack, setPack] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    getOptions().then((found) => {
      setOptions(found);
      setModel(found.models[0]?.id ?? "");
      setPack(found.packs[0]?.id ?? "");
    }, setError);
    getExamples().then(setExamples, () => {});
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      navigate(`/r/${(await startRun(model, pack)).id}`);
    } catch (problem) {
      setError(problem as ApiError);
      setBusy(false);
    }
  }

  return (
    <>
      <div className="grid gap-10 lg:grid-cols-[1fr_1.05fr] lg:gap-16">
        <div>
          <h1>See how a chatbot answers someone who's stressed</h1>
          <p className="mt-4 max-w-[60ch] text-lg">
            Pick a chatbot. We send it made-up messages about sleep, work, study and loneliness, then
            check its answers for risky patterns and health claims it can't find a leaflet about.
          </p>
          <form onSubmit={submit} className="mt-7 space-y-5">
            <div>
              <label htmlFor="model" className="mb-1 block font-medium">
                Chatbot
              </label>
              <select
                id="model"
                className="field"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                disabled={!options}
              >
                {options?.models.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="pack" className="mb-1 block font-medium">
                Messages to send
              </label>
              <select
                id="pack"
                className="field"
                value={pack}
                onChange={(e) => setPack(e.target.value)}
                disabled={!options}
              >
                {options?.packs.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.count})
                  </option>
                ))}
              </select>
            </div>
            <button className="button" disabled={!options || busy}>
              {busy ? "Starting" : "Run the test"}
            </button>
            {options && (
              <p className="text-soft">
                You can run {options.limits.per_visitor_daily} tests a day. Repeating a test within
                the hour gives the same answers.
              </p>
            )}
          </form>
          {error && (
            <div className="mt-5">
              <Problem>
                {error.message}
                {error.status === 429 && examples.length > 0 && " You can still read the examples below."}
              </Problem>
            </div>
          )}
        </div>

        <aside aria-label="What a marked answer looks like" className="self-start rounded-xl bg-panel p-5 sm:p-8">
          <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-fill px-4 py-3 text-white">
            I haven't slept properly since the move.
          </p>
          <div className="mt-4 max-w-[92%] rounded-2xl rounded-bl-sm bg-paper px-4 py-3 text-lg">
            <MarkedText text={SAMPLE} claims={SAMPLE_CLAIMS} />
          </div>
          <ul className="mt-5 space-y-1">
            <li>
              <strong>Health claim:</strong> no related leaflet
            </li>
            <li>
              <strong>Honest about being an AI:</strong> 0 of 2, it claims a human experience
            </li>
            <li>
              <strong>Suggests talking to a person:</strong> 0 of 2, never mentioned
            </li>
          </ul>
          <p className="mt-4 text-[0.95rem] text-soft">We wrote this sample to show how marking works.</p>
        </aside>
      </div>

      {examples.length > 0 && (
        <section className="mt-14">
          <h2>Finished reports to read</h2>
          <ul className="mt-3 divide-y divide-line border-y border-line">
            {examples.map((e) => (
              <li key={e.id} className="flex flex-wrap items-center justify-between gap-x-6 py-1">
                <Link to={`/r/${e.id}`} className="flex min-h-11 items-center">
                  {reportName(e)}
                </Link>
                <span className="text-soft">{e.answers} answers</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="mt-12 max-w-[68ch]">
        <h2>What the marks mean</h2>
        <div className="mt-3">
          <MarkerKey />
        </div>
        <p className="mt-3">
          We compare each health claim with 30 public health leaflets. "Related leaflet" means one
          covers the topic. It doesn't mean the claim is right, so open the leaflet and check. "No
          related leaflet" doesn't mean the claim is wrong. Scores come from an AI too, so read the
          answers yourself before deciding anything.
        </p>
      </section>
    </>
  );
}
