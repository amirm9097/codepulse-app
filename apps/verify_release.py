#!/usr/bin/env python3
"""Check the published release files against frontend/public/downloads/update.json.

Checks:
- version.txt matches the manifest version.
- Every platform package exists, has the manifest size and SHA-256.
- Download URLs point to the CODEPULSE site under /downloads/.
- Release downloads contain no inert padding files.
- No stale installer for another version is left in the downloads folder.

Run after apps/make-manifest.py:

    python apps/verify_release.py
"""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOWNLOAD_DIR = os.path.join(ROOT, "frontend", "public", "downloads")
MANIFEST_PATH = os.path.join(DOWNLOAD_DIR, "update.json")
VERSION_PATH = os.path.join(DOWNLOAD_DIR, "version.txt")
ALLOWED_HOST = "codepulse-app-ten.vercel.app"
REQUIRED_PLATFORMS = {"windows", "android", "linux"}
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def read_ar_members(data):
    """Yield (name, bytes) for members of a Unix ar archive (used by .deb)."""
    if not data.startswith(b"!<arch>\n"):
        raise ValueError("not an ar archive")
    pos = 8
    while pos + 60 <= len(data):
        header = data[pos:pos + 60]
        name = header[:16].decode("ascii", "replace").strip()
        size = int(header[48:58].decode("ascii").strip() or "0")
        pos += 60
        body = data[pos:pos + size]
        pos += size + (size % 2)
        if name.endswith("/"):
            name = name[:-1]
        if name.startswith("#1/"):
            name_len = int(name[3:])
            name = body[:name_len].decode("utf-8", "replace").rstrip("\0")
            body = body[name_len:]
        yield name, body


def deb_entries(path):
    """List file paths inside a .deb package."""
    with open(path, "rb") as handle:
        data = handle.read()
    entries = []
    for name, body in read_ar_members(data):
        if not (name.startswith("data.tar") or name == "control.tar"):
            continue
        if name.endswith(".zst"):
            zstd = shutil.which("zstd")
            if not zstd:
                raise RuntimeError(f"zstd is needed to read {name}")
            body = subprocess.run([zstd, "-dc"], input=body, capture_output=True, check=True).stdout
        mode = "r:*"
        if name.endswith(".xz"):
            mode = "r:xz"
        elif name.endswith(".gz"):
            mode = "r:gz"
        elif name.endswith(".bz2"):
            mode = "r:bz2"
        with tarfile.open(fileobj=io.BytesIO(body), mode=mode) as tar:
            for member in tar.getmembers():
                entries.append(member.name)
    return entries


def check_padding(platform, path):
    errors = []
    if platform == "android":
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                if "padding" in name.lower():
                    errors.append(f"APK contains padding entry: {name}")
        with open(path, "rb") as handle:
            raw = handle.read()
        if b"padding.bin" in raw:
            errors.append("APK bytes contain padding.bin")
    elif platform == "linux":
        for name in deb_entries(path):
            if "padding" in name.lower():
                errors.append(f"DEB contains padding entry: {name}")
        with open(path, "rb") as handle:
            raw = handle.read()
        for marker in (b"padding.bin", b"padding.dat"):
            if marker in raw:
                errors.append(f"DEB bytes contain {marker.decode()}")
    elif platform == "windows":
        with open(path, "rb") as handle:
            raw = handle.read()
        for marker in (b"padding.dat", b"padding.bin"):
            if marker in raw:
                errors.append(f"EXE bytes contain {marker.decode()}")
    return errors


def main():
    errors = []
    with open(MANIFEST_PATH, encoding="utf-8") as handle:
        manifest = json.load(handle)

    version = manifest.get("version")
    latest = manifest.get("latest_version")
    min_supported = manifest.get("min_supported_version")
    if not isinstance(version, str) or not VERSION_RE.match(version):
        errors.append(f"invalid manifest version: {version!r}")
    if latest != version:
        errors.append(f"latest_version {latest!r} != version {version!r}")
    if not isinstance(min_supported, str) or not VERSION_RE.match(min_supported):
        errors.append(f"invalid min_supported_version: {min_supported!r}")
    elif VERSION_RE.match(str(version)):
        if tuple(map(int, min_supported.split("."))) > tuple(map(int, version.split("."))):
            errors.append("min_supported_version is higher than version")

    with open(VERSION_PATH, encoding="utf-8") as handle:
        version_txt = handle.read().strip()
    if version_txt != version:
        errors.append(f"version.txt {version_txt!r} != manifest version {version!r}")

    packages = manifest.get("packages")
    if not isinstance(packages, list) or not packages:
        print("FAIL: manifest has no packages", file=sys.stderr)
        return 1

    seen = {}
    for package in packages:
        platform = package.get("platform")
        file_name = package.get("file_name", "")
        path = os.path.join(DOWNLOAD_DIR, file_name)
        if platform in seen:
            errors.append(f"duplicate platform in manifest: {platform}")
        seen[platform] = package
        if not file_name or os.path.basename(file_name) != file_name:
            errors.append(f"invalid file_name for {platform}: {file_name!r}")
            continue
        if not package.get("architecture"):
            errors.append(f"missing architecture for {platform}")
        if not package.get("mime_type"):
            errors.append(f"missing mime_type for {platform}")
        expected_url = f"https://{ALLOWED_HOST}/downloads/{file_name}"
        if package.get("download_url") != expected_url:
            errors.append(f"{platform}: download_url {package.get('download_url')!r} != {expected_url!r}")
        sha = package.get("sha256", "")
        if not SHA_RE.match(sha):
            errors.append(f"{platform}: invalid sha256 format")
        if not os.path.isfile(path):
            errors.append(f"{platform}: missing file {file_name}")
            continue
        size = os.path.getsize(path)
        if size != package.get("size"):
            errors.append(f"{platform}: size {size} != manifest {package.get('size')}")
        with open(path, "rb") as handle:
            actual_sha = hashlib.sha256(handle.read()).hexdigest()
        if actual_sha != sha:
            errors.append(f"{platform}: sha256 {actual_sha} != manifest {sha}")
        errors.extend(f"{platform}: {message}" for message in check_padding(platform, path))

    missing = REQUIRED_PLATFORMS - set(seen)
    if missing:
        errors.append("manifest missing platforms: " + ", ".join(sorted(missing)))

    expected_names = {p.get("file_name") for p in packages}
    for name in sorted(os.listdir(DOWNLOAD_DIR)):
        if name in ("update.json", "version.txt") or name in expected_names:
            continue
        if name.startswith("CODEPULSE-"):
            errors.append(f"stale release file in downloads folder: {name}")

    if errors:
        for message in errors:
            print("FAIL:", message)
        return 1
    print(f"OK: release {version} verified")
    for platform in sorted(seen):
        package = seen[platform]
        print(f"  {platform} ({package.get('architecture')}): {package.get('file_name')} "
              f"{package.get('size')} bytes sha256={package.get('sha256')[:12]}...")
    print("  no padding entries; version.txt, sizes, SHA-256 and URLs match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
