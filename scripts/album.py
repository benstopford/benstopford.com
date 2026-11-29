#!/usr/bin/env python3
"""Turn a folder of photos into a photo album on benstopford.com.

    python3 scripts/album.py ~/Pictures/Cornwall-2026 --title "Cornwall, summer 2026"

What it does:
  1. Reads every photo in the folder (JPEG, PNG, WebP, TIFF; HEIC too if
     pillow-heif is installed), in the order they were taken.
  2. Writes a web-size copy of each (default 2560px on the long edge, location
     and camera data removed) into content/albums/<slug>/images/. Hugo makes the
     thumbnails and smaller screen sizes from these when the site builds.
  3. Zips the untouched originals into .album-build/<slug>/<slug>.zip.
  4. Uploads the originals and the zip to the Cloudflare R2 bucket under
     <slug>/, marked as downloads (skip with --no-upload).
  5. Writes content/albums/<slug>/index.md, the album page.

Re-running on the same folder is safe: files already in R2 with the same size
are not uploaded again. Use --force to replace an existing album page.

R2 credentials come from environment variables or a .r2.env file in the repo
root (gitignored):
    R2_ACCOUNT_ID=...
    R2_ACCESS_KEY_ID=...
    R2_SECRET_ACCESS_KEY=...
    R2_BUCKET=...
    R2_ENDPOINT=...   (optional; defaults to https://<account>.r2.cloudflarestorage.com)

Needs: pip install Pillow boto3   (and pillow-heif for iPhone HEIC photos)
"""

import argparse
import datetime as dt
import json
import mimetypes
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

try:
    from PIL import Image, ImageOps
except ImportError:
    sys.exit("Pillow is not installed: pip install Pillow")

try:
    import pillow_heif  # type: ignore

    pillow_heif.register_heif_opener()
    HEIC = True
except ImportError:
    HEIC = False

REPO = Path(__file__).resolve().parent.parent
PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}
HEIC_EXT = {".heic", ".heif"}
EXIF_DATETIME_ORIGINAL = 36867
EXIF_DATETIME = 306
EXIF_IFD = 0x8769


def slugify(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "album"


def safe_name(name):
    stem, ext = os.path.splitext(name)
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-") or "photo"
    return stem.lower() + ext.lower()


def taken_at(im, path):
    """When the photo was taken, from EXIF, falling back to the file time."""
    try:
        exif = im.getexif()
        raw = exif.get_ifd(EXIF_IFD).get(EXIF_DATETIME_ORIGINAL) or exif.get(EXIF_DATETIME)
        if raw:
            return dt.datetime.strptime(str(raw).strip()[:19], "%Y:%m:%d %H:%M:%S")
    except Exception:
        pass
    return dt.datetime.fromtimestamp(path.stat().st_mtime)


def load_env_file(path):
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def find_photos(folder):
    photos, skipped = [], []
    for p in sorted(folder.iterdir()):
        if p.name.startswith(".") or not p.is_file():
            continue
        ext = p.suffix.lower()
        if ext in PHOTO_EXT or (ext in HEIC_EXT and HEIC):
            photos.append(p)
        elif ext in HEIC_EXT:
            skipped.append(f"{p.name} (HEIC: pip install pillow-heif to include these)")
        else:
            skipped.append(p.name)
    return photos, skipped


def make_web_copy(src, dest, size, quality):
    with Image.open(src) as im:
        when = taken_at(im, src)
        icc = im.info.get("icc_profile")
        im = ImageOps.exif_transpose(im)
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        im.thumbnail((size, size), Image.LANCZOS)
        # No EXIF is written, so GPS location and camera details are not published.
        im.save(dest, "JPEG", quality=quality, optimize=True, progressive=True,
                **({"icc_profile": icc} if icc else {}))
        return when, im.size


def yaml_str(s):
    # JSON strings are valid YAML scalars and handle quotes and unicode safely.
    return json.dumps(s, ensure_ascii=False)


def write_page(path, title, date, description, slug, zip_info, photos, listed, draft, cover=None):
    lines = [
        "---",
        f"title: {yaml_str(title)}",
        f"date: {date.isoformat()}",
    ]
    if draft:
        lines.append("draft: true  # only shown by `hugo server -D`; delete this line to publish")
    if description:
        lines.append(f"description: {yaml_str(description)}")
    lines += [
        f"albumKey: {yaml_str(slug)}",
        (f"albumCover: {yaml_str(cover)}" if cover else
         "# albumCover: photo to use on the albums index, e.g. \"DSC_4458\" (default: the first)"),
        "zip:",
        f"  file: {yaml_str(zip_info['file'])}",
        f"  bytes: {zip_info['bytes']}",
    ]
    if listed:
        lines += ["build:", "  list: local"]
    else:
        lines += [
            "# Unlisted: reachable by its link only. Not on /albums/, the homepage,",
            "# feeds, the sitemap or search engines.",
            "build:",
            "  list: never",
            "robotsNoIndex: true",
            "sitemap:",
            "  disable: true",
        ]
    lines.append("photos:")
    for ph in photos:
        lines += [
            f"  - file: {yaml_str(ph['file'])}",
            f"    original: {yaml_str(ph['original'])}",
            f"    bytes: {ph['bytes']}",
            '    caption: ""',
        ]
    lines += ["---", ""]
    path.write_text("\n".join(lines))


def r2_client():
    missing = [k for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
               if not os.environ.get(k)]
    if missing:
        sys.exit("Missing R2 settings: " + ", ".join(missing) +
                 f"\nPut them in {REPO / '.r2.env'} or the environment, or use --no-upload.")
    try:
        import boto3
    except ImportError:
        sys.exit("boto3 is not installed: pip install boto3")
    s3 = boto3.client(
        "s3",
        endpoint_url=os.environ.get("R2_ENDPOINT")
        or f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
    )
    return s3, os.environ["R2_BUCKET"]


def upload(s3, bucket, path, key):
    size = path.stat().st_size
    try:
        head = s3.head_object(Bucket=bucket, Key=key)
        if head["ContentLength"] == size:
            print(f"  already there  {key}")
            return
    except s3.exceptions.ClientError:
        pass
    ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    s3.upload_file(str(path), bucket, key, ExtraArgs={
        "ContentType": ctype,
        # Makes the browser save the file instead of opening it.
        "ContentDisposition": f'attachment; filename="{path.name}"',
        "CacheControl": "public, max-age=31536000, immutable",
    })
    print(f"  uploaded       {key}  ({size / 1048576:.1f} MB)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path, help="folder of photos")
    ap.add_argument("--title", help="album title (default: the folder name)")
    ap.add_argument("--slug", help="URL name and R2 folder (default: from the title)")
    ap.add_argument("--date", help="album date, YYYY-MM-DD (default: when the first photo was taken)")
    ap.add_argument("--description", default="", help="one line shown under the title")
    ap.add_argument("--unlisted", action="store_true",
                    help="keep the album off the /albums/ index: link only, hidden from search engines")
    ap.add_argument("--cover", help="photo to use as the album cover, e.g. DSC_4458 (default: the first)")
    ap.add_argument("--draft", action="store_true", help="mark the page as a draft so it isn't published yet")
    ap.add_argument("--size", type=int, default=2560, help="long edge of the web copies in pixels (default 2560)")
    ap.add_argument("--quality", type=int, default=82, help="JPEG quality of the web copies (default 82)")
    ap.add_argument("--no-upload", action="store_true", help="make the page and zip but don't upload to R2")
    ap.add_argument("--force", action="store_true", help="replace an existing album page")
    args = ap.parse_args()

    folder = args.folder.expanduser().resolve()
    if not folder.is_dir():
        sys.exit(f"Not a folder: {folder}")
    title = args.title or folder.name
    slug = slugify(args.slug or title)
    page_dir = REPO / "content" / "albums" / slug
    if page_dir.exists():
        if not args.force:
            sys.exit(f"{page_dir.relative_to(REPO)} already exists. Use --force to replace it.")
        shutil.rmtree(page_dir)
    (page_dir / "images").mkdir(parents=True)

    sources, skipped = find_photos(folder)
    for s in skipped:
        print(f"  skipping {s}")
    if not sources:
        sys.exit("No photos found.")
    if args.cover and not any(os.path.splitext(p.name.lower())[0] == os.path.splitext(args.cover.lower())[0]
                              for p in sources):
        shutil.rmtree(page_dir)
        sys.exit(f"--cover {args.cover}: no photo with that name in {folder}")

    print(f"Making web copies of {len(sources)} photos ...")
    photos, used = [], set()
    for src in sources:
        name = safe_name(src.name)
        stem, ext = os.path.splitext(name)
        n = 2
        while name in used:
            name = f"{stem}-{n}{ext}"
            n += 1
        used.add(name)
        web = os.path.splitext(name)[0] + ".jpg"
        when, (w, h) = make_web_copy(src, page_dir / "images" / web, args.size, args.quality)
        photos.append({"src": src, "original": name, "file": web, "when": when,
                       "bytes": src.stat().st_size})
        print(f"  {src.name} -> images/{web} ({w}x{h})")
    photos.sort(key=lambda p: (p["when"], p["original"]))

    build = REPO / ".album-build" / slug
    build.mkdir(parents=True, exist_ok=True)
    zip_path = build / f"{slug}.zip"
    print(f"Zipping originals into {zip_path.relative_to(REPO)} ...")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_STORED, allowZip64=True) as z:
        for ph in photos:  # photos are already compressed, so store, don't deflate
            z.write(ph["src"], f"{slug}/{ph['original']}")
    zip_info = {"file": zip_path.name, "bytes": zip_path.stat().st_size}

    if args.no_upload:
        print("Skipping upload (--no-upload).")
    else:
        load_env_file(REPO / ".r2.env")
        s3, bucket = r2_client()
        print(f"Uploading to R2 bucket {bucket} ...")
        for ph in photos:
            upload(s3, bucket, ph["src"], f"{slug}/{ph['original']}")
        upload(s3, bucket, zip_path, f"{slug}/{zip_path.name}")

    cover = None
    if args.cover:
        want = os.path.splitext(args.cover.lower())[0]
        match = [p for p in photos if os.path.splitext(p["file"])[0] == want
                 or os.path.splitext(p["src"].name.lower())[0] == want]
        if not match:
            sys.exit(f"--cover {args.cover}: no photo with that name in {folder}")
        cover = match[0]["file"]

    date = (dt.datetime.strptime(args.date, "%Y-%m-%d") if args.date
            else min(p["when"] for p in photos)).replace(microsecond=0)
    write_page(page_dir / "index.md", title, date, args.description, slug, zip_info, photos, not args.unlisted, args.draft, cover)

    web_mb = sum(f.stat().st_size for f in (page_dir / "images").iterdir()) / 1048576
    print(f"\nDone: {page_dir.relative_to(REPO)}/index.md, {len(photos)} photos, "
          f"{web_mb:.1f} MB of web copies to commit, zip {zip_info['bytes'] / 1048576:.1f} MB.")
    print(f"Preview with `hugo server` and open /albums/{slug}/ (URL set by permalinks.albums in hugo.toml).")


if __name__ == "__main__":
    main()
