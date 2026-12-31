"""Bounded, anonymous retrieval of one public HTML document. No subresources."""

import ipaddress
import os
import socket
import ssl
from urllib.parse import urljoin, urlunsplit, quote
import urllib3
from features import parse, suffixes

LIMIT = 768 * 1024
PUBLIC_ONLY = "Live scans require a public website on its standard port, without user information. You can inspect saved HTML instead."


class PageError(Exception):
    pass


def public_v4(s):
    a = ipaddress.ip_address(s)
    return (
        a.version == 4
        and a.is_global
        and not (
            a.is_multicast
            or a.is_reserved
            or a.is_loopback
            or a.is_link_local
            or a.is_unspecified
        )
        and s != "168.63.129.16"
    )


def target(raw):
    u, host, _, _, _, is_ip, _ = parse(raw)
    port = 443 if u.scheme == "https" else 80
    if (
        is_ip
        or not suffixes(host).suffix
        or "@" in u.netloc
        or u.port not in (None, port)
    ):
        raise PageError(PUBLIC_ONLY)
    # Absolute DNS names avoid the machine's local search domains.
    try:
        answers = socket.getaddrinfo(host + ".", port, socket.AF_INET, socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise PageError("DNS lookup failed. Check connectivity or use saved HTML.") from exc
    ips = [a[4][0] for a in answers]
    if not ips or not all(public_v4(a) for a in ips):
        raise PageError(PUBLIC_ONLY)
    path = quote(u.path or "/", safe="/:@!$&'()*+,;=%~-._")
    query = quote(u.query, safe="?:/@!$&'()*+,;=%~-._")
    return urlunsplit((u.scheme, host, path, query, "")), host, ips[0]


def request_once(url, host, address):
    https = url.startswith("https://")
    proxy = os.getenv("HTTPS_PROXY" if https else "HTTP_PROXY") or os.getenv(
        "https_proxy" if https else "http_proxy"
    )
    ctx = ssl.create_default_context()
    if proxy:
        # A proxy resolves the hostname again. Require an operator-confirmed
        # public-only egress policy at the proxy before enabling this path.
        if os.getenv("PHISHLENS_TRUST_PUBLIC_PROXY") != "1":
            raise PageError(
                "Live scans are disabled on this proxy. Inspect saved HTML instead."
            )
        pool = urllib3.ProxyManager(proxy, ssl_context=ctx)
        route = url
    else:
        # Connect only to an approved address. Keep the domain for TLS and Host.
        pool = (
            urllib3.HTTPSConnectionPool(
                address,
                443,
                ssl_context=ctx,
                server_hostname=host,
                assert_hostname=host,
            )
            if https
            else urllib3.HTTPConnectionPool(address, 80)
        )
        route = url.split(host, 1)[1]
    try:
        with pool.request(
            "GET",
            route,
            headers={
                "Host": host,
                "User-Agent": "PhishLens/1.1 (academic page inspection)",
                "Accept": "text/html, application/xhtml+xml",
                "Accept-Encoding": "identity",
                "Connection": "close",
            },
            timeout=urllib3.Timeout(connect=4, read=5),
            redirect=False,
            retries=False,
            preload_content=False,
            decode_content=False,
        ) as res:
            if res.status in (301, 302, 303, 307, 308):
                loc = res.headers.get("location", "")
                if (
                    not loc
                    or len(loc) > 4096
                    or "\\" in loc
                    or any(ord(c) < 32 for c in loc)
                ):
                    raise PageError("The page sent an invalid redirect.")
                return loc, None
            if res.status != 200:
                raise PageError(
                    "The site did not provide a readable page. Try saved HTML."
                )
            if res.headers.get("Content-Type", "").split(";")[
                0
            ].strip().lower() not in ("text/html", "application/xhtml+xml"):
                raise PageError("The response was not an HTML document.")
            if res.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise PageError("The page requires compression. Try saved HTML.")
            body = res.read(LIMIT + 1, decode_content=False)
            if len(body) > LIMIT:
                raise PageError("This page exceeds the 768 KiB inspection limit.")
            return None, body
    finally:
        if proxy:
            pool.clear()
        else:
            pool.close()


def fetch(raw):
    hops = []
    for _ in range(4):
        url, host, address = target(raw)
        if (
            hops
            and raw.lower().startswith("http://")
            and previous.startswith("https://")
        ):
            raise PageError(
                "The page redirected to an unencrypted address. Inspection stopped."
            )
        hops.append(host)
        location, body = request_once(url, host, address)
        if location is None:
            return url, body, hops
        previous = url
        raw = urljoin(url, location)
    raise PageError("The page exceeded the limit of three redirects.")
