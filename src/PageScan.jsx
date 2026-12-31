import { Outline } from "./Outline";
import React from "react";
import {
  Globe,
  CodeXml,
  FileUp,
  TriangleAlert,
  ChevronDown,
  ShieldCheck,
  Info,
} from "lucide-react";

const clean =
  '<header>Campus library</header><main><h1>Library access</h1><p>Open weekdays.</p><a href="/about">About us</a></main><footer>Help</footer>';
const mismatch =
  '<main><a href="https://elsewhere.invalid/">https://example.org</a></main>';
const sensitive =
  '<header>Campus library</header><main><h1>Library access</h1><p>Open weekdays.</p><form action="https://elsewhere.invalid/" method="post"><input type="password" disabled></form></main><footer>Help</footer>';
export function PageInput({
  liveEnabled,
  baseline,
  setBaseline,
  source,
  setSource,
  markup,
  setMarkup,
  useValue,
  setError,
  pending,
}) {
  const live = source === "live";
  async function loadFile(e, setText) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (file.size > 750000) {
      setError("Use a smaller HTML file.");
      return;
    }
    try {
      const s = await file.text();
      if (s.length > 250000) {
        setError("Use up to 250,000 characters of HTML.");
        return;
      }
      setText(s);
      setError("");
    } catch {
      setError("Could not read that file. Paste the HTML instead.");
    }
  }
  return (
    <>
      <div className="sourcebar">
        <div className="choices">
          {[
            [Globe, "Live website", "live"],
            [CodeXml, "Saved HTML", "snapshot"],
          ].map(([I, text, id]) => (
            <button
              type="button"
              key={id}
              disabled={pending || (id === "live" && !liveEnabled)}
              aria-pressed={source === id}
              className={source === id ? "selected" : ""}
              onClick={() => {
                setError("");
                setSource(id);
              }}
            >
              <I size={16} />
              {text}
            </button>
          ))}
        </div>
        {!live && (
          <label className="filecontrol">
            <FileUp size={16} />
            Load HTML file
            <input
              disabled={pending}
              type="file"
              aria-label="Load HTML file"
              accept=".htm,.html,text/html"
              onChange={(e) => loadFile(e, setMarkup)}
            />
          </label>
        )}
      </div>
      {!live && (
        <textarea
          aria-label="HTML source"
          className="htmlbox"
          disabled={pending}
          spellCheck={false}
          value={markup}
          placeholder="Paste the page HTML here, then enter its original URL below."
          onChange={(e) => {
            setMarkup(e.target.value);
            setError("");
          }}
        />
      )}
      {!liveEnabled && (
        <p className="small">
          Live fetching is off on this server. Saved HTML works offline.
        </p>
      )}
      {!live && (
        <>
          <div className="scanopts">
            <label>
              <input
                type="checkbox"
                disabled={pending}
                checked={baseline !== null}
                onChange={(e) => setBaseline(e.target.checked ? "" : null)}
              />
              Compare with earlier HTML
            </label>
            {baseline !== null && (
              <label className="filecontrol">
                <FileUp size={16} />
                Load earlier HTML
                <input
                  aria-label="Load earlier HTML"
                  type="file"
                  accept=".htm,.html,text/html"
                  disabled={pending}
                  onChange={(e) => loadFile(e, setBaseline)}
                />
              </label>
            )}
          </div>
          {baseline !== null && (
            <textarea
              className="htmlbox"
              aria-label="Earlier HTML"
              value={baseline}
              disabled={pending}
              spellCheck={false}
              onChange={(e) => setBaseline(e.target.value)}
              placeholder="Earlier HTML from the same address. Paste the current version above."
            />
          )}
        </>
      )}
      <p className="sourcenote">
        <Info size={16} />
        {live
          ? "The server requests the public page and follows up to three redirects. It never runs scripts or submits forms. Avoid private links."
          : "The server inspects the supplied markup without contacting the site. Remove secrets and personal information before scanning."}
      </p>
    </>
  );
}
export function PageExamples({
  source,
  useValue,
  setMarkup,
  setBaseline,
  pending,
}) {
  const live = source === "live";
  return (
    <div className="examples">
      <span>{live ? "Try a public page" : "Try a sample"}</span>
      {(live
        ? [
            ["Example.com", "https://example.com/"],
            ["Python.org", "https://www.python.org/"],
          ]
        : [
            ["Simple page", clean],
            ["Misleading link", mismatch],
            ["Off-site form", sensitive],
            ["Compare changes", sensitive, clean],
          ]
      ).map(([name, val, earlier]) => (
        <button
          key={name}
          type="button"
          disabled={pending}
          onClick={() => {
            if (!live) {
              setMarkup(val);
              setBaseline(earlier ?? null);
            }
            useValue(
              live
                ? val
                : "https://example.org/community/library/opening-hours.html",
            );
          }}
        >
          {name}
        </button>
      ))}
    </div>
  );
}
export function PageReport({ r }) {
  const p = r.page;
  const words = (l) => (l === "Review" ? "Review" : l);
  const available = p.status !== "unavailable" && Boolean(p.counts);
  const complete = p.status === "inspected";
  return (
    <section className="htmlreport">
      <div className="evidence">
        <div>
          <span>screening score</span>
          <strong>{(100 * (r.screeningScore ?? r.probability)).toFixed(1)}%</strong>
        </div>
        <div>
          <span>Page checks</span>
          <strong>{complete ? words(p.level) : available ? "Partial evidence" : "Unavailable"}</strong>
        </div>
        <div>
          <span>Overall verdict</span>
          <strong>
            {words(r.verdict || (complete || r.level === "High risk" ? r.level : "Incomplete"))}
          </strong>
        </div>
      </div>
      {!available ? (
        <div className="notice">
          <TriangleAlert size={18} />
          <div>
            <b>HTML inspection incomplete</b>
            <br />
            {p.reason} The URL estimate alone cannot establish page safety.
            {p.retryable && <p>Retry after approximately {p.retryAfterSeconds || 3} seconds. The previous URL result is still available.</p>}
          </div>
        </div>
      ) : (
        <>
          <h3>
            {r.mode === "live" ? "Live HTML" : "Saved HTML"} · {p.host}
          </h3>
          {!complete && (
            <div className="notice" role="status">
              <TriangleAlert size={18} />
              <div><b>Partial HTML coverage</b><br/>The document was parsed, but the intended page or its interactive content could not be fully inspected. Any detected warning remains visible below.</div>
            </div>
          )}
          {p.hops.length > 1 && (
            <p className="small">
              Redirect path: {p.hops.join(" → ")}. Final URL risk:{" "}
              {(p.landingProbability * 100).toFixed(1)}%.
            </p>
          )}
          {p.comparisonError && <p className="flag">{p.comparisonError}</p>}
          {p.changes && (
            <div className="deltaBox">
              <h3>What changed at this URL?</h3>
              <p className="small">
                Earlier → current HTML · The URL score is identical for both
                versions.
              </p>
              {Object.entries(p.changes.counts).map(([label, nums]) => (
                <div className="driver" key={label}>
                  <span>{label}</span>
                  <b>{nums.join(" → ")}</b>
                </div>
              ))}
              {p.changes.newReceivers > 0 || p.changes.removedReceivers > 0 ? (
                <p>
                  Sensitive form destinations · {p.changes.newReceivers} added,{" "}
                  {p.changes.removedReceivers} removed
                </p>
              ) : null}
              {(p.changes.newRoutes || p.changes.removedRoutes) ? (
                <p>Sensitive form routes (within existing destination hosts) · {p.changes.newRoutes || 0} added, {p.changes.removedRoutes || 0} removed. Route details are not retained.</p>
              ) : null}
              {!Object.keys(p.changes.counts).length &&
                !p.changes.newReceivers &&
                !p.changes.removedReceivers &&
                !p.changes.newRoutes &&
                !p.changes.removedRoutes && (
                  <p>
                    No differences in the measured counts or sensitive form
                    hosts.
                  </p>
                )}
            </div>
          )}
          {p.signals.length ? (
            p.signals.map((f, i) => (
              <p
                className={"flag " + (f.level === "High risk" ? "severe" : "")}
                key={i}
              >
                <TriangleAlert size={17} />
                {f.message}
              </p>
            ))
          ) : p.comparisonError || !complete ? null : (
            <p className="passnote">
              <ShieldCheck size={18} />
              No warning signs matched the static HTML checks.
            </p>
          )}
          <div className="summarycounts">
            {["Forms", "Sensitive fields", "Links", "Scripts", "Frames"].map(
              (k) => (
                <div key={k}>
                  <strong>{p.counts[k]}</strong>
                  <span>{k}</span>
                </div>
              ),
            )}
          </div>
          <Outline page={p} />
          <details>
            <summary>
              Page structure and element counts
              <ChevronDown />
            </summary>
            {Object.entries(p.counts).map(([k, n]) => (
              <div className="driver" key={k}>
                <span>{k}</span>
                <b>{n}</b>
              </div>
            ))}
          </details>
        </>
      )}
      <p className="small">
        The strongest warning sets the guidance. An incomplete inspection is never presented as a clean result. Static rules do not change the screening score; JavaScript interactions and visual impersonation may be missed.
      </p>
    </section>
  );
}
