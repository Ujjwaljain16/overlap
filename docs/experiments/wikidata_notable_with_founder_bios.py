import json, urllib.parse, urllib.request

Q = """
SELECT DISTINCT ?co ?coLabel ?inception ?website ?founder ?founderLabel
       (GROUP_CONCAT(DISTINCT ?indLabel; separator="|") AS ?inds)
       (GROUP_CONCAT(DISTINCT ?eduLabel; separator="|") AS ?edus)
       (GROUP_CONCAT(DISTINCT ?empLabel; separator="|") AS ?emps)
WHERE {
  { ?co wdt:P17 wd:Q668 } UNION { ?co wdt:P159 ?hq . ?hq wdt:P17 wd:Q668 }
  ?co wdt:P112 ?founder ; wdt:P571 ?inception .
  ?founder wdt:P31 wd:Q5 .
  FILTER(YEAR(?inception) >= 2006)
  FILTER NOT EXISTS { ?co wdt:P576 ?dissolved }
  ?article schema:about ?co ; schema:isPartOf <https://en.wikipedia.org/> .
  OPTIONAL { ?co wdt:P856 ?website }
  OPTIONAL { ?co wdt:P452 ?ind . ?ind rdfs:label ?indLabel FILTER(LANG(?indLabel)="en") }
  OPTIONAL { ?founder wdt:P69 ?edu . ?edu rdfs:label ?eduLabel FILTER(LANG(?eduLabel)="en") }
  OPTIONAL { ?founder wdt:P108 ?emp . ?emp rdfs:label ?empLabel FILTER(LANG(?empLabel)="en") }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
GROUP BY ?co ?coLabel ?inception ?website ?founder ?founderLabel
"""
url = "https://query.wikidata.org/sparql"
body = urllib.parse.urlencode({"query": Q, "format": "json"}).encode()
req = urllib.request.Request(url, data=body, headers={"User-Agent": "india-startup-outreach-demo/0.1 (educational project)", "Content-Type": "application/x-www-form-urlencoded"})
data = json.load(urllib.request.urlopen(req, timeout=90))
rows = data["results"]["bindings"]
cos = {}
for r in rows:
    c = cos.setdefault(r["coLabel"]["value"], {"site": r.get("website", {}).get("value", ""), "year": r["inception"]["value"][:4], "f": [], "ind": r["inds"]["value"]})
    c["f"].append((r["founderLabel"]["value"], r["edus"]["value"][:60], r["emps"]["value"][:40]))
print(len(rows), "rows", len(cos), "companies")
withedu = sum(1 for c in cos.values() if any(f[1] for f in c["f"]))
print("companies with a founder education:", withedu)
for name, c in sorted(cos.items()):
    print(f"{name} | {c['year']} | {c['site'][:35]} | {c['ind'][:40]} | " + "; ".join(f"{n} [{e}] [{m}]" for n, e, m in c["f"]))
