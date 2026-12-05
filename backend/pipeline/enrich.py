"""Step 2: look up companies and founders on Wikipedia + Wikidata (secondary enrichment).

Usage (from backend/):  python -m pipeline.enrich "Name 1" "Name 2" ...

Prints, for each name: the matched Wikipedia page, its intro, and Wikidata education (P69),
employers (P108) and founders (P112). The output is for a curator to copy into data/curated/*.json
with the source URLs; nothing is written automatically.
"""

from __future__ import annotations

import json
import sys
from urllib.parse import quote, urlencode

from app.net import Fetcher

WIKI_API = "https://en.wikipedia.org/w/api.php?"
WD_SPARQL = "https://query.wikidata.org/sparql?"


def wiki_lookup(fetcher: Fetcher, name: str) -> dict | None:
    params = {"action": "query", "format": "json", "redirects": 1, "prop": "extracts|pageprops",
              "exintro": 1, "explaintext": 1, "titles": name}
    pages = json.loads(fetcher.get_api(WIKI_API + urlencode(params)).text)["query"]["pages"]
    page = next(iter(pages.values()))
    if "missing" in page:
        return None
    return {
        "title": page["title"],
        "url": "https://en.wikipedia.org/wiki/" + quote(page["title"].replace(" ", "_")),
        "intro": page.get("extract", "")[:900],
        "qid": page.get("pageprops", {}).get("wikibase_item"),
        "disambiguation": "disambiguation" in page.get("pageprops", {}),
    }


def wikidata_facts(fetcher: Fetcher, qid: str) -> dict[str, list[str]]:
    query = f"""
    SELECT ?p ?vLabel WHERE {{
      VALUES ?p {{ wdt:P69 wdt:P108 wdt:P112 wdt:P571 wdt:P159 wdt:P856 }}
      wd:{qid} ?p ?v .
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }}"""
    body = json.loads(fetcher.get_api(WD_SPARQL + urlencode({"query": query, "format": "json"})).text)
    names = {"P69": "educated_at", "P108": "employer", "P112": "founded_by", "P571": "inception",
             "P159": "headquarters", "P856": "website"}
    out: dict[str, list[str]] = {}
    for row in body["results"]["bindings"]:
        key = names[row["p"]["value"].rsplit("/", 1)[-1]]
        out.setdefault(key, []).append(row["vLabel"]["value"])
    return out


def main(names: list[str]) -> None:
    with Fetcher() as fetcher:
        for name in names:
            info = wiki_lookup(fetcher, name)
            if not info or info["disambiguation"]:
                print(f"## {name}: no usable Wikipedia page\n")
                continue
            facts = wikidata_facts(fetcher, info["qid"]) if info["qid"] else {}
            print(f"## {name} -> {info['title']} ({info['url']}, {info['qid']})")
            print(info["intro"])
            for key, values in facts.items():
                print(f"  {key}: {', '.join(sorted(set(values)))}")
            print()


if __name__ == "__main__":
    main(sys.argv[1:])
