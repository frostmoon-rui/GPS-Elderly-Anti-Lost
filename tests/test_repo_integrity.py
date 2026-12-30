"""Offline repository integrity, .aia ZIP verification, README links, generic privacy, and LF checks."""

from __future__ import annotations

import re
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AIA_PATH = ROOT / "source" / "gps-location-assistant.aia"

GENERIC_PRIVACY_RULES = (
    (re.compile(r"AIza[0-9A-Za-z_-]{20,}"), "Google API key"),
    (re.compile(r"ghp_[0-9A-Za-z]{20,}|github_pat_[0-9A-Za-z_]{20,}"), "GitHub token"),
    (re.compile(r"sk-[0-9A-Za-z_-]{20,}"), "API secret token"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS access key"),
    (re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----"), "private key block"),
    (re.compile(r"\b(?:10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])|192\.168)\.\d{1,3}\.\d{1,3}\b"), "RFC 1918 private IP"),
    (re.compile(r"[A-Za-z]:\\Users\\[^\s\"'<>]+"), "Windows user profile path"),
    (re.compile(r"/home/[A-Za-z0-9._-]+/"), "Unix user home path"),
)

MARKDOWN_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
TEXT_SUFFIXES = {".md", ".py", ".yml", ".yaml", ".properties", ".scm", ".bky", ".txt"}


class RepoIntegrityTests(unittest.TestCase):
    def test_aia_zip_archive_integrity_and_assets(self):
        self.assertTrue(AIA_PATH.is_file())
        self.assertTrue(zipfile.is_zipfile(AIA_PATH))
        expected = {
            "youngandroidproject/project.properties",
            "src/appinventor/ai_public_project/gpsa/Screen1.scm",
            "src/appinventor/ai_public_project/gpsa/Screen1.bky",
            "assets/compass.png",
        }
        with zipfile.ZipFile(AIA_PATH, "r") as zf:
            self.assertIsNone(zf.testzip())
            names = zf.namelist()
            self.assertEqual(set(names), expected)
            for info in zf.infolist():
                self.assertGreater(info.file_size, 0, f"Empty entry in .aia: {info.filename}")
                self.assertFalse(info.filename.startswith("/") or ".." in Path(info.filename).parts)
            png_bytes = zf.read("assets/compass.png")
            self.assertTrue(png_bytes.startswith(b"\x89PNG\r\n\x1a\n"), "compass.png lacks valid PNG signature")
            for text_member in (
                "youngandroidproject/project.properties",
                "src/appinventor/ai_public_project/gpsa/Screen1.scm",
                "src/appinventor/ai_public_project/gpsa/Screen1.bky",
            ):
                decoded = zf.read(text_member).decode("utf-8")
                self.assertTrue(decoded.strip(), f"Blank text member in .aia: {text_member}")

    def test_markdown_relative_links_exist(self):
        for md_path in sorted(ROOT.rglob("*.md")):
            if ".git" in md_path.parts:
                continue
            text = md_path.read_text(encoding="utf-8")
            for raw_target in MARKDOWN_LINK_RE.findall(text):
                target = raw_target.strip().strip("<>").split("#", 1)[0].split("?", 1)[0]
                if not target or target.startswith(("http://", "https://", "mailto:")):
                    continue
                resolved = (md_path.parent / target).resolve()
                self.assertTrue(
                    resolved.exists(),
                    f"Broken relative link in {md_path.relative_to(ROOT).as_posix()}: {raw_target}",
                )

    def test_generic_privacy_and_secret_hygiene(self):
        violations = []
        for path in sorted(ROOT.rglob("*")):
            if not path.is_file() or ".git" in path.parts or "__pycache__" in path.parts:
                continue
            if path.name == Path(__file__).name:
                continue
            if path.suffix.lower() not in TEXT_SUFFIXES and path.name not in {".gitignore"}:
                continue
            content = path.read_text(encoding="utf-8-sig", errors="ignore")
            rel = path.relative_to(ROOT).as_posix()
            for pattern, label in GENERIC_PRIVACY_RULES:
                if pattern.search(content):
                    violations.append(f"{rel}: {label}")
        self.assertEqual(violations, [])

    def test_new_qa_and_ci_files_use_pure_lf(self):
        for rel in ("tests/test_repo_integrity.py", ".github/workflows/ci.yml"):
            target = ROOT / rel
            self.assertTrue(target.is_file(), f"Missing expected file: {rel}")
            self.assertNotIn(b"\r", target.read_bytes(), f"{rel} must use pure LF line endings")


if __name__ == "__main__":
    unittest.main()
