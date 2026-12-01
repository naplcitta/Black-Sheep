# Black Sheep

Endless trivia where the rarest valid answer wins. Follow the herd, or be the black sheep.

Every prompt has dozens of right answers. Give one that is true but that hardly anyone else would think of. Your answer is a sheep breaking out of the pen: the rarer the answer, the farther it runs.

| Level | Points | Share of people who give that answer |
| --- | --- | --- |
| Herd | 5 | 10% or more |
| Stray | 15 | 4 to 10% |
| Wanderer | 30 | 1.5 to 4% |
| Lone Ram | 45 | 0.5 to 1.5% |
| Black Sheep | 65 | 0.15 to 0.5% |
| Silver Fleece | 85 | 0.04 to 0.15% |
| Golden Fleece | 100 | under 0.04% (about 1 in 2,500) |

## What's in it

- 91 prompts with over 100,000 valid answers between them, built from Wikidata and dictionary data, so real answers are accepted, not just the popular ones
- Wrong answers are rejected with a "Not found" and a shake, and you keep guessing until time runs out
- Close spellings get a "Did you mean" check, and plurals, doubled letters and small typos are accepted
- A big 5 to 1 countdown in the last five seconds
- Seven levels from Herd to Golden Fleece, with only genuinely obscure answers reaching the top
- The best Golden Fleece answers revealed after every prompt, plus a searchable full answer key
- Sets of 7 with auto next, streaks and a running flock of every sheep you have earned
- Installable on your phone and playable offline

## Install it on your phone

- **iPhone (Safari):** open the site, tap Share, then Add to Home Screen
- **Android (Chrome):** open the site and tap Install in the header, or use the menu and Add to Home Screen

## Run it locally

It is a static site with no build step:

```bash
python3 -m http.server 8000
```

Then open http://localhost:8000. Offline support only switches on over HTTPS.

## Files

- `index.html` the whole game
- `data/index.json` the list of prompts, and `data/q/<id>.json` the full answer key for each one
- `tools/curated.txt` hand-tuned popularity numbers for the common answers to every prompt
- `tools/build.py` builds `data/` from Wikidata and dictionary data
- `sw.js` offline cache
- `manifest.webmanifest` and `icons/` for installing as an app
- `.github/workflows/pages.yml` deploys to GitHub Pages on every push to `main`

## Where the answers come from

Each prompt's answer key is built to include every valid answer, not just the popular ones:

- **Wikidata** supplies complete lists: every dog breed, cheese, bird and mammal species (common and scientific names), comune of Italy, Juventus player, Scorsese film, board game and more, with their alternate names
- **Dictionary data** (the `english-words` and `pronouncing` packages) supplies every real word ending in "-ology" and every true rhyme for the rhyme prompts
- **Closed sets** (planets, countries, Greek letters, US presidents and so on) are complete hand lists

Rarity: the common answers use the hand-tuned numbers in `tools/curated.txt`. Every other answer is ranked by how widely known it is (the number of Wikipedia language editions covering it, or word frequency for words) and placed on a scale from about 1 in 80 people down to about 1 in 30,000.

To rebuild after editing `tools/curated.txt` or `tools/build.py`:

```bash
pip install pronouncing wordfreq english-words
python3 tools/build.py
```

Query results are cached in `tools/cache/`, so reruns are fast. Delete that folder to pull fresh data.
