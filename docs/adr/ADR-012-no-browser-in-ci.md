---
name: ADR-012-no-browser-in-ci
description: No browser in CI for now
---

# ADR-012: No browser in CI for now

## Status
Accepted (owner, 11 December 2026)

## Context and Problem Statement

PDF, PNG and PowerPoint export and the Deck Studio end-to-end tests need Chromium. Neither the template's CI nor its Dev Container installs a browser.

Recorded as D-11 in the migration plan.

## Considered Options

* Tests that need a browser skip when none is found; run them locally before approving export or Studio work
* Ask the template to install Playwright and Chromium

## Decision Outcome

Chosen option: no browser install at this stage. Browser tests skip in CI and run locally.

### Confirmation

* A test that needs a browser is marked as such and skips with a visible reason when none is found
* Pull requests touching export or Deck Studio say in Validation whether the browser tests ran locally
* Revisit when export becomes a core flow or the template offers a browser
