"""Semantic Digital Library — Streamlit front end on the knowledge graph (Phase 7 bonus app).

Run from the repo root:   .venv/bin/streamlit run app/app.py        (Windows: .venv\\Scripts\\streamlit)
Then open http://localhost:8501

Back end: every screen is a SPARQL query.
- GraphDB (default): http://localhost:7200/repositories/semantic-library, with OWL2-RL inference on.
  Start GraphDB with scripts/start_graphdb.sh so the Wikidata (federated) parts work.
- Local files (fallback, no GraphDB needed): the same RDF files loaded into RDFLib, in the same named
  graphs. Wikidata look-ups and GraphDB's own OWL2-RL inferences are not available in this mode.
Override the endpoint with the GRAPHDB_ENDPOINT environment variable.
"""
import os
import re
from decimal import Decimal
from pathlib import Path

import altair as alt
import pandas as pd
import requests
import streamlit as st
from rdflib import Dataset, Literal, URIRef
from SPARQLWrapper import JSON, POST, SPARQLWrapper

ROOT = Path(__file__).resolve().parent.parent
ENDPOINT = os.environ.get("GRAPHDB_ENDPOINT", "http://localhost:7200/repositories/semantic-library")
USER_AGENT = "SemanticDigitalLibrary-StudentProject/1.0 (AI311 KRR course project; Streamlit app)"
DATA = "http://example.org/library/"
LIB = "http://example.org/library#"
WD = "http://www.wikidata.org/entity/"
GRAPH = "http://example.org/library/graph/"
FILES = [("ontology", "ontology/library.owl", "xml"), ("books", "rdf/books.ttl", "turtle"),
         ("wikidata-links", "rdf/links_wikidata.ttl", "turtle"),
         ("hermit-inferences", "rdf/inferred_hermit.ttl", "turtle")]
PREFIXES = """PREFIX lib: <http://example.org/library#>
PREFIX schema: <https://schema.org/>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
"""
# palette
CREAM, MAUVE, PEACH, SAGE, BROWN = "#FBEED2", "#AA817E", "#FCCEAB", "#A19D70", "#504027"

# derived classes: label, rule (as defined in library.owl), why(facts) -> explanation
CLASSES = {
    "RecommendedEdition": ("Recommended", "HighlyRated ⊓ Popular",
                           lambda f: "highly rated and popular (intersection)"),
    "HighlyRatedEdition": ("Highly rated", "rating ≥ 4.0", lambda f: f"rating {f['rating']:.2f} ≥ 4.0"),
    "PopularEdition": ("Popular", "≥ 1,000 ratings", lambda f: f"{f['count']:,} ratings ≥ 1,000"),
    "LongEdition": ("Long", "≥ 500 pages", lambda f: f"{f['pages']} pages ≥ 500"),
    "MediumEdition": ("Medium", "200–499 pages", lambda f: f"{f['pages']} pages in 200–499"),
    "ShortEdition": ("Short", "< 200 pages", lambda f: f"{f['pages']} pages < 200"),
    "CompactEdition": ("Compact", "Short ⊔ Medium", lambda f: "short or medium (union)"),
    "MultiAuthorEdition": ("Multi-author", "≥ 2 distinct authors",
                           lambda f: "two different verified authors (min 2 + AllDifferent)"),
    "EnglishEdition": ("English", "inLanguage value en", lambda f: "language is English (hasValue)"),
    "NonEnglishEdition": ("Non-English", "BookEdition ⊓ ¬English",
                          lambda f: f"{f['language']} ≠ English (complement + AllDifferent)"),
}

st.set_page_config(page_title="Semantic Digital Library", page_icon="📚", layout="wide")

st.markdown(f"""
<style>
.block-container {{ padding-top: 3.2rem; max-width: 1250px; }}
h1, h2, h3 {{ letter-spacing: .01em; }}
.hero {{ background: linear-gradient(120deg, {PEACH} 0%, #F3D3BE 45%, #E3CFC3 100%);
        border-radius: 1.2rem; padding: 1.8rem 2.2rem 1.5rem; margin-bottom: 1.2rem;
        border: 1px solid #EBC9A6; }}
.hero h1 {{ font-family: 'Cormorant Garamond', serif; font-size: 3rem; margin: 0; color: {BROWN};
           line-height: 1.05; font-weight: 600; }}
.hero p {{ margin: .45rem 0 0; color: #6B5840; font-size: 1.02rem; max-width: 52rem; }}
.chip {{ display: inline-block; padding: .22rem .7rem; margin: .15rem .25rem .15rem 0; border-radius: 999px;
         font-size: .83rem; font-weight: 600; }}
.chip.asserted {{ background: {BROWN}; color: {CREAM}; }}
.chip.hermit {{ background: {SAGE}; color: #2E2A12; }}
.chip.rl {{ background: {MAUVE}; color: #FFF8EE; }}
.chip.soft {{ background: {PEACH}; color: {BROWN}; }}
.card {{ background: #FFF7E6; border: 1px solid #EBD3B3; border-radius: 1rem; padding: 1.1rem 1.3rem;
         margin-bottom: .9rem; }}
.card h4 {{ font-family: 'Cormorant Garamond', serif; font-size: 1.45rem; margin: 0 0 .35rem; color: {BROWN}; }}
.why {{ color: #6B5840; font-size: .9rem; margin: .1rem 0 .1rem .2rem; }}
.muted {{ color: #7A6A52; font-size: .9rem; }}
.facts, .facts tr, .facts td {{ border: none !important; background: transparent !important; }}
.facts td {{ padding: .22rem 1rem .22rem 0; vertical-align: top; }}
.monogram {{ aspect-ratio: 4/5; border-radius: 1rem; background: linear-gradient(160deg, {MAUVE}, {BROWN});
             display: flex; flex-direction: column; align-items: center; justify-content: center; }}
.monogram span {{ font-family: 'Cormorant Garamond', serif; font-size: 4.2rem; color: {CREAM}; line-height: 1; }}
.monogram small {{ color: {PEACH}; margin-top: .6rem; font-size: .78rem; }}
.status {{ display: inline-block; padding: .3rem .8rem; border-radius: 999px; font-size: .85rem; font-weight: 700; }}
.status.ok {{ background: {SAGE}; color: #2E2A12; }}
.status.local {{ background: {PEACH}; color: {BROWN}; }}
.facts td:first-child {{ color: #8A7658; font-size: .88rem; white-space: nowrap; }}
div[data-testid="stMetric"] {{ background: #FFF7E6; border: 1px solid #EBD3B3; border-radius: 1rem;
                               padding: .8rem 1rem; }}
div[data-testid="stMetricValue"] {{ font-family: 'Cormorant Garamond', serif; font-weight: 600; }}
section[data-testid="stSidebar"] h1, section[data-testid="stSidebar"] h2 {{ color: {PEACH}; }}
.stTabs [data-baseweb="tab-list"] {{ gap: .4rem; }}
.block-container code {{ color: #8A5F5B; background: #F6E2C8; }}
section[data-testid="stSidebar"] code {{ color: {PEACH}; background: #655236; }}
.stTabs [data-baseweb="tab"] {{ font-weight: 600; }}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------ back end
def lit(s: str) -> str:
    """User text as a safe SPARQL string literal (no injection)."""
    s = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").replace("\r", " ")
    return f'"{s}"'


def iri(u: str) -> str:
    if not re.fullmatch(r"https?://[^\s<>\"{}|\\^`]+", u):
        raise ValueError(f"unexpected IRI {u!r}")
    return f"<{u}>"


@st.cache_data(ttl=20, show_spinner=False)
def graphdb_available() -> bool:
    try:
        return requests.get(f"{ENDPOINT}/size", timeout=2).ok
    except requests.RequestException:
        return False


@st.cache_resource(show_spinner="Loading the RDF files into RDFLib (local mode)…")
def local_dataset() -> Dataset:
    ds = Dataset(default_union=True)
    for name, path, fmt in FILES:
        ds.graph(URIRef(GRAPH + name)).parse(ROOT / path, format=fmt)
    return ds


def _py(v):
    if isinstance(v, Decimal):
        return float(v)
    return v


@st.cache_data(ttl=900, show_spinner=False)
def run(query: str, mode: str) -> pd.DataFrame:
    if mode == "graphdb":
        sw = SPARQLWrapper(ENDPOINT, agent=USER_AGENT)
        sw.setQuery(query)
        sw.setMethod(POST)
        sw.setReturnFormat(JSON)
        sw.setTimeout(120)
        res = sw.query().convert()
        cols = res["head"]["vars"]
        rows = []
        for b in res["results"]["bindings"]:
            row = {}
            for c in cols:
                v = b.get(c)
                if v is None:
                    row[c] = None
                elif v["type"] == "uri":
                    row[c] = v["value"]
                else:
                    row[c] = _py(Literal(v["value"], datatype=v.get("datatype"), lang=v.get("xml:lang")).toPython())
            rows.append(row)
        return pd.DataFrame(rows, columns=cols)
    res = local_dataset().query(query)
    cols = [str(v) for v in res.vars]
    rows = [{c: (None if r[c] is None else _py(r[c].toPython()) if isinstance(r[c], Literal) else str(r[c]))
             for c in cols} for r in res]
    return pd.DataFrame(rows, columns=cols)


def q(query: str, title: str = "SPARQL") -> pd.DataFrame:
    """Run a query (with prefixes) and optionally show it."""
    full = PREFIXES + query
    if st.session_state.get("show_sparql"):
        with st.expander(f"🔍 {title}"):
            st.code(full.strip(), language="sparql")
    return run(full, st.session_state["mode"])


def short(u):
    if not isinstance(u, str):
        return u
    return u.replace(DATA, "").replace(WD, "wd:").replace(LIB, "lib:")


def chips(names, kind):
    return " ".join(f'<span class="chip {kind}">{n}</span>' for n in names) or '<span class="muted">—</span>'


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown("## 📚 Semantic Digital Library")
    st.caption("AI311 Knowledge Representation & Reasoning · Rabia Yasin, Qurat Ulain Ahmed")
    up = graphdb_available()
    options = ["GraphDB", "Local files (RDFLib)"]
    choice = st.radio("Back end", options, index=0 if up else 1,
                      help="GraphDB: the published endpoint with OWL2-RL reasoning and Wikidata federation. "
                           "Local: the same RDF files in RDFLib, for when GraphDB is not running.")
    st.session_state["mode"] = "graphdb" if choice == "GraphDB" else "local"
    if st.session_state["mode"] == "graphdb":
        if up:
            st.markdown('<span class="status ok">● GraphDB connected</span>', unsafe_allow_html=True)
        else:
            st.error("GraphDB is not reachable. Start it with `scripts/start_graphdb.sh`, "
                     "or switch to local files.", icon="🔴")
            st.stop()
    else:
        st.markdown('<span class="status local">● Local RDF files</span>', unsafe_allow_html=True)
        st.caption("No Wikidata look-ups and no GraphDB OWL2-RL inferences in this mode.")
    st.toggle("Show the SPARQL behind each screen", key="show_sparql")
    st.divider()
    st.markdown("""
**How it works**
1. Goodreads CSV → RDF (`books.ttl`)
2. OWL ontology + **HermiT** → derived classes
3. **GraphDB** OWL2-RL reasoning
4. `owl:sameAs` → **Wikidata**, queried live
""")

MODE = st.session_state["mode"]
GRAPHDB = MODE == "graphdb"

st.markdown("""
<div class="hero">
  <h1>Semantic Digital Library</h1>
  <p>800 Goodreads book editions as an OWL knowledge graph — searched with SPARQL, classified by a
  reasoner, and linked to Wikidata. Nothing below is read from the CSV: every screen is a query.</p>
</div>
""", unsafe_allow_html=True)

tab_search, tab_edition, tab_author, tab_cq, tab_overview = st.tabs(
    ["🔎 Search", "📖 Edition & reasoning", "🌍 Authors & Wikidata", "❓ Competency questions", "📊 Overview"])


# ------------------------------------------------------------------ shared look-ups
@st.cache_data(ttl=900, show_spinner=False)
def languages(mode):
    return run(PREFIXES + f"""SELECT ?code (SAMPLE(STR(?label)) AS ?name) (COUNT(DISTINCT ?e) AS ?n) WHERE {{
  ?e a lib:BookEdition ; schema:inLanguage ?l . ?l lib:languageCode ?code ; rdfs:label ?label .
  FILTER(STRSTARTS(STR(?l), "{DATA}"))
}} GROUP BY ?code ORDER BY DESC(?n)""", mode)


@st.cache_data(ttl=900, show_spinner=False)
def all_editions(mode):
    return run(PREFIXES + """SELECT ?e ?title WHERE { ?e a lib:BookEdition ; dcterms:title ?title }""", mode)


@st.cache_data(ttl=900, show_spinner=False)
def linked_authors(mode):
    return run(PREFIXES + f"""SELECT ?a (SAMPLE(STR(?n)) AS ?name) (SAMPLE(?w) AS ?wd) (COUNT(DISTINCT ?e) AS ?editions) WHERE {{
  ?a a lib:Author ; schema:name ?n ; owl:sameAs ?w . ?e schema:author ?a .
  FILTER(STRSTARTS(STR(?a), "{DATA}") && STRSTARTS(STR(?w), "{WD}"))
}} GROUP BY ?a ORDER BY ?name""", mode)


# ------------------------------------------------------------------ search
with tab_search:
    st.markdown("### Find book editions")
    langs = languages(MODE)
    lang_names = dict(zip(langs.code.astype(str), langs.name))
    c1, c2, c3 = st.columns([1.2, 1.2, 1])
    author = c1.text_input("Author", placeholder="e.g. Rowling, Márquez, Christie")
    title = c2.text_input("Title contains", placeholder="e.g. Harry Potter")
    sel_langs = c3.multiselect("Language", list(lang_names), format_func=lambda c: f"{lang_names[c]} ({c})")
    c4, c5, c6 = st.columns([1, 1, 1.2])
    min_rating = c4.slider("Minimum average rating", 0.0, 5.0, 0.0, 0.1)
    min_count = c5.select_slider("Minimum number of ratings", [0, 100, 1_000, 10_000, 100_000, 1_000_000], 0,
                                 format_func=lambda v: f"{v:,}")
    sel_classes = c6.multiselect("Inferred class (reasoner)", list(CLASSES),
                                 format_func=lambda c: f"{CLASSES[c][0]} · {CLASSES[c][1]}",
                                 help="Classes filled by the HermiT reasoner — none of them is in the source data.")
    sort = st.radio("Sort by", ["Most ratings", "Highest rating", "Title", "Newest"], horizontal=True)

    filters = []
    if author.strip():
        filters.append(f"""FILTER EXISTS {{ ?e schema:author ?fa . ?fa schema:name ?fn .
    FILTER(CONTAINS(LCASE(STR(?fn)), LCASE({lit(author.strip())}))) }}""")
    if title.strip():
        filters.append(f"FILTER(CONTAINS(LCASE(STR(?title)), LCASE({lit(title.strip())})))")
    if sel_langs:
        filters.append("FILTER(STR(?code) IN (" + ", ".join(lit(c) for c in sel_langs) + "))")
    if min_rating > 0:
        filters.append(f'FILTER(?rating >= "{min_rating:.1f}"^^xsd:decimal)')
    if min_count > 0:
        filters.append(f"FILTER(?count >= {int(min_count)})")
    for c in sel_classes:
        filters.append(f"?e a lib:{c} .")
    order = {"Most ratings": "DESC(?count)", "Highest rating": "DESC(?rating) DESC(?count)",
             "Title": "?title", "Newest": "DESC(?published)"}[sort]
    body = "\n  ".join(filters)
    df = q(f"""SELECT ?e ?title (GROUP_CONCAT(DISTINCT STR(?an); separator=", ") AS ?authors)
       (SAMPLE(STR(?ln)) AS ?language) ?pages ?rating ?count (SAMPLE(STR(?pn)) AS ?publisher) ?published WHERE {{
  ?e a lib:BookEdition ; dcterms:title ?title ; schema:numberOfPages ?pages ;
     schema:inLanguage ?l ; schema:publisher ?p ; lib:hasRatingSummary ?r .
  ?l lib:languageCode ?code ; rdfs:label ?ln . FILTER(STRSTARTS(STR(?l), "{DATA}"))
  ?p schema:name ?pn .
  ?r schema:ratingValue ?rating ; schema:ratingCount ?count .
  OPTIONAL {{ ?e schema:datePublished ?d }} BIND(SUBSTR(STR(?d), 1, 10) AS ?published)
  OPTIONAL {{ ?e schema:author ?a . ?a schema:name ?an . FILTER(STRSTARTS(STR(?a), "{DATA}")) }}
  {body}
}} GROUP BY ?e ?title ?pages ?rating ?count ?published ORDER BY {order}""", "Search query")

    st.markdown(f"**{len(df):,} editions** match")
    if len(df):
        view = df.assign(edition=df.e.map(short)).drop(columns="e")[
            ["title", "authors", "language", "pages", "rating", "count", "publisher", "published", "edition"]]
        st.dataframe(view, hide_index=True, width="stretch", height=min(38 * len(view) + 40, 560),
                     column_config={
                         "title": st.column_config.TextColumn("Title", width="large"),
                         "authors": "Authors", "language": "Language", "publisher": "Publisher",
                         "pages": st.column_config.NumberColumn("Pages", format="%d"),
                         "rating": st.column_config.ProgressColumn("Rating", min_value=0, max_value=5, format="%.2f ★"),
                         "count": st.column_config.NumberColumn("Ratings", format="localized"),
                         "published": "Published", "edition": "IRI",
                     })
        st.caption("Tip: open an edition in the *Edition & reasoning* tab to see what the reasoner inferred about it.")


# ------------------------------------------------------------------ edition & reasoning
with tab_edition:
    eds = all_editions(MODE).sort_values("title")
    labels = dict(zip(eds.e, eds.title))
    default = list(labels).index(DATA + "edition/1") if DATA + "edition/1" in labels else 0
    e = st.selectbox("Choose an edition", list(labels), index=default,
                     format_func=lambda u: f"{labels[u]}  ·  {short(u)}")
    E = iri(e)
    facts = q(f"""SELECT ?title ?pages ?published ?rating ?count ?reviews ?isbn13 ?isbn10 ?publisher ?language ?gid WHERE {{
  {E} dcterms:title ?title ; schema:numberOfPages ?pages ; lib:goodreadsId ?gid ;
      schema:publisher/schema:name ?publisher ; schema:inLanguage ?l ;
      lib:hasRatingSummary ?r .
  ?l rdfs:label ?language ; lib:languageCode ?code . FILTER(STRSTARTS(STR(?l), "{DATA}"))
  ?r schema:ratingValue ?rating ; schema:ratingCount ?count ; schema:reviewCount ?reviews .
  OPTIONAL {{ {E} schema:datePublished ?d }} BIND(SUBSTR(STR(?d), 1, 10) AS ?published)
  OPTIONAL {{ {E} lib:hasISBN13/lib:identifierValue ?isbn13 }}
  OPTIONAL {{ {E} lib:hasISBN10/lib:identifierValue ?isbn10 }}
}} LIMIT 1""", "Edition facts")
    authors = q(f"""SELECT ?a (SAMPLE(STR(?n)) AS ?name) (SAMPLE(?w) AS ?wd) WHERE {{
  {E} schema:author ?a . ?a schema:name ?n . FILTER(STRSTARTS(STR(?a), "{DATA}"))
  OPTIONAL {{ ?a owl:sameAs ?w . FILTER(STRSTARTS(STR(?w), "{WD}")) }}
}} GROUP BY ?a ORDER BY ?name""", "Authors + Wikidata links")
    explicit = q(f"""SELECT ?c ?g WHERE {{ GRAPH ?g {{ {E} a ?c }} }}""", "Asserted vs HermiT classes (per named graph)")
    every = q(f"""SELECT DISTINCT ?c WHERE {{ {E} a ?c }}""", "All classes (with GraphDB inference)")

    f = facts.iloc[0].to_dict()
    f["pages"], f["count"], f["rating"] = int(f["pages"]), int(f["count"]), float(f["rating"])
    left, right = st.columns([1.05, 1])
    with left:
        auth_html = ", ".join(
            f'{r["name"]} <a href="{r["wd"]}" target="_blank">({short(r["wd"])})</a>' if r["wd"] else r["name"]
            for _, r in authors.iterrows())
        st.markdown(f"""<div class="card"><h4>{f['title']}</h4>
<table class="facts">
<tr><td>Author(s)</td><td>{auth_html}</td></tr>
<tr><td>Publisher</td><td>{f['publisher']}</td></tr>
<tr><td>Language</td><td>{f['language']}</td></tr>
<tr><td>Published</td><td>{f['published'] or '—'}</td></tr>
<tr><td>Pages</td><td>{f['pages']}</td></tr>
<tr><td>Rating</td><td>{f['rating']:.2f} ★ from {f['count']:,} ratings, {int(f['reviews']):,} reviews</td></tr>
<tr><td>ISBN-13 / ISBN-10</td><td>{f['isbn13'] or '—'} / {f['isbn10'] or '—'}</td></tr>
<tr><td>IRI</td><td><code>{e}</code></td></tr>
</table></div>""", unsafe_allow_html=True)

    def lname(u):
        return u.split("#")[-1] if "#" in u else u.rstrip("/").split("/")[-1]

    skip = {"NamedIndividual", "Thing", "Resource"}
    asserted = sorted({lname(c) for c, g in zip(explicit.c, explicit.g) if g == GRAPH + "books"} - skip)
    hermit = [c for c in CLASSES if c in {lname(c) for c, g in zip(explicit.c, explicit.g)
                                          if g == GRAPH + "hermit-inferences"}]
    explicit_all = set(explicit.c)
    rl = sorted({short(c).replace("https://schema.org/", "schema:") for c in every.c
                 if c not in explicit_all and lname(c) not in skip and "ISBN" not in c
                 and c.startswith("http") and "genid" not in c}) if GRAPHDB else []
    with right:
        st.markdown("#### What the graph knows about this edition")
        st.markdown(f"**Asserted in the converted data**<br>{chips(asserted, 'asserted')}", unsafe_allow_html=True)
        st.markdown(f"**Inferred by HermiT (OWL 2 DL)** — {len(hermit)} classes nobody typed in<br>"
                    f"{chips([CLASSES[c][0] for c in hermit], 'hermit')}", unsafe_allow_html=True)
        for c in hermit:
            st.markdown(f'<div class="why">• <b>{CLASSES[c][0]}</b> because {CLASSES[c][2](f)}</div>',
                        unsafe_allow_html=True)
        if GRAPHDB:
            st.markdown(f"<br>**Inferred by GraphDB (OWL2-RL rules)**<br>{chips(rl, 'rl')}", unsafe_allow_html=True)
            st.caption("e.g. schema:Book comes from BookEdition ⊑ schema:Book.")
        missing = [CLASSES[c][0] for c in CLASSES if c not in hermit]
        st.markdown(f"<br><span class='muted'>Not in: {', '.join(missing)}</span>", unsafe_allow_html=True)

    st.markdown("#### Same author, same language (CQ9)")
    sim = q(f"""SELECT DISTINCT ?o ?title ?rating WHERE {{
  {E} schema:author ?a ; schema:inLanguage ?l . FILTER(STRSTARTS(STR(?a), "{DATA}"))
  ?o a lib:BookEdition ; schema:author ?a ; schema:inLanguage ?l ; dcterms:title ?title ;
     lib:hasRatingSummary/schema:ratingValue ?rating .
  FILTER(?o != {E})
}} ORDER BY DESC(?rating)""", "Similar editions")
    if len(sim):
        st.dataframe(sim.assign(edition=sim.o.map(short)).drop(columns="o"), hide_index=True, width="stretch",
                     column_config={"rating": st.column_config.NumberColumn("Rating", format="%.2f ★"),
                                    "title": "Title", "edition": "IRI"})
    else:
        st.markdown('<span class="muted">No other edition by the same author in the same language.</span>',
                    unsafe_allow_html=True)


# ------------------------------------------------------------------ competency questions
with tab_cq:
    st.markdown("### The 12 competency questions")
    st.markdown('<span class="muted">The saved queries from <code>queries/</code>, run live on the '
                "selected back end.</span>", unsafe_allow_html=True)
    files = sorted((ROOT / "queries").glob("cq*.rq"))
    meta = {}
    for p in files:
        lines = p.read_text(encoding="utf-8").splitlines()
        meta[p.name] = (lines[0].lstrip("# ").strip(), lines[1].lstrip("# ").strip() if len(lines) > 1 else "")
    name = st.selectbox("Question", list(meta), format_func=lambda n: meta[n][0])
    question, kind = meta[name]
    federated = "federated" in kind.lower()
    st.markdown(f'<span class="chip {"rl" if federated else "hermit" if "reasoning" in kind.lower() else "soft"}">'
                f"{kind.split('.')[0]}</span> <span class='muted'>{'.'.join(kind.split('.')[1:]).strip()}</span>",
                unsafe_allow_html=True)
    text = (ROOT / "queries" / name).read_text(encoding="utf-8")
    with st.expander("Show the query", expanded=False):
        st.code(text, language="sparql")
    if federated and not GRAPHDB:
        st.info("This question uses Wikidata (federated SERVICE), so it needs the GraphDB back end.", icon="🌐")
    elif st.button("Run query", type="primary"):
        try:
            with st.spinner("Running…" + (" (asks Wikidata, 5–15 s)" if federated else "")):
                res = run(text, MODE)
            st.markdown(f'<span class="status ok">{len(res):,} rows</span>', unsafe_allow_html=True)
            st.dataframe(res.map(short), hide_index=True, width="stretch")
        except Exception as ex:
            st.warning(f"The query failed: {type(ex).__name__}: {str(ex)[:300]}", icon="⚠️")


# ------------------------------------------------------------------ overview
with tab_overview:
    st.markdown("### The knowledge graph at a glance")
    counts = q(f"""SELECT
  (COUNT(DISTINCT ?e) AS ?editions) (COUNT(DISTINCT ?a) AS ?authors) (COUNT(DISTINCT ?p) AS ?publishers)
  (COUNT(DISTINCT ?l) AS ?languages) WHERE {{
  ?e a lib:BookEdition ; schema:author ?a ; schema:publisher ?p ; schema:inLanguage ?l .
  FILTER(STRSTARTS(STR(?a), "{DATA}") && STRSTARTS(STR(?l), "{DATA}"))
}}""", "Counts").iloc[0]
    links = q(f"""SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{GRAPH}wikidata-links> {{ ?s owl:sameAs ?o }} }}""",
              "sameAs links").iloc[0].n
    c = st.columns(5)
    c[0].metric("Editions", int(counts.editions))
    c[1].metric("Authors", int(counts.authors))
    c[2].metric("Publishers", int(counts.publishers))
    c[3].metric("Languages", int(counts.languages))
    c[4].metric("Wikidata links", int(links))

    l, r = st.columns(2)
    with l:
        st.markdown("#### Editions per language")
        lg = languages(MODE).head(8).rename(columns={"name": "Language", "n": "Editions"})
        chart = alt.Chart(lg).mark_bar(color=MAUVE, cornerRadiusEnd=4, height=18).encode(
            x=alt.X("Editions:Q", title=None, axis=alt.Axis(grid=True, gridColor="#EAD7BC", domain=False)),
            y=alt.Y("Language:N", sort="-x", title=None),
            tooltip=["Language", "Editions"])
        text_ = chart.mark_text(align="left", dx=5, color=BROWN, font="Nunito Sans").encode(text="Editions:Q")
        st.altair_chart((chart + text_).properties(height=300).configure_view(stroke=None)
                        .configure(background="transparent", font="Nunito Sans")
                        .configure_axis(labelColor=BROWN, labelFontSize=12), width="stretch")
    with r:
        st.markdown("#### Classes the reasoner filled")
        cls = q("""SELECT ?c (COUNT(DISTINCT ?e) AS ?n) WHERE {
  GRAPH <http://example.org/library/graph/hermit-inferences> { ?e a ?c }
  ?e a lib:BookEdition .
} GROUP BY ?c""", "Inferred class sizes")
        cls = cls.assign(Class=cls.c.map(lambda u: CLASSES.get(u.split("#")[-1], (None,))[0]),
                         Editions=cls.n.astype(int)).dropna(subset=["Class"])
        chart = alt.Chart(cls).mark_bar(color=SAGE, cornerRadiusEnd=4, height=18).encode(
            x=alt.X("Editions:Q", title=None, scale=alt.Scale(domain=[0, 800]),
                    axis=alt.Axis(grid=True, gridColor="#EAD7BC", domain=False)),
            y=alt.Y("Class:N", sort="-x", title=None),
            tooltip=["Class", "Editions"])
        text_ = chart.mark_text(align="left", dx=5, color=BROWN, font="Nunito Sans").encode(text="Editions:Q")
        st.altair_chart((chart + text_).properties(height=300).configure_view(stroke=None)
                        .configure(background="transparent", font="Nunito Sans")
                        .configure_axis(labelColor=BROWN, labelFontSize=12), width="stretch")
        st.caption("All of these memberships are inferred: the converted data asserts 0 of them.")


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_image(url: str):
    """Download the Wikimedia portrait on the server; None if Commons is unreachable."""
    try:
        r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=6)
        if r.ok and r.headers.get("content-type", "").startswith("image/"):
            return r.content
    except requests.RequestException:
        pass
    return None


# Rendered last on purpose: the live Wikidata call can be slow, and Streamlit runs the script top
# to bottom, so the other tabs are already drawn while it waits.
# ------------------------------------------------------------------ authors & wikidata
@st.cache_data(ttl=3600, show_spinner=False)
def wikidata_facts(qid: str, show: bool):
    if not re.fullmatch(r"Q\d+", qid):
        raise ValueError(qid)
    # One small sub-select per fact, so the OPTIONALs do not multiply into a cross product.
    query = PREFIXES + f"""SELECT * WHERE {{
  SERVICE <https://query.wikidata.org/sparql> {{
    {{ SELECT (SAMPLE(?b) AS ?birth) (SAMPLE(?dd) AS ?death) (SAMPLE(?img) AS ?image) (SAMPLE(?ds) AS ?description) WHERE {{
        OPTIONAL {{ wd:{qid} wdt:P569 ?b }}
        OPTIONAL {{ wd:{qid} wdt:P570 ?dd }}
        OPTIONAL {{ wd:{qid} wdt:P18 ?img }}
        OPTIONAL {{ wd:{qid} <http://schema.org/description> ?ds FILTER(LANG(?ds) = "en") }} }} }}
    {{ SELECT (GROUP_CONCAT(DISTINCT ?cl; separator=" · ") AS ?citizenship) WHERE {{
        OPTIONAL {{ wd:{qid} wdt:P27 ?c . ?c rdfs:label ?cl FILTER(LANG(?cl) = "en") }} }} }}
    {{ SELECT (GROUP_CONCAT(DISTINCT ?pl; separator=" · ") AS ?birthplace) WHERE {{
        OPTIONAL {{ wd:{qid} wdt:P19 ?p . ?p rdfs:label ?pl FILTER(LANG(?pl) = "en") }} }} }}
    {{ SELECT (GROUP_CONCAT(DISTINCT ?al; separator=" | ") AS ?awards) WHERE {{
        OPTIONAL {{ wd:{qid} wdt:P166 ?aw . ?aw rdfs:label ?al FILTER(LANG(?al) = "en") }} }} }}
  }}
}}"""
    return query, run(query, "graphdb")


with tab_author:
    st.markdown("### Authors linked to Wikidata")
    st.markdown('<span class="muted">50 authors were matched to Wikidata by hand (`owl:sameAs`). '
                "Their birth date, citizenship and awards are not in our CSV — they are fetched live from "
                "Wikidata with a federated <code>SERVICE</code> query through GraphDB.</span>", unsafe_allow_html=True)
    la = linked_authors(MODE)
    a = st.selectbox("Choose an author", list(la.a), format_func=lambda u: la.set_index("a").loc[u, "name"],
                     index=int((la.name == "J.K. Rowling").idxmax()) if (la.name == "J.K. Rowling").any() else 0)
    row = la.set_index("a").loc[a]
    A = iri(a)
    stats = q(f"""SELECT (COUNT(DISTINCT ?e) AS ?editions) (AVG(?rating) AS ?avg) (SUM(?count) AS ?ratings)
       (COUNT(DISTINCT ?hr) AS ?highly) (COUNT(DISTINCT ?l) AS ?langs) WHERE {{
  ?e a lib:BookEdition ; schema:author {A} ; schema:inLanguage ?l ;
     lib:hasRatingSummary/schema:ratingValue ?rating ; lib:hasRatingSummary/schema:ratingCount ?count .
  FILTER(STRSTARTS(STR(?l), "{DATA}"))
  OPTIONAL {{ ?e a lib:HighlyRatedEdition . BIND(?e AS ?hr) }}
}}""", "Author statistics (local graph)").iloc[0]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Editions in our graph", int(stats.editions))
    m2.metric("Average rating", f"{stats.avg:.2f} ★")
    m3.metric("Ratings in total", f"{int(stats.ratings):,}")
    m4.metric("Languages", int(stats.langs))
    if int(stats.highly) > 0:
        st.markdown(f'<span class="chip hermit">Acclaimed author</span> <span class="muted">SWRL rule: '
                    f"{int(stats.highly)} of their editions is a HighlyRatedEdition → AcclaimedAuthor</span>",
                    unsafe_allow_html=True)

    qid = row.wd.rsplit("/", 1)[1]
    st.markdown(f"#### Live from Wikidata · [{qid}]({row.wd})")
    if not GRAPHDB:
        st.info("Wikidata facts need GraphDB (federated SERVICE query). Switch the back end to GraphDB.", icon="🌐")
    else:
        try:
            with st.spinner("Asking Wikidata through GraphDB…"):
                wq, wf = wikidata_facts(qid, True)
            if st.session_state.get("show_sparql"):
                with st.expander("🔍 Federated query"):
                    st.code(wq.strip(), language="sparql")
            w = wf.iloc[0].to_dict() if len(wf) else {}
            pic, info = st.columns([1, 2.6])
            with pic:
                img = fetch_image(str(w["image"]).replace("http://", "https://") + "?width=400") if w.get("image") else None
                if img:
                    st.image(img, width="stretch")
                else:
                    initials = "".join(x[0] for x in row["name"].replace(".", " ").split()[:3])
                    note = "Portrait could not be loaded" if w.get("image") else "No portrait on Wikidata"
                    st.markdown(f'<div class="monogram"><span>{initials}</span><small>{note}</small></div>',
                                unsafe_allow_html=True)
            with info:
                def d(v):
                    return str(v)[:10] if v else "—"
                awards = [x for x in str(w.get("awards") or "").split(" | ") if x]
                st.markdown(f"""<div class="card"><h4>{row['name']}</h4>
<p class="muted">{w.get('description') or ''}</p>
<table class="facts">
<tr><td>Born</td><td>{d(w.get('birth'))} · {w.get('birthplace') or '—'}</td></tr>
<tr><td>Died</td><td>{d(w.get('death'))}</td></tr>
<tr><td>Citizenship</td><td>{w.get('citizenship') or '—'}</td></tr>
</table></div>""", unsafe_allow_html=True)
                st.markdown(f"**Awards ({len(awards)})**<br>{chips(awards, 'soft')}", unsafe_allow_html=True)
        except Exception as ex:  # Wikidata rate limits / network
            st.warning(f"Wikidata did not answer ({type(ex).__name__}). It rate-limits clients; "
                       "wait a minute and try again.", icon="⏳")

    st.markdown("#### Their editions")
    ed = q(f"""SELECT ?e ?title (SAMPLE(STR(?ln)) AS ?language) ?rating ?published WHERE {{
  ?e a lib:BookEdition ; schema:author {A} ; dcterms:title ?title ; schema:inLanguage ?l ;
     lib:hasRatingSummary/schema:ratingValue ?rating .
  ?l rdfs:label ?ln . FILTER(STRSTARTS(STR(?l), "{DATA}"))
  OPTIONAL {{ ?e schema:datePublished ?d }} BIND(SUBSTR(STR(?d), 1, 10) AS ?published)
}} GROUP BY ?e ?title ?rating ?published ORDER BY ?published""", "Author's editions")
    st.dataframe(ed.assign(edition=ed.e.map(short)).drop(columns="e"), hide_index=True, width="stretch",
                 column_config={"rating": st.column_config.NumberColumn("Rating", format="%.2f ★"),
                                "title": "Title", "language": "Language", "published": "Published",
                                "edition": "IRI"})
