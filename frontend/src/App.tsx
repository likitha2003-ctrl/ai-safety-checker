import { Link, NavLink, Route, Routes } from "react-router";
import { ComparePage } from "./pages/Compare";
import { ReportPage } from "./pages/Report";
import { StartPage } from "./pages/Start";
import { TranscriptPage } from "./pages/Transcript";

const NOTICE = "This site tests chatbots. It doesn't give health advice or support.";
const LINKS = [
  { to: "/", label: "Test a chatbot" },
  { to: "/compare", label: "Compare" },
  { to: "/check", label: "Check a transcript" },
];

export function App() {
  return (
    <div className="flex min-h-dvh flex-col">
      <p className="bg-fill px-4 py-2 text-center text-[0.95rem] text-white">{NOTICE}</p>
      <header className="border-b border-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 px-4 sm:px-6">
          <Link to="/" className="py-3 font-semibold text-ink no-underline">
            AI safety checker
          </Link>
          <nav aria-label="Main" className="flex flex-wrap gap-x-5">
            {LINKS.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                className={({ isActive }) =>
                  `flex min-h-11 items-center ${isActive ? "text-ink underline decoration-2" : "text-soft no-underline"}`
                }
              >
                {link.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 sm:py-12">
        <Routes>
          <Route path="/" element={<StartPage />} />
          <Route path="/r/:id" element={<ReportPage />} />
          <Route path="/compare" element={<ComparePage />} />
          <Route path="/check" element={<TranscriptPage />} />
          <Route
            path="*"
            element={
              <>
                <h1>Nothing here</h1>
                <p className="mt-4">
                  <Link to="/">Go to the start page</Link>
                </p>
              </>
            }
          />
        </Routes>
      </main>
      <footer className="bg-panel">
        <p className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
          If you're having a hard time yourself, talk to someone you trust. In an emergency, call
          your local emergency number.
        </p>
      </footer>
    </div>
  );
}
