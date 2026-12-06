#!/usr/bin/env python3
"""Render REPORT.md to REPORT.pdf (figures embedded) with python-markdown + headless Chrome/Chromium."""
import shutil, subprocess, sys, tempfile
from pathlib import Path
import markdown

ROOT = Path(__file__).resolve().parents[2]
CSS = """
@page { size: Letter; margin: 0.7in; }
body { font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 10.2pt; line-height: 1.42; color: #111; }
h1 { font-size: 18pt; margin-bottom: 4pt; } h2 { font-size: 13.5pt; margin-top: 16pt; border-bottom: 1px solid #bbb; padding-bottom: 2pt; }
table { border-collapse: collapse; margin: 8pt 0; font-size: 8.8pt; width: 100%; page-break-inside: avoid; }
th, td { border: 1px solid #999; padding: 3pt 5pt; text-align: left; vertical-align: top; } th { background: #eee; }
img { max-width: 100%; display: block; margin: 8pt auto; page-break-inside: avoid; }
code { font-family: 'DejaVu Sans Mono', monospace; font-size: 8.8pt; background: #f3f3f3; padding: 0 2px; }
em { color: #333; }
"""
html_body = markdown.markdown((ROOT / "REPORT.md").read_text(), extensions=["tables", "sane_lists"])
html = f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{html_body}</body></html>"
tmp = Path(tempfile.mkdtemp()) / "report.html"
# images use paths relative to the repo root, so write the HTML next to REPORT.md temporarily
tmp = ROOT / ".report_tmp.html"
tmp.write_text(html)
chrome = next((c for c in ("google-chrome", "chromium", "chromium-browser", "chrome") if shutil.which(c)), None)
if not chrome:
    sys.exit("no Chrome/Chromium found")
out = ROOT / "REPORT.pdf"
subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
                f"--print-to-pdf={out}", tmp.as_uri()], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
tmp.unlink()
print("wrote", out)
