import glob, os, re
from html import escape
from research_metrics import achievement_sentences, publication_count

SITE = "https://cmammides.github.io"

for p in glob.glob("_site/*.html"):
    s = open(p, encoding="utf-8").read()
    name = os.path.basename(p)
    if name == "index.html":
        s = re.sub(r"<title>.*?</title>", "<title>Christos Mammides | Conservation Scientist</title>", s, count=1, flags=re.S)
        # Refresh the homepage metrics after Quarto renders the source pages.
        publications_path, grants_path = "_site/publications.html", "_site/grants.html"
        if os.path.exists(publications_path) and os.path.exists(grants_path):
            with open(publications_path, encoding="utf-8") as file:
                publications = file.read()
            with open(grants_path, encoding="utf-8") as file:
                grants = file.read()
            count = publication_count(publications)
            if count:
                achievements = achievement_sentences(publications, grants, count, first_person=True)
                s = re.sub(
                    r'(<span class="hero-achievements">).*?(</span>)',
                    lambda match: match.group(1) + escape(achievements) + match.group(2),
                    s,
                    count=1,
                    flags=re.S,
                )
        canonical = SITE + "/"
    else:
        s = s.replace(" – Christos Mammides", " | Christos Mammides")
        canonical = SITE + "/" + name
    if 'rel="canonical"' not in s:
        s = s.replace("</title>", '</title>\n<link rel="canonical" href="%s">' % canonical, 1)
    open(p, "w", encoding="utf-8").write(s)

sitemap = "_site/sitemap.xml"
if os.path.exists(sitemap):
    s = open(sitemap, encoding="utf-8").read()
    s = s.replace("<loc>%s/index.html</loc>" % SITE, "<loc>%s/</loc>" % SITE)
    open(sitemap, "w", encoding="utf-8").write(s)
