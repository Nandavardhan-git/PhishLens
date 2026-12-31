import React, { useState } from "react";
import { ChevronDown, ArrowRight } from "lucide-react";
import "./review.css";
const fmt = (n) => n.toLocaleString("en-US");
const pct = (n) => (n * 100).toFixed(2) + "%";
export function ExternalStudy({ d }) {
  const [slice, select] = useState("All URLs");
  const study = d.comparison;
  if (!study)
    return (
      <section className="panel body">
        No matching external benchmark for this model release.
      </section>
    );
  const ours = study.models.PhishLens.slices;
  const added = slice.includes("HTTPS");
  const entries = Object.entries(study.models);
  return (
    <section className="panel body external">
      <div className="tiny">Open models · Same test addresses</div>
      <div className="between">
        <h2>How do the three predictors compare?</h2>
        <select
          value={slice}
          onChange={(e) => select(e.target.value)}
          aria-label="Comparison group"
        >
          {Object.keys(ours).map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </div>
      <p>
        We ran the released LinearSVM and URLBERT weights and our trained model
        on {fmt(ours[slice].n)} URLs.{" "}
        {added
          ? "For this check we added https:// wherever the protocol was missing."
          : "Each model received the address as recorded."}{" "}
        We counted predictions of 50% or more as phishing.
      </p>
      <div className="bench">
        <div className="benchhead">
          <span>Predictor</span>
          <span>Macro F1</span>
          <span>Misses</span>
          <span>False alarms</span>
        </div>
        {entries.map(([key, v]) => {
          const item = v.slices[slice];
          return (
            <div key={key} className={key === "PhishLens" ? "focusrow" : ""}>
              <b>{key}</b>
              <strong>{item.metrics ? pct(item.metrics[2]) : "—"}</strong>
              <span>{fmt(item.matrix[2])}</span>
              <span>{fmt(item.matrix[1])}</span>
            </div>
          );
        })}
      </div>
      <p className="small">
        These domains were held out for PhishLens. We do not know which
        addresses the other models saw during training. PhishLens trained on the
        same two data sources as this test. A different collection can change
        the ranking.
      </p>
      {entries.every(([, v]) => v.flips !== undefined) && (
        <details>
          <summary>
            What if a user leaves out https://? <ChevronDown />
          </summary>
          <p>
            We supplied the {fmt(ours["Missing scheme"].n)} addresses without a
            protocol twice, once as recorded and once with an HTTPS prefix. The
            number of changed binary predictions was{" "}
            {entries.map(([k, v]) => k + " " + fmt(v.flips)).join(", ")}.
            PhishLens normalizes this part of the input before scoring. The URL
            checks still warn about explicit HTTP.
          </p>
          <button
            className="textbtn"
            onClick={() =>
              select(added ? "All URLs" : "HTTPS added where absent")
            }
          >
            {added ? "See original inputs" : "See normalized inputs"}{" "}
            <ArrowRight size={15} />
          </button>
        </details>
      )}
      <details>
        <summary>
          What can a URL-only score miss? <ChevronDown />
        </summary>
        <p>
          When the same address starts showing a new login form, all three URL
          inputs stay unchanged. Compare two saved copies to see whether the
          page added sensitive fields or changed where a form sends data. A new
          destination needs verification and may be legitimate.
        </p>
        <a className="textbtn" href="#page">
          Try the page comparison <ArrowRight size={15} />
        </a>
      </details>
    </section>
  );
}
