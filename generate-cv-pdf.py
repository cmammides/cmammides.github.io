"""Export the rendered website CV with a dedicated, print-friendly layout."""

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "_site"
OUTPUT = SITE / "Christos_Mammides_CV.pdf"


def main():
    # Use Quarto's rendered CV so that there is only one source of content.
    rendered = (SITE / "cv.html").read_text(encoding="utf-8")
    match = re.search(
        r'<main\b[^>]*\bid=["\']quarto-document-content["\'][^>]*>.*?</main>',
        rendered,
        re.DOTALL | re.IGNORECASE,
    )
    if match is None:
        raise RuntimeError("Could not find the CV content in the rendered cv.html")

    print_css = (ROOT / "cv-print.css").read_text(encoding="utf-8")
    printable = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Christos Mammides | Curriculum vitae</title>
  <base href="https://cmammides.github.io/">
  <style>
{print_css}
  </style>
</head>
<body>
  <header class="pdf-heading">
    <h1>Christos Mammides</h1>
    <p class="pdf-subtitle">Curriculum vitae</p>
    <p class="pdf-website"><a href="https://cmammides.github.io/">cmammides.github.io</a></p>
  </header>
  {match.group()}
</body>
</html>
"""

    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    if chrome is None:
        raise RuntimeError("Chrome or Chromium is required to generate the CV PDF")

    # Keep the print document and Chrome profile outside the deployed website.
    with tempfile.TemporaryDirectory(prefix="cv-pdf-") as temp:
        temp_dir = Path(temp)
        html_file = temp_dir / "cv.html"
        pdf_file = temp_dir / "cv.pdf"
        html_file.write_text(printable, encoding="utf-8")
        subprocess.run(
            [
                chrome,
                "--headless",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--user-data-dir={temp_dir / 'chrome-profile'}",
                f"--print-to-pdf={pdf_file}",
                html_file.as_uri(),
            ],
            check=True,
            timeout=90,
        )
        if not pdf_file.is_file() or not pdf_file.read_bytes().startswith(b"%PDF-"):
            raise RuntimeError("Chrome did not produce a valid PDF")
        shutil.copyfile(pdf_file, OUTPUT)

    print(f"Generated {OUTPUT.name} ({OUTPUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
