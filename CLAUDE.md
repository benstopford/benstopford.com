# benstopford.com

Ben Stopford's personal site and blog. It was migrated from WordPress to Hugo in February 2026.

## Stack
- Hugo 0.157 (extended), PaperMod theme as a git submodule in `themes/PaperMod`.
- Hosted on GitHub Pages, built and deployed by `.github/workflows/hugo.yml` on every push to `main`. The Hugo version is pinned there.
- Custom domain via `static/CNAME` (benstopford.com). DNS runs through Cloudflare (see `DEPLOYMENT.md`).

## Layout
- `content/posts/<year>/<date>-<slug>/index.md`: one page bundle per post, images in `images/`. Exported with wordpress-export-to-markdown, so some posts still contain raw HTML (`markup.goldmark.renderer.unsafe = true`).
- Old WordPress *pages* also live in `content/posts/` but set `url: "/<slug>/"` so they keep their root URLs (e.g. `/aboutme/`).
- Post permalinks are `/:year/:month/:day/:slug/`, matching WordPress.
- Homepage: `layouts/index.html`, `layouts/partials/index-block.html`, and `data/homepage.yaml` (About links and the Talks list). The "top4" category drives the four cards at the top.
- Custom header: `layouts/partials/header.html`.
- `static/uploads/`: PDFs, slides and downloads. `static/old/`: the pre-WordPress site, kept as-is.

## Old URL compatibility
GitHub Pages can't do server-side redirects, so:
- `/category/<name>/` and `/tag/<name>/` are static meta-refresh pages under `static/category/` and `static/tag/`, pointing at `/categories/<name>/` and `/tags/<name>/` (or `/posts/` for categories that no longer exist).
- `/feed/` is a second copy of the RSS feed (output format `FeedCompat` in `hugo.toml`, template `layouts/index.feedcompat.html`). Feed readers don't follow meta-refresh, so it is a real feed, not a redirect.
- Moved pages use front matter `aliases:`.
- Old `/wp-content/uploads/...` URLs are deliberately not restored (Ben's decision, Nov 2026). Every upload a post used was copied into its bundle, so they only matter for links from other sites.

## Commands
- `hugo server` to preview, `hugo --minify` to build (output in `public/`, gitignored).
- Clone with `--recurse-submodules` or run `git submodule update --init`.

## Rules from Ben
- Don't push, change DNS, or touch the old WordPress hosting without asking first.
- The old WordPress hosting was cancelled long before the migration was verified, so there is no backup of it.
- Ask when there is a real decision to make. Summarise what was done after each stage.
- WordPress comments were not migrated, and Ben does not want comments on the site (decided Nov 2026). Do not add Giscus or any other comment system.
