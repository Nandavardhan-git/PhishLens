import { ExternalStudy } from "./ExternalStudy";
import { Impact, Study, Related, SourceChecks } from "./Evidence";
import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  ScanLine,
  CodeXml,
  History,
  ChartNoAxesColumn,
  BookOpen,
  Moon,
  Sun,
  Link2,
  Clipboard,
  ArrowRight,
  ChevronRight,
  ShieldCheck,
  ShieldAlert,
  ShieldX,
  LockKeyhole,
  Layers,
  Download,
  Search,
  X,
  Trash2,
  FileText,
  TriangleAlert,
  ExternalLink,
  Info,
  ChevronDown,
  Menu,
  ArrowLeft,
  FlaskConical,
  CircleX,
  ChartColumn,
  Globe,
  Clock3,
  RotateCcw,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import { PageInput, PageExamples, PageReport } from "./PageScan";

const pages = [
  ["scan", "URL Scanner", ScanLine],
  ["history", "History", History],
  ["model", "Model Insights", ChartNoAxesColumn],
  ["review", "Project Review", BookOpen],
];
const tests = [
  [
    "https://www.python.org/",
    "Standard domain",
    "A familiar homepage with a short hostname and no query string.",
  ],
  [
    "https://verify-account-login.example/signin",
    "Account verification",
    "Multiple account-related words appear in a hyphenated hostname.",
  ],
  [
    "https://www.google.com",
    "False alarm check",
    "Even a familiar homepage can trigger review. The model sees character patterns and cannot verify who owns a domain.",
  ],
  [
    "http://192.0.2.10/login",
    "IP address",
    "An address in the documentation range replaces a domain name.",
  ],
  [
    "https://accounts.example.org@secure-check.example/verify",
    "Hidden destination",
    "Only the part after the @ sign names the destination host.",
  ],
  [
    "https://bücher.example",
    "Internationalized name",
    "The host converts to ASCII using IDNA. Legitimate multilingual names can trigger warnings.",
  ],
  [
    "https://example.org/?next=https%3A%2F%2Fexample.net",
    "Nested URL",
    "An encoded address appears inside a query. The scanner cannot tell if a redirect will occur.",
  ],
  [
    "https://example.org/news/2026/12/latest-headlines",
    "Long article link",
    "Several path segments and digits alone do not establish phishing.",
  ],
  [
    "https://example..org/login",
    "Malformed hostname",
    "The empty domain label must cause a validation error without receiving a risk score.",
  ],
  [
    "ftp://example.org/files",
    "Unsupported protocol",
    "Only HTTP and HTTPS links enter the model.",
  ],
  [
    "http://example.org",
    "Unencrypted link",
    "The HTTP warning can trigger review independently of a low model score.",
  ],
  [
    "https://portal.example.org:8443/home",
    "Unusual port",
    "A nonstandard port is a reason to verify the destination, not proof of wrongdoing.",
  ],
];
const colors = {
  "Low risk": "green",
  Review: "amber",
  "High risk": "red",
  Invalid: "gray",
  Incomplete: "gray",
};
const icons = {
  "Low risk": ShieldCheck,
  Review: ShieldAlert,
  "High risk": ShieldX,
  Invalid: CircleX,
  Incomplete: Info,
};
const fmt = (n) => Number(n).toLocaleString("en-US");
const pct = (n) => (100 * n).toFixed(2) + "%";
const stamp = (s) =>
  new Date(s).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
function getSaved(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
}
function save(key, v) {
  try {
    localStorage.setItem(key, JSON.stringify(v));
    return true;
  } catch {
    return false;
  }
}
function download(data, name) {
  const href = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = href;
  a.download = name + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
}
async function analyze(urls, page, expected) {
  if (page) {
    const response = await fetch("/api/page", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ url: urls[0], expected, ...page }),
      signal: typeof AbortSignal.timeout === "function" ? AbortSignal.timeout(35000) : undefined,
    });
    if (!response.ok)
      throw Error(
        response.status === 413
          ? "The combined HTML is too large. Keep the request under 1 MiB."
          : response.status === 403
            ? "Live inspection is disabled. Select Saved HTML."
            : "Could not inspect the page. Check the URL and HTML size and try again.",
      );
    const report = await response.json();
    return [{ ...report, url: urls[0], id: report.timestamp + "-page" }];
  }
  const r = await fetch("/api/scan", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ urls, expected }),
    signal: typeof AbortSignal.timeout === "function" ? AbortSignal.timeout(15000) : undefined,
  });
  if (!r.ok)
    throw Error("Analysis unavailable. Check your connection and try again.");
  return (await r.json()).map((a, i) => ({
    ...a,
    url: urls[i],
    id: a.timestamp + "-" + i,
  }));
}
function Badge({ level }) {
  const Icon = icons[level];
  return (
    <span className={"badge " + colors[level]}>
      <Icon size={15} />
      {level}
    </span>
  );
}
function Score({ r }) {
  return r.error ? (
    <span className="muted">No score</span>
  ) : (
    <div className={"score " + colors[r.urlLevel || r.level]}>
      <i>
        <b style={{ width: (r.screeningScore ?? r.probability) * 100 + "%" }} />
      </i>
      {Math.round((r.screeningScore ?? r.probability) * 100)}%
    </div>
  );
}
function URLIcon({ r }) {
  if (r.page)
    return (
      <span className="favicon" title="Page scan">
        <CodeXml color="var(--blue)" size={18} />
      </span>
    );
  if (r.host === "www.google.com")
    return (
      <span className="favicon">
        <svg width="21" height="21" viewBox="0 0 24 24">
          <path
            fill="#4285F4"
            d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.2 3.32v2.76h3.57c2.09-1.92 3.27-4.75 3.27-8.09Z"
          />
          <path
            fill="#34A853"
            d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.76c-.97.66-2.21 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84A11 11 0 0 0 12 23Z"
          />
          <path
            fill="#FBBC05"
            d="M5.84 14.09a6.6 6.6 0 0 1 0-4.18V7.07H2.18a11 11 0 0 0 0 9.86Z"
          />
          <path
            fill="#EA4335"
            d="M12 5.38c1.62 0 3.06.56 4.2 1.64l3.15-3.15A10.55 10.55 0 0 0 12 1a11 11 0 0 0-9.82 6.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53Z"
          />
        </svg>
      </span>
    );
  return (
    <span className="favicon">
      {r.error ? (
        <CircleX />
      ) : r.host?.startsWith("docs.") ? (
        <FileText color="#4185f5" />
      ) : (
        <Globe size={20} />
      )}
    </span>
  );
}
function displayedLevel(r) {
  return r.verdict || (r.page && r.page.status !== "inspected" && r.level !== "High risk"
    ? "Incomplete"
    : r.level);
}
function Rows({ data, onOpen, samples = false }) {
  return (
    <div className="panel table">
      <div className="row headings">
        <span>URL</span>
        <span>Verdict</span>
        <span>Screening score</span>
        <span>{samples ? "Test case" : "Scanned"}</span>
        <span />
      </div>
      {data.map((r) => (
        <button key={r.id} className="row item" onClick={() => onOpen(r)}>
          <span className="url">
            <URLIcon r={r} />
            <span dir="ltr">{r.url}</span>
          </span>
          <span>
            <Badge level={displayedLevel(r)} />
          </span>
          <Score r={r} />
          <span className="muted">{samples ? r.case : stamp(r.timestamp)}</span>
          <ChevronRight size={18} className="chevron" />
        </button>
      ))}
    </div>
  );
}
function Dialog({ children, close }) {
  const ref = useRef();
  useEffect(() => {
    const el = ref.current;
    el.showModal();
    document.body.style.overflow = "hidden";
    return () => {
      el.close();
      document.body.style.overflow = "";
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label="Details"
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="dialogin">
        <button className="icon close" aria-label="Close" onClick={close}>
          <X size={19} />
        </button>
        {children}
      </div>
    </dialog>
  );
}
function Result({ r, onDelete, rerun }) {
  const [confirm, setConfirm] = useState(false);
  const top = r.error
    ? []
    : Object.entries(r.contributions)
        .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
        .slice(0, 4);
  const label =
    displayedLevel(r) === "Incomplete"
      ? "Page scan incomplete"
      : r.level === "Low risk"
        ? "Few warning signs"
        : r.level === "High risk"
          ? "High-risk indicators detected"
          : r.error
            ? "Invalid URL"
            : "Check this link carefully";
  return (
    <>
      <div className="tiny">
        {r.case
          ? "Test case · " + r.case
          : r.page
            ? "URL + HTML report"
            : "Scan report"}
      </div>
      <h2>{label}</h2>
      <div className="resulturl" dir="ltr">
        {r.url}
      </div>
      {r.redacted && (
        <p className="small">
          The saved address hides private fields. This report reflects the
          original input.
        </p>
      )}
      {r.note && <p>{r.note}</p>}
      {r.error ? (
        <div className="warning">{r.error} No classification was made.</div>
      ) : (
        <>
          {r.destination && (
            <div className="deltaBox">
              <h3>Expected domain · {r.destination.expected}</h3>
              {Object.entries({
                address: "Entered address",
                redirects: "Redirects",
                sensitiveForms: "Resolved sensitive form hosts",
              })
                .filter(([k]) => k in r.destination)
                .map(([k, label]) => (
                  <div key={k} className="driver">
                    <span>{label}</span>
                    <b>{r.destination[k] ? "Matches" : "Mismatch"}</b>
                  </div>
                ))}
              <p className="small">
                Matches include subdomains and are based on the domain you supplied. This does not verify ownership or lower a security warning.
              </p>
            </div>
          )}
          {r.page ? (
            <PageReport r={r} />
          ) : (
            <div className={"resultmeter " + colors[r.level]}>
              <div>
                <Badge level={displayedLevel(r)} />
                <strong>
                  {((r.screeningScore ?? r.probability) * 100).toFixed(1)}% <small>screening score</small>
                </strong>
              </div>
              <i>
                <b style={{ width: 100 * (r.screeningScore ?? r.probability) + "%" }} />
              </i>
            </div>
          )}
          <p className="small" role="note">
            Screening scores are study estimates. They cannot establish who owns a site or whether it is safe. 
            {r.homepageContext && <> This exact homepage appears in a saved Tranco top 10,000 list. Experimental adjustment from {pct(r.probability)} to {pct(r.screeningScore)}. No phishing examples qualified during calibration. Paths, queries and other subdomains receive no adjustment.</>}
          </p>
          <p>
            {r.level === "High risk"
              ? "Avoid opening the link or entering personal details. Find the service through its official app or a trusted bookmark."
              : r.level === "Low risk"
                ? "This scan found few signs of phishing. Verify the sender before sharing information. A low score cannot guarantee safety."
                : "Verify the destination independently before continuing. Review the available evidence before sharing information."}
          </p>
          {r.page && <h3>URL analysis</h3>}
          <div className="facts">
            <div>
              Actual host<strong>{r.host}</strong>
            </div>
            <div>
              Original URL model<strong>{r.classification} · {pct(r.probability)}</strong>
            </div>
            <div>
              Fixed rules<strong>{r.heuristic ? "Flagged" : "No match"}</strong>
            </div>
          </div>
          {r.flags.length > 0 && (
            <>
              <h3>Additional checks</h3>
              {r.flags.map((v) => (
                <p className="flag" key={v}>
                  <TriangleAlert size={17} />
                  {v}
                </p>
              ))}
            </>
          )}
          <h3>What influenced the original model?</h3>
          {top.map(([k, n]) => (
            <div className="driver" key={k}>
              <span>
                {k} <b>{+r.features[k].toFixed(3)}</b>
              </span>
              <span className={n > 0 ? "red" : "green"}>
                {n > 0 ? "↑ Raises risk" : "↓ Lowers risk"}
              </span>
            </div>
          ))}
          <p className="small">
            These features explain the original URL model before any homepage adjustment. The binary model cutoff is 50%; user guidance uses separate bands (below 25%, 25–74.99%, and 75% or above). Additional evidence may raise the warning. The base model only uses the link text.
          </p>
          <details>
            <summary>
              All {Object.keys(r.features).length} extracted features{" "}
              <ChevronDown />
            </summary>
            <p className="small">
              The character pattern logit is a learned score from short
              character sequences. Positive values lean toward phishing and
              negative values toward benign. Values use a normalized link
              without its scheme, leading www. or root slash. Binary indicators
              use 1 for yes and 0 for no.
            </p>
            {Object.entries(r.features).map(([k, n]) => (
              <div className="driver" key={k}>
                <span>{k}</span>
                <b>{+n.toFixed(4)}</b>
              </div>
            ))}
          </details>
        </>
      )}
      <div className="stamp">
        <Clock3 size={14} />
        {new Date(r.timestamp).toLocaleString()} · {r.model || "Validation"}
      </div>
      <div className="actions">
        {onDelete && (
          <button
            className="secondary danger"
            onClick={() => (confirm ? onDelete() : setConfirm(true))}
          >
            <Trash2 size={16} />
            {confirm ? "Confirm delete" : "Delete"}
          </button>
        )}
        {rerun && (
          <button className="secondary" onClick={rerun}>
            <RotateCcw size={16} />
            Try in scanner
          </button>
        )}
        <button
          className="primary"
          onClick={() => download(withoutPreview(r), "phishlens-report")}
        >
          <Download size={16} />
          Export JSON
        </button>
      </div>
    </>
  );
}
function Scanner({
  liveEnabled,
  remember,
  setRemember,
  records,
  examples,
  open,
  submit,
  pending,
  initial,
  online,
}) {
  const [mode, setMode] = useState(location.hash === "#page" ? 1 : 0),
    [selectedSource, setSource] = useState("live"),
    [baseline, setBaseline] = useState(null),
    [expected, setExpected] = useState(""),
    [showDomain, setShowDomain] = useState(false),
    [markup, setMarkup] = useState(""),
    [value, setValue] = useState(initial),
    [error, setError] = useState(""),
    [results, setResults] = useState([]);
  const source = liveEnabled ? selectedSource : "snapshot";
  const bulk = mode === 2,
    page = mode === 1;
  const ref = useRef();
  const useValue = (s) => {
    setError("");
    setValue(s);
    ref.current?.focus();
  };
  async function paste() {
    try {
      const clip = (await navigator.clipboard.readText()).trim();
      if (!bulk && /[\n\r]/.test(clip)) {
        setError("Use Bulk scan to paste more than one URL.");
        return;
      }
      useValue(clip);
    } catch {
      setError("Clipboard access is unavailable. Paste using Ctrl+V or ⌘V.");
      ref.current?.focus();
    }
  }
  async function go(e) {
    e.preventDefault();
    const urls = (bulk ? value.split(/\r?\n/) : [value])
      .map((s) => s.trim())
      .filter(Boolean);
    if (!urls.length || urls.length > 50) {
      setError(
        bulk
          ? "Enter between 1 and 50 links, one per line."
          : "Enter a URL to scan.",
      );
      ref.current.focus();
      return;
    }
    if (urls.some((s) => s.length > 4096)) {
      setError("Each link can contain up to 4,096 characters.");
      return;
    }
    setError("");
    try {
      if (
        page &&
        source === "snapshot" &&
        (!markup.trim() || markup.length > 250000)
      ) {
        setError("Provide HTML up to 250,000 characters long.");
        return;
      }
      if (
        page &&
        source === "snapshot" &&
        baseline !== null &&
        (!baseline.trim() || baseline.length > 250000)
      ) {
        setError(
          "Provide earlier HTML up to 250,000 characters, or turn off comparison.",
        );
        return;
      }
      const list = await submit(
        urls,
        page
          ? {
              mode: source,
              ...(source === "snapshot" ? { html: markup, baseline } : {}),
            }
          : null,
        showDomain ? expected.trim() : undefined,
      );
      setResults(bulk ? list : []);
      if (!bulk && ref.current) open(list[0]);
    } catch (e) {
      setError(
        e.name === "TimeoutError" || e.name === "AbortError"
          ? "Scan timed out. Try again; no safety verdict was produced."
          : e instanceof TypeError
          ? "Unable to reach the model. Check your connection and try again."
          : e.message,
      );
    }
  }
  const Tag = bulk ? "textarea" : "input";
  return (
    <>
      <section className="hero">
        <div className="art" aria-hidden="true" />
        <div className="copy">
          <div className="eyebrow">
            <span />
            PhishLens 2.2 · URL and HTML analysis
          </div>
          <h1>Phishing URL Scanner</h1>
          <p>Check a URL for phishing risk or inspect the page’s HTML.</p>
        </div>
      </section>
      <section className="panel scanner">
        <div className="tabs">
          <div>
            {[Link2, CodeXml, Layers].map((Icon, i) => (
              <button
                key={i}
                className={mode === i ? "active" : ""}
                disabled={pending}
                aria-pressed={mode === i}
                onClick={() => {
                  if (mode !== i) {
                    setMode(i);
                    setError("");
                    if (bulk || i === 2) setValue("");
                    setResults([]);
                  }
                }}
              >
                <Icon size={18} />
                {["Single URL", "Page scan", "Bulk scan"][i]}
              </button>
            ))}
          </div>
          <span className="privacy">
            <LockKeyhole size={14} />
            {page ? "Static HTML analysis" : "URL text only"}
          </span>
        </div>
        <form onSubmit={go}>
          {page && (
            <PageInput
              {...{
                source,
                liveEnabled,
                baseline,
                setBaseline,
                setSource,
                markup,
                setMarkup,
                useValue,
                setError,
                pending,
              }}
            />
          )}
          <div className={"entry " + (bulk ? "multi" : "")}>
            <div className="field">
              <Link2 className="prefix" size={21} />
              <Tag
                ref={ref}
                disabled={pending}
                aria-label={bulk ? "URLs to scan" : "URL to scan"}
                onPaste={(e) => {
                  if (
                    !bulk &&
                    /[\n\r]/.test(e.clipboardData.getData("text").trim())
                  ) {
                    e.preventDefault();
                    setError("Use Bulk scan to paste more than one URL.");
                  }
                }}
                spellCheck="false"
                autoCapitalize="none"
                autoComplete="off"
                value={value}
                onChange={(e) => {
                  setValue(e.target.value);
                  setError("");
                }}
                placeholder={
                  bulk
                    ? "Enter up to 50 URLs, one per line"
                    : page
                      ? source === "live"
                        ? "Enter a public website URL"
                        : "Original page URL"
                      : "Paste or enter a URL to scan"
                }
              />
              {value ? (
                <button
                  type="button"
                  className="clear"
                  aria-label="Clear input"
                  onClick={() => useValue("")}
                >
                  <X size={18} />
                </button>
              ) : (
                <button type="button" className="paste" onClick={paste}>
                  <Clipboard size={16} />
                  Paste
                </button>
              )}
            </div>
            <button disabled={pending} aria-busy={pending} className="primary scan">
              <ScanLine size={21} />
              {pending
                ? page ? "Waiting / scanning…" : "Scanning…"
                : bulk
                  ? "Scan URLs"
                  : page
                    ? "Scan page"
                    : "Scan URL"}
            </button>
          </div>
          <div className="scanopts">
            <button
              type="button"
              className="textbtn"
              aria-expanded={showDomain}
              disabled={pending}
              onClick={() => setShowDomain(!showDomain)}
            >
              <Globe size={15} />
              Check expected domain{" "}
              <ChevronDown
                size={14}
                style={{ transform: showDomain ? "rotate(180deg)" : undefined }}
              />
            </button>
            <label>
              <input
                type="checkbox"
                role="switch"
                checked={remember}
                disabled={pending}
                onChange={(e) => setRemember(e.target.checked)}
              />
              Save history
            </label>
          </div>
          {showDomain && (
            <div className="domainentry">
              <input
                disabled={pending}
                value={expected}
                onChange={(e) => setExpected(e.target.value)}
                aria-label="Expected domain"
                maxLength={255}
                placeholder="example.org"
                spellCheck="false"
                autoComplete="off"
              />
              <span>
                Use a domain from a trusted source. We check{" "}
                {bulk
                  ? "each address"
                  : page
                    ? "the address, redirects and sensitive form destinations"
                    : "the address"}{" "}
                against it and its subdomains.
              </span>
            </div>
          )}
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          {page ? (
            <PageExamples
              {...{ setBaseline, source, useValue, setMarkup, pending }}
            />
          ) : (
            <div className="examples">
              <span>{bulk ? "Try a sample batch" : "Try an example"}</span>
              {bulk ? (
                <button
                  type="button"
                  onClick={() => useValue(tests.map((t) => t[0]).join("\n"))}
                >
                  <Layers />
                  Load {tests.length} test cases
                </button>
              ) : (
                ["Low risk", "Review", "High risk"].map((v, i) => (
                  <button
                    type="button"
                    key={v}
                    disabled={
                      pending ||
                      !examples.some(
                        (r) =>
                          r.level === ["Low risk", "Review", "High risk"][i],
                      )
                    }
                    onClick={() =>
                      useValue(
                        examples.find(
                          (r) =>
                            r.level === ["Low risk", "Review", "High risk"][i],
                        ).url,
                      )
                    }
                  >
                    <i className={["green", "amber", "red"][i]} />
                    {v}
                  </button>
                ))
              )}
            </div>
          )}
        </form>
      </section>
      {results.length ? (
        <section className="listing">
          <div className="between">
            <h2>Batch results ({results.length})</h2>
            <div className="actions">
              <button
                className="textbtn"
                onClick={() => download(results, "phishlens-batch")}
              >
                <Download size={16} />
                Export
              </button>
              <button
                className="icon"
                aria-label="Dismiss batch"
                onClick={() => setResults([])}
              >
                <X size={17} />
              </button>
            </div>
          </div>
          <Rows data={results} onOpen={open} />
        </section>
      ) : (
        <section className="listing">
          <div className="between">
            <h2>
              {records.length ? (
                <>
                  <History />
                  Recent scans
                </>
              ) : (
                <>
                  <FlaskConical />
                  Example scans
                </>
              )}
            </h2>
            <a
              className="textbtn"
              href={records.length ? "#history" : "#cases"}
            >
              {records.length ? "View history" : "View all test cases"}
              <ArrowRight size={16} />
            </a>
          </div>
          {records.length || examples.length ? (
            <Rows
              data={records.length ? records.slice(0, 4) : examples.slice(0, 3)}
              samples={!records.length}
              onOpen={open}
            />
          ) : (
            <div className="panel empty">
              {online === false
                ? "The model is offline. Reload to reconnect."
                : "Loading example scans…"}
            </div>
          )}
        </section>
      )}
    </>
  );
}
function Heading({ title, sub, children }) {
  return (
    <div className="pagehead">
      <h1>{title}</h1>
      <p>{sub}</p>
      {children}
    </div>
  );
}
function Archive({ records, open, clear, cases }) {
  const [q, query] = useState(""),
    [type, filter] = useState("All verdicts"),
    [confirm, setConfirm] = useState(false);
  const list = records.filter(
    (r) =>
      (r.url + " " + (r.case || "")).toLowerCase().includes(q.toLowerCase()) &&
      (type === "All verdicts" || displayedLevel(r) === type),
  );
  return (
    <>
      {cases && (
        <a className="textbtn back" href="#scan">
          <ArrowLeft size={16} />
          URL Scanner
        </a>
      )}
      <Heading
        title={cases ? "Test cases" : "Scan history"}
        sub={
          cases
            ? "Explore example links and their model outputs. These cases illustrate behavior and are not ground-truth labels."
            : "Your last 100 scans are stored in this browser. Saved URLs omit user information, query strings and fragments."
        }
      />
      {records.length > 0 && (
        <div className="tools">
          <div className="field">
            <Search size={17} />
            <input
              aria-label="Search URLs"
              placeholder="Search URLs"
              value={q}
              onChange={(e) => query(e.target.value)}
            />
          </div>
          <select
            aria-label="Filter verdicts"
            value={type}
            onChange={(e) => filter(e.target.value)}
          >
            {[
              "All verdicts",
              ...Object.keys(colors).filter(
                (k) => !cases || k !== "Incomplete",
              ),
            ].map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
          <button
            className="secondary"
            disabled={!list.length}
            onClick={() =>
              download(list, cases ? "test-cases" : "phishlens-history")
            }
          >
            <Download size={16} />
            Export JSON
          </button>
          {!cases && (
            <button
              className="secondary danger"
              onClick={() => setConfirm(true)}
            >
              <Trash2 size={16} />
              Clear
            </button>
          )}
        </div>
      )}
      {list.length ? (
        <Rows data={list} onOpen={open} samples={cases} />
      ) : (
        <section className="panel empty">
          <History size={34} />
          <h2>{records.length ? "No matches" : "No scans yet"}</h2>
          <p>
            {records.length
              ? "Try another URL or verdict."
              : "Scan a link to see its report here."}
          </p>
          <a href="#scan" className="primary">
            URL Scanner <ArrowRight size={17} />
          </a>
        </section>
      )}
      {confirm && (
        <Dialog close={() => setConfirm(false)}>
          <h2>Clear scan history?</h2>
          <p>
            This removes all {records.length} saved scans from this browser.
          </p>
          <div className="actions">
            <button className="secondary" onClick={() => setConfirm(false)}>
              Cancel
            </button>
            <button
              className="primary"
              onClick={() => {
                clear();
                setConfirm(false);
              }}
            >
              Clear history
            </button>
          </div>
        </Dialog>
      )}
    </>
  );
}
const metrics = ["Macro precision", "Macro recall", "Macro F1", "ROC AUC"];
function Insights({ data: d }) {
  const [metric, setMetric] = useState(2);
  const model = d.models[0],
    m = model.matrix;
  return (
    <>
      <Heading
        title="Model insights"
        sub="These results cover the URL model on unseen domains. HTML inspection uses separate rules."
      />
      <div className="stats five">
        {[
          "Training URLs",
          "Validation URLs",
          "Calibration URLs",
          "Test URLs",
          "Test domains",
        ].map((v, i) => (
          <div className="panel" key={v}>
            <span>{v}</span>
            <strong>{fmt([...d.counts, d.domains[3]][i])}</strong>
          </div>
        ))}
      </div>
      {d.featureAudit && <section className="panel body">
        <h2>20 metrics · URL screening</h2>
        <p>Phishing is the positive class. Binary decisions use a 0.50 cutoff. Values are decimals. Lower error rates, Brier score, log loss and calibration error (ECE) are better.</p>
        <details><summary>Compare the original and screening scores</summary>
          <table style={{width:"100%",textAlign:"left",fontVariantNumeric:"tabular-nums"}}>
            <thead><tr><th>Metric</th><th>Original</th><th>Screening</th></tr></thead>
            <tbody>{Object.entries(d.featureAudit.all.original.metrics).map(([key,value])=>
              <tr key={key}><th scope="row">{key}</th><td>{value.toFixed(5)}</td><td>{d.featureAudit.all.screening.metrics[key].toFixed(5)}</td></tr>)}</tbody>
          </table>
        </details>
        <details><summary>Check all 55 features</summary>
          <p>Nonzero counts cover 20,000 test URLs. Splits count forest decisions using each input. The archive warning is a separate rule.</p>
          <ol>{d.featureAudit.features.map(f=><li key={f.name}>{f.name} · {fmt(f.nonzero)} nonzero · {fmt(f.splits)} splits · {f.errors} mismatches</li>)}</ol>
        </details>
      </section>}
      {d.rankStudy && <section className="panel body">
        <h2>Homepage experiment · 2.2</h2>
        <p>On the same 20,000 URLs, the experimental screening score reduced false alarms from {d.rankStudy.overall.before.matrix[1]} to {d.rankStudy.overall.after.matrix[1]} at the 50% cutoff. Phishing recall was {pct(d.rankStudy.overall.after.recall)}.</p>
        <p>Only {d.rankStudy.overall.matches} test homepages qualified. None was labelled phishing. This later ranking cannot establish how the scanner would have performed at the time of collection. The original study is shown separately below.</p>
      </section>}
      <Impact d={d} />
      {d.releaseVerification && (
        <section className="panel body">
          <h2>Previous release · 2.1 verification</h2>
          <p>
            The original training, validation, calibration and test split fingerprints and the 20,000-URL confusion matrix were independently reproduced. The frozen URL model's evaluation is unchanged.
          </p>
          <div className="facts">
            <div>Regression tests<strong>{d.releaseVerification.testsPassed} passed</strong></div>
            <div>Saved HTML burst<strong>{d.releaseVerification.savedHtml20} / 20 inspected</strong></div>
            <div>URL burst<strong>{d.releaseVerification.url200} / 200 scored</strong></div>
          </div>
          <details><summary>Load-test results <ChevronDown /></summary>
            {d.releaseVerification.loadTests.map((r) => (
              <div className="auditrow" key={r.mode + r.concurrency}>
                <span>{r.concurrency} concurrent {r.mode === "page" ? "saved HTML" : "URL"} requests</span>
                <small>{r.results.inspected ?? r.results.scored ?? 0} completed · {r.results.unavailable ?? 0} unavailable</small>
                <strong>{Math.round(r.p95_ms)} ms P95</strong>
              </div>
            ))}
            <p className="small">Local Python API; small controlled inputs, single server, no network retrieval. Hosted live scanning capacity is not established.</p>
          </details>
          <p className="small">Experimental classifier corrections were evaluated separately. The source package contains the full selection results and release decision; the scanner displays the original model and a separate screening score.</p>
        </section>
      )}
      <ExternalStudy d={d} />
      <Study d={d} />
      {d.latency && (
        <section className="panel body">
          <h2>How fast is a scan?</h2>
          <p>
            Local API measurements after warm-up, including JSON decoding. Each
            row shows the median and the time that 95% of requests finished
            within.
          </p>
          {Object.entries({
            single: "Single URL",
            distinct_batch: "50 different links",
            repeated_batch: "50 copies of one link",
            saved_html: "Small saved page",
          }).map(([k, title]) => {
            const r = d.latency[k];
            return (
              <div className="auditrow" key={k}>
                <span>{title}</span>
                <small>
                  {r.samples} requests · 95th percentile {r.p95_ms} ms
                </small>
                <strong>{r.median_ms} ms</strong>
              </div>
            );
          })}
          <p className="small">
            Synthetic examples on {d.latency.platform} with Python{" "}
            {d.latency.python}. Live retrieval depends on the target website and
            network. Repeat these measurements with latency.py on your own
            deployment.
          </p>
        </section>
      )}
      <section className="panel body">
        <div className="between">
          <h2>Baseline comparison</h2>
          <button
            className="textbtn"
            onClick={() => download(d, "phishlens-evaluation")}
          >
            <Download size={16} />
            Evaluation JSON
          </button>
        </div>
        <p>
          All methods use the same {fmt(d.counts[3])} test URLs. PhishLens uses
          the selected
          {d.winner.toLowerCase()} with {d.features.length} features. “Original
          · refit” uses the old boosting configuration and 30 features. “30
          features only” uses the new forest and the original features. Select a
          metric to view its 95% confidence interval.
        </p>
        <div className="choices">
          {metrics.map((v, i) => (
            <button
              className={metric === i ? "selected" : ""}
              aria-pressed={metric === i}
              key={v}
              onClick={() => setMetric(i)}
            >
              {v}
            </button>
          ))}
        </div>
        {d.models.map((v, i) => (
          <div className="bar" key={v.name}>
            <span>{v.name}</span>
            <i>
              <b
                style={{
                  width: 100 * v.metrics[metric] + "%",
                  background: i ? "var(--subbar)" : "var(--blue)",
                }}
              />
            </i>
            <strong>{pct(v.metrics[metric])}</strong>
            <small>{v.ci[metric].map(pct).join(" – ")}</small>
          </div>
        ))}
        <p className="small">
          {
            [
              "Precision measures how often a predicted label was correct.",
              "Recall measures how many actual cases of each class were identified.",
              "F1 balances precision and recall for each class.",
              "ROC AUC measures how well scores rank phishing URLs above benign ones. Fixed rules and exact matches produce only two score values.",
            ][metric]
          }{" "}
          {metric < 3
            ? "Macro averaging gives both classes equal weight. An undefined precision counts as zero."
            : ""}{" "}
          Intervals use {d.bootstrap} bootstrap samples, resampling entire
          domains.
        </p>
        <div className="notice">
          <Info size={18} />
          The exact blocklist contains only training-set phishing links. Every
          test domain is new by design, so there are no matches. This
          illustrates a cold start and does not measure a live threat feed.
        </div>
      </section>
      <div className="twocol">
        <section className="panel body">
          <h2>Where the model fails</h2>
          <p>
            At a 50% decision threshold, the test set contains{" "}
            {fmt(m[2] + m[3])} links of each class.
          </p>
          <div className="matrix">
            {[
              "Correct benign",
              "False alarms",
              "Missed phishing",
              "Detected phishing",
            ].map((s, i) => (
              <div className={i === 1 || i === 2 ? "red" : "green"} key={s}>
                <strong>{fmt(m[i])}</strong>
                {s}
              </div>
            ))}
          </div>
          <p>
            Phishing recall is {pct(m[3] / (m[2] + m[3]))}. Short,
            ordinary-looking links can conceal harmful content, while legitimate
            sign-in pages can look suspicious.
          </p>
        </section>
        <section className="panel body">
          <h2>Feature ablation</h2>
          <p>
            Each row shows the change in macro F1 when we retrain without that
            group. Expand it to see which features we removed.
          </p>
          {d.ablation.map(([k, f, names]) => (
            <details key={k}>
              <summary>
                {k}
                <span className="ablate">
                  {((f - model.metrics[2]) * 100).toFixed(2)} pp
                </span>
                <ChevronDown />
              </summary>
              <p>
                {names.join(", ")}. Remaining macro F1 is {pct(f)}.
              </p>
            </details>
          ))}
          <p className="small">
            Changes are in percentage points. Feature groups can contain
            correlated signals, so their effects do not add up.
          </p>
        </section>
      </div>
      <SourceChecks d={d} />{" "}
      <section className="panel body">
        <h2>Study design</h2>
        <p>
          Each split has equal numbers of benign and phishing URLs from{" "}
          <a
            target="_blank"
            rel="noreferrer"
            href="https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset"
          >
            UCI PhiUSIIL
          </a>{" "}
          and{" "}
          <a
            target="_blank"
            rel="noreferrer"
            href="https://www.kaggle.com/datasets/sid321axn/malicious-urls-dataset"
          >
            Kaggle Malicious URLs
          </a>
          . Defacement and malware labels are excluded. Deduplication and a
          seeded hash keep registrable domains separate across splits.
        </p>
        <p>
          We remove the scheme and leading www. before scoring to reduce source
          bias. Dataset artifacts can remain, especially differences in path
          length. Equal class sizes differ from everyday traffic. Treat each
          probability as a study estimate.
        </p>
        <p>
          Scikit-learn {d.sklearn} · {d.params.n_estimators} trees · depth{" "}
          {d.params.max_depth} · minimum of {d.params.min_samples_leaf} samples
          per leaf · seed {d.seed} · frozen {d.date}. The evaluation download
          includes split and source hashes.
        </p>
      </section>
    </>
  );
}
function Review({ data: d }) {
  return (
    <>
      <Heading
        title="Project review"
        sub="PhishLens · Early warnings on unfamiliar domains"
      />
      <a
        className="textbtn"
        href="/Review.html"
        download="PhishLens-Review.html"
      >
        <Download size={16} />
        Download original model review (2.0)
      </a>
      {d.bundle && (
        <a
          className="textbtn"
          style={{ marginLeft: 14 }}
          href="/api/download"
          download
        >
          <Download size={16} />
          Download project
        </a>
      )}
      <section className="panel body">
        <h2>What did we build?</h2>
        <p>
          PhishLens estimates phishing risk from the text of a link before
          anyone visits the page. It can score a domain absent from a blocklist.
          The contribution is an explainable screening workflow with a
          reproducible evaluation on unseen domains.
        </p>
        <div className="steps">
          {[
            [
              Link2,
              "Validate",
              "Parse HTTP and HTTPS links. Reject malformed input without a safety label.",
            ],
            [
              Layers,
              "Extract",
              `Compute ${d.features.length - 1} measurements and a learned score for short character sequences.`,
            ],
            [
              ChartColumn,
              "Predict",
              `Combine ${d.params.n_estimators} trees in a ${d.winner.toLowerCase()}. Calibrate the score on a separate set.`,
            ],
            [
              FileText,
              "Explain",
              "Record the score, time, feature values and factors that raised or lowered risk.",
            ],
          ].map(([I, k, t]) => (
            <div key={k}>
              <I />
              <h3>{k}</h3>
              <p>{t}</p>
            </div>
          ))}
        </div>
        <p>
          Python handles URL parsing. Scikit-learn trains the models. The
          website uses FastAPI and React, and the project package includes a
          Streamlit demo using the same predictor.
        </p>
      </section>
      <ExternalStudy d={d} />
      <Impact d={d} review />
      <Related />{" "}
      <section className="panel body">
        <h2>Same address, different page</h2>
        <div className="actions">
          <a className="textbtn" target="_blank" rel="noreferrer" href="/api/demo">View server checks</a>
          <a className="textbtn" target="_blank" rel="noreferrer" href="https://github.com/Nandavardhan-git/PhishLens">GitHub repository</a>
        </div>
        <p>We tested 50 controlled changes across 10 addresses. Each comparison added an inert form pointing to a different site. In all 50 pairs the URL score stayed fixed, the form destination changed, and the page warning reached High risk.</p>
        <p>The snapshots were constructed for testing. They make no claim about the actual websites. These checks measure rule behavior, not detection accuracy on real phishing pages.</p>
        <p>
          A familiar-looking link can lead to a page that sends sensitive
          information elsewhere. Page scan examines form destinations, sensitive
          inputs, misleading links, hidden frames and automatic redirects. It
          also counts headings, scripts, images and other elements.
        </p>
        <p>
          Try Page scan → Saved HTML → Compare changes. The two snapshots use
          the same URL, so the model score stays fixed while the page evidence
          changes the verdict. Legitimate third-party sign-in providers can also
          trigger warnings.
        </p>
        <p>
          The strongest warning determines the overall verdict. Failed
          inspections are incomplete. All published performance figures apply
          only to the URL model. The HTML rules still need testing on
          independently labeled pages.
        </p>
        <a href="#page" className="textbtn">
          Try Page scan <ArrowRight size={16} />
        </a>
      </section>
      <section className="panel body">
        <h2>Existing systems and trade-offs</h2>
        {[
          [
            "McAfee WebAdvisor",
            "https://www.mcafee.com/en-us/safe-browser/mcafee-webadvisor.html",
            "WebAdvisor protects users while browsing. Its public product description does not provide downloadable model weights or a training split we could reproduce. Our tool lets a reviewer inspect the evidence and replay saved HTML. We did not test McAfee.",
          ],
          [
            "PhishTank and threat feeds",
            "https://phishtank.org/",
            "A verified report is strong evidence. New links may appear before anyone submits or verifies them. PhishLens can estimate risk during this gap, but it cannot confirm a report.",
          ],
          [
            "Fixed heuristic rules",
            null,
            "Rules can flag IP addresses or combinations of unusual characters. A fixed threshold misses some combinations and can penalize legitimate URLs. Trees learn different thresholds across branches.",
          ],
          [
            "Logistic regression",
            null,
            "This baseline uses the same inputs as the forest. Its linear decision function does not explicitly model interactions. Random forests can learn interactions, at the cost of a more complex explanation.",
          ],
          [
            "Hugging Face · pirocheto/phishing-url-detection",
            "https://huggingface.co/pirocheto/phishing-url-detection",
            "This LinearSVM model already offers URL classification and an ONNX export. Our contribution includes a per-scan feature record, additional warnings and an evaluation grouped by domain. Its published scores use a different evaluation.",
          ],
          [
            "Hugging Face · URLBERT Tiny v4",
            "https://huggingface.co/CrabInHoney/urlbert-tiny-v4-phishing-classifier",
            "This transformer learns patterns in URL tokens. A class score alone can be hard to interpret. PhishLens exposes named measurements and their decision-path contributions. Its input window is 64 tokens. The comparison above includes a separate group for longer URLs.",
          ],
        ].map(([k, url, t]) => (
          <div className="compare" key={k}>
            <h3>
              {url ? (
                <a href={url} target="_blank" rel="noreferrer">
                  {k} <ExternalLink size={14} />
                </a>
              ) : (
                k
              )}
            </h3>
            <p>{t}</p>
          </div>
        ))}
      </section>
      <section className="panel body">
        <h2>What remains unproven?</h2>
        <p>
          The URL model still misses some phishing pages and sometimes flags
          familiar websites. A shift in the kinds of links people receive can
          change both error rates.
        </p>
        <div className="notice">
          <Info size={18} />
          “Zero-day” is the research goal. Domain separation tests unfamiliar
          links. Demonstrating earlier detection than a live feed would require
          timestamped first-seen URLs and historical feed snapshots.
        </div>
        <p>
          The included prospective study tool records URL predictions with a
          model fingerprint and timestamp. After independent verification, it
          counts early warnings, missed links and unknown feed times separately.
          The study guide explains how to collect future evidence.
        </p>
        <div className="actions">
          <a href="#model" className="textbtn">
            See measured results <ArrowRight size={16} />
          </a>
        </div>
      </section>
      <section className="panel body">
        <h2>Which cases does the scanner handle?</h2>
        <p>
          Examples cover user information hiding a destination, encoded nested
          links, internationalized hosts, raw IPs, unusual ports and invalid
          formats. An ordinary subdomain illustrates why some results need human
          review.
        </p>
        <p>
          Scores below 25% indicate low risk unless extra checks raise a
          warning. Scores from 25% to below 75% prompt review. Higher scores
          indicate high risk. The model’s binary prediction uses 50%. The review
          bands are guidance choices and have not been optimized for deployment.
        </p>
        <p>
          URL-only mode does not contact websites. Page scan reads one public
          HTML document or a supplied snapshot. It cannot see
          JavaScript-rendered content or verify ownership. Avoid pasting
          confidential URLs. The server processes links in memory. Optional
          browser history keeps the host and path. Direct report downloads can
          include the full URL.
        </p>
        <a href="#cases" className="textbtn">
          Explore all {tests.length} test cases <ArrowRight size={16} />
        </a>
      </section>
      <section className="panel body">
        <h2>Print a copy</h2>
        <p>For a paper or PDF copy, open the sections you want to include before printing.</p>
        <div className="actions">
          <button className="secondary" onClick={() => window.print()}>
            <FileText size={16} />
            Print review
          </button>
        </div>
      </section>
    </>
  );
}
function withoutPreview(r) {
  if (!r.page?.preview) return r;
  const { preview, ...page } = r.page;
  return { ...r, page };
}
function savedReport(r) {
  r = withoutPreview(r);
  if (r.error) return { ...r, url: "Invalid input hidden" };
  const url = r.url
    .split(/[?#]/)[0]
    .replace(/^((?:https?:\/\/)?)[^/]*@/i, "$1");
  return { ...r, url, redacted: url !== r.url };
}
function App() {
  const [route, go] = useState(location.hash.slice(1) || "scan"),
    [dark, toggle] = useState(getSaved("pl-dark", false)),
    [menu, setMenu] = useState(false);
  const [attempt, retry] = useState(0);
  const [examples, setExamples] = useState([]),
    [remember, storeChoice] = useState(getSaved("pl-remember", false)),
    [records, setRecords] = useState(getSaved("pl-history", [])),
    [report, open] = useState(null),
    [data, setData] = useState(null),
    [evalError, setEvalError] = useState(false),
    [liveEnabled, setLiveEnabled] = useState(false),
    [online, status] = useState(null),
    [pending, wait] = useState(false),
    [initial, fill] = useState(""),
    [key, reset] = useState(0),
    [saveError, fail] = useState(false);
  useEffect(() => {
    const change = () => {
      go(location.hash.slice(1) || "scan");
      setMenu(false);
      open(null);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    let active = true;
    status(null);
    setEvalError(false);
    // Scanner availability is independent of the research/evaluation attachment.
    analyze(tests.map((t) => t[0]))
      .then((rows) => {
        if (!active) return;
        setExamples(rows.map((r, i) => ({ ...r, case: tests[i][1], note: tests[i][2] })));
        status(true);
      })
      .catch(() => { if (active) status(false); });
    fetch("/api/health")
      .then((r) => { if (!r.ok) throw Error("Health unavailable"); return r.json(); })
      .then((h) => { if (active) setLiveEnabled(h.live === true); })
      .catch(() => { if (active) setLiveEnabled(false); });
    fetch("/api/evaluation")
      .then((r) => { if (!r.ok) throw Error("Evaluation unavailable"); return r.json(); })
      .then((d) => {
        if (!Array.isArray(d.models) || !d.models.length || !Array.isArray(d.counts)) throw Error("Invalid study data");
        if (active) setData(d);
      })
      .catch(() => { if (active) setEvalError(true); });
    return () => {
      active = false;
      window.removeEventListener("hashchange", change);
    };
  }, [attempt]);
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    save("pl-dark", dark);
  }, [dark]);
  const latest = useRef(records);
  function setRemember(value) {
    storeChoice(value);
    fail(!save("pl-remember", value));
  }
  function update(rows) {
    latest.current = rows;
    setRecords(rows);
    fail(!save("pl-history", rows));
  }
  async function submit(urls, page, expected) {
    wait(true);
    try {
      const list = await analyze(urls, page, expected);
      if (remember)
        update([...list.map(savedReport), ...latest.current].slice(0, 100));
      status(true);
      return list;
    } catch (e) {
      if (e instanceof TypeError) status(false);
      throw e;
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <header>
        <div className="wrap nav">
          <a href="#scan" className="brand">
            <img src="/logo.svg" alt="" />
            Phish<span>Lens</span>
          </a>
          <nav className={menu ? "show" : ""}>
            {pages.map(([s, title, I]) => (
              <a
                key={s}
                className={
                  route === s ||
                  (["cases", "page"].includes(route) && s === "scan")
                    ? "current"
                    : ""
                }
                href={"#" + s}
                onClick={() => setMenu(false)}
              >
                <I size={17} />
                {title}
              </a>
            ))}
          </nav>
          <div className="statusgroup">
            <span role="status" aria-live="polite" className={"status " + (online ? "" : "off")}>
              <i />
              {online === null
                ? "Connecting"
                : online
                  ? "Model online"
                  : "Model offline"}
            </span>
            <button
              className="icon theme"
              aria-label={dark ? "Light mode" : "Dark mode"}
              onClick={() => toggle(!dark)}
            >
              {dark ? <Sun /> : <Moon />}
            </button>
            <button
              className="icon hamburger"
              aria-label="Menu"
              aria-expanded={menu}
              onClick={() => setMenu(!menu)}
            >
              {menu ? <X /> : <Menu />}
            </button>
          </div>
        </div>
      </header>
      <main className="wrap">
        {online === false && (
          <div className="notice" role="alert">
            Could not connect to the analysis service.{" "}
            <button className="textbtn" onClick={() => retry((n) => n + 1)}>
              Reconnect
            </button>
          </div>
        )}
        {saveError && (
          <div className="notice">
            Browser storage unavailable. History changes may be lost on reload.
          </div>
        )}
        {route === "history" || route === "cases" ? (
          <Archive
            key={route}
            cases={route === "cases"}
            records={route === "cases" ? examples : records}
            open={open}
            clear={() => update([])}
          />
        ) : route === "model" || route === "review" ? (
          data ? (
            route === "model" ? (
              <Insights data={data} />
            ) : (
              <Review data={data} />
            )
          ) : (
            <div className="empty">
              {evalError ? (
                <div role="alert">Evaluation unavailable. The scanner can still be used when the model is online. <button className="textbtn" onClick={() => retry((n) => n + 1)}>Retry evaluation</button></div>
              ) : "Loading…"}
            </div>
          )
        ) : (
          <Scanner
            liveEnabled={liveEnabled}
            remember={remember}
            setRemember={setRemember}
            key={key + route}
            {...{ records, examples, open, submit, pending, initial, online }}
          />
        )}
      </main>
      <footer className="wrap">
        <span>
          <ShieldCheck size={16} />
          PhishLens · Zero-Day Phishing URL Predictor
        </span>
        <a href="#review">
          About the project <ArrowRight size={14} />
        </a>
      </footer>
      {report && (
        <Dialog close={() => open(null)}>
          <Result
            r={report}
            onDelete={
              !report.case && records.some((r) => r.id === report.id)
                ? () => {
                    update(records.filter((x) => x.id !== report.id));
                    open(null);
                  }
                : null
            }
            rerun={
              report.case
                ? () => {
                    fill(report.url);
                    reset(key + 1);
                    open(null);
                    location.hash = "scan";
                    window.scrollTo(0, 0);
                  }
                : null
            }
          />
        </Dialog>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
