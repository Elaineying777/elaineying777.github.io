#!/usr/bin/env python3
"""Check the links in the built site (docs/).

    python3 scripts/check_links.py               # internal links only
    python3 scripts/check_links.py --external    # also fetch external links

Internal links (/about/, /assets/..., #anchors, and https://<domain>/...) must
resolve to a file in docs/; any miss is an error.

External links are fetched once each. A 404/410, a DNS failure or a refused
connection is an error. Sites that block automated requests (401, 403, 429,
999) or time out are reported as warnings only, since that says nothing about
whether the link works for a reader.

Exit code 1 if there are errors. No dependencies beyond the standard library.
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag, urlparse

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs"
DOMAIN = json.loads((ROOT / "data" / "site.json").read_text(encoding="utf-8"))["domain"]

SOFT_STATUS = {401, 403, 405, 429, 999}
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 link-check")


class Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("name"):
            self.ids.add(a["name"])
        # preconnect / dns-prefetch point at hosts, not pages
        if tag == "link" and (a.get("rel") or "") in ("preconnect", "dns-prefetch"):
            return
        for key in ("href", "src"):
            if a.get(key):
                self.links.append(a[key])


def parse(path: Path) -> Links:
    p = Links()
    p.feed(path.read_text(encoding="utf-8"))
    return p


def resolve(url_path: str) -> Path | None:
    """Map a site path like /about/ to the file GitHub Pages would serve."""
    rel = unquote(url_path).lstrip("/")
    target = OUT / rel
    for cand in (target, target / "index.html", Path(str(target) + ".html")):
        if cand.is_file():
            return cand
    return None


def check_internal(pages: dict[Path, Links]) -> tuple[list[str], set[str]]:
    errors: list[str] = []
    external: set[str] = set()
    for page, parsed in pages.items():
        here = "/" + str(page.parent.relative_to(OUT)).strip(".") + "/"
        here = here.replace("//", "/")
        for link in parsed.links:
            u = urlparse(link)
            if u.scheme in ("mailto", "tel", "data", "javascript"):
                continue
            if u.scheme in ("http", "https"):
                if u.netloc not in (DOMAIN, "www." + DOMAIN):
                    external.add(urldefrag(link)[0])
                    continue
                path = u.path or "/"
            elif u.scheme:
                continue
            elif link.startswith("#"):
                path = here
            elif u.path.startswith("/"):
                path = u.path
            else:
                path = here + u.path
            target = resolve(path)
            where = page.relative_to(ROOT)
            if target is None:
                errors.append(f"{where}: broken internal link {link}")
                continue
            frag = u.fragment
            if frag and target.suffix == ".html":
                if frag not in (pages.get(target) or parse(target)).ids:
                    errors.append(f"{where}: missing anchor #{frag} in {link}")
    return errors, external


def fetch(url: str) -> tuple[str, str]:
    """Return (status, detail): status is ok, warn or error."""
    last = ""
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, method=method, headers={
            "User-Agent": UA, "Accept": "text/html,*/*;q=0.8"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return "ok", str(r.status)
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code in (404, 410):
                return "error", last
            if method == "HEAD":
                continue  # many servers mishandle HEAD: retry with GET
            return ("warn" if e.code in SOFT_STATUS or e.code >= 500 else "error"), last
        except TimeoutError:
            return "warn", "timed out"
        except urllib.error.URLError as e:
            reason = str(e.reason)
            if "timed out" in reason:
                return "warn", "timed out"
            return "error", reason
        except Exception as e:  # noqa: BLE001
            return "warn", repr(e)
    return "warn", last


def main() -> int:
    if not OUT.is_dir():
        print("docs/ not found: run scripts/build.py first", file=sys.stderr)
        return 1
    pages = {p: parse(p) for p in sorted(OUT.rglob("*.html"))}
    errors, external = check_internal(pages)
    print(f"Checked {sum(len(p.links) for p in pages.values())} links "
          f"on {len(pages)} pages.")

    if "--external" in sys.argv:
        print(f"Fetching {len(external)} external links...")
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = dict(zip(sorted(external), pool.map(fetch, sorted(external))))
        for url, (status, detail) in results.items():
            if status == "error":
                errors.append(f"broken external link {url} ({detail})")
            elif status == "warn":
                print(f"::warning::could not confirm {url} ({detail})")

    for e in errors:
        print(f"::error::{e}")
    print("OK" if not errors else f"{len(errors)} broken link(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
