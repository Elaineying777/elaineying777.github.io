#!/usr/bin/env python3
"""Refresh citation metrics from OpenAlex into data/metrics.json.

Design notes, so that whoever reads this later knows why it is built this way:

* Google Scholar is NOT used. Scholar has no API, its robots.txt disallows the
  paging parameter needed for a full list, and requests from datacentre IPs
  (which is what a GitHub Actions runner is) get blocked or served a CAPTCHA.
  Scraping it from CI would fail silently and intermittently, which is worse
  than not doing it.

* OpenAlex is used instead, with the author ID pinned rather than resolved from
  the ORCID at run time. OpenAlex builds author records algorithmically and can
  merge distinct people; pinning the ID means a bad merge upstream cannot
  silently swap in someone else's numbers. If the pinned record ever stops
  matching, that is a human decision, not something this script should guess at.

* The numbers OpenAlex reports are lower than Google Scholar's, because Scholar
  counts citations Scholar can find and merges versions of the same work. For
  this author the gap was about 7 per cent at the time of writing, with an
  identical h-index. The site therefore always states the source and the date
  next to the figures.

THE THREE GUARDS. The site must never display a zero, a blank, or a number that
collapsed because an API had a bad day. So this script only ever overwrites the
stored values when all three pass, and otherwise exits non-zero without touching
the file. A failed run leaves the previous good values on the site and sends the
repository owner a workflow-failure email.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
METRICS = ROOT / "data" / "metrics.json"

AUTHOR_ID = os.environ.get("OPENALEX_AUTHOR_ID", "A5101523443")
CONTACT = os.environ.get("OPENALEX_CONTACT", "chunli.ying@dmu.ac.uk")
TIMEOUT = 30
MAX_DROP = 0.10  # reject a fall of more than 10% against the stored value


def fail(msg: str) -> "NoReturn":  # type: ignore[name-defined]
    print(f"refresh_metrics: {msg}", file=sys.stderr)
    print("refresh_metrics: stored values left untouched", file=sys.stderr)
    sys.exit(1)


def fetch() -> dict:
    url = (
        f"https://api.openalex.org/authors/{AUTHOR_ID}"
        "?select=id,display_name,works_count,cited_by_count,summary_stats"
    )
    req = urllib.request.Request(
        url, headers={"User-Agent": f"chunliying.com metrics refresh ({CONTACT})"}
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            if resp.status != 200:
                fail(f"OpenAlex returned HTTP {resp.status}")
            return json.load(resp)
    except urllib.error.HTTPError as exc:
        fail(f"OpenAlex HTTP error {exc.code}")
    except Exception as exc:  # network, timeout, malformed JSON
        fail(f"OpenAlex request failed: {type(exc).__name__}: {exc}")


def main() -> int:
    stored = json.loads(METRICS.read_text(encoding="utf-8"))
    data = fetch()

    # ── guard 1: the shape is what we expect ────────────────────────
    stats = data.get("summary_stats") or {}
    try:
        citations = int(data["cited_by_count"])
        h_index = int(stats["h_index"])
        i10_index = int(stats["i10_index"])
    except (KeyError, TypeError, ValueError):
        fail(f"unexpected payload shape: {json.dumps(data)[:400]}")

    # ── guard 2: nothing is zero or absurd ──────────────────────────
    if citations <= 0 or h_index <= 0:
        fail(f"refusing zero/negative values (citations={citations}, h={h_index})")

    # ── guard 3: no unexplained collapse against the stored value ───
    prev = int(stored.get("citations") or 0)
    if prev and citations < prev * (1 - MAX_DROP):
        fail(
            f"citations fell from {prev} to {citations}, more than "
            f"{int(MAX_DROP * 100)}%. This usually means the upstream author "
            f"record was split or merged. Check "
            f"https://openalex.org/{AUTHOR_ID} by hand before trusting it."
        )

    today = date.today().isoformat()
    changed = (
        citations != prev
        or h_index != stored.get("h_index")
        or i10_index != stored.get("i10_index")
    )

    stored.update(
        {
            "citations": citations,
            "h_index": h_index,
            "i10_index": i10_index,
            "source": "OpenAlex",
            "source_url": f"https://openalex.org/{AUTHOR_ID}",
            "last_checked": today,
        }
    )
    if changed:
        stored["last_updated"] = today

    METRICS.write_text(
        json.dumps(stored, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    verb = "updated" if changed else "unchanged"
    print(
        f"refresh_metrics: {verb} — {citations} citations, h={h_index}, "
        f"i10={i10_index} (was {prev} citations)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
