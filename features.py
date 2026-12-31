"""Offline URL processing. This module never resolves or fetches user input."""

import math
import ipaddress
import re
from collections import Counter
from urllib.parse import urlsplit, unquote
import idna
import tldextract

suffixes = tldextract.TLDExtract(cache_dir=None, suffix_list_urls=())

BASE_NAMES = [
    "URL length",
    "Host length",
    "Domain label length",
    "Subdomain depth",
    "Host hyphens",
    "Host digits",
    "IP address",
    "Internationalized host",
    "Host entropy",
    "Digit fraction in host",
    "Longest host label",
    "Host keywords",
    "URL entropy",
    "Digit fraction",
    "Symbol fraction",
    "Longest digit run",
    "Path length",
    "Path segments",
    "Query length",
    "Query fields",
    "Encoded bytes",
    "At signs",
    "Extra URL schemes",
    "Repeated slashes",
    "Nonstandard port",
    "Sensitive words",
    "Hyphens",
    "Periods",
    "Equals signs",
    "Uncommon suffix",
    "Label entropy",
    "Label vowel fraction",
    "Longest consonant run",
    "Label digit transitions",
    "Longest repeated run",
    "Distinct host characters",
    "Suffix length",
    "Organization suffix",
    "Education or government suffix",
    "Country suffix",
    "Brand outside its domain",
    "Short link service",
    "File extension length",
    "Server-side file",
    "Executable or archive suffix",
    "Path uppercase fraction",
    "Path entropy",
    "Longest path segment",
    "Fragment length",
    "Decoded sensitive terms in path",
    "Query entropy",
    "Long encoded token",
    "Extra domain in path",
    "Character repetition in path",
]
NAMES = BASE_NAMES + ["Character pattern logit"]
WORDS = re.compile(
    r"login|sign[-_]?in|secure|verify|update|password|banking|wallet|confirm|account|billing|authenticate|security|recover|support|validate|payment|unlock",
    re.I,
)
COMMON = set(
    "com org net edu gov mil int uk de fr jp au ca us br in nl it es cn ru ch info eu co io".split()
)


def entropy(s):
    return -sum((v / len(s)) * math.log2(v / len(s)) for v in Counter(s).values())


def parse(raw):
    s = raw.strip()
    if (
        not s
        or len(s) > 4096
        or re.search(r'[\s\x00-\x1f\x7f\\<>"\u202a-\u202e\u2066-\u2069]', s)
    ):
        raise ValueError(
            "Enter a URL of up to 4,096 characters without spaces or control characters."
        )
    if re.search(r"%(?![A-Fa-f0-9]{2})", s):
        raise ValueError(
            "Invalid percent encoding. Each % must be followed by two hexadecimal digits."
        )
    is_explicit = bool(re.match("^https?://", s, re.I))
    if not is_explicit and re.match(r"^[a-z][\w+.-]*:(?!\d+(?:[/?#]|$))", s, re.I):
        raise ValueError("Only HTTP and HTTPS links are supported.")
    try:
        u = urlsplit(s if is_explicit else "https://" + s)
        host = (u.hostname or "").removesuffix(".")
        port = u.port
        if port == 0 or u.netloc.endswith(":") or u.netloc.count("@") > 1 or not host:
            raise ValueError
        if "[" in u.netloc and not re.fullmatch(
            r"\[[a-fA-F0-9:.]+\](?::\d+)?", u.netloc.rsplit("@", 1)[-1]
        ):
            raise ValueError
    except (ValueError, UnicodeError):
        raise ValueError(
            "Check the hostname and port. A complete domain or IP address is required."
        ) from None
    try:
        host = str(ipaddress.ip_address(host))
        ip = True
        group = label = host
        depth = 0
    except ValueError:
        try:
            host = idna.encode(host, uts46=True, std3_rules=True).decode()
        except (idna.IDNAError, UnicodeError):
            raise ValueError(
                "Invalid hostname. Check the dots, hyphens and characters in the address."
            ) from None
        if "." not in host or not re.fullmatch(
            r"[a-z]{2,63}|xn--[a-z0-9-]+", host.split(".")[-1]
        ):
            raise ValueError(
                "Enter a full domain such as example.com or a valid IP address."
            )
        ip = False
        part = suffixes(host)
        group = part.top_domain_under_public_suffix or ".".join(host.split(".")[-2:])
        label = group.split(".")[0]
        depth = host.removeprefix("www.").count(".") - group.count(".")
    return u, host, group, label, max(0, depth), ip, is_explicit


BRANDS = {
    "google": {
        "google.com",
        "google.co.in",
        "google.co.uk",
        "google.de",
        "google.fr",
        "google.com.br",
        "google.ca",
    },
    "paypal": {"paypal.com", "paypal.me", "paypal.co.uk"},
    "microsoft": {"microsoft.com", "microsoftonline.com", "live.com", "office.com"},
    "apple": {"apple.com", "icloud.com"},
    "amazon": {"amazon.com", "amazon.in", "amazon.co.uk", "amazon.de", "amazon.ca"},
    "facebook": {"facebook.com", "fb.com"},
    "netflix": {"netflix.com"},
    "instagram": {"instagram.com"},
    "dropbox": {"dropbox.com"},
    "github": {"github.com", "github.io"},
}
SHORTENERS = {
    "bit.ly",
    "t.co",
    "tinyurl.com",
    "is.gd",
    "goo.gl",
    "ow.ly",
    "buff.ly",
    "cutt.ly",
    "rb.gy",
}


def extras(parsed, h, path):
    u, host, group, label, *_ = parsed
    suffix = host.split(".")[-1]
    ext = (
        path.rsplit("/", 1)[-1].rpartition(".")[-1].lower()
        if "." in path.rsplit("/", 1)[-1]
        else ""
    )
    decoded = unquote(path).lower()
    return [
        entropy(label),
        sum(c in "aeiou" for c in label) / len(label),
        max(map(len, re.findall(r"[bcdfghjklmnpqrstvwxyz]+", label)), default=0),
        sum(a.isdigit() != b.isdigit() for a, b in zip(label, label[1:])),
        max((len(m[0]) for m in re.finditer(r"(.)\1+", label)), default=1),
        len(set(h)),
        len(suffix),
        int(suffix == "org"),
        int(bool(set(host.split(".")[-2:]) & {"edu", "gov", "ac", "mil"})),
        int(len(suffix) == 2),
        int(any(k in h and group not in allowed for k, allowed in BRANDS.items())),
        int(group in SHORTENERS),
        len(ext),
        int(ext in {"php", "asp", "aspx", "jsp", "cgi"}),
        int(
            ext
            in {"exe", "scr", "msi", "zip", "rar", "apk", "dmg", "iso", "bat", "cmd"}
        ),
        sum(c.isupper() for c in path) / max(1, len(path)),
        entropy(path),
        max(map(len, path.split("/"))),
        len(u.fragment),
        len(WORDS.findall(decoded)),
        entropy(u.query),
        int(bool(re.search(r"[A-Za-z0-9_-]{32,}", path + "?" + u.query))),
        int(bool(re.search(r"\.(?:com|org|net|info|co|io|edu|gov)(?:/|$)", decoded))),
        1 - len(set(path)) / len(path) if path else 0,
    ]


def extract(parsed):
    u, host, _, label, depth, ip, _ = parsed
    h = host.removeprefix("www.")
    path = u.path if u.path != "/" else ""
    tail = (
        path
        + ("?" + u.query if u.query else "")
        + ("#" + u.fragment if u.fragment else "")
    )
    user = u.netloc.rsplit("@", 1)[0] + "@" if "@" in u.netloc else ""
    s = user + h + (":" + str(u.port) if u.port else "") + tail
    d = sum(c.isdigit() for c in h)
    return [
        len(s),
        len(h),
        len(label),
        depth,
        h.count("-"),
        d,
        int(ip),
        int("xn--" in h),
        entropy(h),
        d / len(h),
        max(map(len, h.split("."))),
        len(WORDS.findall(h)),
        entropy(s),
        sum(c.isdigit() for c in s) / len(s),
        sum(not c.isalnum() for c in s) / len(s),
        max(map(len, re.findall(r"[0-9]+", s)), default=0),
        len(path),
        sum(bool(x) for x in path.split("/")),
        len(u.query),
        u.query.count("&") + int(bool(u.query)),
        s.count("%"),
        s.count("@"),
        unquote(tail).lower().count("://"),
        path.count("//"),
        int(u.port not in (None, 80, 443)),
        len(WORDS.findall(unquote(s))),
        s.count("-"),
        s.count("."),
        s.count("="),
        int(not ip and h.split(".")[-1] not in COMMON),
    ] + extras(parsed, h, path)


def heuristic(x):
    return int(
        2 * x[6]
        + (x[3] >= 3)
        + (x[4] >= 2)
        + (x[0] >= 90)
        + (x[5] >= 5)
        + 2 * (x[21] > 0)
        + (x[20] >= 3)
        + (x[25] > 0)
        + (x[11] > 0)
        + x[29]
        + x[7]
        >= 2
    )
