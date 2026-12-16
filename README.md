# Creator Finder

A local tool that finds Instagram creators by hashtag and place, measures how well they perform, and
exports them to CSV. It runs on your own computer, uses your own Instagram accounts, and has an
interface in English and Ukrainian.

> **Read this first.** Creator Finder uses Instagram's private mobile API through
> [instagrapi](https://github.com/subzeroid/instagrapi). Automated collection is against Meta's terms,
> and Instagram may ask for verification, restrict an account or disable it. Use **separate
> accounts**, never your main one.

![Results: a table of creators with followers, reel views and engagement rate](docs/screenshots/results.png)

*All screenshots show the demo mode: the creators are made up.*

## Why it exists

Finding creators by hand means opening a hashtag, clicking through profiles one by one, and copying
numbers into a spreadsheet. Follower counts alone also say little: an account can have many followers
and few views.

Hosted scrapers automate this, but they charge for usage and keep the process on someone else's
servers. Creator Finder does the same job locally, with no subscription and no service in between:
searches, results and sessions stay on your computer.

## What it is for

- Building a shortlist of creators for a campaign, a niche or a country.
- Checking that they are really based where you need them, not just posting from a trip.
- Comparing them by reel views and engagement, not only by followers.
- Finding more creators like the ones you already chose.
- Handing the list over as a CSV that opens in Excel and Google Sheets.

## Who it is for

- Marketers and founders who look for creators themselves.
- Small agencies and influencer managers who need local creators in several countries.
- Anyone comfortable running a few commands in a terminal. Everything after logging in happens in the
  browser.

It is a tool for one person on one computer, not a team service.

## Features

### Search

![Search form: hashtags, countries, follower range and limit](docs/screenshots/search.png)

- **Hashtags.** Authors of top reels and posts from Instagram's search for the tag. Tags from the last
  search are filled in, and earlier ones are one click away.
- **Places.** Whole regions, about 200 countries, and cities.
  - Without hashtags, creators come from each place's location page, on any topic.
  - With hashtags, places only narrow the results to authors from there.
- **Find similar.** Select up to 10 creators in the results to search the accounts Instagram suggests
  next to them.
- **Follower range and limit.** Set before the search. Profiles are read until enough creators fit;
  anyone outside the range costs no further requests.

### Local score (0–4)

Searches with places check whether a creator is really from there:

| Signal | Score |
|---|---|
| "About this account" shows a chosen country | 3, or 4 when a chosen city matches too |
| "About this account" shows another country | 0, whatever the bio says |
| The country is not shown | Counted from post geotags, profile city and bio |

In a hashtag search, a post geotagged in a chosen place is enough for a score of 1, and the country is
not requested.

Only creators with a score of 1 or more count toward the limit. Authors whose account is based elsewhere
are skipped before their profile is read, so they are not in the results. A switch on the results page
shows the others that were read but scored 0.

### Metrics

- **Engagement rate:** (average likes + average comments) / followers.
- **Median reel views**, and **views per follower**, which helps spot inflated audiences.
- Counted from reels when there are any, otherwise from all posts. Optionally, the latest 12 reels are
  read for creators with fewer than 3 found.

### Results and export

![A running search: progress, share of each account and the log](docs/screenshots/progress.png)

- A table with sorting, filters and quick search, filled in while the search runs.
- CSV of all shown or only selected creators: profile, contacts, country, metrics, where they were found.
- **Not checked:** authors the search found but did not get to, with links, post metrics and their own CSV,
  to look through by hand. Likely local ones come first.
- A history of searches. Opening an old one makes no requests.

### Several accounts

- Run `just login` once per account and switch accounts on or off on the Accounts page. A change applies
  from the next search start.
- Enabled accounts share one queue, so no profile is requested twice.
- If Instagram stops one account, all of them stop, so the others are not put at risk.

### Protecting accounts

- A 4–10 second pause between requests for every account, and only one search at a time.
- **A daily limit**, 200 requests per account by default, changed on the Accounts page. When it is reached,
  the search waits and goes on by itself the next day after 9:00, if the program is open. Instagram
  publishes no safe number, so the default is only a cautious guess.
- **Fewer requests per creator.** Authors who look local by geotags, flags and names are checked first, and
  the country is read before the profile (or after it when the follower range is stricter). Replaying two
  saved searches gave the same creators with 25–28% fewer requests.
- Profiles are cached for 14 days and not requested again.
- When Instagram asks for verification or a pause, the search stops at once, says why and keeps its progress.
  **Continue search** picks up from the same point.
- The password and 2FA code are typed in the terminal and never stored. Only the session is.

### Language

The **УКР / ENG** switch in the header changes the pages, the log and the terminal messages. The choice is
kept between runs; Ukrainian is the default. CSV column names are always in English.

## Getting started

You need [uv](https://docs.astral.sh/uv/) and [just](https://just.systems/). uv installs Python 3.12 and
the dependencies on the first run.

```bash
just ui-fake   # try it with made-up data, no Instagram account needed
just login     # log in, once per account
just ui        # open http://127.0.0.1:8080
```

Other commands:

```bash
just check                                # linter and tests
uv run creator-finder status              # accounts and today's usage
uv run creator-finder logout <username>   # delete a saved session
uv run creator-finder export <search id>  # CSV without the interface
```

### With Docker

Only Docker is needed, not uv or Python. `compose.yaml` keeps data in the same
`~/.config/creator-finder/` folder, so accounts and searches are shared with the version without Docker.

```bash
mkdir -p ~/.config/creator-finder          # once, so that the folder belongs to you

docker compose up --build demo             # made-up data, no Instagram account needed
docker compose run --rm --build app login  # log in, once per account
docker compose up --build app              # open http://127.0.0.1:8080
```

With just, the same commands are `just docker-demo`, `just docker-login` and `just docker-ui`.

- Where the interface says `just login`, use the Docker login command above.
- Times are in UTC unless you set `TZ`, for example `TZ=Europe/Kyiv docker compose up app`.
  `just docker-ui` takes it from your computer.
- Do not run the Docker and the normal version on the same data at the same time.
- While it runs, other commands go through it: `docker compose exec app creator-finder status`.
- The container runs as user 1000. On Linux, if your user id is different, add
  `--user "$(id -u):$(id -g)"` to `run`, or set `user:` in `compose.yaml`.

## Limitations

- **Accounts can be restricted.** Pauses lower the risk but do not remove it. Several accounts on one
  computer share one network, so Instagram may link them. There is no proxy support.
- **It is slow on purpose.** One account checked about 50 profiles in 15 minutes in a real search with
  places. More accounts help with profiles and with several tags, but one tag is always read by one account.
- **Hashtag search returns top posts only.** Instagram returns the recent and reels tabs empty for this
  kind of access.
- **Location is not always known.** Many creators hide their country; the score then relies on weaker signals.
- **Metrics are a sample.** They come from the posts found and, optionally, the latest 12 reels, not from
  a creator's full history.
- **Instagram only**, one search at a time, one user, no remote access: the interface listens on
  `127.0.0.1`.

You are responsible for how you use the collected data, including privacy laws such as GDPR.

## What it is made of

| Part | Used for |
|---|---|
| Python 3.12, [uv](https://docs.astral.sh/uv/) | Language and dependencies |
| [instagrapi](https://github.com/subzeroid/instagrapi) | Access to Instagram |
| [NiceGUI](https://nicegui.io/) with AG Grid | Interface and results table |
| SQLite | Searches, posts and cached profiles |
| [Typer](https://typer.tiangolo.com/) | Terminal commands |
| Docker (optional) | Running without installing Python |
| pytest, Ruff, just | Tests, linting, command shortcuts |

### Code

```
src/creator_finder/
  ui/            pages: search form, results, history, accounts
  searches/      how each kind of search collects candidates
  pipeline.py    runs a search, shares work between accounts, counts metrics
  source.py      every request to Instagram
  fake.py        made-up data for the demo mode and tests
  geo.py         the local score
  clues.py       who to check first
  regions.py     regions, countries and cities; edit to add more
  store.py       the database
  session.py     logins and saved sessions
  i18n.py        all texts in Ukrainian and English
  export.py      CSV
  cli.py         terminal commands
tests/           never contact Instagram
docs/            screenshots for this page
```

### Data

Everything is kept in `~/.config/creator-finder/`, outside the repository:

| File | Contents |
|---|---|
| `sessions/<username>.json` | Saved sessions, readable only by you. Treat them like passwords |
| `accounts.json` | Which accounts are switched off |
| `settings.json` | Interface language and the daily limit |
| `data.db` | Searches, posts and profiles |
| `exports/` | CSV files saved from the terminal |

### Settings

Environment variables, all optional:

| Variable | Default | Meaning |
|---|---|---|
| `CREATOR_FINDER_HOME` | `~/.config/creator-finder` | Where data is kept |
| `CREATOR_FINDER_DELAY_MIN`, `CREATOR_FINDER_DELAY_MAX` | `4`, `10` | Pause between requests, seconds |
| `CREATOR_FINDER_PROFILE_MAX_AGE_DAYS` | `14` | How long profiles stay cached |
| `CREATOR_FINDER_HOST` | `127.0.0.1` | Address the interface listens on. It has no password, so keep it local; the Docker image sets `0.0.0.0` inside the container |
| `CREATOR_FINDER_FAKE` | off | `1` turns on demo data |
