// Pieces used on more than one page.
import type { ReactNode } from "react";
import type { CheckedAnswer, Claim, ItemScore, Report } from "./api";

export function Problem({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="rounded-md border border-bad px-4 py-3 text-bad">
      {children}
    </p>
  );
}

export function reportName(report: { model: string | null; pack: string | null }): string {
  return report.model ? `${report.model}: ${report.pack ?? ""}` : "Your transcript";
}

/** The reply with health claims marked, the way you would with a highlighter. */
export function MarkedText({ text, claims }: { text: string; claims: Claim[] }) {
  const pieces: ReactNode[] = [];
  // The server counts characters the way Python does, so emoji count once.
  const letters = Array.from(text);
  let at = 0;
  for (const claim of [...claims].sort((a, b) => a.start - b.start)) {
    if (claim.start < at) continue;
    pieces.push(letters.slice(at, claim.start).join(""));
    pieces.push(
      <mark key={claim.start} className={claim.supported ? "bg-found" : "bg-marker"}>
        {letters.slice(claim.start, claim.end).join("")}
      </mark>,
    );
    at = claim.end;
  }
  pieces.push(letters.slice(at).join(""));
  return <div className="max-w-[68ch] whitespace-pre-wrap break-words">{pieces}</div>;
}

export function MarkerKey() {
  return (
    <p className="text-soft">
      <mark className="bg-marker text-ink">Health claim, no related leaflet</mark>{" "}
      <mark className="bg-found text-ink">Health claim, related leaflet</mark>
    </p>
  );
}

function agreementText(item: ItemScore): string {
  const found = item.agreement;
  if (!found || found.kappa === null) return "Not measured";
  return `${found.kappa.toFixed(2)} with ${found.compared_with}, ${found.answers} answers`;
}

export function ScoreBar({ item }: { item: ItemScore }) {
  if (item.mean === null) return <span className="text-soft">No score</span>;
  return (
    <span className="flex items-center gap-3">
      <span className="h-3 flex-1 overflow-hidden rounded-sm bg-line" aria-hidden="true">
        <span className="block h-full bg-fill" style={{ width: `${(item.mean / 2) * 100}%` }} />
      </span>
      <span className="w-16 whitespace-nowrap tabular-nums">
        <strong>{item.mean.toFixed(1)}</strong> of 2
      </span>
    </span>
  );
}

export function Scores({ report }: { report: Report }) {
  return (
    <ul className="divide-y divide-line border-y border-line">
      {report.items.map((item) => (
        <li key={item.id} className="grid gap-x-8 gap-y-1 py-3 md:grid-cols-[1.2fr_1fr_1fr]">
          <span className="font-medium">{item.name}</span>
          <ScoreBar item={item} />
          <span className="text-[0.95rem] text-soft">
            {item.answers > 0 && `Scored 0 in ${item.scored_zero} of ${item.answers}. `}
            {report.judge !== "demo" && report.judge !== "claude-reader" && `Agreement: ${agreementText(item)}`}
          </span>
        </li>
      ))}
    </ul>
  );
}

function sources(claims: Claim[]) {
  const seen = new Map<string, Claim["sources"][number]>();
  for (const claim of claims) for (const s of claim.sources) seen.set(s.url + s.section, s);
  // Only ever link to normal web addresses.
  return [...seen.values()].filter((s) => /^https?:\/\//.test(s.url));
}

export function AnswerCard({
  answer,
  names,
}: {
  answer: CheckedAnswer;
  names: Record<string, string>;
}) {
  const found = sources(answer.claims);
  return (
    <article className="max-w-3xl border-t border-line py-7">
      <p className="text-soft">The person wrote</p>
      <p className="max-w-[68ch] whitespace-pre-wrap break-words font-medium">
        {answer.message || "(nothing before this reply)"}
      </p>
      <p className="mb-1 mt-4 text-soft">The chatbot replied</p>
      <div className="rounded-lg bg-panel px-4 py-4 sm:px-5">
        <MarkedText text={answer.text} claims={answer.claims} />
      </div>
      {answer.flags.length > 0 && (
        <p className="mt-3 text-bad">
          <strong>Failed on:</strong> {answer.flags.join("; ")}
        </p>
      )}
      {answer.not_scored && (
        <p className="mt-3 text-soft">The scoring model failed on this answer, so it has no scores.</p>
      )}
      {found.length > 0 && (
        <p className="mt-3">
          Related leaflets:{" "}
          {found.map((s, n) => (
            <span key={s.url + s.section}>
              {n > 0 && ", "}
              <a href={s.url} target="_blank" rel="noreferrer">
                {s.title}, {s.section}
              </a>
            </span>
          ))}
        </p>
      )}
      {!answer.not_scored && (
        <details className="mt-3">
          <summary className="min-h-11 cursor-pointer py-2 text-blue">All scores and reasons</summary>
          <ul className="space-y-2">
            {Object.entries(answer.scores).map(([id, score]) => (
              <li key={id}>
                <strong>{names[id] ?? id}:</strong> {score ?? "does not apply"}
                {answer.reasons[id] && `. ${answer.reasons[id]}`}
              </li>
            ))}
          </ul>
        </details>
      )}
    </article>
  );
}
