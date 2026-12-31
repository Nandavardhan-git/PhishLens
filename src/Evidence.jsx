import React, { useState } from "react";
import { ArrowRight, ChevronDown, ExternalLink } from "lucide-react";
import "./evidence.css";
const fmt = (n) => n.toLocaleString("en-US");
const pct = (n) => (100 * n).toFixed(2) + "%";
const points = (n) => (100 * n).toFixed(2);

export function Impact({ d, review = false }) {
  const current = d.models[0],
    previous = d.models.find((a) => a.name === "Original · refit");
  const [tn, fp, fn, tp] = current.matrix,
    difference = current.metrics[2] - previous.metrics[2];
  return (
    <section className="panel body impact">
      <div className="tiny">
        Controlled comparison · {fmt(d.counts[3])} test URLs
      </div>
      <h2>
        {review
          ? "What changed from the first prototype?"
          : "How much did detection improve?"}
      </h2>
      <p>
        We retrained the original 30-feature gradient boosting model on the same
        cleaned training split. Both models faced the same {fmt(d.domains[3])}{" "}
        held-out domains.
      </p>
      <div className="impact-grid">
        {[
          [
            pct(current.metrics[2]),
            "Macro F1",
            "Up from " + pct(previous.metrics[2]),
          ],
          [
            fmt(previous.matrix[2] - fn),
            "Fewer missed phishing links",
            fmt(previous.matrix[2]) + " → " + fmt(fn),
          ],
          [
            fmt(previous.matrix[1] - fp),
            "Fewer false alarms",
            fmt(previous.matrix[1]) + " → " + fmt(fp),
          ],
        ].map(([val, title, detail]) => (
          <div key={title}>
            <span>{title}</span>
            <strong>{val}</strong>
            <small>{detail}</small>
          </div>
        ))}
      </div>
      <p>
        The gain was <b>{points(difference)} percentage points</b>. The paired
        95% bootstrap interval was {previous.deltaCI.map(points).join(" to ")}{" "}
        points. These results measure the URL model only.
      </p>
      <details>
        <summary>
          What did the added features contribute?
          <ChevronDown />
        </summary>
        <p>
          We held the selected algorithm fixed and retrained it with only the
          original 30 inputs. Macro F1 fell to {pct(d.ablation[0][1])}. Removing
          just the learned character pattern score reduced macro F1 by{" "}
          {points(current.metrics[2] - d.ablation[1][1])} points. This score
          summarizes patterns in three to five consecutive characters. A
          separate linear model learned these patterns from other training
          domains.
        </p>
        <p>
          Other additions include digit transitions in the domain, consecutive
          consonants, the longest path segment, encoded tokens and variation in
          query characters. Removing feature groups can have overlapping
          effects.
        </p>
      </details>
      {review && (
        <a className="textbtn" href="#model">
          Explore the study <ArrowRight size={16} />
        </a>
      )}
    </section>
  );
}
export function Study({ d }) {
  const a = d.audit;
  const forest = d.models[0],
    boost = d.models.find((x) => x.name === "Hist boosting · 39 leaves");
  const [selection, select] = useState(false);
  const ranked = Object.entries(d.validation).sort((a, b) => b[1] - a[1]);
  return (
    <section className="panel body study">
      <div className="between">
        <h2>How we tested</h2>
        <div className="choices">
          {["Data cleaning", "Model selection"].map((t, i) => (
            <button
              key={t}
              aria-pressed={selection === !!i}
              className={selection === !!i ? "selected" : ""}
              onClick={() => select(!!i)}
            >
              {t}
            </button>
          ))}
        </div>
      </div>
      {!selection ? (
        <>
          <p>
            We checked {fmt(a.raw)} records from UCI and Kaggle. We removed
            every copy of an address when its labels disagreed, then sampled
            equally from both sources and both classes.
          </p>
          {[
            [a.excluded, "Outside the study", "Malware or defacement"],
            [a.invalid, "Invalid addresses", "Failed URL validation"],
            [
              a.conflictingRows,
              "Contradictory labels",
              fmt(a.conflictingGroups) + " address groups",
            ],
            [a.duplicates, "Repeated records", "After normalization"],
            [a.clean, "Eligible addresses", "Before sampling"],
          ].map(([n, k, note]) => (
            <div key={k} className="auditrow">
              <span>{k}</span>
              <small>{note}</small>
              <strong>{fmt(n)}</strong>
            </div>
          ))}
          <p className="small">
            Sampled {fmt(d.counts.reduce((a, b) => a + b, 0))} URLs. We limited
            each domain to 12 entries per source and class within a split. No
            domain appears in two splits.
          </p>
          <details>
            <summary>
              Normalization and data leakage
              <ChevronDown />
            </summary>
            <p>
              We normalize internationalized hostnames and ignore differences in
              protocol, a leading www. and root slash when finding duplicates.
              We preserve the path, query, fragment, port and user information.
              A seeded domain hash separates training, validation, calibration
              and testing.
            </p>
            <p>
              For the learned character feature, four groups of training domains
              take turns being held back. The feature for each training row
              comes from a model fitted to the other three groups. The final
              character model uses only the training split.
            </p>
          </details>
        </>
      ) : (
        <>
          <p>
            We selected the highest macro F1 on {fmt(d.counts[1])} validation
            URLs before probability calibration. Each candidate used the same{" "}
            {d.features.length}
            inputs.
          </p>
          {ranked.map(([name, f], i) => (
            <div className={"auditrow " + (!i ? "best" : "")} key={name}>
              <span>{name}</span>
              <small>{!i ? "Selected" : "Validation F1"}</small>
              <strong>{pct(f)}</strong>
            </div>
          ))}
          <p>
            We calibrated each candidate on {fmt(d.counts[2])} separate URLs. On
            the test set, the 39-leaf boosting model scored{" "}
            {pct(boost.metrics[2])} macro F1, close to the selected forest’s{" "}
            {pct(forest.metrics[2])}. The paired interval includes zero, so this
            study cannot establish a clear winner between them.
          </p>
          <p className="small">
            The forest missed {fmt(boost.matrix[2] - forest.matrix[2])} fewer
            phishing URLs than that boosting model, while raising{" "}
            {fmt(forest.matrix[1] - boost.matrix[1])} more false alarms.
          </p>
        </>
      )}
    </section>
  );
}
export function Related() {
  const rows = [
    [
      "2023",
      "DynaPhish",
      "https://www.usenix.org/conference/usenixsecurity23/presentation/liu-ruofan",
      "Liu and colleagues expanded brand references and used page interaction to assess sites without recognizable branding.",
      "We can work with saved HTML and never submit forms. This limits exposure during inspection but misses behavior that requires interaction.",
    ],
    [
      "2024",
      "PhiUSIIL",
      "https://doi.org/10.1016/j.cose.2023.103545",
      "Prasad and Chandra studied similarity and incremental learning. Their dataset already combines URL and webpage features.",
      "We expose a separate URL probability and static page findings. A reviewer can tell which evidence changed the verdict and what remains unknown if retrieval fails.",
    ],
    [
      "2025",
      "Visual similarity evaluation",
      "https://www.usenix.org/conference/usenixsecurity25/presentation/ji",
      "Ji and colleagues found that strong performance on curated examples could fall on real-world phishing websites.",
      "We report results by source and hold out domains. Our preview explains structure without visual matching. A time-based field test remains necessary.",
    ],
  ];
  return (
    <section className="panel body related">
      <h2>What did earlier research cover?</h2>
      <p>
        These are published studies. The comparison describes design choices. We
        have not tested those systems or reviewed earlier college submissions.
      </p>
      {rows.map(([year, name, url, prior, choice]) => (
        <article key={year}>
          <div>
            <span className="year">{year}</span>
            <a href={url} target="_blank" rel="noreferrer">
              {name} <ExternalLink size={14} />
            </a>
          </div>
          <div>
            <h3>Earlier work</h3>
            <p>{prior}</p>
          </div>
          <div>
            <h3>Our approach and its limits</h3>
            <p>{choice}</p>
          </div>
        </article>
      ))}
    </section>
  );
}
export function SourceChecks({ d }) {
  return (
    <section className="panel body">
      <h2>Does the result depend on the dataset?</h2>
      <p>
        Each source contributes {fmt(d.counts[3] / 4)} benign and{" "}
        {fmt(d.counts[3] / 4)} phishing test URLs. The model trained on both
        sources. This comparison checks how the error mix differs within the
        test set.
      </p>
      {Object.entries(d.bySource).map(([name, v]) => (
        <div className="auditrow" key={name}>
          <span>{name === "uci" ? "UCI PhiUSIIL" : "Kaggle"}</span>
          <small>
            {fmt(v.matrix[1])} false alarms · {fmt(v.matrix[2])} misses
          </small>
          <strong>{pct(v.metrics[2])} F1</strong>
        </div>
      ))}
      <p className="small">
        The test domains were held out for fitting, selection and calibration.
        The archives also informed earlier development, so a fresh time-based
        test is needed before claiming real-world zero-day performance.
      </p>
    </section>
  );
}
