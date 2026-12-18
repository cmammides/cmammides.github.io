import glob, os, re

SITE = "https://cmammides.github.io"

for p in glob.glob("_site/*.html"):
    s = open(p, encoding="utf-8").read()
    name = os.path.basename(p)
    if name == "index.html":
        s = re.sub(r"<title>.*?</title>", "<title>Christos Mammides | Conservation Scientist</title>", s, count=1, flags=re.S)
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
