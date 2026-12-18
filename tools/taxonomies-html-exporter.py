"""
Generate the HTML documentation of the AIoD taxonomies (docs/taxonomies/).

Reads the SKOS concept schemes in model/taxonomies.ttl and writes one page per
scheme plus an index.html, all with the sidebar layout used on GitHub Pages.
Replaces the older two-step process (document_taxonomy + wrap_html_pages.py).

Usage, from the repository root with the venv active:
    python tools/taxonomies-html-exporter.py
Optional arguments: [path/to/taxonomies.ttl] [output/folder]
"""
import html
import sys
from pathlib import Path

from rdflib import Graph, RDF, RDFS, SKOS, URIRef, Literal
from rdflib.namespace import DCTERMS, OWL

REPO_ROOT = Path(__file__).resolve().parents[1]
TTL_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT / "model" / "taxonomies.ttl"
OUTPUT_DIR = Path(sys.argv[2]) if len(sys.argv) > 2 else REPO_ROOT / "docs" / "taxonomies"

PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>{title}</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      background-color: #f9f9f9;
      color: #333;
    }}
    .sidebar {{
      position: fixed;
      top: 0;
      left: 0;
      width: 280px;
      height: 100%;
      background-color: #1f2532;
      padding-top: 20px;
      overflow-y: auto;
      box-shadow: 2px 0 5px rgba(0, 0, 0, 0.1);
      z-index: 10000;
    }}
    .sidebar h2 {{
      color: #fff;
      font-size: 1.3rem;
      padding: 0 20px;
      margin-bottom: 10px;
    }}
    .sidebar a {{
      display: block;
      color: #c2c9d6;
      padding: 10px 20px;
      text-decoration: none;
      border-bottom: 1px solid #2d3344;
    }}
    .sidebar a:hover {{
      background-color: #2a3242;
      color: #fff;
    }}
    .sidebar a.active {{
      background-color: #2a3242;
      color: #fff;
    }}
    .main {{
      margin-left: 280px;
      padding: 30px;
    }}
    .main h1 {{
      font-size: 2rem;
      margin-bottom: 20px;
      color: #1f2532;
    }}
    .concept {{
      margin-bottom: 1em;
    }}
    .footer {{
      margin-top: 60px;
      font-size: 0.9rem;
      color: #888;
    }}
  </style>
</head>
<body>

<div class="sidebar">
  <a href="index.html" style="text-decoration: none; color: inherit;">
        <h2 style="margin-bottom: 10px;">Taxonomies</h2>
  </a>
  {sidebar_links}
</div>

<div class="main">
  <h1>{heading}</h1>
{content}
  <div class="footer">
    Part of the AIoD Knowledge Base – All rights reserved.
  </div>
</div>

</body>
</html>
"""

INDEX_TEXT = (
    "<p>Explore the available concept schemes using the navigation panel on the left. "
    "Each scheme offers curated SKOS concepts relevant to AI development, adoption, and innovation.</p>"
)


def pick_english(values):
    """Prefer an English (or untagged) literal; otherwise take any."""
    values = list(values)
    for v in values:
        if isinstance(v, Literal) and v.language in (None, "en"):
            return v
    return values[0] if values else None


def get_label(g, uri):
    label = pick_english(g.objects(uri, SKOS.prefLabel)) or pick_english(g.objects(uri, RDFS.label))
    return str(label) if label else str(uri).rstrip("/").split("/")[-1]


def main():
    g = Graph()
    g.parse(TTL_PATH, format="turtle")

    deprecated = set(g.subjects(OWL.deprecated, Literal(True)))

    schemes = {}  # scheme uri -> label
    for s in g.subjects(RDF.type, SKOS.ConceptScheme):
        if s not in deprecated:
            schemes[s] = get_label(g, s)

    concepts_by_scheme = {s: [] for s in schemes}
    for c in g.subjects(RDF.type, SKOS.Concept):
        if c in deprecated:
            continue
        for scheme in g.objects(c, SKOS.inScheme):
            if scheme in concepts_by_scheme:
                concepts_by_scheme[scheme].append(c)

    pages = {s: f"{label.replace(' ', '_').replace('/', '-')}.html" for s, label in schemes.items()}
    if len(set(p.lower() for p in pages.values())) != len(pages):
        sys.exit("Two schemes map to the same file name; rename one of them in taxonomies.ttl.")

    def sidebar(active_file=None):
        links = []
        for s, filename in sorted(pages.items(), key=lambda kv: kv[1]):
            cls = ' class="active"' if filename == active_file else ""
            links.append(f'<a href="{filename}"{cls}>{html.escape(schemes[s])}</a>')
        return "\n  ".join(links)

    # Start from a clean folder so renamed or removed schemes leave no stale pages
    # (macOS file names are case-insensitive, GitHub Pages is not).
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUTPUT_DIR.glob("*.html"):
        old.unlink()

    for s, filename in pages.items():
        label = schemes[s]
        parts = []
        desc = pick_english(g.objects(s, DCTERMS.description))
        if desc:
            parts.append(f"<p><strong>Description:</strong> {html.escape(str(desc))}</p>")

        for c in sorted(concepts_by_scheme[s], key=lambda u: get_label(g, u).lower()):
            parts.append("<div class='concept'>")
            parts.append(f"<h3>{html.escape(get_label(g, c))}</h3>")
            definition = pick_english(g.objects(c, SKOS.definition))
            if definition:
                parts.append(f"<p><strong>Definition:</strong> {html.escape(str(definition))}</p>")
            broader = sorted(get_label(g, b) for b in g.objects(c, SKOS.broader))
            if broader:
                parts.append(f"<p><strong>Broader:</strong> {', '.join(map(html.escape, broader))}</p>")
            narrower = sorted(get_label(g, n) for n in g.objects(c, SKOS.narrower))
            if narrower:
                parts.append(f"<p><strong>Narrower:</strong> {', '.join(map(html.escape, narrower))}</p>")
            parts.append("</div>")

        page = PAGE_TEMPLATE.format(
            title=html.escape(label),
            heading=html.escape(label),
            sidebar_links=sidebar(filename),
            content="\n".join(parts),
        )
        (OUTPUT_DIR / filename).write_text(page, encoding="utf-8")
        print(f"  {filename}: {len(concepts_by_scheme[s])} concepts")

    index = PAGE_TEMPLATE.format(
        title="SKOS Taxonomy Index",
        heading="Welcome to the AIoD Taxonomies",
        sidebar_links=sidebar(),
        content=INDEX_TEXT,
    )
    (OUTPUT_DIR / "index.html").write_text(index, encoding="utf-8")
    print(f"✅ {len(pages)} taxonomy pages + index.html written to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
