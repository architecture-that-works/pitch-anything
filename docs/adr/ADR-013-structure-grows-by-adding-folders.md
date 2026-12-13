---
name: ADR-013-structure-grows-by-adding-folders
description: The application's folders are its concepts, and a layout is a folder that is found, never listed
---

# ADR-013: A structure that grows by adding folders

## Status
Proposed (the owner accepts it by merging the pull request that adds it)

## Context and Problem Statement

Every feature pull request edited the same shared files: the catalog fixture, two test files, the page stylesheet and the Module Map. `src/deck/` held the deck definition, the layouts, the HTML page and two command lines; the styles lived in a folder named after brands. About twenty more layouts (#33), a library of default slides (#35) and a PowerPoint export (#17) are planned.

ADR-002 chose one file per layout and asked to revisit it at about 35 layouts. With #33 the count reaches 36.

## Considered Options

* Concept folders at the top of `src/`, one folder per layout that the loader and the tests find, and one command line
* Keep the two packages and tidy inside them
* One folder per processing step (load, check, render, export)

## Decision Outcome

Chosen option: concept folders. The questions asked of this code are about concepts ("where is the cover layout", "where is the dark accent"), and a member that is found is added without touching a shared file.

1. **One place per kind of thing.** `src/deck/` is what a deck is and its strict check. `src/layouts/` holds the layouts. `src/styles/` holds the styles, and `styles.yaml` in it is the one place for a colour. `src/html/` is the HTML output. `src/library/` holds what a talk starts from: the starter deck today, the default slides with #35; the code that loads them belongs in `src/deck/`, beside the loader of the layouts. An export (PDF, PowerPoint) starts from the rendered page, as ADR-003 decided, and is a folder beside `src/html/`; exports that share a tool share a folder.
2. **A layout is a folder, found, never listed.** ADR-002's one template file per layout stays, and so does the one generated schema for the deck. The folder adds the layout's example (`example.yaml`, a deck of one slide that builds as it is), the slide that example builds (`expected.html`, recorded by the tests and compared on every run), the rows its tests run on it (`tests.yaml`: the changes that must fail the build) and, only when the layout has behaviour of its own, a test. No module, test or fixture lists the layouts or the styles; the tests pin a floor only, the layouts and families the first talks were written with.
3. **A layout folder holds no code of its own besides its test.** Code that a template calls, such as a geometry helper, is a function of the renderer in `src/html/`, registered in `render.py`. That is one shared line, accepted because few layouts need code.
4. **One command line.** `pitch`, in `src/cli.py`, is the only module that joins the deck, the styles and the HTML output. `src/html/` may import from `src/deck/` and `src/styles/`, and `src/deck/` from `src/styles/`, never the other way round. The one exception is `src/deck/build.py`: it keeps the first command name working and only forwards to `src/cli.py`.
5. **One vocabulary.** Folder, file and identifier names come from the glossary in `CONTEXT.md`: the arrangement a slide names is a layout everywhere in the code. The deck's YAML key `pattern:` and the printed messages are behaviour; they keep their wording until the owner decides otherwise.

### Confirmation

* Adding a layout adds one folder and changes no other file. Adding a style family changes `src/styles/styles.yaml` only. The tests read the layout folders and the registry instead of naming their members.
* `tests/app/test_repo_shape.py` holds the shape: everything directly under `src/` has a Module Map row, and a layout folder holds its template, its example and nothing unexpected. The import direction is kept by review, not by a test.
* Every deck that built before the change builds to the same bytes after it.
* Revisit when a layout needs a script of its own (the page's script is still one shared file), when a third layout needs code of its own, and when `src/cli.py` nears the 300-line limit of a module.

## Pros and Cons of the Options

### Concept folders, layouts found

| | |
|---|---|
| **Good** | "Where does X live?" has a one-folder answer for every glossary term |
| **Good** | A new layout or style touches one place and no shared file |
| **Good** | A second output format has an obvious home beside the first |
| **Bad** | Tests sit in two places: `tests/app/`, and beside a layout that has behaviour of its own. Those fall under the 300-line limit of `src/`, travel with the package, and need a file name no test in `tests/app/` has |
| **Bad** | Five small folders instead of two packages |

### Keep the two packages and tidy inside

| | |
|---|---|
| **Good** | The smallest diff |
| **Bad** | `src/deck/` stays the place where everything lands |
| **Bad** | The catalog fixture and the layout tests stay shared files that every layout edits |

### One folder per processing step

| | |
|---|---|
| **Good** | Mirrors the order in which a build runs |
| **Bad** | The steps are four calls inside one command; nobody looks for "step two" |
| **Bad** | A layout, a style and the page would each be spread over several step folders |
