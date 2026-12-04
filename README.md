# Crowther v. Board of Regents: enacted findings and purposes for Titles VI, VII and IX

Enacted findings, purposes and related statements that Congress attached to Title IX of the
Education Amendments of 1972 (20 U.S.C. 1681 et seq.), Title VI of the Civil Rights Act of 1964
(42 U.S.C. 2000d et seq.) and Title VII of that Act (42 U.S.C. 2000e et seq.), with where each is
lodged in the US Code, collected from the US Code site (uscode.linkedlegislation.org) and the
Statutes at Large site (statutes.linkedlegislation.org).

The site: https://aih.github.io/Crowther-vii-v-ix/

| Path | Description |
|---|---|
| `findings/` | The pipeline (`python3 -m findings run`) and the site builder (`python3 -m findings site`) |
| `data/cache/` | Every API response the pipeline read, gzipped; `FINDINGS_OFFLINE=1` builds from it alone |
| `data/pipeline.json` | The pipeline's output: passages, laws, statements, lodging, coverage links |
| `data/review.json` | The review of each statement and link (by Claude, not yet by a person) and the person-versus-pipeline comparison |
| `data/findings.json` | The two merged; what the site reads |
| `docs/design.md` | Method and site design |
| `site/` | The built site |

Python 3.11 or later with `lxml`.

```
python3 -m findings run        # fetch (cached) and write data/pipeline.json
python3 -m findings merge      # apply data/review.json → data/findings.json
python3 -m findings site       # build site/
python3 -m findings all        # the three in order
python3 -m unittest discover -s tests -t .
```

## GitHub Pages

`.github/workflows/pages.yml` publishes `site/` on every push to `main` that changes it. It
needs Settings → Pages → Source set to **GitHub Actions** once.
