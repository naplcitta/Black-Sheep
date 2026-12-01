# Black Sheep

Endless trivia where the rarest valid answer wins. Follow the herd, or be the black sheep.

Every prompt has dozens of right answers. Give one that is true but that hardly anyone else would think of. Your answer is a sheep breaking out of the pen: the rarer the answer, the farther it runs.

| Sheep | Points | How rare |
| --- | --- | --- |
| Herd | 10 | 15% of people or more say it |
| Stray | 30 | 5 to 15% |
| Wanderer | 60 | 1.5 to 5% |
| Black Sheep | 85 | 0.3 to 1.5% |
| Golden Sheep | 100 | under 0.3% |

## What's in it

- 97 hand-built prompts with full answer keys and rarity estimates, plus about 2,970 twist versions ("Starts with P", "Exactly 6 letters", "No letter E anywhere") for 3,000+ prompts in total
- The 3 nichest answers revealed after every prompt
- Forgiving spelling: plurals, doubled letters and small typos are accepted, and near misses get a "Did you mean" check
- Sets of 7 with auto next, a 30 second timer, streaks and a running flock of every sheep you have earned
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
- `bank.txt` the question bank, one prompt per line: `Category ~ Prompt ~ Answer/alias=percent | ...`
- `sw.js` offline cache
- `manifest.webmanifest` and `icons/` for installing as an app
- `.github/workflows/pages.yml` deploys to GitHub Pages on every push to `main`

## Adding questions

Add a line to `bank.txt`. The number after each answer is the estimated percent of people who would give it. Twists are generated automatically from any prompt with 14 or more answers.

Rarity numbers are estimates, not survey data.
