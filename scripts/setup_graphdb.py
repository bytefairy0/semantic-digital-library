"""Phase 4 — create the GraphDB repository and load ontology, data and links into it.

GraphDB must be running (http://localhost:7200) and have a licence set. Run from the repo root:
    .venv/bin/python scripts/setup_graphdb.py        (Windows: .venv\\Scripts\\python)

1. Creates the repository `semantic-library` (ruleset OWL2-RL, owl:sameAs reasoning on) if missing.
2. Imports library.owl -> books.ttl -> links_wikidata.ttl, each into its own named graph. A normal
   query sees all of them together. Re-running replaces those three graphs, so nothing is duplicated.
3. Queries the endpoint: triples per graph, inferred triples, and members of each class.
"""
import sys
from pathlib import Path

import requests

BASE = "http://localhost:7200"
REPO = "semantic-library"
ENDPOINT = f"{BASE}/repositories/{REPO}"
GRAPH = "http://example.org/library/graph/"
FILES = [  # order matters: ontology, then data, then links
    ("ontology", "ontology/library.owl", "application/rdf+xml"),
    ("books", "rdf/books.ttl", "text/turtle"),
    ("wikidata-links", "rdf/links_wikidata.ttl", "text/turtle"),
    # Phase 5: classes HermiT infers but OWL2-RL cannot (Short/Long/Recommended/MultiAuthor/NonEnglish...).
    # Produced by scripts/materialise_inferences.py; kept in its own graph so it is clearly "inferred".
    ("hermit-inferences", "rdf/inferred_hermit.ttl", "text/turtle"),
]
PREFIXES = """PREFIX lib: <http://example.org/library#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
"""


def call(method, url, **kw):
    r = requests.request(method, url, timeout=120, **kw)
    if not r.ok:
        sys.exit(f"GraphDB error {r.status_code} on {method} {url}\n  {r.text[:400]}")
    return r


def select(query, infer=True):
    r = call("GET", ENDPOINT, params={"query": PREFIXES + query, "infer": str(infer).lower()},
             headers={"Accept": "application/sparql-results+json"})
    return [{k: v["value"] for k, v in b.items()} for b in r.json()["results"]["bindings"]]


def create_repo():
    if any(r["id"] == REPO for r in call("GET", f"{BASE}/rest/repositories").json()):
        print(f"Repository {REPO}: already exists")
        return
    config = call("GET", f"{BASE}/rest/repositories/default-config/graphdb").json()
    config.update({"id": REPO, "title": "Semantic Digital Library", "type": "graphdb", "location": ""})
    config["params"]["id"]["value"] = REPO
    config["params"]["title"]["value"] = "Semantic Digital Library"
    config["params"]["ruleset"]["value"] = "owl2-rl-optimized"
    config["params"]["disableSameAs"]["value"] = "false"  # we need owl:sameAs for the Wikidata links
    call("POST", f"{BASE}/rest/repositories", json=config)
    print(f"Repository {REPO}: created (OWL2-RL)")


def main():
    try:
        requests.get(f"{BASE}/rest/repositories", timeout=10)
    except requests.ConnectionError:
        sys.exit("GraphDB is not running. Start GraphDB Desktop and wait until http://localhost:7200 opens.")
    create_repo()
    for name, path, mime in FILES:
        if not Path(path).exists():
            sys.exit(f"{path} is missing (links: run scripts/03_link_wikidata.py build first)")
        call("PUT", f"{ENDPOINT}/rdf-graphs/service", params={"graph": GRAPH + name},
             data=Path(path).read_bytes(), headers={"Content-Type": mime})
        n = select(f"SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{GRAPH}{name}> {{ ?s ?p ?o }} }}")[0]["n"]
        print(f"  imported {path}: {n} triples")

    count = "SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }"
    asserted, total = int(select(count, infer=False)[0]["n"]), int(select(count)[0]["n"])
    print(f"Triples: {asserted} asserted, {total} with inference")
    links = select("SELECT ?t (COUNT(DISTINCT ?s) AS ?n) WHERE { GRAPH <%swikidata-links> { ?s owl:sameAs ?w } "
                   "VALUES ?t { lib:Author lib:Language } ?s a ?t } GROUP BY ?t" % GRAPH)
    print("Linked to Wikidata:", ", ".join(f"{r['t'].split('#')[-1]} {r['n']}" for r in links))
    print("Members per class (with inference):")
    for r in select("""SELECT ?c (COUNT(DISTINCT ?x) AS ?n) WHERE { ?x a ?c
                       FILTER(STRSTARTS(STR(?c), STR(lib:))) } GROUP BY ?c ORDER BY ?c"""):
        print(f"  {r['c'].split('#')[-1]:20s} {r['n']}")
    print(f"SPARQL endpoint: {ENDPOINT}")


if __name__ == "__main__":
    main()
