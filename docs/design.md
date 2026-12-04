# Enacted findings and purposes for Titles VI, VII and IX: method and site design

Status: draft for review, 2026-12-03.

## Question

For three provisions at issue in Crowther v. Board of Regents (No. 25-183): Title IX of the
Education Amendments of 1972 (Pub. L. 92-318, 20 U.S.C. 1681 et seq.), Title VI of the Civil
Rights Act of 1964 (Pub. L. 88-352, 42 U.S.C. 2000d et seq.) and Title VII of the same Act (42
U.S.C. 2000e et seq.):

1. Did Congress enact findings or purposes?
2. At what level: a provision, a title, an Act?
3. What do they say?
4. Where are they lodged besides the Statutes at Large: Code text, a statutory note, a note
   that only describes them, nowhere?
5. How does a person find them, and how does a program?

## Sources

| Source | What it gives | Endpoint |
|---|---|---|
| US Code mirror (aih/uscode-redesign), release point 119-121 | Each Code section's text, source credit and notes, as OLRC's USLM | `GET uscode.linkedlegislation.org/api/v1/us/usc/{id}?format=json` |
| Statutes at Large site (aih/statutes-at-large) | Each law's table of contents, long title, short titles; each section's text as enacted, its Statutes at Large pages, and the compiled (COMPS) alternative | `GET statutes.linkedlegislation.org/api/v1/laws/{c}/{n}`, `/api/v1/us/pl/{c}/{n}/{path}` |
| The same site's citation index | Every Code section whose credit, note or text cites a law section, with the context (`source_credit`, `note`, `text`) | `GET statutes.linkedlegislation.org/api/v1/cited-by?identifier=…` |

## Method

### 1. The provisions

The Code units: 20 U.S.C. ch. 38 (§§ 1681-1689), 42 U.S.C. ch. 21 subch. V (§§ 2000d to
2000d-7), 42 U.S.C. ch. 21 subch. VI (§§ 2000e to 2000e-17). Each section and each subsection
is a *passage*, identified by its USLM `@identifier` (`/us/usc/t42/s2000e–2/k`).

### 2. The laws

The laws in scope are every law that:

- appears in a source credit of a passage's section (it enacted or amended the section), or
- is cited at the start of a statutory note under one of those sections that sets out or
  describes a provision of that law ("Pub. L. 100-259, § 2, …, provided that:").

Each amendment note line of the form `Subsec. (k). Pub. L. 102–166, § 105(a), added subsec.
(k).` attributes a specific law provision to a specific subsection. That attribution is what
makes coverage passage-level.

### 3. Candidate statements in each law

A *statement* is a section (or subsection) of a law that states findings, purposes, a policy,
the sense of Congress, or what may be used as legislative history. Candidates are found two
ways and both are recorded:

- **Heading.** Every unit heading in the law's table of contents matched against
  `find|purpose|policy|sense of|declaration|statement of`. False positives (Tax Reform Act
  "for purposes of …") are removed by the text test below.
- **Text.** The section's enacted text matched against the opening formulas: `Congress finds`,
  `The purposes? of this (Act|title|part|subtitle|division)`, `It is the (purpose|policy) of`,
  `It is the sense of (the )?Congress`, `shall be considered legislative history`.

Text is read for every section of a law of 70 sections or fewer, and for a larger law, for
each heading candidate and every section of the title that holds the provision credited to a
passage.

The law's long title ("To restore the broad scope of coverage …") is recorded as a statement
of kind `long-title`. It is enacted text but is not a findings or purposes section; the site
labels it so.

### 4. Scope of a statement

The unit a statement speaks for:

- the text says `this Act`, `this title`, `this part`, `this subtitle`, `this division`: that unit
  (resolved against the statement's own position in the law's hierarchy);
- otherwise a section at the top level of the Act: the Act;
- otherwise the unit that contains the section.

### 5. Coverage: which statements cover which passage

A statement covers a passage when one of these holds; each covering link records which rule:

| Rule | Test |
|---|---|
| `amended-by` | The statement's law amended or enacted the passage (amendment note naming the subsection, else the source credit naming the section), and the provision that did so is inside the statement's scope. |
| `names` | The statement's text names the Act or title the passage belongs to (`title IX of the Education Amendments of 1972`, `title VI of the Civil Rights Act of 1964`, `title VII of the Civil Rights Act of 1964`, `Civil Rights Act of 1964`, or a U.S.C. citation inside the unit). |
| `long-title` | The passage's section was enacted or amended by the law whose long title it is. |

A covering link from `amended-by` at the subsection level is *direct*; from the source credit
it is *section-level*; from `names` it is *unit-level* (every passage of the named title).

Candidates that cover nothing are kept in the report with the reason (Emergency School Aid
Act findings, Pub. L. 92-318 § 702: scope is title VII of that Act; Title IX is title IX).

### 6. Lodging

For each statement:

1. `cited-by` lists the Code sections that cite it, with context.
2. For a `note` context, the note under that Code section whose text begins with the citation is
   read: `provided that:` → **set out as a note**; otherwise → **described in a note**.
3. A `source_credit` context → **codified in the Code's text**.
4. If the statement's own section is not cited, the enclosing title of the law is tried (the
   Glass Ceiling Act, Pub. L. 102-166 title II, is described as a whole under 42 U.S.C. 2000e).
5. Nothing → **Statutes at Large only**.

The compiled view (`/us/sComp/…`) is recorded where the site has one, since GPO's Statute
Compilations carry uncodified sections as amended.

### 7. Validation

The pipeline's output is compared with a manual read: the notes under each target Code
section, read in the US Code site's reader, and the first sections of each amending Act read
in the Statutes at Large reader. Differences in either direction are listed in the report.

## Site design

A static site in `site/`, built by `python3 -m findings.site` from `data/*.json`, no server
and no calls to the two APIs at view time (their CSP and CORS answer only their own origin).
Every quotation links to its original: the Statutes at Large reader, GovInfo's page PDF, and
the US Code reader's section with notes.

### Primary view: a passage

Left: the three titles as a tree, Code section → subsection, each with a count of covering
statements. Selecting a passage shows, right:

1. The passage's citation, heading, and the law provision that enacted it, linked.
2. **Statements that cover this passage**, grouped:
   - *Enacted with it* (statements of the enacting law covering it);
   - *From amending Acts*, in date order, each with the amendment it rode on ("Pub. L. 102-166
     § 105(a) added subsec. (k)");
   - *Naming this title from other Acts*.
   Each statement card: kind (Findings / Purposes / Policy / Sense of Congress / Legislative
   history / Long title), law and section, Statutes at Large cite, scope, the quoted text, where
   it is lodged in the Code, and links.
3. A note when nothing covers the passage, saying what was searched.

The URL fragment carries the passage (`#/us/usc/t42/s2000e–2/k`), so a view can be cited.

### Secondary views

- **Statements**: every statement, with the passages it covers (the inverse view).
- **Laws**: each law in scope, its statements and the candidates excluded, with reasons.
- **Method**: this document's method and the human-versus-pipeline comparison.

### Accessibility

Keyboard-navigable tree (`role="tree"`), visible focus, text at reading size, no colour-only
distinctions for kinds (each kind is a word label).
