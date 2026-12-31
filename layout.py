"""Summarize layout as inert blocks, never HTML, external resources or form values."""

import re
from collections import Counter


def heading(el):
    # Only short title/heading fragments. Suppress URLs, bidi controls and identifiers.
    chunks = []
    for s in el.xpath(
        ".//text()[not(ancestor::script or ancestor::style or ancestor::template or ancestor::noscript or ancestor::textarea)]"
    ):
        chunks.append(s[:100])
        if len(chunks) > 6:
            break
    text = " ".join(" ".join(chunks).split())[:88]
    text = re.sub(r"[^\s]*[@:/\\][^\s]*|\S{24,}|\d{5,}", "…", text)
    return re.sub(r"[<>\u202a-\u202e\u2066-\u2069]", "", text)


def summarize(root, forms):
    limits = {
        "header": 1,
        "nav": 2,
        "h1": 2,
        "h2": 3,
        "h3": 2,
        "main": 1,
        "section": 2,
        "article": 1,
        "p": 3,
        "img": 2,
        "a": 3,
        "form": 4,
        "iframe": 1,
        "footer": 1,
        "table": 1,
        "video": 1,
    }
    seen = Counter()
    title = root.find(".//title")
    blocks = []
    for el in root.iter():
        k = el.tag
        if k not in limits or seen[k] >= limits[k]:
            continue
        if any(
            a.tag in {"template", "script", "style", "noscript", "svg"} or (a.tag=="form" and a is not el)
            or "hidden" in a.attrib
            for a in [el, *el.iterancestors()]
        ):
            continue
        if k == "a" and any(
            a.tag in ("nav", "header", "footer", "p") for a in el.iterancestors()
        ):
            continue
        block = dict(tag=k)
        if k in ("h1", "h2", "h3"):
            block["heading"] = heading(el)
        if k == "form":
            block.update(forms.get(el, {}))
        if k in ("header", "nav", "footer"):
            block["links"] = len(el.findall(".//a"))
        if k == "p":
            block["lines"] = min(3, 1 + len("".join(el.itertext())) // 90)
        blocks.append(block)
        seen[k] += 1
    return dict(title=heading(title) if title is not None else "", blocks=blocks)
