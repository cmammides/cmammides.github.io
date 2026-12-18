"""Build the downloadable academic CV from the rendered website pages."""

import re
import shutil
import subprocess
import tempfile
from html import escape, unescape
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


def level_two_sections(content):
    """Return Quarto's top-level sections in their existing order."""
    starts = list(re.finditer(
        r'<section\b(?=[^>]*\bid="([^"]+)")(?=[^>]*\bclass="level2")[^>]*>',
        content,
    ))
    return [
        (match.group(1), content[match.start():starts[i + 1].start() if i + 1 < len(starts) else len(content)])
        for i, match in enumerate(starts)
    ]


def inner_by_class(content, tag, class_name):
    match = re.search(
        rf'<{tag}\b[^>]*\bclass="{re.escape(class_name)}"[^>]*>(.*?)</{tag}>',
        content,
        re.DOTALL,
    )
    if match is None:
        raise RuntimeError(f"Could not find {tag}.{class_name}")
    return match.group(1)


def plain_text(markup):
    return " ".join(unescape(re.sub(r"<[^>]+>", "", markup)).split())


def terminal_period(markup):
    return "" if plain_text(markup).endswith((".", "?", "!")) else "."


def publication_sections(rendered):
    """Convert the site's entries to author-first academic citations by year."""
    entry_pattern = r'<div\b[^>]*\bclass="pub"[^>]*>(.*?)</div>'
    groups = []
    citation_by_doi = {}
    count = 0
    for _, section in level_two_sections(rendered):
        entries = re.findall(entry_pattern, section, re.DOTALL)
        if not entries:
            continue
        heading = re.search(r'<h2\b[^>]*>(.*?)</h2>', section, re.DOTALL)
        if heading is None:
            raise RuntimeError("Publication section is missing a year heading")
        year = plain_text(heading.group(1))
        citations = []
        for entry in entries:
            authors = inner_by_class(entry, "span", "pub-authors")
            journal = inner_by_class(entry, "span", "pub-journal")
            title = re.search(r'<a\b[^>]*\bclass="pub-title"[^>]*>.*?</a>', entry, re.DOTALL)
            if title is None:
                raise RuntimeError("Publication entry is missing its article link")
            link = re.sub(r'<i\b[^>]*>.*?</i>', "", title.group(), flags=re.DOTALL)
            # Move the publication year to the conventional position after the authors.
            details = re.fullmatch(r'(.*</em>),\s*(\d{4})(?!\d)(.*)', journal, re.DOTALL)
            if details:
                journal, publication_year, note = details.groups()
                journal += note
            else:
                publication_year = year
            citation = (
                f'<p class="citation">{authors} ({escape(publication_year)}). '
                f'{link}{terminal_period(link)} {journal}{terminal_period(journal)}</p>'
            )
            citations.append(citation)
            doi = re.search(r'\bhref="https://doi\.org/([^"]+)"', link)
            if doi:
                citation_by_doi[unescape(doi.group(1)).lower()] = citation
            count += 1
        groups.append(f"<section><h3>{escape(year)}</h3>{''.join(citations)}</section>")
    total = len(re.findall(entry_pattern, rendered, re.DOTALL))
    if count == 0 or count != total:
        raise RuntimeError(f"Could not export all publication entries ({count}/{total})")
    return "\n".join(groups), count, citation_by_doi


def selected_publications(citations):
    """Use the editable DOI list to display the selected papers in that order."""
    selection = (ROOT / "cv-selected-publications.txt").read_text(encoding="utf-8")
    dois = [
        line.strip().removeprefix("https://doi.org/").lower()
        for line in selection.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    items = []
    for doi in dict.fromkeys(dois):
        if doi in citations:
            items.append(citations[doi])
        else:
            print(f"Selected publication no longer listed: {doi}")
    if not items:
        return ""
    return (
        '<section class="pdf-publications"><h2>Selected publications</h2>'
        + "\n".join(items)
        + "</section>"
    )


def selected_policy_impact(home):
    """Use the policy highlights already selected for the website's homepage."""
    items = []
    for item in re.findall(r'<div class="media-item">(.*?)</div>', home, re.DOTALL):
        if 'class="policy-cites"' not in item:
            continue
        institution = inner_by_class(item, "span", "rg-year")
        report = inner_by_class(item, "span", "media-title")
        study = inner_by_class(item, "span", "policy-cites")
        citation = re.search(r'\(([^()]*)\)\s*$', study)
        cited = f' <span class="cited-study">Cites {citation.group(1)}.</span>' if citation else ""
        items.append(f'<p class="policy-entry"><strong>{institution}</strong>. {report}{terminal_period(report)}{cited}</p>')
    if not items:
        return ""
    return (
        "<section><h2>Research and policy impact</h2>"
        + "\n".join(items)
        + '<p class="reference-link"><a href="https://cmammides.github.io/media-policy.html#policy-impact">Full list of policy citations and media coverage</a></p></section>'
    )


def academic_sections(cv, grants, policy, selected):
    """Arrange the academic record in order of relevance to research faculty."""
    sections = dict(level_two_sections(cv))
    grant_sections = dict(level_two_sections(grants))
    positions = sections.pop("positions").replace(">Positions</h2>", ">Academic and professional appointments</h2>", 1)
    education = sections.pop("education")
    funding = grant_sections["research-grants"].replace(">Research grants</h2>", ">Research grants and funding</h2>", 1)
    awards = grant_sections["awards-and-memberships"].replace(">Awards and memberships</h2>", ">Honours and awards</h2>", 1)
    service = sections.pop("academic-service").replace(">Academic service</h2>", ">Academic and editorial service</h2>", 1)
    talks = sections.pop("selected-invited-talks")
    teaching = sections.pop("teaching").replace(">Teaching</h2>", ">Teaching experience</h2>", 1)
    skills = sections.pop("skills").replace(">Skills</h2>", ">Research methods and technical skills</h2>", 1)

    # Memberships are distinct from editorial service and academic honours.
    match = re.search(r'<section id="memberships" class="level3">.*?</section>', service, re.DOTALL)
    if match is None:
        raise RuntimeError("CV is missing its professional memberships section")
    memberships = match.group().replace('class="level3"', 'class="level2"', 1)
    memberships = re.sub(r'(</?)h3(?=[\s>])', r'\1h2', memberships)
    memberships = memberships.replace(">Memberships</h2>", ">Professional memberships</h2>", 1)
    service = service.replace(match.group(), "", 1)

    # Keep the date from the grants page for the MSCA alumni membership.
    alumni = "Marie Skłodowska-Curie Actions Alumni"
    award_rows = re.findall(r'<div class="cv-item">.*?</div>', awards, re.DOTALL)
    alumni_row = next((row for row in award_rows if alumni in row), None)
    if alumni_row:
        awards = awards.replace(alumni_row, "", 1)
        date = plain_text(inner_by_class(alumni_row, "span", "when"))
        if date.endswith("–"):
            date += " present"
        member = f"<p>{alumni} ({escape(date)})</p>"
        if f"<p>{alumni}</p>" in memberships:
            memberships = memberships.replace(f"<p>{alumni}</p>", member, 1)
        else:
            memberships = memberships.replace("</section>", f'<div class="cv-flat">{member}</div></section>', 1)

    # Include any future CV sections in addition to the established sequence.
    return "\n".join([
        positions,
        education,
        selected,
        funding,
        awards,
        policy,
        service,
        talks,
        teaching,
        memberships,
        skills,
        *sections.values(),
    ])


def research_profile(cv, publications, grants, count):
    """Write the approved CV profile using the current publication and funding figures."""
    paragraphs = re.findall(r'<p\b[^>]*>(.*?)</p>', publications, re.DOTALL)
    summary = next((plain_text(p) for p in paragraphs if "citations" in p and "h-index" in p), "")
    metrics = []
    citations = re.search(r'\b(over |more than )?([\d,]+)\s+citations', summary)
    if citations:
        metrics.append(f"{citations.group(1) or ''}{citations.group(2)} citations")
    h_index = re.search(r'\bh-index of (\d+)', summary)
    if h_index:
        metrics.append(f"an h-index of {h_index.group(1)}")
    publication_sentence = f"He has published {count} papers"
    if metrics:
        publication_sentence += ", with " + " and ".join(metrics)

    total = re.search(r'<p>Total funding\s*≈\s*(.*?)\.</p>', grants)
    funded_amount = f"approximately {plain_text(total.group(1))} in " if total else ""
    funding_sentence = (
        f"His research has received {funded_amount}funding, including grants from the National "
        "Natural Science Foundation of China and the EU’s Horizon Europe programme."
    )

    editorial_section = re.search(r'<section\b[^>]*\bid="associate-editor"[^>]*>.*?</section>', cv, re.DOTALL)
    dates = re.findall(r'<span class="when">(.*?)</span>', editorial_section.group(), re.DOTALL) if editorial_section else []
    current = sum("present" in plain_text(date).lower() for date in dates)
    words = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
    editorships = ""
    if current:
        number = words[current] if current < len(words) else str(current)
        journal = "journal" if current == 1 else "journals"
        editorships = f"Associate Editor for {number} international conservation {journal} and as "

    paragraph = (
        "Christos Mammides is a conservation scientist whose research examines human impacts on "
        "biodiversity and the effectiveness of conservation measures, integrating spatial ecology, "
        "causal inference, and acoustic monitoring. "
        + publication_sentence + ". "
        + funding_sentence + " "
        + f"He serves as {editorships}an expert evaluator and rapporteur for Horizon Europe grant "
        "proposals, including MSCA Postdoctoral Fellowships, Twinning, and Cluster 6."
    )
    return f'<div class="research-profile"><p>{escape(paragraph)}</p></div>'


def build_printable():
    home = rendered_main("index.html")
    cv = rendered_main("cv.html")
    grants = rendered_main("grants.html")
    publications = rendered_main("publications.html")
    citations, publication_count, citation_by_doi = publication_sections(publications)
    role = inner_by_class(home, "p", "role")
    profile = research_profile(cv, publications, grants, publication_count)
    selected = selected_publications(citation_by_doi)
    record = academic_sections(cv, grants, selected_policy_impact(home), selected)
    scholar = re.search(r'<a href="(https://scholar\.google\.com/citations[^"]*)"', home)
    if scholar is None:
        raise RuntimeError("Could not find the Google Scholar profile")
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
    <h1>Christos Mammides, PhD</h1>
    <p class="pdf-role">{role}</p>
    <p class="pdf-links"><a href="https://cmammides.github.io/">cmammides.github.io</a> · <a href="{scholar.group(1)}">Google Scholar</a></p>
  </header>
  <main>
    {profile}
    {record}
    <section class="pdf-publications" aria-labelledby="pdf-publications-heading">
      <h2 id="pdf-publications-heading">Complete publication list</h2>
      {citations}
    </section>
  </main>
</body>
</html>
"""
    return printable, publication_count


def main():
    printable, publication_count = build_printable()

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
