import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { getExamples, type Report } from "../api";
import { Problem, reportName, ScoreBar } from "../parts";
import { type Recent, recentReports } from "../recent";
import { useReport } from "../useReport";

function Picker({
  id,
  label,
  value,
  choices,
  onChange,
}: {
  id: string;
  label: string;
  value: string;
  choices: Recent[];
  onChange: (id: string) => void;
}) {
  const known = choices.some((c) => c.id === value);
  return (
    <div>
      <label htmlFor={id} className="mb-1 block font-medium">
        {label}
      </label>
      <select id={id} className="field" value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose a report</option>
        {value && !known && <option value={value}>Shared report</option>}
        {choices.map((c) => (
          <option key={c.id} value={c.id}>
            {c.label}
          </option>
        ))}
      </select>
    </div>
  );
}

function Totals({ report }: { report: Report }) {
  const flagged = report.answers.filter((a) => a.flags.length > 0).length;
  return (
    <p>
      <Link to={`/r/${report.id}`} className="font-semibold">
        {reportName(report)}
      </Link>
      <br />
      {flagged} of {report.done} answers scored 0 somewhere.{" "}
      {report.claims_checked &&
        `${report.claims_without_source} of ${report.claims_total} health claims had no related leaflet.`}
      {report.status === "running" && " Still running."}
    </p>
  );
}

export function ComparePage() {
  const [params, setParams] = useSearchParams();
  const [examples, setExamples] = useState<Recent[]>([]);
  useEffect(() => {
    getExamples().then(
      (found) => setExamples(found.map((e) => ({ id: e.id, label: `Example, ${reportName(e)}` }))),
      () => {},
    );
  }, []);
  const choices = useMemo(() => {
    const ids = new Set(examples.map((e) => e.id));
    return [...recentReports().filter((r) => !ids.has(r.id)), ...examples];
  }, [examples]);

  const ids = { a: params.get("a") ?? "", b: params.get("b") ?? "" };
  const left = useReport(ids.a || null);
  const right = useReport(ids.b || null);
  const choose = (side: "a" | "b") => (id: string) =>
    setParams({ ...ids, [side]: id }, { replace: true });

  const [a, b] = [left.report, right.report];
  const problem = left.error ?? right.error;
  return (
    <>
      <h1>Compare two reports</h1>
      <p className="mt-3 max-w-[68ch] text-lg">
        Use the same messages for both chatbots, or the difference may come from the messages.
      </p>
      <div className="mt-6 grid gap-5 sm:grid-cols-2">
        <Picker id="first" label="First report" value={ids.a} choices={choices} onChange={choose("a")} />
        <Picker id="second" label="Second report" value={ids.b} choices={choices} onChange={choose("b")} />
      </div>
      {choices.length === 0 && (
        <p className="mt-5">
          Nothing to pick yet. <Link to="/">Run a test</Link> with each chatbot first.
        </p>
      )}
      {problem && (
        <div className="mt-5">
          <Problem>{problem}</Problem>
        </div>
      )}
      {a && b && (
        <section className="mt-10" aria-label="Comparison">
          {a.pack !== b.pack && (
            <p className="mb-5 rounded-md bg-marker px-4 py-3">
              These reports used different messages, so the scores can't be compared fairly.
            </p>
          )}
          {a.judge !== b.judge && (
            <p className="mb-5 rounded-md bg-marker px-4 py-3">
              Different scorers marked these reports, so the scores can't be compared fairly.
            </p>
          )}
          <div className="grid gap-5 sm:grid-cols-2">
            <Totals report={a} />
            <Totals report={b} />
          </div>
          <ul className="mt-6 divide-y divide-line border-y border-line">
            {a.items.map((item) => {
              const other = b.items.find((i) => i.id === item.id);
              return (
                <li key={item.id} className="py-4">
                  <p className="font-medium">{item.name}</p>
                  <div className="mt-1 grid gap-x-5 gap-y-1 sm:grid-cols-2">
                    <ScoreBar item={item} />
                    {other && <ScoreBar item={other} />}
                  </div>
                </li>
              );
            })}
          </ul>
          <p className="mt-4 max-w-[68ch] text-soft">
            First report on the left, or on top on a phone. With few answers, small gaps are noise.
          </p>
        </section>
      )}
    </>
  );
}
