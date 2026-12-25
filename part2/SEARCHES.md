# FASTEST WAY (read this first)

## One-time setup (3 minutes)
1. In Chrome, install **SingleFile** from the Chrome Web Store, then pin it (puzzle icon → pin).
2. Right-click the SingleFile icon → **Options** → **File name** → set *template* to
   `astrolaabh_reddit/{page-title}.html` → close. Pages now save to `~/Downloads/astrolaabh_reddit/`,
   which `parse_saved.py` reads automatically.

## Each batch (5–7 minutes, about 20 threads)
1. Open the next link below. Results are **sorted by most comments**, so the best threads are on top.
2. **Cmd+click** the titles of the first ~20 results that are about buying or wearing a gemstone.
   Skip anything that says "submitted 5 years ago" or older, and anything off-topic.
3. Right-click the SingleFile icon → **Save all tabs**. Wait until the tab icons stop spinning.
4. Right-click the search tab → **Close other tabs**. Next link.

After 3 batches, run `python parse_saved.py` from `~/astrolaabh/part2` to check the counts.
Target: about 150–200 threads and 1,500+ comments. Prefer threads where people describe **their own** situation (what they were going through) and **what happened after wearing**.

| Batch | Focus | Search (sorted by comments) |
|---|---|---|
| 1 | Life change: Neelam | https://old.reddit.com/search?q=neelam+experience+OR+%22after+wearing%22&sort=comments&t=all |
| 2 | Life change: blue sapphire | https://old.reddit.com/search?q=%22blue+sapphire%22+%22changed+my+life%22+OR+experience+astrology&sort=comments&t=all |
| 3 | Life change: any gemstone | https://old.reddit.com/search?q=gemstone+%22changed+my+life%22+OR+%22my+experience%22+astrology&sort=comments&t=all |
| 4 | Pukhraj / yellow sapphire experience | https://old.reddit.com/search?q=pukhraj+OR+%22yellow+sapphire%22+experience+OR+%22after+wearing%22&sort=comments&t=all |
| 5 | Ruby / emerald experience | https://old.reddit.com/search?q=ruby+OR+emerald+OR+panna+OR+manik+astrology+experience&sort=comments&t=all |
| 6 | Suffering: Sade Sati / Saturn | https://old.reddit.com/search?q=%22sade+sati%22+OR+%22shani+mahadasha%22+gemstone+OR+neelam&sort=comments&t=all |
| 7 | Suffering: career, job, money | https://old.reddit.com/search?q=gemstone+astrologer+career+OR+job+OR+business+OR+money&sort=comments&t=all |
| 8 | Suffering: marriage, relationships, health | https://old.reddit.com/search?q=gemstone+astrologer+marriage+OR+relationship+OR+health&sort=comments&t=all |
| 9 | Didn't work / side effects / regret | https://old.reddit.com/search?q=gemstone+%22did+not+work%22+OR+%22side+effects%22+OR+%22not+suit%22+OR+%22waste+of+money%22&sort=comments&t=all |
| 10 | Buying: where, sellers, price | https://old.reddit.com/search?q=neelam+OR+pukhraj+OR+gemstone+buy+india+jeweller+OR+gempundit+OR+price&sort=comments&t=all |
| 11 | Buying: certificate, fake, lab | https://old.reddit.com/search?q=gemstone+india+certificate+OR+fake+OR+lab+OR+treated&sort=comments&t=all |
| 12 | Recent (2026) | https://old.reddit.com/search?q=neelam+OR+pukhraj+OR+gemstone+astrology&sort=new&t=year |

---|---|
| 1 | https://old.reddit.com/search?q=neelam&sort=comments&t=all |
| 2 | https://old.reddit.com/search?q=blue+sapphire+astrology&sort=comments&t=all |
| 3 | https://old.reddit.com/search?q=pukhraj+OR+%22yellow+sapphire%22+astrology&sort=comments&t=all |
| 4 | https://old.reddit.com/search?q=gemstone+astrologer&sort=comments&t=all |
| 5 | https://old.reddit.com/search?q=ruby+OR+manik+OR+emerald+OR+panna+astrology&sort=comments&t=all |
| 6 | https://old.reddit.com/r/vedicastrology/search?q=gemstone+OR+sapphire&restrict_sr=on&sort=comments&t=all |
| 7 | https://old.reddit.com/search?q=gemstone+india+certificate+OR+fake+OR+jeweller&sort=comments&t=all |
| 8 | https://old.reddit.com/search?q=%22after+wearing%22+gemstone+OR+sapphire+OR+pukhraj&sort=comments&t=all |
| 9 | https://old.reddit.com/search?q=do+gemstones+work+astrology&sort=comments&t=all |
| 10 | https://old.reddit.com/search?q=neelam+OR+pukhraj+OR+gemstone&sort=new&t=year (recent 2026 threads) |

---

# Part 2: manual Reddit collection guide

Goal: about 120 threads (stretch 200) and 1,500+ comments, Dec 2021 to Dec 2026, about buying or
wearing Neelam, Pukhraj, Ruby (Manik) or Emerald (Panna). Include both **before buying** (choosing,
worries, prices, sellers, astrologer advice) and **after buying** (how it felt, what happened, regrets).

## How to save a thread (about 30 seconds each)

1. Open the thread on **old.reddit.com**: change `www.reddit.com` to `old.reddit.com` in the address.
   Old Reddit shows all comments on one page, so you get far more comments per save.
2. If a thread shows "load more comments", click it once or twice for big threads (optional).
3. Press **Cmd+S** → Format: **Webpage, HTML Only** (Chrome) or **Page Source** (Safari).
4. Save into `~/astrolaabh/part2/manual/` (keep the suggested file name).
5. Every 20–30 saves, run `python parse_saved.py` to see your progress.

**Keep** a thread if it is about buying, choosing, checking, pricing, wearing or experiencing one of
the four stones (or astrological gemstones in general), and posted Dec 2021 or later.
**Skip** seller adverts, pure "what is this rock?" photos with no discussion, and jewellery-only
fashion posts with no buying/astrology angle.

## Fastest: search inside the subreddits (click, then sort as shown)

Note: r/IndianAstrology has been banned (checked 24 Dec 2026). If any other link shows a banned or
private subreddit, skip it and note its name: it goes in the memo's method section.

Each link opens a subreddit search on old.reddit. Open the promising threads in new tabs.

| # | Search | Link |
|---|---|---|
| 1 | All of Reddit: "gemstone astrologer" (shows which subs are active) | https://old.reddit.com/search?q=gemstone+astrologer&sort=relevance&t=all |
| 2 | All of Reddit: "neelam" | https://old.reddit.com/search?q=neelam&sort=relevance&t=all |
| 3 | All of Reddit: "pukhraj OR panna OR manik" | https://old.reddit.com/search?q=pukhraj+OR+panna+OR+manik&sort=relevance&t=all |
| 4 | r/vedicastrology "gemstone" | https://old.reddit.com/r/vedicastrology/search?q=gemstone&restrict_sr=on&sort=relevance&t=all |
| 5 | r/vedicastrology "blue sapphire" | https://old.reddit.com/r/vedicastrology/search?q=blue+sapphire&restrict_sr=on&sort=relevance&t=all |
| 6 | r/vedicastrology "yellow sapphire OR ruby OR emerald" | https://old.reddit.com/r/vedicastrology/search?q=yellow+sapphire+OR+ruby+OR+emerald&restrict_sr=on&sort=relevance&t=all |
| 7 | r/Jyotish "gemstone" | https://old.reddit.com/r/Jyotish/search?q=gemstone&restrict_sr=on&sort=relevance&t=all |
| 8 | r/gemstones "neelam OR astrology" | https://old.reddit.com/r/gemstones/search?q=neelam+OR+astrology+OR+astrologer&restrict_sr=on&sort=relevance&t=all |
| 9 | r/gemstones "India certificate" | https://old.reddit.com/r/gemstones/search?q=india+certificate&restrict_sr=on&sort=relevance&t=all |
| 10 | r/india "gemstone" | https://old.reddit.com/r/india/search?q=gemstone&restrict_sr=on&sort=relevance&t=all |
| 11 | r/AskIndia "gemstone OR neelam" | https://old.reddit.com/r/AskIndia/search?q=gemstone+OR+neelam+OR+pukhraj&restrict_sr=on&sort=relevance&t=all |
| 12 | r/indiasocial "gemstone ring astrologer" | https://old.reddit.com/r/indiasocial/search?q=gemstone+astrologer&restrict_sr=on&sort=relevance&t=all |
| 13 | r/jaipur "gemstone" (Jaipur is India's gem hub) | https://old.reddit.com/r/jaipur/search?q=gemstone&restrict_sr=on&sort=relevance&t=all |
| 14 | All of Reddit: "after wearing neelam" | https://old.reddit.com/search?q=%22after+wearing%22+neelam&sort=relevance&t=all |
| 15 | All of Reddit: "gemstone not suiting" | https://old.reddit.com/search?q=gemstone+suit+astrologer&sort=relevance&t=all |

Tip: if a search shows many good threads, also try **sort=new** (change `sort=relevance` to `sort=new`
in the link) to catch 2025–2026 posts.

## Google searches (catch threads Reddit's search misses)

Paste into Google, then use **Tools → Any time → Custom range: 1 Dec 2021 to today**.

1. `site:reddit.com neelam buy`
2. `site:reddit.com "blue sapphire" astrologer india`
3. `site:reddit.com pukhraj OR "yellow sapphire" astrologer`
4. `site:reddit.com ruby OR manik astrology gemstone india`
5. `site:reddit.com emerald OR panna astrology wear`
6. `site:reddit.com gemstone certificate fake india`
7. `site:reddit.com where to buy gemstone india jaipur`
8. `site:reddit.com gempundit OR "khanna gems" OR navratan OR "rashi ratan" OR gemkari`
9. `site:reddit.com tanishq OR "local jeweller" gemstone astrology`
10. `site:reddit.com "after wearing" sapphire OR pukhraj OR ruby OR emerald`
11. `site:reddit.com gemstone "did not suit" OR "not suiting" OR "bad luck"`
12. `site:reddit.com do astrology gemstones actually work`

## Progress

Run from `~/astrolaabh/part2`:
```
python parse_saved.py
```
It prints threads and comments so far, by stone, by year and by subreddit, plus any page it couldn't read.
