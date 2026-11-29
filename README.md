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
  metrics.json      citation figures (written by the weekly job)
src/
  layout.html       page shell, meta tags, nav, footer
  pages/*.html      one per page; the first three HTML comments set the
                    <title>, meta description and canonical URL
  styles/site.css   the design system, including dark mode and print
assets/img/     portrait, WebP and JPEG, several sizes
scripts/
  build.py           renders data + templates into docs/
  refresh_metrics.py fetches citation figures from OpenAlex
docs/           the built site — committed, because Pages serves it
```

## Building

```bash
python3 scripts/build.py           # build into docs/
python3 scripts/build.py --serve   # build and serve on http://localhost:8000
```

Commit `docs/` along with your source change. Pages publishes from
`main` → `/docs`, so a push goes live on its own; no Actions run is needed for
a content change.

The build fails if a template still contains an unresolved `{{TOKEN}}`, so a
mistyped placeholder cannot reach the published site.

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

`data/metrics.json` is refreshed by `.github/workflows/weekly-metrics.yml`,
scheduled for Mondays.

**This schedule is not running at the time of writing.** The site is
unaffected, because publishing does not depend on Actions, but the figures will
not advance until the schedule runs again or they are refreshed by hand (see
below). While that is the case, do not describe the figures on the site as
automatically updated.

The figures come from **OpenAlex**, not Google Scholar. Scholar has no API, its
robots.txt disallows the paging parameter a full fetch needs, and requests from
CI runners are blocked. OpenAlex is free and keyless, and for this author
reports the same h-index and i10-index, with citations roughly seven per cent
lower because Scholar merges versions of a work and indexes sources OpenAlex
does not. The site therefore always prints the source and the date beside the
numbers.

The OpenAlex author ID is pinned in `refresh_metrics.py` rather than resolved
from the ORCID at run time: OpenAlex merges author records algorithmically, and
a bad merge upstream would otherwise swap in someone else's figures silently.

`refresh_metrics.py` refuses to write when the fetch fails, when a figure is
zero or missing, or when citations fall more than ten per cent below the stored
value. In those cases it exits non-zero, the run fails, GitHub emails the
repository owner, and the site keeps showing the last good figures. It never
shows a zero or a blank.

If the weekly job cannot run, the site is unaffected; the figures simply stop
advancing. To refresh by hand:

```bash
python3 scripts/refresh_metrics.py && python3 scripts/build.py
```

## Scheduled runs stop after 60 days of silence

GitHub disables scheduled workflows in a public repository after 60 days with
no repository activity. Any content commit resets that. If the site goes
untouched for two months, check **Actions → Weekly metrics refresh** and
re-enable it.

## Custom domain

`data/site.json` has `custom_domain_live`. While it is `false` the build writes
no `CNAME` file, which keeps the site on its `github.io` address.

Set it to `true` only once the DNS records for the domain resolve. In
branch-publishing mode the `CNAME` file is what sets the custom domain, so
writing it before DNS exists takes the site off its working address and blocks
the TLS certificate.
