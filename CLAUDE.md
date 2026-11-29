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

## Photo albums
- Shared photo albums live in `content/albums/<slug>/` (page bundle). `images/` holds web-size copies (2560px, no EXIF/GPS) that Hugo turns into thumbnails; full-size originals and a zip of the album are in a Cloudflare R2 bucket under `<slug>/`.
- Review before merging: `python3 scripts/stage_album.py` uploads a noindex copy of the album pages to R2 under `staging/` (https://photos.benstopford.com/staging/albums/index.html).
- Make one with `python3 scripts/album.py <folder> --title "..."` (needs `pip install Pillow boto3`, plus `pillow-heif` for HEIC). Flags: `--cover DSC_1234`, `--draft`, `--unlisted`, `--no-upload`, `--force`, `--size`. R2 credentials go in `.r2.env` (gitignored): `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`.
- Templates: `layouts/albums/single.html` and `list.html`, lightbox in `assets/js/album-lightbox.js`, styles in `assets/css/extended/albums.css`.
- `/albums/` (`layouts/albums/list.html`) is the album index, reached from the homepage only by the Photography link in `data/homepage.yaml` (no menu item, Ben's choice): a cover tile per album, newest first. `albumCover` in front matter (or `--cover`) picks the cover; it accepts the camera name, e.g. `DSC_4458` (not `cover`, which PaperMod uses).
- Albums are listed on `/albums/` by default (Ben's choice, Nov 2026). `--unlisted` makes one link-only: `noindex`, not in the sitemap or on `/albums/`. No album appears on the homepage or in the feeds.
- R2 bucket `benstopford-photos`, public at https://photos.benstopford.com (`params.albums.originalsBaseURL` in `hugo.toml`). Downloads are plain links; the script sets `Content-Disposition: attachment`, so no CORS policy is needed. The album URL path is `permalinks.albums`.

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
