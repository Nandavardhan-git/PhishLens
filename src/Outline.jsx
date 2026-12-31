import React, { useState } from "react";
import {
  CodeXml,
  LayoutTemplate,
  Image as ImageIcon,
  LockKeyhole,
  Globe,
  PanelTop,
  ArrowUpRight,
} from "lucide-react";
import "./outline.css";

function Block({ block: b }) {
  const k = b.tag;
  if (["header", "nav", "footer"].includes(k))
    return (
      <div className="region">
        <span>{k}</span>
        {[0, 1, 2, 3].slice(0, b.links).map((i) => (
          <i key={i} />
        ))}
        {b.links > 0 && <small>{b.links} links</small>}
      </div>
    );
  if (["h1", "h2", "h3"].includes(k))
    return <div className={"headpiece " + k}>{b.heading || "Heading"}</div>;
  if (k === "img" || k === "video" || k === "iframe")
    return (
      <div className="media-placeholder">
        <ImageIcon size={16} />
        {{ img: "Image", video: "Video", iframe: "Embedded frame" }[k]} hidden
      </div>
    );
  if (k === "form")
    return (
      <div
        className={
          "form-outline " + (b.destination === "Off-site" ? "outbound" : "")
        }
      >
        <div>
          <b>
            <LockKeyhole size={14} />
            {b.sensitive ? "Sensitive form" : "Form"}
          </b>
          <span>
            {b.destination}{" "}
            {b.destination === "Off-site" && <ArrowUpRight size={13} />}
          </span>
        </div>
        {b.inputs > 0 && (
          <div className="fields">
            <span>
              {b.inputs} input {b.inputs === 1 ? "field" : "fields"}
            </span>
            <i />
          </div>
        )}
      </div>
    );
  if (k === "p")
    return (
      <div className="text-outline">
        {Array.from({ length: b.lines }, (_, i) => (
          <i key={i} />
        ))}
      </div>
    );
  if (k === "a") return <div className="link-outline">Link ↗</div>;
  return (
    <div className="divider">
      <span>{k}</span>
    </div>
  );
}
export function Outline({ page }) {
  const [code, change] = useState(false);
  const view = page.preview;
  if (!view) return null;
  return (
    <div className="preview-panel">
      <div className="preview-actions">
        <button
          className={!code ? "on" : ""}
          aria-pressed={!code}
          onClick={() => change(false)}
        >
          <LayoutTemplate size={15} />
          Page preview
        </button>
        <button
          className={code ? "on" : ""}
          aria-pressed={code}
          onClick={() => change(true)}
        >
          <CodeXml size={16} />
          HTML outline
        </button>
      </div>
      <div className="miniwindow">
        <div className="minibar">
          <Globe size={14} />
          <span>{view.title || page.host}</span>
          <b>Static</b>
        </div>
        <div
          className={"outline-scroll " + (code ? "code-view" : "")}
          tabIndex="0"
          aria-label="Static page preview"
        >
          {!view.blocks.length ? (
            <div className="region">
              <PanelTop size={16} /> No visible sections in this HTML
            </div>
          ) : (
            view.blocks.map((b, i) =>
              code ? (
                <div key={i} className="tagrow">
                  <b>{"<" + b.tag + ">"}</b>
                  <span>
                    {b.heading ||
                      b.destination ||
                      (b.links ? b.links + " links" : "")}
                    {b.sensitive ? " · sensitive field" : ""}
                  </span>
                </div>
              ) : (
                <Block key={i} block={b} />
              ),
            )
          )}
        </div>
      </div>
      <p className="small">
        Simplified layout from selected HTML elements. Images, scripts, styles
        and form values are omitted. Preview text is excluded from history and
        exports.
      </p>
    </div>
  );
}
