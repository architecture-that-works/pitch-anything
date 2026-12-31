---
name: ADR-012-no-browser-in-ci
description: No browser install in CI; the built page is opened with the browser the runner has
---

# ADR-012: No browser in CI for now

## Status
Accepted (owner, 11 December 2026). Amended by #166 (28 December 2026): still no browser
install, but the built page is opened with the Chrome the GitHub-hosted runner already has.
Amended by #175 (29 December 2026): the PowerPoint export itself uses an installed browser.
Amended by #182 (30 December 2026): it does so for every deck.

## Context and Problem Statement

PDF, PNG and PowerPoint export and the Deck Studio end-to-end tests need Chromium. Neither the template's CI nor its Dev Container installs a browser.

Recorded as D-11 in the migration plan.

Nothing in CI opened the page, so a script error, a dead arrow key or text cut off at the edge passed with green checks. GitHub's hosted runner has Chrome preinstalled, and a headless start with `--dump-dom` reads a probed copy of the whole catalog in about a second, with no new dependency (#166).

## Considered Options

* Tests that need a browser skip when none is found; run them locally before approving export or Studio work
* Ask the template to install Playwright and Chromium
* Open the built page with the browser the runner already has, headless, from the standard library's subprocess support (#166)

## Decision Outcome

Chosen option: no browser install at this stage — no Playwright, no CDP client, no workflow or Dev Container change. Browser tests skip where no browser is found and run locally. The built page is opened headless, with `--dump-dom`, by the Chrome or Chromium a machine already has, the GitHub-hosted runner included (#166).

`pitch pptx` uses a browser too, for every deck, because its file is made from the rendered page (ADR-003, #175, #182): the first installed of Chrome, Edge and Chromium (`src/browser/find.py`, the one list, which the tests use as well), or the default browser when none of them is installed (#176); no test opens a default browser. The page's own script posts what it reads to a service on 127.0.0.1, so there is still no browser install, no Playwright, no CDP client and no new dependency. The sandbox stays on, except as root on Linux, where Chrome refuses to start with it. `pitch build` and `pitch check` start no browser.

### Confirmation

* A test that needs a browser is marked as such and skips with a visible reason when none is found
* `tests/app/test_page_in_a_browser.py` opens the catalog at 1600×900 with reduced motion and fails on a script error, a wrong slide after `#slide-<n>`, `ArrowRight` or `End`, and a text outside its slide or cut off by its box. Without a browser it skips with its reason; on a GitHub-hosted runner (`RUNNER_ENVIRONMENT=github-hosted`), where every pull request check runs, it fails instead
* `tests/app/test_page_export_system.py` exports one deck, with pictures, a brand mark and a backdrop, through an installed browser, and `tests/app/test_powerpoint_catalog_system.py` exports every layout's example with one browser start, both under the same rule: they skip with their reason without a browser and fail on a GitHub-hosted runner. Every other test of the command takes a fake page reader
* Pull requests touching export or Deck Studio say in Validation whether the browser tests ran locally
* Revisit when export becomes a core flow or the template offers a browser
