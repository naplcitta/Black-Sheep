"""Build the Black Sheep answer data.

For each prompt in curated.txt this pulls every valid answer it can find from
Wikidata or dictionary data, merges in the hand-tuned popularity numbers from
curated.txt, and estimates how rare every other answer is.

Output: ../data/index.json and ../data/q/<id>.json
Raw query results are cached in tools/cache so reruns are cheap.

Run:  python3 tools/build.py            (all prompts)
      python3 tools/build.py dog cheese (only prompts containing these words)
"""
import json, os, re, sys, unicodedata
import wd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(HERE, "cache")
OUT = os.path.join(ROOT, "data")

# ---------- where clauses ----------
def cls(q):
    """Instances of a class (or its subclasses) plus the subclasses themselves."""
    return f"{{ ?item wdt:P31/wdt:P279* wd:{q} }} UNION {{ ?item wdt:P279+ wd:{q} }}"

def inst(q):
    return f"?item wdt:P31/wdt:P279* wd:{q} ."

FILM = "?item wdt:P31/wdt:P279* wd:Q11424 ."

# kind: 'wd' (labels and aliases), 'taxon' (English common names, scientific name as alias)
SPECS = {
    "Name a pasta shape": {"where": cls("Q178"), "ban": ["pasta"]},
    "Name a type of cheese": {"where": cls("Q10943"), "ban": ["cheese"]},
    "Name an Italian dessert": {"where": f"{{ {cls('Q182940')} }} ?item wdt:P495 wd:Q38 .", "ban": ["dessert"]},
    "Name a fruit": {"where": cls("Q3314483"), "ban": ["fruit"]},
    "Name a vegetable": {"where": cls("Q11004"), "ban": ["vegetable"]},
    "Name a herb or spice": {"where": f"{{ {cls('Q42527')} }} UNION {{ {cls('Q207123')} }}", "ban": ["herb", "spice"]},
    "Name a cocktail": {"where": cls("Q134768"), "ban": ["cocktail"]},
    "Name a breed of dog": {"where": "?item wdt:P31 wd:Q39367 .", "ban": ["dog", "dog breed"]},
    "Name a bird": {"kind": "taxon", "where": "?item wdt:P171+ wd:Q5113 .", "need_common": True, "ban": ["bird"]},
    "Name a mammal": {"kind": "taxon", "where": "?item wdt:P171+ wd:Q7377 .", "need_common": True, "ban": ["mammal"]},
    "Name a type of shark": {"kind": "taxon", "where": "?item wdt:P171+ wd:Q7372 .", "ban": ["shark"]},
    "Name an insect": {"kind": "taxon", "split": ["Q28319", "Q22671", "Q70862", "Q25740", "Q27191", "Q25309", "Q19570", "Q25433", "Q131085", "Q8063", "Q131072", "Q130938", "Q132242"], "need_common": True, "ban": ["insect"]},
    "Name a dinosaur": {"kind": "taxon", "where": "?item wdt:P31 wd:Q23038290 ; wdt:P105 wd:Q34740 ; wdt:P171+ wd:Q430 .", "ban": ["dinosaur"]},
    "Name a mythical creature": {"where": cls("Q2239243"), "ban": ["mythical creature", "legendary creature"]},
    "Name a Canadian city or town": {"wheres": ["?item wdt:P17 wd:Q16 ; wdt:P1082 ?pop .", "?item wdt:P17 wd:Q16 ; wdt:P31 ?t . VALUES ?t { wd:Q532 wd:Q5084 wd:Q17343829 wd:Q3957 wd:Q515 wd:Q1549591 wd:Q486972 wd:Q15284 }"], "drop": r"\b(county|counties|district|regional municipality|region|division|province|territory|canada)\b"},
    "Name a city in Italy": {"where": "?item wdt:P31 wd:Q747074 ."},
    "Name a Roman emperor": {"where": "?item wdt:P39 wd:Q842606 ."},
    "Name a Greek god or goddess": {"where": inst("Q22989102")},
    "Name a word that ends in \"-ology\"": {"kind": "ology"},
    "Name a word that rhymes with \"cat\"": {"kind": "rhyme", "word": "cat"},
    "Name a word that rhymes with \"day\"": {"kind": "rhyme", "word": "day"},
    "Name a film directed by Martin Scorsese": {"where": "?item wdt:P57 wd:Q41148 ."},
    "Name a Christopher Nolan film": {"where": "?item wdt:P57 wd:Q25191 ."},
    "Name a film that won the Oscar for Best Picture": {"where": "?item wdt:P166 wd:Q102427 . " + FILM},
    "Name a character from The Simpsons": {"where": "?item wdt:P1441 wd:Q886 ."},
    "Name a character from Friends": {"where": "?item wdt:P1441 wd:Q79784 ."},
    "Name a musical instrument": {"where": "?item wdt:P279+ wd:Q34379 .", "maxwords": 4, "drop": r"\b(with|without|for)\b|,|soprano|tenor|baritone|contralto|mezzo|voice|speaker|headphone|buds|earphone|earbud|monitor|amplifier|microphone", "ban": ["musical instrument", "instrument"]},
    "Name an Italian singer or band": {"where": "{ ?item wdt:P106 ?occ . VALUES ?occ { wd:Q177220 wd:Q488205 wd:Q2252262 wd:Q639669 } ?item wdt:P27 wd:Q38 } UNION { ?item wdt:P31 ?t . VALUES ?t { wd:Q215380 wd:Q5741069 } ?item wdt:P495 wd:Q38 }", "cap": 15000},
    "Name a dance style": {"where": "{ ?item wdt:P31 wd:Q107357104 } UNION { ?item wdt:P279+ wd:Q11639 }", "ban": ["dance"]},
    "Name a Juventus player, past or present": {"where": "?item wdt:P54 wd:Q1422 ; wdt:P31 wd:Q5 ."},
    "Name a player who has won the Ballon d'Or": {"where": "?item wdt:P166 wd:Q166177 ."},
    "Name a kitchen utensil": {"where": cls("Q3773693"), "ban": ["kitchen utensil", "utensil"]},
    "Name a board game": {"where": inst("Q131436"), "ban": ["board game"]},
    "Name a social media app or site, past or present": {"where": inst("Q3220391")},
    "Name a car brand": {"where": f"{{ {inst('Q10429667')} }} UNION {{ {inst('Q786820')} }}"},
    "Name a fast food chain": {"where": inst("Q18509232")},
    "Name a famous painter": {"where": "?item wdt:P106 wd:Q1028181 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 12)", "cap": 15000},
    "Name a superhero": {"where": "{ ?item wdt:P31/wdt:P279* wd:Q188784 } UNION { ?item wdt:P106 wd:Q188784 }", "ban": ["superhero"]},
    "Name a sport": {"where": "{ ?item wdt:P31 wd:Q31629 } UNION { ?item wdt:P279 wd:Q349 }", "maxwords": 5, "drop": r"\bin\b|\d|championship|\bcup\b|league|season|tournament|video game|\bof\b|game forcing", "ban": ["sport"], "cap": 15000},
    "Name a colour": {"where": inst("Q1075"), "ban": ["color", "colour"]},
    "Name a type of bread": {"where": cls("Q7802"), "ban": ["bread"]},
    "Name a Star Wars character": {"where": f"{{ {inst('Q33125444')} }} UNION {{ ?item wdt:P1080 wd:Q19786052 ; wdt:P31/wdt:P279* wd:Q95074 }}"},
    "Name a video game console": {"where": cls("Q8076"), "ban": ["video game console"]},
    "Name a piece of furniture": {"where": "?item wdt:P279+ wd:Q14745 .", "maxwords": 4, "ban": ["furniture"]},
    "Name a type of shoe": {"where": "{ ?item wdt:P279+ wd:Q22676 } UNION { ?item wdt:P279+ wd:Q161928 }", "maxwords": 4, "ban": ["shoe", "footwear"]},
    "Name a gemstone": {"where": cls("Q83437"), "ban": ["gemstone", "gem"]},
    "Name a programming language": {"where": inst("Q9143"), "ban": ["programming language"]},
    "Name a famous scientist": {"wheres": ["?item wdt:P106 wd:Q901 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)", "?item wdt:P106 wd:Q169470 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)", "?item wdt:P106 wd:Q593644 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)", "?item wdt:P106 wd:Q864503 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)", "?item wdt:P106 wd:Q170790 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)", "?item wdt:P106 wd:Q11063 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)", "?item wdt:P106 wd:Q520549 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)", "?item wdt:P106 wd:Q350979 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)", "?item wdt:P106 wd:Q2374149 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)", "?item wdt:P106 wd:Q205375 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)", "?item wdt:P106 wd:Q1650915 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)", "?item wdt:P106 wd:Q3055126 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)", "?item wdt:P106 wd:Q11900058 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)", "?item wdt:P106 wd:Q13416354 ; wikibase:sitelinks ?s0 . FILTER(?s0 >= 20)"], "cap": 15000},
    "Name a chocolate bar or candy": {"where": f"{{ {cls('Q1361086')} }} UNION {{ {cls('Q185583')} }}", "ban": ["candy", "chocolate bar"]},
    "Name an item of clothing": {"where": "?item wdt:P279+ wd:Q11460 .", "maxwords": 4, "ban": ["clothing", "clothes"], "cap": 15000},
}

# ---------- helpers ----------
def norm(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace("&", " and ")
    s = re.sub(r"['`.’]", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    s = re.sub(r"^(the|a|an) ", "", s)
    return s.replace(" ", "")

def clean(name):
    name = re.sub(r"\s*\([^)]*\)\s*$", "", name.strip())
    if not name or len(name) > 60 or re.fullmatch(r"Q\d+", name):
        return None
    if not re.search(r"[A-Za-z]", name):
        return None
    if name[0].islower():
        name = name[0].upper() + name[1:]
    return name

def qid(prompt):
    h = 5381
    for c in prompt:
        h = ((h << 5) + h + ord(c)) & 0xFFFFFFFF
    n, out = h, ""
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    while True:
        n, r = divmod(n, 36)
        out = digits[r] + out
        if n == 0:
            break
    return "q" + out

def cached(slug, fn):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, slug + ".json")
    if os.path.exists(path):
        return json.load(open(path))
    data = fn()
    json.dump(data, open(path, "w"))
    return data

# ---------- fetchers: return {key: {"names": [primary, ...aliases], "fame": number}} ----------
def item_ids(where, slug, timeout=120):
    q = f"SELECT DISTINCT ?item WHERE {{ {where} }}"
    rows = cached(slug + "-ids", lambda: wd.sparql(q, timeout=timeout))
    return [r["item"]["value"].rsplit("/", 1)[1] for r in rows]

def names_for(ids, slug, taxon=False, batch=400):
    rows = []
    for i in range(0, len(ids), batch):
        vals = " ".join("wd:" + x for x in ids[i:i + batch])
        common = '{ ?item wdt:P1843 ?name BIND(1 AS ?m) FILTER(LANG(?name) = "en") } UNION' if taxon else ""
        lab = "0" if taxon else "1"
        q = f"""SELECT ?item ?name ?m ?sl WHERE {{
          VALUES ?item {{ {vals} }}
          ?item wikibase:sitelinks ?sl .
          {common}
          {{ ?item rdfs:label ?name BIND({lab} AS ?m) FILTER(LANG(?name) = "en") }}
          UNION {{ ?item skos:altLabel ?name BIND(0 AS ?m) FILTER(LANG(?name) = "en") }}
        }}"""
        rows += cached(f"{slug}-n{i // batch}", lambda q=q: wd.sparql(q, timeout=120))
    return rows

def fetch_wd(spec, slug):
    if "wheres" in spec:
        ids = []
        for i, w in enumerate(spec["wheres"]):
            try:
                ids += item_ids(w, f"{slug}-w{i}", timeout=180)
            except Exception as e:
                print(f"  skipped part {i} of {slug}: {e}", flush=True)
        if not ids:
            raise RuntimeError("no parts loaded")
        ids = list(dict.fromkeys(ids))
    else:
        ids = item_ids(spec["where"], slug)
    return rows_to_items(names_for(ids, slug))

def fetch_taxon(spec, slug):
    parts = spec.get("split")
    need = '?item wdt:P1843 ?cn0 . FILTER(LANG(?cn0) = "en")' if spec.get("need_common") else ""
    wheres = [f"?item wdt:P171+ wd:{p} . {need}" for p in parts] if parts else [spec["where"] + " " + need]
    ids = []
    for i, w in enumerate(wheres):
        try:
            ids += item_ids(w, f"{slug}-{i}", timeout=180)
        except Exception as e:
            if not parts:
                raise
            print(f"  skipped part {i} of {slug}: {e}", flush=True)
    ids = list(dict.fromkeys(ids))
    return rows_to_items(names_for(ids, slug, taxon=True))

def rows_to_items(rows):
    items = {}
    for r in rows:
        it = items.setdefault(r["item"]["value"], {"primary": [], "alias": [], "fame": int(r["sl"]["value"])})
        n = clean(r["name"]["value"])
        if n:
            (it["primary"] if r["m"]["value"] == "1" else it["alias"]).append(n)
    out = {}
    for uri, it in items.items():
        names = list(dict.fromkeys(it["primary"] + it["alias"]))
        if names:
            out[uri] = {"names": names, "fame": it["fame"]}
    return out

def fetch_ology(spec, slug):
    from english_words import get_english_words_set
    from wordfreq import zipf_frequency
    words = sorted(w for w in get_english_words_set(["web2"], lower=True) if w.endswith("ology") and len(w) > 5)
    return {w: {"names": [w.capitalize()], "fame": zipf_frequency(w, "en") * 20} for w in words}

def fetch_rhyme(spec, slug):
    """Every real word whose sound from its last stressed vowel matches the target word."""
    import pronouncing
    from wordfreq import top_n_list, zipf_frequency
    pronouncing.init_cmu()
    from english_words import get_english_words_set
    vocab = set(top_n_list("en", 200000)) & get_english_words_set(["web2", "gcide"], lower=True, alpha=True)
    def tail(ph):
        p = ph.split()
        idx = max((i for i, x in enumerate(p) if x[-1] in "12"), default=0)
        return " ".join(x.rstrip("012") for x in p[idx:])
    targets = {tail(ph) for ph in pronouncing.phones_for_word(spec["word"])}
    out = {}
    for w, ph in pronouncing.pronunciations:
        w = w.split("(")[0].lower()
        if w == spec["word"] or len(w) < 3 or not w.isalpha() or w not in vocab or w in out:
            continue
        if tail(ph) in targets and zipf_frequency(w, "en") >= 1.5:
            out[w] = {"names": [w.capitalize()], "fame": zipf_frequency(w, "en") * 20}
    return out

# ---------- rarity ----------
# Unlisted answers: ranked by fame, the best known get P_TOP (about 1 in 33 people),
# the least known P_LOW (about 1 in 12,500). CURVE > 1 keeps most of them in the middle
# levels so only genuinely obscure answers reach Silver or Golden Fleece.
P_TOP, P_LOW, CURVE = 3.0, 0.008, 2.2

def build_prompt(cat, prompt, curated):
    spec = SPECS.get(prompt)
    found = {}
    if spec:
        slug = re.sub(r"[^a-z0-9]+", "-", prompt.lower()).strip("-")[:60]
        kind = spec.get("kind", "wd")
        found = {"wd": fetch_wd, "taxon": fetch_taxon, "ology": fetch_ology, "rhyme": fetch_rhyme}[kind](spec, slug)
        ban = {norm(b) for b in spec.get("ban", [])}
        drop = re.compile(spec["drop"], re.I) if spec.get("drop") else None
        maxw = spec.get("maxwords", 99)
        def ok(n):
            return len(n.split()) <= maxw and not (drop and drop.search(n))
        for v in found.values():
            v["names"] = [n for n in v["names"] if ok(n)]
        found = {k: v for k, v in found.items() if v["names"]}
        found = {k: v for k, v in found.items() if norm(v["names"][0]) not in ban}
        for v in found.values():
            v["names"] = [n for n in v["names"] if norm(n) not in ban and norm(n)]
        found = {k: v for k, v in found.items() if v["names"]}
        cap = spec.get("cap")
        if cap and len(found) > cap:
            found = dict(sorted(found.items(), key=lambda kv: -kv[1]["fame"])[:cap])

    # curated answers first: they set the popularity of the common answers
    answers = []
    taken = {}
    for c in curated:
        a = {"names": list(c["names"]), "p": c["p"]}
        answers.append(a)
        for n in a["names"]:
            taken.setdefault(norm(n), a)
    extra = []
    for v in found.values():
        hit = next((taken[norm(n)] for n in v["names"] if norm(n) in taken), None)
        if hit:
            for n in v["names"]:
                if norm(n) not in taken and len(hit["names"]) < 12:
                    hit["names"].append(n)
                    taken[norm(n)] = hit
            continue
        names = [n for n in v["names"] if norm(n) not in taken]
        if not names:
            continue
        a = {"names": names[:8], "fame": v["fame"]}
        for n in a["names"]:
            taken[norm(n)] = a
        extra.append(a)
    extra.sort(key=lambda a: -a["fame"])
    n = len(extra)
    for i, a in enumerate(extra):
        r = i / (n - 1) if n > 1 else 1
        a["p"] = round(P_TOP * (P_LOW / P_TOP) ** (r ** CURVE), 4)
        del a["fame"]
    answers += extra
    return {"id": qid(prompt), "c": cat, "p": prompt, "a": [[a["names"][0], a["p"]] + ([a["names"][1:]] if len(a["names"]) > 1 else []) for a in answers]}

def read_curated():
    out = []
    for line in open(os.path.join(HERE, "curated.txt"), encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        cat, prompt, rest = line.split(" ~ ")
        ans = []
        for x in rest.split(" | "):
            i = x.rfind("=")
            ans.append({"names": x[:i].split("/"), "p": float(x[i + 1:])})
        out.append((cat, prompt, ans))
    return out

def main():
    only = [w.lower() for w in sys.argv[1:]]
    os.makedirs(os.path.join(OUT, "q"), exist_ok=True)
    index = []
    for cat, prompt, curated in read_curated():
        if only and not any(w in prompt.lower() for w in only):
            continue
        try:
            q = build_prompt(cat, prompt, curated)
        except Exception as e:
            print(f"FAILED {prompt}: {e}", flush=True)
            continue
        json.dump(q, open(os.path.join(OUT, "q", q["id"] + ".json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        index.append({"id": q["id"], "c": cat, "p": prompt, "n": len(q["a"])})
        print(f"{len(q['a']):>6}  {prompt}", flush=True)
    path = os.path.join(OUT, "index.json")
    if only and os.path.exists(path):
        old = {x["id"]: x for x in json.load(open(path, encoding="utf-8"))}
        old.update({x["id"]: x for x in index})
        order = [qid(p) for _, p, _ in read_curated()]
        index = [old[i] for i in order if i in old]
    json.dump(index, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("total answers:", sum(x["n"] for x in index), "prompts:", len(index))

if __name__ == "__main__":
    main()
