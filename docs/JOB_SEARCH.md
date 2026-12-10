# Job search

How Job Radar finds current job openings. Code: `backend/app/jobs/`, API: `backend/app/api/jobs.py`,
UI: `frontend/src/pages/JobsPage.tsx`.

## The plan

| Phase | Covers | Status |
|---|---|---|
| 1. Collect jobs | Company directory, multi-select, custom careers URLs with platform detection, hiring-platform connectors, job-board APIs, a basic job list and job detail | **Done** |
| 2. Search and dashboard | Filters (experience, job type, date posted, salary, company, sector), match % for every job against the profile | **Done** |
| 3. Job detail analysis | Short summary of the description, strengths, gaps, resume tips (Gemini, on click, cached) | **Done** |
| 4. Extras | Government job sources (from the old scanner), Google Jobs results via a paid API, new-job alerts | **Done** |

## How it works

1. The user picks companies: from the built-in directory (`companies.json`) or by pasting any careers page link.
   In December 2026 every entry (then 1,827) was read live and only the working ones were kept (about 490).
   Broken ones were repaired where possible: a current careers link found on the organisation's own site, the
   notice-board reader for government sites, or the hiring platform (Workday, Greenhouse, ...) a careers page
   links to, read directly. Entries that could not be read were removed: a dead link, a site that blocks
   automated reading or answers only with JavaScript, no job adverts, or no answer. `companies_recheck.json` holds
   478 careers pages that could only be checked with the AI reader, whose free quota ran out during the check;
   re-check them and move the working ones back. A built-in source the directory no longer lists is marked
   `retired` in the database (`seed_directory`): hidden from every list and never searched, while its saved jobs
   and users' selections stay; listing it again brings it back, and pasting its link adds it as the user's own.
   A temporary failure (the site busy or slow, the connection dropped, the page reader unavailable) does not
   mark a working source as broken: it keeps its status and is tried again after the 15-minute pause. Only a
   real failure (dead link, blocked, no jobs) shows the warning.
2. A search refreshes the chosen companies whose cached jobs are out of date, in parallel, then searches
   the stored jobs (keywords in title/department/description, location with city aliases, remote).
   The Jobs page searches with `background: true`: the answer comes at once with the jobs saved so far, while
   the due sources are read in a background thread (`start_background_refresh`); each source's jobs are saved
   as soon as it answers. The page searches again every 1.5 s while `reading.active`, so the list grows source
   by source, with a progress bar ("Reading sources: X of Y done"). A failed poll is retried with a longer
   pause (at most 8 in a row). Alerts still read their sources first (`background: false`).
   With the database on another machine (Supabase over a slow link: about 150 KB/s was measured), a search
   does not download job descriptions (about 17 MB for 2,300 jobs). The search reads each job without its text,
   plus whether it has one. The texts this server saved or read before are kept in memory (`_descriptions`,
   kept current by ORM events), and match scores are kept per job (`_fits`). A text is fetched only when a
   job's features must be worked out or the job checked; the jobs shown get a 400-character snippet. Texts
   not yet in memory are fetched in the background after the reading ends, and their scores are then worked
   out again. Saving compares descriptions by the MD5 that Postgres computes, and the stale-job and checker
   queries read only the columns they need. With SQLite (and in tests) everything is read as before.
3. Opening a job loads its full description; for platforms whose list has no description
   (SmartRecruiters, Workday, careers pages) it is fetched the first time and saved.

Jobs are stored in `job_postings`, companies in `companies`, the user's picks in `profile_companies`.

## Sources

| Source | How | Cache |
|---|---|---|
| Greenhouse, Lever, Ashby | Public job-board APIs; the whole list in one call | 6 h; closed jobs are removed |
| SmartRecruiters, Workday, Amazon | Public search APIs, searched with the user's keywords (first pages only) | 2 h per search |
| Any other careers page | schema.org `JobPosting` data in the page; else Gemini lists the jobs (every job must link to a URL on the page) | 6 h |
| FreeJobAlert, SarkariResult, IndGovtJobs (government), FacultyTick (academic) | Their public RSS/Atom feeds of the latest posts; results, admit cards, answer keys and roundup pages are skipped | 2 h; a job that drops out of the feed is kept until its last date to apply passes (or 21 days unseen) |
| Adzuna, Jooble (optional) | Job-board search APIs across many companies; need free developer keys in `.env` | 2 h per search |
| Google Jobs (optional) | Google's job results through SerpApi (paid, small free plan); `SERPAPI_KEY` in `.env`; 2 SerpApi searches per search | 2 h per search |

A site that fails (often Workday rate limits) is left alone for 15 minutes; its cached jobs still show.

### Careers URL detection (`detect.py`)

- The link itself is on a platform: `boards.greenhouse.io/x`, `jobs.lever.co/x`, `jobs.ashbyhq.com/x`,
  `careers.smartrecruiters.com/x`, `x.wd5.myworkdayjobs.com/Site`, `amazon.jobs`.
- Else the page is read and a platform link embedded in it is used (e.g. razorpay.com/jobs embeds Greenhouse).
- Else the page itself is read.

## Match score (Phase 2)

`jobs/skills.py` finds known skills (about 180, with aliases) in job text and the profile. `jobs/matching.py`
turns a job into features (skills asked, nice-to-have, "X, Y or similar" groups, years, degree, job type),
stored in `job_postings.features_json` and recomputed when the text or `FEATURES_VERSION` changes.
The score (0-100) weighs skills 45, role/title 20, experience 20, education 10, location 5. Few skills
found means the skills part counts less. A job with no description (title only) is capped at 60 and
marked "est." in the UI. Labels: Strong >= 75, Good >= 55, Fair >= 35, else Low. The result lists matched
skills (strengths), missing skills (gaps), missing nice-to-haves and short notes.

## Job insights (Phase 3)

`GET /api/jobs/{id}/insights` (called by the job panel after the description has loaded) returns a
summary, key points by section (what you will do, requirements, nice to have, perks), and for a filled
profile: strengths, gaps with a suggestion each, resume tips and keywords. `jobs/insights.py`:

- Rules always work: the description is split at its headings, legal boilerplate (equal opportunity,
  accommodation, privacy) is dropped, and the advice comes from the match result.
- With a Gemini key, Gemini writes the summary and advice from the description and the profile
  (name, contact details and birth date are never sent). Keywords must appear in the job text; any
  part it leaves out keeps the rule value. After a failed call, rules only for 10 minutes.
- Cached in `job_insights` per job and profile; recomputed when the description, the profile, the
  version or the Gemini availability changes. A failed Gemini result is not cached.

## Government jobs and job alerts (Phase 4)

- **Feeds** (`connectors/feeds.py`) are directory entries with platform `feed` (industry "Government jobs" or
  "Academic & research"), so they are added like any company. Each post gives the hiring organisation
  ("X (ABC) has released..."), an Indian state when named, and the **last date to apply** (`apply_by`,
  parsed from "till 18 December 2026", "Last Date 09-12-2026", ...). Closed jobs are hidden and deleted a
  week later. Employment News was left out: its site had an expired security certificate.
- **Alerts** (`api/alerts.py`, table `saved_searches`): "Get alerts for this search" saves the search.
  While the app runs, every saved search is re-run hourly (the usual caches apply). A job is new for an
  alert when it was first found after the alert was last viewed and was not posted long before (so adding
  a company does not flood alerts with its old jobs). The Find Jobs menu shows the total; the browser shows
  a notification when the number grows and the tab is in the background (if the user allowed it).
  Opening an alert shows only its new jobs; "Mark all as seen" resets the count.

## All job sites, official verification, eligibility, one entry per job

The sites come from [JOB_RADAR_JOB_SOURCES.md](../JOB_RADAR_JOB_SOURCES.md). `jobs/sites.json` is that list in
data form (136 sites; regenerate it when the list changes). `GET /api/jobs/sites` serves it, marking each site:

- **auto**: read by Job Radar. The site has a directory entry: a feed, an official notice board, or a public API.
- **link**: opened on the site itself, through a search link that carries the keywords. Each says why
  (`terms` / `access` in sites.json, `_LINK_REASON` in service.py): `forbidden` (the site's terms: Naukri,
  LinkedIn, Indeed, Glassdoor, foundit...), `robots` (robots.txt: Workforce Australia, Nature Careers),
  `blocked` (a Cloudflare/captcha/JavaScript security check: RBI, ReliefWeb, GulfTalent, Devex...), `login`,
  `key` (Adzuna, Jooble, Careerjet, USAJOBS need a developer key; Adzuna and Jooble turn auto once set),
  `down` (did not answer properly when checked), `broken` (a feed without job titles), or no value: the site
  builds its list in the browser and has no public feed (UPSC, SSC, NCS, Unstop...). These are never
  worked around: no browser impersonation, no private APIs, no challenge solving.

A site is matched to directory entries by its address and by `alsoAt` (other addresses it publishes on:
SBI on sbi.bank.in, DRDO through rac.gov.in, the PSU entry through BHEL/NTPC/ONGC/POWERGRID/Coal India/BEL).
`_site_key` keeps `*.europa.eu` and `*.gc.ca` sites apart.

Sources read automatically (directory entries; `SITE_PLATFORMS` in `connectors/__init__.py`):

- **Official notice boards** (`connectors/notices.py`, platform `notices`): the recruitment page of DRDO RAC,
  SBI, LIC, POWERGRID, Coal India, BARC, ESIC, NTA, BEL, AIIMS, ONGC, IBPS, ISRO, CSIR, NABARD, NTPC, BHEL, KVS
  and the JPSC, RPSC, TPSC, UPPSC, MPPSC, PPSC, GPSC and BPSC commissions. Each link to a vacancy notice becomes
  a job. Menus, results, corrigenda, schedules, forms, closed notices and notices older than last year are
  skipped. `include` replaces the vacancy-word test (KVS posts in Hindi: `भर्ती`).
- **Job-board list pages** (platform `listing`, same reader): every link whose address matches `link` is one
  job (DevNetJobsIndia, EURAXESS, UNjobnet, Adda247). These are third-party: each job is checked on the
  hiring organisation's own site like any board job.
- **Free job APIs** (`connectors/apis.py`): Remotive, Arbeitnow, Remote OK, Himalayas, Jobicy, Working
  Nomads, UN Careers (RSS), Hacker News "Who is hiring", MyCareersFuture (Singapore), and USAJOBS when
  `USAJOBS_API_KEY` is set.
- **Feeds**: FreeJobAlert, SarkariResult, SarkariJobs, Hasjob, We Work Remotely, Science Careers, Chronicle,
  Times Higher Education, HigherEdJobs (20 category feeds in one source: `url` may list several, separated
  by spaces), Job Bank Canada, and EPSO. `official: "1"` marks an organisation's own feed (EPSO): its jobs
  count as official notices. `title_from: "description"` is for feeds whose title is only a reference.

**The page flow** (`JobsPage.tsx`). Nothing is searched on arrival.

1. `SourceChooser.tsx` lists every source in the directory, grouped by `kind` (`company_kind` in
   service.py): government, public sector and academic; job sites; and companies by industry. The user's
   last choice is already ticked. There are "select" ticks for everything, per group, and for each source.
2. "Find jobs" opens the time range: a slider from N days ago (1-180) to today (`postedWithinDays`, which
   bounds the whole search, so the background checks start with those jobs). The ticked sources are saved
   with `PUT /api/companies/selected`, which replaces the list, and then searched.
3. Results: a Filters button opens a wide (16:9) window; the filters apply on Save. The box under it shows
   each applied filter as a removable tag, with its category in faint text.

The order "Best for you" (`sort=match`) puts eligible jobs first, then likely eligible, then not known, then
not eligible. Within each group the higher profile match % comes first; the UI shows a heading per group.
`allSites` (every job site in the directory) is still accepted by the API but the UI no longer uses it.
USAJOBS is left out of the directory list until its key is set.

**Verification** (`jobs/verify.py`). Each job gets a `verify_status`:

- `official`: the job came from the organisation's own site (ATS, careers page, notice board, UN, USAJOBS).
  For notice boards the advertisement itself (usually a PDF) is opened and read.
- `verified`: a third-party listing was followed to the organisation's site. The listing page's links
  are ranked; signs of the real advertisement are notification or "official website" wording, a PDF, a
  government or academic host, a hiring-platform host, and the organisation's name in the host. Social
  networks and other job sites are never accepted. The best links are opened (an official page may lead
  on to its advertisement PDF) until one names the job: most of its title words, or the organisation and
  some of them.
- `not_found` / `unconfirmed`: the official site was read but did not name the job, the listing gave no
  official link, or the site refused automated access. These are hidden by default and re-checked after 3 days.
- `error`: a site did not answer (timeout, no connection, busy or 5xx). Tried again after 20 minutes. A
  notice-board job in this state still shows as `official` (only its advertisement is not read yet).
- `not_a_job`: the "notice" was not a job advertisement. These are always hidden.

The official text is stored (`official_text`), and the official last date replaces the third-party one.
The checks run in 10 background threads (`start_verifier` in the lifespan, never under pytest). They follow
robots.txt and wait 1 second between requests to the same host. A host that does not answer is left alone
for 15 minutes, and one that refuses automated access (401/403) for 6 hours; a missing page (404) affects
only that page. Every 10 minutes a sweep queues jobs that are due a check. Jobs in the user's current
search are checked first. While jobs are pending, the UI polls the
search, so confirmed jobs appear as they are found.

**Eligibility** (`jobs/eligibility.py`) comes from the official text only.

- Rules read these from the advertisement:
  - the age limit, with its "as on" date and the OBC/SC/ST/PwBD relaxations
  - the qualification: the degree named first is the main requirement, and a lower degree named later
    only gives "check"
  - professional degrees, disciplines, minimum marks, experience ("desirable" is ignored), exams
    (NET/GATE...), gender-only posts, and the last date
- When an AI provider is configured and the rules missed the age or the qualification, the AI also reads
  the advertisement post by post. Each value must come with a quote found in the text, or it is dropped.
- `evaluate()` compares the rules with the profile (dob, category, PwBD, degrees, subjects, marks, exams,
  experience, gender). The verdict is eligible / check / not_eligible / closed / unknown, with one line per
  rule giving the advertisement's own words. Category, PwBD and ex-serviceman come only from what the user
  entered.

**One entry per job.** Search groups copies that lead to the same official advertisement (the same
PDF or document), or that share the organisation and title core. It keeps the most trustworthy copy
(official > verified > others) and lists the rest under `alsoOn`.

## Limits (honest)

- **LinkedIn, Naukri, Indeed** have no public API and forbid scraping; they are search links only.
- Some employers' pages need a browser (Workable, some Ashby pages, Coast Guard, UPSC's application site),
  so their jobs stay "not confirmed". **Remote OK** hides the employer's link from automated readers, so its
  jobs stay "not confirmed" too (shown under "All jobs").
- Eligibility is read from free text by rules (and optionally AI); an unusual advertisement can be misread.
  Every check shows the advertisement's words, and the UI asks the user to read the advertisement before
  applying.
- **Eightfold careers sites** (Microsoft; `connectors/ats.py`, platform `eightfold`, params `host` and `domain`) are read through their public `/api/pcsx` search, which their robots.txt allows. The 100 most recent matches of the user's keywords per search; the full description is fetched when a job is opened. `detect.py` recognises `*.eightfold.ai/careers?domain=...` links.
- **robots.txt** is evaluated by our own standard (RFC 9309) parser in `http.py`: longest matching rule wins, Allow wins a tie. Python's `RobotFileParser` takes the first match and mangles `Disallow: /?`, which wrongly blocked google.com and microsoft.com.
- **Google Careers** is read from its public jobs feed (`connectors/ats.py`, platform `googlecareers`: about 3,000 jobs in one file, 3 s). Its pages cannot be scraped, but the feed is allowed. Python's robots parser misreads Google's `Disallow: /?` rule as blocking everything, so `robots_allowed` drops such rules.
- **robots.txt is respected** for pages read directly. Some sites (Zomato) disallow
  automated reading, so they cannot be added as careers pages.
- **JavaScript-only careers sites** (Microsoft, Deloitte, Flipkart, Swiggy at the time of writing) have no
  jobs in their HTML. `connectors/browser.py` can render them with headless Chromium (Playwright; optional: set
  `PLAYWRIGHT_BROWSERS_PATH` in `.env`, install with `playwright install --only-shell chromium`). It runs only when
  the plain reader finds nothing. In a test of 60 such pages it helped on 2: most need clicks or a search first.
- Of the ~1,730 careers pages imported from `Company Career Pages.xlsx`, a plain read found jobs on about 60
  (those on a hiring platform). Many others are dead links, refuse automated access or need a browser session.
  They are listed anyway; their logos come from their own websites (about 88% found, the rest show initials).
- Without a Gemini key, plain careers pages are read only through their structured job data.
- Adzuna/Jooble descriptions are short snippets; the full text is on the job's own page.
- Government feeds hold only the latest posts (SarkariResult's has 10, mostly results), and their text is a
  summary: the full notification (PDF) is on the linked page.
- Alerts are checked only while Job Radar is running; there are no email alerts.
