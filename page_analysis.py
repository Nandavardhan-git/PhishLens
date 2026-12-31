"""Static page signals. No DOM execution, asset loading or form submission."""

from layout import summarize
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import hashlib
from pathlib import Path
import re
import subprocess
import sys
from threading import BoundedSemaphore
from urllib.parse import urljoin
from lxml import etree, html
import tldextract
from features import parse

from page_fetch import PageError, fetch
from urllib3.exceptions import HTTPError

sites = tldextract.TLDExtract(
    cache_dir=None, suffix_list_urls=(), include_psl_private_domains=True
)
slots = BoundedSemaphore(4)


def site(host):
    return sites(host).top_domain_under_public_suffix or host


def resolve(base, ref):
    try:
        v = urljoin(base, ref.strip().replace("\\", "/"))
        u, h, *_ = parse(v)
        return u.scheme, h, site(h)
    except ValueError:
        return None


def inspect_html(url, source, hops):
    if not source.strip() or not re.search(
        rb"<[a-zA-Z][a-zA-Z0-9:-]*(?:[\s/>])", source
    ):
        raise PageError("No recognizable HTML elements were found.")
    # Use the HTML parser even for XHTML. Never resolve XML external entities.
    parser = html.HTMLParser(no_network=True, recover=True, huge_tree=False)
    root = html.document_fromstring(source, parser=parser)
    if any(e.type_name == "ERR_RESOURCE_LIMIT" for e in parser.error_log):
        raise PageError("The document is too complex to inspect reliably.")
    elements = [e for e in root.iter() if isinstance(e.tag, str)]
    if len(elements) > 18000:
        raise PageError("Too many HTML elements to inspect reliably.")
    _, host, *_ = parse(url)
    domain = site(host)
    tags = Counter(e.tag for e in elements)
    base = url
    for el in root.iter("base"):
        if el.get("href"):
            base = urljoin(url, el.get("href").strip().replace("\\", "/"))
            break
    issues = {}

    def warn(key, msg, severe=False):
        issues[key] = {"message": msg, "level": "High risk" if severe else "Review"}

    if any(site(h) != domain for h in hops):
        warn(
            "redirect", "A redirect crossed to a different site. Verify the final host."
        )
    formids = {e.get("id"): e for e in root.iter("form") if e.get("id")}
    targets = defaultdict(list)
    sensitive = set()
    receivers = set()
    receiver_routes = set()
    field_counts = Counter()
    form_layout = {}
    count = Counter()
    for el in elements:
        tag = el.tag
        if tag in ("input", "button", "textarea", "select"):
            kind = (
                el.get("type", "submit" if tag == "button" else "text").lower().strip()
            )
            owner = (
                formids.get(el.get("form"))
                if "form" in el.attrib
                else next(el.iterancestors("form"), None)
            )
            if (
                owner is not None
                and tag in ("input", "textarea", "select")
                and kind not in ("hidden", "submit", "button", "reset", "image")
            ):
                field_counts[owner] += 1
            autocomplete = el.get("autocomplete", "").lower().split()
            if kind == "password" or (autocomplete[-1] if autocomplete else "") in (
                "current-password",
                "new-password",
                "one-time-code",
                "cc-number",
                "cc-csc",
            ):
                count["sensitive"] += 1
                if owner is not None:
                    sensitive.add(owner)
                else:
                    warn(
                        "detached",
                        "A sensitive field has no form. Static analysis cannot verify where the data goes.",
                    )
            if (
                owner is not None
                and kind in ("submit", "image")
                and ("formaction" in el.attrib or "formmethod" in el.attrib)
            ):
                targets[owner].append(
                    (
                        el.get("formaction", owner.get("action", "")),
                        el.get("formmethod", owner.get("method", "get")),
                    )
                )
        if tag in ("a", "script", "iframe", "img"):
            ref = el.get("href" if tag == "a" else "src", "").strip()
            dest = resolve(base, ref) if ref else None
            external = bool(dest and dest[2] != domain)
            if external:
                count["external " + tag] += 1
            if tag == "a" and dest:
                text = "".join(el.itertext()).strip()
                if len(text) < 256 and re.fullmatch(
                    r"(?:https?://)?[\w.-]+\.[A-Za-z]{2,}(?:/[^\s]*)?", text
                ):
                    visible = resolve(url, text if "://" in text else "https://" + text)
                    if visible and visible[2] != dest[2]:
                        count["mismatch"] += 1
                        warn(
                            "mismatch",
                            "A link displays a different site from the one it points to.",
                        )
            if tag == "iframe" and el.get("srcdoc", "").strip():
                warn(
                    "embedded", "An embedded HTML document is present. Its internal content is not inspected.",
                )
            if tag == "iframe" and external:
                hidden = (
                    "hidden" in el.attrib
                    or el.get("width") == "0"
                    or el.get("height") == "0"
                    or re.search(
                        r"display\s*:\s*none|visibility\s*:\s*hidden",
                        el.get("style", ""),
                        re.I,
                    )
                )
                if hidden:
                    count["hidden"] += 1
                    warn(
                        "frame",
                        "An invisible frame loads another site. This may also be an analytics integration.",
                    )
        if tag == "meta" and el.get("http-equiv", "").strip().lower() == "refresh":
            match = re.search(r";\s*(?:url\s*=\s*)?(.+)", el.get("content", ""), re.I)
            if match:
                dest = resolve(base, match[1].strip("\"' "))
                if dest and dest[2] != domain:
                    warn(
                        "refresh",
                        "The HTML requests an automatic redirect to a different site.",
                    )
    if count["sensitive"] and url.startswith("http://"):
        warn("http", "An unencrypted page asks for sensitive information.", True)
    for form in root.iter("form"):
        choices = targets[form] + [(form.get("action", ""), form.get("method", "get"))]
        external = False
        unknown = False
        for action, method in choices:
            if method.lower().strip() == "dialog":
                continue
            dest = resolve(base, action) if action.strip() else resolve(url, url)
            if not dest:
                unknown = True
                warn(
                    "action",
                    "A form destination could not be verified from the markup.",
                )
                continue
            if dest[2] != domain:
                external = True
                if form in sensitive:
                    warn(
                        "cross",
                        "A form containing a sensitive field points to a different site. Check whether it is a trusted sign-in provider.",
                        True,
                    )
                elif field_counts[form]:
                    warn(
                        "external",
                        "A form with input fields can submit to another site.",
                    )
            if form in sensitive:
                receivers.add(dest[1])
                # Compare only scheme/host/port/path; omit credentials, query and
                # fragment. Route fingerprints never leave the parser process.
                target_url = urljoin(base, action.strip().replace("\\", "/")) if action.strip() else url
                target_parts, target_host, *_ = parse(target_url)
                route = (dest[0], target_host, target_parts.port or (443 if dest[0] == "https" else 80), target_parts.path or "/")
                receiver_routes.add(hashlib.sha256(json.dumps(route).encode()).hexdigest())
                if dest[0] == "http":
                    warn(
                        "plain",
                        "A sensitive form can submit over unencrypted HTTP.",
                        True,
                    )
                if method.lower().strip() != "post":
                    warn(
                        "get",
                        "A sensitive form may expose submitted values in the address bar.",
                    )
        form_layout[form] = dict(
            inputs=field_counts[form],
            sensitive=form in sensitive,
            destination="Off-site"
            if external
            else "Unverified"
            if unknown
            else "Same site",
        )
        count["external forms"] += int(external)
    if tags["script"] and not (
        tags["input"] or tags["a"] or tags["p"] or tags["h1"] or tags["article"]
    ):
        warn(
            "dynamic",
            "Little static content was visible. The site may build its interface with JavaScript.",
        )
    if not any(
        tags[k]
        for k in (
            "a",
            "p",
            "div",
            "form",
            "main",
            "article",
            "input",
            "button",
            "h1",
            "img",
            "table",
            "iframe",
            "section",
            "script",
            "pre",
        )
    ):
        warn(
            "empty", "There is too little page structure to draw a reliable conclusion."
        )
    if "captcha" in " ".join(root.xpath("//title/text()")).lower() or re.search(
        r"just a moment|access denied|verify you are human",
        " ".join(root.xpath("//title/text()")),
        re.I,
    ):
        warn(
            "challenge", "This may be an access challenge instead of the intended page."
        )
    if any(i["level"] == "High risk" for i in issues.values()):
        level = "High risk"
    elif issues:
        level = "Review"
    else:
        level = "Low risk"
    return dict(
        status="partial" if any(k in issues for k in ("dynamic", "empty", "challenge", "embedded")) else "inspected",
        coverageReasons=[issues[k]["message"] for k in ("dynamic", "empty", "challenge", "embedded") if k in issues],
        _receivers=sorted(receivers),
        _receiver_routes=sorted(receiver_routes),
        preview=summarize(root, form_layout),
        host=host,
        hops=hops,
        level=level,
        signals=list(issues.values()),
        counts={
            "HTML elements": len(elements),
            "Headings": sum(tags["h" + str(i)] for i in range(1, 7)),
            "Forms": tags["form"],
            "Off-site forms": count["external forms"],
            "Input fields": tags["input"],
            "Sensitive fields": count["sensitive"],
            "Links": tags["a"],
            "Off-site links": count["external a"],
            "Mismatched links": count["mismatch"],
            "Scripts": tags["script"],
            "Off-site scripts": count["external script"],
            "Frames": tags["iframe"],
            "Hidden off-site frames": count["hidden"],
            "Images": tags["img"],
        },
    )


def el_is_input(form):
    return any(
        e.get("type", "text").lower()
        not in ("hidden", "button", "submit", "image", "reset")
        for e in form.iter("input")
    )


def compare_pages(report, previous):
    # Retain only numerical differences, never the prior preview or its fields.
    changes = {
        k: [previous["counts"][k], n]
        for k, n in report["counts"].items()
        if n != previous["counts"][k]
    }
    new_receivers = len(set(report["_receivers"]) - set(previous["_receivers"]))
    new_routes = len(set(report["_receiver_routes"]) - set(previous["_receiver_routes"]))
    removed_routes = len(set(previous["_receiver_routes"]) - set(report["_receiver_routes"]))
    report["changes"] = {
        "counts": changes,
        "newReceivers": new_receivers,
        "removedReceivers": len(
            set(previous["_receivers"]) - set(report["_receivers"])
        ),
    }
    if (new_routes or removed_routes) and not (new_receivers or report["changes"]["removedReceivers"]):
        report["changes"]["newRoutes"] = new_routes
        report["changes"]["removedRoutes"] = removed_routes
    if new_receivers or new_routes or any(
        k in changes and changes[k][1] > changes[k][0]
        for k in [
            "Sensitive fields",
            "Off-site forms",
            "Mismatched links",
            "Hidden off-site frames",
        ]
    ):
        report["signals"].append(
            dict(
                level="Review",
                message="Sensitive inputs, destinations or warning signs changed since the supplied snapshot. Verify the change before continuing.",
            )
        )
        if report["level"] == "Low risk":
            report["level"] = "Review"


def analyze_page(raw, markup, baseline=None):
    if markup is None:
        url, source, hops = fetch(raw)
    else:
        u, host, *_ = parse(raw)
        url = u.geturl()
        source = markup.encode("utf-8")
        hops = [host]
    report = inspect_html(url, source, hops)
    if baseline is not None:
        try:
            previous = inspect_html(url, baseline.encode("utf-8"), hops)
            if previous["status"] != "inspected":
                raise PageError("Earlier snapshot is incomplete.")
            compare_pages(report, previous)
        except (PageError, ValueError, etree.LxmlError):
            report["comparisonError"] = (
                "The earlier HTML could not be inspected. Only the current page was checked."
            )
            if report["level"] == "Low risk":
                report["level"] = "Review"
    if len(hops) > 1:
        from rank_context import predict

        landing = predict(url)
        report["landingLevel"] = landing["level"]
        report["landingProbability"] = landing["screeningScore"]
    return report


def combine_report(result, page, expected):
    """Preserve strongest evidence while explicitly distinguishing incomplete scans."""
    result["page"] = page
    result["timestamp"] = datetime.now(timezone.utc).isoformat()
    result["level"] = max(
        [result["urlLevel"], page["level"], page.get("landingLevel", "Low risk")],
        key=["Low risk", "Review", "High risk"].index,
    )
    from context_checks import check_destination
    result = check_destination(result, expected)
    page.pop("_receiver_routes", None)
    result["verdict"] = (
        "Incomplete" if page["status"] != "inspected" and result["level"] != "High risk" else result["level"]
    )
    return result


def incomplete_page(raw, mode, reason, expected=None, code="unavailable", retry_after=None):
    from rank_context import predict
    result = predict(raw)
    result["urlLevel"] = result["level"]
    result["mode"] = mode
    page = dict(
        status="unavailable", level="Review", reason=reason, reasonCode=code,
        retryable=retry_after is not None,
    )
    if retry_after is not None:
        page["retryAfterSeconds"] = retry_after
    return combine_report(result, page, expected)


def inspect_page(raw, markup=None, baseline=None, expected=None):
    from rank_context import predict

    result = predict(raw)
    result["urlLevel"] = result["level"]
    result["mode"] = "live" if markup is None else "snapshot"
    try:
        if not slots.acquire(blocking=False):
            raise PageError("Page inspection is busy. Try again in a moment.")
        try:
            # Hard deadline includes DNS, redirects and parsing untrusted input.
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).resolve())],
                input=json.dumps([raw, markup, baseline], ensure_ascii=False).encode(),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=16,
                check=True,
            )
            page = json.loads(proc.stdout)
        finally:
            slots.release()
        if "error" in page:
            raise PageError(page["error"])
    except (PageError, subprocess.SubprocessError, ValueError, OSError) as exc:
        reason = (
            str(exc)
            if isinstance(exc, PageError)
            else "The page timed out or could not be parsed. Try saved HTML."
        )
        page = dict(status="unavailable", level="Review", reason=reason, reasonCode="inspection_failed", retryable=False)
    return combine_report(result, page, expected)


if __name__ == "__main__":
    try:
        data = analyze_page(*json.load(sys.stdin))
    except PageError as e:
        data = {"error": str(e)}
    except (ValueError, HTTPError, OSError, etree.LxmlError, OverflowError):
        data = {
            "error": "The site or document could not be read safely. Try a saved HTML copy."
        }
    print(json.dumps(data))
