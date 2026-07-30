# The Signal Brief

The Signal Brief is a source-driven daily intelligence agent for identity,
cybersecurity, AI, technology, and the political and economic developments that
shape them. It runs as a GitHub Action at **06:17 GMT**, selects only the
**three to five highest-priority stories from the preceding 24 hours**, and
sends one polished executive email.

The editorial design is an original broadsheet treatment: a clean white canvas,
serif display headlines, highly readable sans-serif body text, restrained red
accents, numbered stories, and compact executive analysis. It takes cues from
serious financial newspapers without copying any publisher's brand, logo, or
page design.

![Email preview](docs/briefing-preview.png)

## What it does

1. Collects fresh reporting from security and technology RSS feeds plus
   targeted Google News RSS searches.
2. Applies a strict 24-hour cutoff, normalises links, and removes duplicate
   coverage of the same story.
3. Scores for relevance, recency, impact language, source trust, and the
   identity thought-leader watchlist.
4. Gives the strongest candidates to OpenAI for an editorial selection of
   exactly three to five items.
5. Renders both HTML and plain-text editions and delivers one email through
   Resend or SMTP.
6. Uploads the generated HTML, text, and source-linked JSON as a private
   workflow artifact for seven days.

Routine breaches, product announcements, promotional posts, listicles, and
repeated coverage are explicitly de-prioritised. Breaches rise to the editorial
desk only when there is evidence of systemic, cross-industry, nation-state,
supply-chain, critical-infrastructure, or similarly exceptional consequence.
If fewer than three eligible stories are available, the agent withholds the
email instead of padding it.

## Identity watchlist

The default watchlist recognises canonical names and likely spelling variants:

- Saviynt and its leadership
- Sachin Nayyar
- Jim Routh
- David Lee / Identity Jedi
- Henrique Teixeira
- Simon Gooch
- Pam Dingle, Ian Glazer, Eric Olden, Eve Maler, and Vittorio Bertocci

Edit [`config/sources.yaml`](config/sources.yaml) to add people, feeds, trusted
domains, or Google News queries. A watchlist match raises editorial priority
but does not automatically force promotional or low-impact content into the
brief.

Names under `identity_thought_leaders` receive an additional priority boost,
including when the name appears in feed author or source metadata. This makes
substantive original analysis more likely to outrank routine breach reporting.

## Publish and configure

Create a GitHub repository and push this project:

```bash
git branch -M main
git remote add origin https://github.com/YOUR-USER/signal-brief.git
git push -u origin main
```

In **Settings → Secrets and variables → Actions**, add:

| Type | Name | Required | Purpose |
|---|---|---:|---|
| Secret | `OPENAI_API_KEY` | Yes | Editorial ranking and writing |
| Secret | `RESEND_API_KEY` | Recommended | Email delivery |
| Secret | `EMAIL_TO` | Yes | Recipient; comma-separated addresses are supported |
| Variable | `EMAIL_FROM` | Yes | For example `The Signal Brief <brief@yourdomain.com>` |
| Variable | `EMAIL_PROVIDER` | No | `resend` by default; or `smtp` |
| Variable | `OPENAI_MODEL` | No | `gpt-5.6` by default |
| Variable | `OPENAI_REASONING_EFFORT` | No | `medium` by default |

For Resend, verify the sending domain and use a sending-only API key. The
delivery call includes a per-recipient, per-edition idempotency key so a retry
cannot send the same daily brief twice.

For SMTP instead, set `EMAIL_PROVIDER=smtp` and add `SMTP_HOST`, `SMTP_PORT`,
`SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_USE_SSL`, and `SMTP_USE_STARTTLS`.
SMTP idempotency is provider-dependent; Resend is the recommended route when
"one and only one" delivery matters.

## Run it

Render the included illustrative design preview without network access or API
keys:

```bash
python -m pip install -r requirements.txt
python -m briefing_agent sample
```

Generate a live edition without sending it:

```bash
set OPENAI_API_KEY=...
python -m briefing_agent run --no-send
```

On macOS or Linux, use `export OPENAI_API_KEY=...` instead of `set`.

From GitHub, open **Actions → Daily Signal Brief → Run workflow**. Select
`dry_run` for a source and model test that only uploads artifacts.

## Schedule and delivery semantics

The workflow uses `17 6 * * *`. GitHub interprets scheduled workflows in UTC,
which is the same as GMT throughout the year. Minute 17 avoids the high-load
start-of-hour boundary where GitHub warns that scheduled events may be delayed
or dropped. GitHub schedules are still not real-time timers and can
occasionally queue late; the edition label remains the 06:00 GMT briefing.

Scheduled workflows run from the default branch. Keep Actions enabled and the
repository active. The `concurrency` group prevents overlapping runs, while
Resend idempotency protects against repeated sends during retries.

## Editorial safety and provenance

- The model only selects article IDs supplied by the collector; it cannot
  invent source URLs.
- Output is schema-validated, capped at five, checked for duplicate or unknown
  article IDs, and retried once before delivery is withheld.
- Source text is treated as untrusted data to reduce prompt-injection risk.
- Each entry links to its primary source, and generated JSON retains the source
  metadata used for that edition.
- The email advises verifying linked reporting before material decisions.

Some publishers may change or block feeds. Collection failures are isolated
and logged, so one unavailable source does not stop the edition. Review the
workflow artifacts periodically and update feeds in
[`config/sources.yaml`](config/sources.yaml) when needed.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest --cov=briefing_agent
```

The test workflow runs automatically on pushes and pull requests.

## Licence

MIT. Publisher names mentioned in this README are descriptive references only;
this project is not affiliated with or endorsed by them.
