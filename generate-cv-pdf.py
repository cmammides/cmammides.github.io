"""Export the rendered website CV with a dedicated, print-friendly layout."""

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "_site"
OUTPUT = SITE / "Christos_Mammides_CV.pdf"


def rendered_main(filename):
    """Return the main content from a page rendered by Quarto."""
    rendered = (SITE / filename).read_text(encoding="utf-8")
    match = re.search(
        r'<main\b[^>]*\bid=["\']quarto-document-content["\'][^>]*>(.*?)</main>',
        rendered,
        re.DOTALL | re.IGNORECASE,
    )
    if match is None:
        raise RuntimeError(f"Could not find the main content in {filename}")
    return match.group(1)


def publication_sections():
    """Keep the year sections and entries, excluding the web filters and summary."""
    rendered = rendered_main("publications.html")
    entry_pattern = r'<div\b[^>]*\bclass="pub"[^>]*>'
    sections = re.findall(
        r'<section\b[^>]*\bclass="level2"[^>]*>.*?</section>',
        rendered,
        re.DOTALL,
    )
    sections = [section for section in sections if re.search(entry_pattern, section)]
    content = "\n".join(sections)
    included = len(re.findall(entry_pattern, content))
    total = len(re.findall(entry_pattern, rendered))
    if included == 0 or included != total:
        raise RuntimeError(f"Could not export all publication entries ({included}/{total})")

    # Year headings are subheadings of the Publications section in the PDF.
    content = re.sub(r'(</?)h2(?=[\s>])', r'\1h3', content)
    return content, included


def main():
    # Export both pages from their rendered HTML to avoid maintaining duplicate content.
    cv_content = rendered_main("cv.html")
    publications, publication_count = publication_sections()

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
  <main>
    {cv_content}
    <section class="pdf-publications" aria-labelledby="pdf-publications-heading">
      <h2 id="pdf-publications-heading">Publications</h2>
      {publications}
    </section>
  </main>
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

    print(f"Generated {OUTPUT.name} with {publication_count} publications ({OUTPUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
