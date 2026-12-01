"""Small polite client for Wikidata (search, entities, SPARQL) with backoff on 429/5xx."""
import json, time, http.client, urllib.request, urllib.parse, urllib.error

UA = "BlackSheepGame/1.0 (https://github.com/naplcitta/Black-Sheep) data build"
_last = [0.0]

def _get(url, accept="application/json", tries=6, gap=1.2, timeout=90, data=None):
    for i in range(tries):
        wait = gap - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": accept})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode('utf-8', 'replace'), strict=False)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                ra = e.headers.get("Retry-After")
                time.sleep(int(ra) if ra and ra.isdigit() else 5 * (i + 1))
                continue
            raise
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ValueError, ConnectionError, OSError):
            time.sleep(5 * (i + 1))
    raise RuntimeError("gave up: " + url[:120])

def search(term, limit=3):
    u = "https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode({"action": "wbsearchentities", "search": term, "language": "en", "format": "json", "limit": limit})
    return _get(u)["search"]

def sparql(query, timeout=90):
    body = urllib.parse.urlencode({"query": query, "format": "json"}).encode()
    return _get("https://query.wikidata.org/sparql", accept="application/sparql-results+json", gap=1.5, timeout=timeout, tries=3, data=body)["results"]["bindings"]
