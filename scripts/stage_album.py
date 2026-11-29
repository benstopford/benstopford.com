#!/usr/bin/env python3
"""Publish a review copy of the album pages to R2, before they go live.

    python3 scripts/stage_album.py

Builds the site (drafts included, not indexed by search engines) with
baseURL https://photos.benstopford.com/staging/ and plain .html page URLs
(R2 does not serve index.html for bare folder URLs), then uploads the album pages and
the CSS/JS/images they use to the R2 bucket under staging/. Review at
https://photos.benstopford.com/staging/albums/index.html

Delete the staging/ folder in the bucket when you're done; it is not linked
from anywhere.
"""

import mimetypes
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import album  # noqa: E402  (reuses the .r2.env loading and R2 client)

PREFIX = "staging/"


def main():
    album.load_env_file(album.REPO / ".r2.env")
    public = os.environ.get("R2_PUBLIC_URL", "https://photos.benstopford.com").rstrip("/")
    base = f"{public}/{PREFIX}"
    out = Path(tempfile.mkdtemp(prefix="album-staging-"))
    env = dict(os.environ, HUGO_UGLYURLS="true")
    subprocess.run(["hugo", "--minify", "-D", "--environment", "staging",
                    "--baseURL", base, "-d", str(out)], cwd=album.REPO, env=env, check=True)

    # CSS, JS and images go up before the pages that use them, so nobody
    # opening a page mid-upload gets a 404 that Cloudflare then caches.
    # Tag CSS/JS links with this run's time, so neither Cloudflare nor a
    # browser can serve a copy (or a 404) cached from an earlier staging run.
    stamp = str(int(time.time()))
    for page in out.rglob("*.html"):
        html = page.read_text(encoding="utf-8")
        html = re.sub(r'((?:href|src)="?[^" >]+\.(?:css|js))(?=["\s>])', rf"\1?v={stamp}", html)
        page.write_text(html, encoding="utf-8")

    files = []
    for d in ("assets", "js"):
        files += [p for p in (out / d).rglob("*") if p.is_file()]
    files += [p for p in out.glob("favicon*") if p.is_file()]
    files += [p for p in (out / "albums").rglob("*") if p.is_file() and p.suffix != ".html"]
    files += [p for p in (out / "albums").rglob("*.html")]

    s3, bucket = album.r2_client()
    for p in files:
        key = PREFIX + p.relative_to(out).as_posix()
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        if p.suffix in (".html", ".xml"):
            ctype += "; charset=utf-8"
        s3.upload_file(str(p), bucket, key, ExtraArgs={"ContentType": ctype, "CacheControl": "no-cache"})
    # R2 doesn't serve index.html for a bare folder URL, so also store the
    # index under "staging/albums/" for people who type the short address.
    s3.upload_file(str(out / "albums" / "index.html"), bucket, PREFIX + "albums/",
                   ExtraArgs={"ContentType": "text/html; charset=utf-8", "CacheControl": "no-cache"})
    print(f"Uploaded {len(files)} files. Review at {base}albums/index.html")


if __name__ == "__main__":
    main()
