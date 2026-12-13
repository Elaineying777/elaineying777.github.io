#!/usr/bin/env python3
"""Build chunliying.com.

Reads data/*.json and src/, writes a complete static site to _site/.
No dependencies beyond the standard library.

    python3 scripts/build.py            # build
    python3 scripts/build.py --serve    # build and serve on :8000
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
OUT = ROOT / "docs"   # served directly by GitHub Pages (branch mode, /docs)

PAGES = {
    "index": "",
    "research": "research",
    "costwright": "costwright",
    "demo": "demo",
    "publications": "publications",
    "about": "about",
}


def load(name: str) -> dict:
    with open(DATA / f"{name}.json", encoding="utf-8") as fh:
        return json.load(fh)


def pretty_date(iso: str) -> str:
    """2026-11-29 -> 29 November 2026"""
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%-d %B %Y")
    except ValueError:
        return iso


def short_date(iso: str) -> str:
    """2026-11-29 -> 29 Nov 2026"""
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%-d %b %Y")
    except ValueError:
        return iso


# ── generated blocks ────────────────────────────────────────────────

def render_metrics(m: dict) -> str:
    """The metrics panel. Always labelled with source and date, so a reader can
    see where the figures came from and how current they are."""
    return f"""<div class="metrics">
    <div class="m"><b>{m['citations']:,}</b><span>Citations</span></div>
    <div class="m"><b>{m['h_index']}</b><span>h-index</span></div>
    <div class="m"><b>{m['i10_index']}</b><span>i10-index</span></div>
    <div class="msrc">source <a class="lnk" href="{m['source_url']}">{m['source']}</a><br>updated {short_date(m['last_updated'])}</div>
  </div>"""


def render_credentials(c: dict) -> str:
    out = ['<div class="creds">']
    for grp in c["groups"]:
        out.append(f'<div class="credgroup"><div class="label">{grp["label"]}</div><ul>')
        for it in grp["items"]:
            out.append(f'<li>{it["t"]}<em>{it["s"]}</em></li>')
        out.append("</ul></div>")
    out.append("</div>")
    return "\n  ".join(out)


def render_publications(pubs: dict) -> str:
    out = []
    for group in pubs["groups"]:
        out.append(f'<div class="pubgroup">{group["label"]}</div>')
        for it in group["items"]:
            tags = "".join(f'<span class="tag">{t}</span>' for t in it.get("tags", []))
            title = it["title"]
            if it.get("doi"):
                title = (f'<a class="lnk" href="https://doi.org/{it["doi"]}">{title}</a>')
            out.append(
                f'<div class="pub"><div class="yr">{it["year"]}</div>'
                f'<div><div class="t">{title}{tags}</div>'
                f'<div class="meta">{it["authors"]} — <i>{it["venue"]}</i></div></div></div>'
            )
    return "\n  ".join(out)


def render_updates(upd: dict, limit: int | None = None) -> str:
    items = upd["items"][:limit] if limit else upd["items"]
    out = []
    for it in items:
        out.append(
            f'<div class="upd"><div class="d">{short_date(it["date"])}</div>'
            f'<div class="k">{it["kind"]}</div>'
            f'<div class="b">{it["text"]}</div></div>'
        )
    return "\n  ".join(out)


def render_jsonld(site: dict, metrics: dict) -> str:
    doc = {
        "@context": "https://schema.org",
        "@type": "Person",
        "name": site["name"],
        "honorificPrefix": "Dr",
        "jobTitle": site["title"],
        "url": f"https://{site['domain']}/",
        "email": f"mailto:{site['email']}",
        "image": f"https://{site['domain']}/assets/img/portrait-640.jpg",
        "affiliation": {"@type": "Organization", "name": site["institution"]},
        "worksFor": {"@type": "Organization", "name": site["institution"]},
        "identifier": site["orcid_url"],
        "sameAs": [site["orcid_url"], site["scholar_url"], site["dmu_url"]],
        "knowsAbout": [
            "Quantity surveying", "Construction economics", "Whole-life cost",
            "Embodied carbon", "Building information modelling",
            "Point-cloud modelling", "Digital twins",
        ],
    }
    return json.dumps(doc, ensure_ascii=False, separators=(",", ":"))


# ── build ───────────────────────────────────────────────────────────

def meta_from(raw: str, key: str, default: str = "") -> str:
    m = re.search(rf"<!--{key}:\s*(.*?)-->", raw)
    return m.group(1).strip() if m else default


DATE_RE = re.compile(r"Last updated (\d{1,2} [A-Z][a-z]+ \d{4})")


def previous_dates(slug_paths: dict[str, Path]) -> dict[str, tuple[str, str]]:
    """Read each page as it is in docs/ before the rebuild: {name: (html, date)}.

    Used to keep a page's "Last updated" date when nothing else on it changed,
    so a rebuild of unchanged content gives byte-identical output."""
    prev = {}
    for name, path in slug_paths.items():
        if path.exists():
            html = path.read_text(encoding="utf-8")
            m = DATE_RE.search(html)
            if m:
                prev[name] = (html, m.group(1))
    return prev


def build() -> int:
    site = load("site")
    metrics = load("metrics")
    pubs = load("publications")
    upd = load("updates")
    creds = load("credentials")

    layout = (SRC / "layout.html").read_text(encoding="utf-8")
    build_date = pretty_date(date.today().isoformat())

    dests = {name: (OUT / slug / "index.html" if slug else OUT / "index.html")
             for name, slug in PAGES.items()}
    prev = previous_dates(dests)
    page_dates: dict[str, str] = {}

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    # assets
    (OUT / "assets").mkdir()
    shutil.copy2(SRC / "styles" / "site.css", OUT / "assets" / "site.css")
    shutil.copytree(ASSETS / "img", OUT / "assets" / "img")
    for extra in ("favicon.svg",):
        p = ASSETS / extra
        if p.exists():
            shutil.copy2(p, OUT / "assets" / extra)

    tokens_common = {
        "{{LEDE}}": site["lede"],
        "{{LEDE_SUB}}": site["lede_sub"],
        "{{LOCATION}}": site["location"],
        "{{OUTPUT_COUNT}}": site["output_count"],
        "{{EMAIL}}": site["email"],
        "{{SCHOOL}}": site["school"],
        "{{FACULTY}}": site["faculty"],
        "{{ADDRESS}}": site["address"],
        "{{ORCID_URL}}": site["orcid_url"],
        "{{SCHOLAR_URL}}": site["scholar_url"],
        "{{DMU_URL}}": site["dmu_url"],
        "{{METRICS}}": render_metrics(metrics),
        "{{PUBLICATIONS}}": render_publications(pubs),
        "{{CREDENTIALS}}": render_credentials(creds),
        "{{JSONLD}}": render_jsonld(site, metrics),
    }

    written = []
    for name, slug in PAGES.items():
        raw = (SRC / "pages" / f"{name}.html").read_text(encoding="utf-8")
        content = re.sub(r"<!--(TITLE|DESC|CANON):.*?-->\n?", "", raw)

        # updates: 6 on the home page, all on about
        content = content.replace(
            "{{UPDATES}}", render_updates(upd, 6 if name == "index" else None)
        )

        page = layout.replace("{{CONTENT}}", content)
        page = page.replace("{{PAGE_TITLE}}", meta_from(raw, "TITLE", site["name"]))
        page = page.replace("{{PAGE_DESC}}", meta_from(raw, "DESC"))
        page = page.replace("{{CANONICAL}}", meta_from(raw, "CANON", "/"))
        for k, v in tokens_common.items():
            page = page.replace(k, v)

        # nav current-page marker
        for p in PAGES:
            marker = f"{{{{A_{p.upper()}}}}}"
            page = page.replace(marker, ' aria-current="page"' if p == name else "")

        leftover = set(re.findall(r"\{\{[A-Z_]+\}\}", page)) - {"{{BUILD_DATE}}"}
        if leftover:
            print(f"  ! unresolved tokens in {name}: {sorted(set(leftover))}", file=sys.stderr)
            return 1

        # Keep the old date if the page is otherwise unchanged.
        old = prev.get(name)
        stamp = build_date
        if old and page.replace("{{BUILD_DATE}}", old[1]) == old[0]:
            stamp = old[1]
        page = page.replace("{{BUILD_DATE}}", stamp)
        page_dates[name] = datetime.strptime(stamp, "%d %B %Y").date().isoformat()

        dest = dests[name]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page, encoding="utf-8")
        written.append(str(dest.relative_to(OUT)))

    # CNAME: in branch-publishing mode this file IS what sets the custom domain,
    # so it must not appear until the DNS records exist. Writing it too early
    # points Pages at a domain that does not resolve yet, which blocks the TLS
    # certificate and takes the site off its .github.io address as well.
    # Set site.json "custom_domain_live": true once DNS resolves.
    if site.get("custom_domain_live"):
        (OUT / "CNAME").write_text(site["domain"] + "\n", encoding="utf-8")

    (OUT / ".nojekyll").write_text("", encoding="utf-8")

    (OUT / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: https://{site['domain']}/sitemap.xml\n",
        encoding="utf-8",
    )

    urls = "".join(
        f"<url><loc>https://{site['domain']}/{slug + '/' if slug else ''}</loc>"
        f"<lastmod>{page_dates[name]}</lastmod></url>"
        for name, slug in PAGES.items()
    )
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n',
        encoding="utf-8",
    )

    print(f"Built {len(written)} pages into {OUT.relative_to(ROOT)}/")
    for w in written:
        print(f"  {w}")
    print(f"  metrics: {metrics['citations']} citations, h={metrics['h_index']} "
          f"({metrics['source']}, {metrics['last_updated']})")
    return 0


if __name__ == "__main__":
    rc = build()
    if rc == 0 and "--serve" in sys.argv:
        import http.server, socketserver, functools
        os.chdir(OUT)
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(OUT))
        with socketserver.TCPServer(("", 8000), handler) as httpd:
            print("Serving http://localhost:8000 — Ctrl-C to stop")
            httpd.serve_forever()
    sys.exit(rc)
