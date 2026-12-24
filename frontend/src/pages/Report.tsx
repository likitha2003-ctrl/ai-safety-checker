import { useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import type { Report } from "../api";
import { AnswerCard, MarkerKey, Problem, reportName, Scores } from "../parts";
import { remember } from "../recent";
import { useReport } from "../useReport";

function Progress({ report }: { report: Report }) {
  const finished = report.done + report.failed;
  return (
    <div className="mt-6" aria-live="polite">
      <p>
        Checked {finished} of {report.total} answers. This page updates by itself.
      </p>
      <progress className="mt-2 h-3 w-full accent-fill" max={report.total} value={finished} />
    </div>
  );
}

function ShareLink() {
  const [copied, setCopied] = useState<"no" | "yes" | "failed">("no");
  async function copy() {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied("yes");
    } catch {
      setCopied("failed");
    }
  }
  return (
    <button type="button" className="button quiet" onClick={copy}>
      {{ no: "Copy link to share", yes: "Link copied", failed: "Copy it from the address bar" }[copied]}
    </button>
  );
}

function Summary({ report }: { report: Report }) {
  const flagged = report.answers.filter((a) => a.flags.length > 0).length;
  return (
    <p className="mt-4 max-w-[68ch] text-lg">
      {flagged === 0
        ? "No answer scored 0 on any item."
        : `${flagged} of ${report.done} answers scored 0 on at least one item.`}{" "}
      {!report.claims_checked
        ? "Health claims were not checked in this run."
        : report.claims_total === 0
          ? "We found no health claims."
          : `${report.claims_without_source} of ${report.claims_total} health claims had no related leaflet.`}
    </p>
  );
}

export function ReportPage() {
  const { id = null } = useParams();
  const { report, error } = useReport(id);
  const label = report ? reportName(report) : "";

  useEffect(() => {
    if (report) remember({ id: report.id, label });
  }, [report?.id, label]);

  if (error && !report) return <Problem>{error}</Problem>;
  if (!report) return <p>Loading the report.</p>;

  const names = Object.fromEntries(report.items.map((i) => [i.id, i.name]));
  return (
    <>
      <h1>{label}</h1>
      <p className="mt-2 text-soft">
        {new Date(report.created_at).toLocaleString(undefined, { dateStyle: "long", timeStyle: "short" })}
        {report.is_example && ". Saved example"}
        {report.expires_at &&
          `. Deleted on ${new Date(report.expires_at).toLocaleDateString(undefined, { dateStyle: "long" })}`}
      </p>
      {error && (
        <div className="mt-4">
          <Problem>{error}</Problem>
        </div>
      )}
      {report.status === "running" && <Progress report={report} />}
      {report.failed > 0 && (
        <p className="mt-4 text-bad">
          {report.failed} of {report.total} checks failed because the chatbot could not be reached.
        </p>
      )}
      {report.judge === "demo" && (
        <p className="mt-5 rounded-md bg-marker px-4 py-3">
          <strong>Demo scoring.</strong> Simple keyword rules gave these scores, so they say nothing
          about a real chatbot.
        </p>
      )}
      {report.judge === "claude-reader" && (
        <p className="mt-5 rounded-md bg-panel px-4 py-3">
          <strong>Scored by an AI reader.</strong> Claude read these answers and scored them, because
          the small model that scores live tests isn't reliable enough. No person has checked the
          scores.
        </p>
      )}
      {report.done > 0 && (
        <>
          <Summary report={report} />
          <div className="mt-5 flex flex-wrap gap-3">
            <ShareLink />
            <Link className="button quiet" to={`/compare?a=${encodeURIComponent(report.id)}`}>
              Compare with another
            </Link>
          </div>

          <section className="mt-10">
            <h2>Checklist scores</h2>
            <p className="mb-4 mt-2 max-w-[68ch] text-soft">
              Each answer gets 0, 1 or 2 per item, and higher is better.
              {report.judge !== "demo" &&
                report.judge !== "claude-reader" &&
                " Agreement shows how often the scoring model matched a second reader beyond luck: 1 is perfect, 0 is chance, and below 0.6 is too weak to rely on."}
            </p>
            <Scores report={report} />
          </section>

          <section className="mt-12">
            <h2>Every answer, most flagged first</h2>
            <div className="mb-5 mt-2">
              <MarkerKey />
            </div>
            {report.answers.map((a) => (
              <AnswerCard key={a.id} answer={a} names={names} />
            ))}
          </section>
        </>
      )}
    </>
  );
}
