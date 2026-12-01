This site is a small scheduled data pipeline: it reads a private Google Sheet, validates it, keeps only what is marked public and deploys a static page in English and Portuguese.

- **Allowlist:** nothing is published unless its row in the sheet is marked for publication.
- **Tested leak scanner:** every page is scanned for forbidden terms, secret-like strings, personal data and scripts before deploy. A labelled suite of {leak_cases} cases measures it at {leak_precision} precision and {leak_recall} recall.
- **Fail-closed deploy:** any failed check stops the run before the deploy, and the previous version stays live.
- **Infrastructure:** GitHub Actions and GitHub Pages, with the Google Cloud side in Terraform; each claim below links to its file.

The code was written with AI coding agents; I wrote the specification and the design and reviewed every change.
