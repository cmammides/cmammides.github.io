"""Shared publication and funding statements for the homepage and CV."""

import re
from html import unescape


def plain_text(markup):
    return " ".join(unescape(re.sub(r"<[^>]+>", "", markup)).split())


def publication_count(publications):
    return len(re.findall(r'<div\b[^>]*\bclass="pub"[^>]*>', publications))


def achievement_sentences(publications, grants, count, first_person=False):
    """Build a publication and funding statement from the rendered pages."""
    paragraphs = re.findall(r'<p\b[^>]*>(.*?)</p>', publications, re.DOTALL)
    summary = next((plain_text(p) for p in paragraphs if "citations" in p and "h-index" in p), "")
    metrics = []
    citations = re.search(r'\b(over |more than )?([\d,]+)\s+citations', summary)
    if citations:
        metrics.append(f"{citations.group(1) or ''}{citations.group(2)} citations")
    h_index = re.search(r'\bh-index of (\d+)', summary)
    if h_index:
        metrics.append(f"an h-index of {h_index.group(1)}")
    author = "I have" if first_person else "He has"
    publication_sentence = f"{author} published {count} papers"
    if metrics:
        publication_sentence += ", with " + " and ".join(metrics)

    total = re.search(r'<p>Total funding\s*≈\s*(.*?)\.</p>', grants)
    funded_amount = f"approximately {plain_text(total.group(1))} in " if total else ""
    research = "My research" if first_person else "His research"
    funder = "NSFC" if first_person else "National Natural Science Foundation of China"
    funding_sentence = (
        f"{research} has received {funded_amount}funding, including grants from the "
        f"{funder} and the EU’s Horizon Europe programme."
    )
    return f"{publication_sentence}. {funding_sentence}"
