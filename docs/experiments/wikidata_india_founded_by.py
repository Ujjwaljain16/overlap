import json, sys, urllib.parse, urllib.request

Q = """
SELECT ?co ?coLabel ?inception ?website ?founder ?founderLabel ?industryLabel WHERE {
  ?co wdt:P17 wd:Q668 ;
      wdt:P112 ?founder ;
      wdt:P571 ?inception ;
      wdt:P856 ?website .
  ?founder wdt:P31 wd:Q5 .
  FILTER(YEAR(?inception) >= 2008)
  OPTIONAL { ?co wdt:P452 ?industry . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
"""
url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": Q, "format": "json"})
req = urllib.request.Request(url, headers={"User-Agent": "india-startup-outreach-demo/0.1 (educational project)"})
data = json.load(urllib.request.urlopen(req, timeout=60))
rows = data["results"]["bindings"]
cos = {}
for r in rows:
    c = cos.setdefault(r["coLabel"]["value"], {"site": r["website"]["value"], "year": r["inception"]["value"][:4], "founders": set(), "ind": set()})
    c["founders"].add(r["founderLabel"]["value"])
    if "industryLabel" in r:
        c["ind"].add(r["industryLabel"]["value"])
print(len(rows), "rows", len(cos), "companies")
for name, c in sorted(cos.items()):
    print(f"{name} | {c['year']} | {c['site']} | {', '.join(sorted(c['founders']))} | {', '.join(sorted(c['ind']))[:60]}")
