"""User-supplied destination and previous HTML are context, never training labels."""

from features import parse
from page_analysis import sites


def expected_host(value):
    if not value or not value.strip():
        return None
    value = value.strip()
    try:
        _, host, *rest = parse(value)
        if (
            any(c in value for c in "/@?#:")
            or rest[-2]
            or not sites(host).domain
            or not sites(host).suffix
        ):
            raise ValueError
    except ValueError:
        raise ValueError(
            "Enter the expected domain only, such as example.org, or leave it blank."
        ) from None
    return host


def check_destination(result, expected):
    page = result.get("page", {})
    forms = page.pop("_receivers", [])
    if not expected:
        return result

    def matches(host):
        return host == expected or host.endswith("." + expected)

    info = {"expected": expected, "address": matches(result["host"])}
    if page.get("status") in ("inspected", "partial"):
        if len(page["hops"]) > 1:
            info["redirects"] = all(matches(h) for h in page["hops"][1:])
        if forms:
            info["sensitiveForms"] = all(matches(h) for h in forms)
    result["destination"] = info
    if False in info.values():
        if result["level"] == "Low risk":
            result["level"] = "Review"
        result["flags"].append(
            "The destination differs from the expected domain. Check any third-party sign-in provider independently."
        )
    return result
