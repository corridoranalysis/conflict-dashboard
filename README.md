# World Conflict Dashboard (free, auto-updating news)

A world map of active conflicts plus a **live news feed** that refreshes every ~3 hours.
Costs nothing: it uses public news RSS feeds, a free GitHub Action and free GitHub Pages. No API key.

## Setup (about 10 minutes)
1. Create a free account at github.com, then click **New repository**. Name it e.g. `conflict-dashboard`, set it to **Public**.
2. Upload every file from this folder, **including the hidden `.github/workflows/update.yml`** (easiest: drag the whole unzipped folder into the repo page, or use GitHub Desktop).
3. Go to **Settings → Pages**. Under "Build and deployment" choose **Deploy from a branch**, branch `main`, folder `/ (root)`, then Save.
4. Go to the **Actions** tab. If asked, enable workflows. Open **Update news → Run workflow** to run the first update.
5. After a minute or two your dashboard is live at `https://YOUR-USERNAME.github.io/conflict-dashboard/`.

From then on the Action fetches the feeds every 3 hours and the page picks up the new `news.json` automatically.

## How it works
- `feeds.py` reads public RSS feeds (Al Jazeera, BBC, UN News, DW, Guardian), keeps headlines that mention a tracked conflict **and** a violence/diplomacy term, tags them by conflict, and writes `news.json` (last 7 days, max 200).
- `index.html` shows the map and briefings, and lists headlines for the conflict you click.

## Good to know
- The conflict **briefings** (summaries, parties, dated developments) are written by hand and do not update by themselves. Only the news feed is automatic. Edit the `D=[...]` list in `index.html`, or ask Claude to refresh it and replace the file.
- Matching is keyword-based, so you will see some irrelevant or missed headlines. Tune `TOPICS` and `ACTION` in `feeds.py`.
- Feeds sometimes change their URLs. The Action log shows which feeds failed; edit `FEEDS` to fix or add sources.
- GitHub pauses scheduled workflows in repos with no activity for 60 days. If the feed stops, open Actions and re-enable it.
- Headlines link to the publishers. Only titles are shown, no article text.

## Corridor Analysis version: what changed
- New header with the Corridor Analysis name and logo (SVG in `index.html`, search for `class="logo"` to restyle it).
- Tabs: **Overview**, **News** (own tab with conflict / period / source / search filters), **Timeline**, **Analysis**.
- Overview filters: level, region, **type**, **trend**, search. Each conflict shows **key figures** with sources.
- **Substack:** put your address in `config.json`, for example `{"substack": "https://yourname.substack.com"}`. The Action then reads your Substack RSS feed into `posts.json` every 3 hours. Your latest posts appear in the Analysis tab, and posts that mention a conflict show up in that conflict's panel.
- Trend labels and conflict types are editorial judgements. Key figures are as reported by the cited organisations and are often contested or unverified.
