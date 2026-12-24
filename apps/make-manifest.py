#!/usr/bin/env python3
"""Write frontend/public/downloads/update.json and version.txt.

Run this after the three platform build scripts finish. It records the real
file size and SHA-256 of each installer, so the apps can verify every download.
"""
import argparse
import datetime
import hashlib
import json
import os
import sys

SITE = "https://codepulse-app-ten.vercel.app"

PACKAGES = [
    ("windows", "x64", "CODEPULSE-Setup-{version}.exe", "application/vnd.microsoft.portable-executable"),
    ("android", "universal", "CODEPULSE-android.apk", "application/vnd.android.package-archive"),
    ("linux", "x64", "CODEPULSE-linux-x64.deb", "application/vnd.debian.binary-package"),
]


def digest(path):
    sha = hashlib.sha256()
    size = 0
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            size += len(chunk)
            sha.update(chunk)
    return size, sha.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--min-supported", default="1.0.0")
    parser.add_argument("--notes", default="")
    parser.add_argument("--date", default=datetime.date.today().isoformat())
    parser.add_argument("--mandatory", action="store_true")
    parser.add_argument("--site", default=SITE)
    parser.add_argument("--allow-missing", action="store_true")
    args = parser.parse_args()

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.join(root, "frontend", "public", "downloads")
    site = args.site.rstrip("/")
    packages = []
    missing = []
    for platform, arch, pattern, mime in PACKAGES:
        name = pattern.format(version=args.version)
        path = os.path.join(out_dir, name)
        if not os.path.isfile(path):
            missing.append(name)
            continue
        size, sha256 = digest(path)
        packages.append({
            "platform": platform,
            "architecture": arch,
            "file_name": name,
            "download_url": f"{site}/downloads/{name}",
            "size": size,
            "mime_type": mime,
            "sha256": sha256,
            "mandatory": args.mandatory,
        })
    if missing and not args.allow_missing:
        print("Missing installer files: " + ", ".join(missing), file=sys.stderr)
        return 1

    manifest = {
        "version": args.version,
        "latest_version": args.version,
        "min_supported_version": args.min_supported,
        "release_date": args.date,
        "release_notes": args.notes,
        "mandatory": args.mandatory,
        "platforms": ["windows", "android", "linux"],
        "packages": packages,
    }
    with open(os.path.join(out_dir, "update.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(manifest, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    with open(os.path.join(out_dir, "version.txt"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(args.version + "\n")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
