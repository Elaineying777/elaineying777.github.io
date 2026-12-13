# chunliying.com

Personal academic site for Dr Chunli Ying, Lecturer in Quantity Surveying,
De Montfort University.

A hand-written static site. No framework; nothing outside the Python standard
library. Content lives in `data/*.json`, pages are templates in `src/`, and
`scripts/build.py` renders the two into `docs/`, which GitHub Pages serves.

## Layout

```
data/           content — edit these, not the HTML
  site.json         name, titles, contact, the two opening sentences
  publications.json the publication list
  updates.json      the updates feed
  metrics.json      citation figures (updated by hand; see below)
src/
  layout.html       page shell, meta tags, nav, footer
  pages/*.html      one per page; the first three HTML comments set the
                    <title>, meta description and canonical URL
  styles/site.css   the design system, including dark mode and print
assets/img/     portrait, WebP and JPEG, several sizes
scripts/
  build.py           renders data + templates into docs/
  check_links.py     checks the links in docs/
docs/           the built site — committed, because Pages serves it
```

## Building

```bash
python3 scripts/build.py           # build into docs/
python3 scripts/build.py --serve   # build and serve on http://localhost:8000
```

Commit `docs/` along with your source change. Pages publishes from
`main` → `/docs`, so a push goes live on its own.

The build fails if a template still contains an unresolved `{{TOKEN}}`, so a
mistyped placeholder cannot reach the published site.

Each page's "Last updated" date (and its sitemap `lastmod`) changes only when
that page's content changes, so rebuilding unchanged sources gives identical
output.

## Checks

`.github/workflows/check-site.yml` runs on every push and pull request, and
weekly:

- rebuilds the site and fails if `docs/` differs from what was committed
  (i.e. a source change was pushed without rebuilding);
- fails on any broken internal link or `#anchor`;
- fetches external links in a separate job. A 404 fails that job; sites that
  block automated checks (403, 429) only show a warning.

Run the same checks locally:

```bash
python3 scripts/check_links.py              # internal links
python3 scripts/check_links.py --external   # also external links
```

## Adding an update

Put a new object at the top of `items` in `data/updates.json`:

```json
{ "date": "YYYY-MM-DD", "kind": "Talk", "text": "One sentence on what happened." }
```

`kind` is one of `Paper`, `Funding`, `Standards`, `Talk`, `Teaching`, `Role`.
Then run the build and commit both files.

Write only what has already happened, and say what stage it is at. A submission
is a fact once it has been submitted, so "submitted to X" is fine; an outcome is
not a fact until it is decided, so never write that something was awarded,
accepted or published before it was. Never state a grant total.

## Citation figures

`data/metrics.json` holds the three figures printed at the top of the
Publications page. They are **updated by hand** and are not fetched
automatically.

The figures come from **Google Scholar**. The page always prints the source and
the date next to them, so a reader can see how current they are.

To update them, open the Google Scholar profile, read the **All** column of the
"Cited by" panel, and edit `data/metrics.json`:

```json
{ "citations": 392, "h_index": 9, "i10_index": 9,
  "source": "Google Scholar", "last_updated": "2026-11-29" }
```

Set `last_updated` to the date the figures were read, run the build, and commit
both files.

These figures are not refreshed automatically. Nothing in this repository
updates them.

Never leave a zero or a blank here: the panel prints whatever is in the file.

## Custom domain

`data/site.json` has `custom_domain_live`. While it is `false` the build writes
no `CNAME` file, which keeps the site on its `github.io` address.

Set it to `true` only once the DNS records for the domain resolve. In
branch-publishing mode the `CNAME` file is what sets the custom domain, so
writing it before DNS exists takes the site off its working address and blocks
the TLS certificate.
