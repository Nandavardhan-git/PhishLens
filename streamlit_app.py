"""Alternative classroom interface. Run streamlit run streamlit_app.py."""

import streamlit as st
import json, os
from context_checks import check_destination, expected_host
from prepare_model import prepare
prepare()
from rank_context import predict, ARTIFACTS
from page_analysis import inspect_page

st.set_page_config(page_title="PhishLens", page_icon="🔎")
st.title("PhishLens")
st.caption("Zero-Day Phishing URL Predictor")
st.write(
    "URL-only scans stay offline. Live scans request the public page without running scripts. Do not paste URLs containing personal information or secrets."
)
mode = st.radio(
    "Inspection mode",
    [
        "URL only",
        *(["Live website"] if os.getenv("PHISHLENS_LIVE", "0") == "1" else []),
        "Saved HTML",
    ],
    horizontal=True,
)
if mode == "Saved HTML":
    st.caption(
        "Supply the original URL and sanitized markup. The server does not contact the site."
    )
with st.form("scan"):
    u = st.text_input("URL", placeholder="https://example.com")
    source = (
        st.text_area("HTML source", max_chars=250000) if mode == "Saved HTML" else None
    )
    baseline = (
        st.text_area("Earlier HTML from the same address (optional)", max_chars=250000)
        if mode == "Saved HTML"
        else None
    )
    expected = st.text_input("Expected domain (optional)", max_chars=255)
    submit = st.form_submit_button("Scan URL", type="primary")
if submit:
    st.session_state.pop("report", None)
    try:
        st.session_state.report = (
            check_destination(predict(u), expected_host(expected))
            if mode == "URL only"
            else inspect_page(u, source, baseline or None, expected_host(expected))
        )
    except ValueError as e:
        st.error(f"Invalid URL. {e} No score assigned.")
if "report" in st.session_state:
    r = st.session_state.report
    st.subheader(
        r["level"]
        if r.get("page", {}).get("status") != "unavailable"
        else "Incomplete page scan · URL guidance " + r["urlLevel"]
    )
    if "destination" in r:
        st.write("Expected domain checks", r["destination"])
    if "page" in r:
        page = r["page"]
        if page["status"] == "unavailable":
            st.warning(page["reason"])
        else:
            st.text("Page checks · " + page["level"] + " · " + page["host"])
            if page.get("comparisonError"):
                st.warning(page["comparisonError"])
            if "changes" in page:
                st.write("Changes since the earlier snapshot", page["changes"])
            for signal in page["signals"]:
                st.warning(signal["message"])
            with st.expander("Static page outline"):
                st.text(page["preview"]["title"] or page["host"])
                for b in page["preview"]["blocks"]:
                    st.text(
                        " · ".join(
                            filter(
                                None, [b["tag"], b.get("heading"), b.get("destination")]
                            )
                        )
                    )
            with st.expander("Page structure"):
                st.json(page["counts"])
        st.caption(
            "The overall verdict incorporates separate HTML rules. Static analysis cannot inspect content created by scripts."
        )
    st.text("Scanned host: " + r["host"])
    st.metric("Original URL model", f"{r['probability']:.1%}")
    st.metric("Screening score", f"{r['screeningScore']:.1%}")
    if r["homepageContext"]: st.caption("Exact ranked homepage. Popularity cannot prove safety.")
    st.write("URL prediction at the 50% threshold", r["classification"])
    for warning in r["flags"]:
        st.warning(warning)
    st.info(
        {
            "High risk": "Avoid visiting the link. Use a trusted bookmark instead.",
            "Review": "Verify the destination through a trusted source.",
            "Low risk": "A low score cannot guarantee safety. Check the sender before sharing information.",
        }[r["level"]]
    )
    st.subheader("Main influences")
    for name, d in sorted(r["contributions"].items(), key=lambda x: -abs(x[1]))[:4]:
        st.text(f"{name} = {r['features'][name]:.4g} ({d:+.3f} log odds)")
    with st.expander("All extracted features"):
        st.json(r["features"])
    st.caption(r["timestamp"])
    st.download_button(
        "Download report",
        json.dumps(
            {
                **r,
                **(
                    {"page": {k: v for k, v in r["page"].items() if k != "preview"}}
                    if "page" in r
                    else {}
                ),
            },
            indent=2,
        ),
        "phishlens.json",
        "application/json",
    )
with st.expander("URL model evaluation on unseen domains"):
    d = json.loads((ARTIFACTS / "evaluation.json").read_text())
    st.table(
        [
            dict(
                Method=m["name"],
                Macro_F1=f"{m['metrics'][2]:.2%}",
                ROC_AUC=round(m["metrics"][3], 4),
            )
            for m in d["models"]
        ]
    )
    st.write(
        f"{d['counts'][3]:,} held-out links. Domain separation is a proxy for unfamiliar URLs. A true zero-day study would need time-stamped feed snapshots. The blocklist has no overlap by design."
    )
