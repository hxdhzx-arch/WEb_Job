# Contributing to WEb_Job

Start with the [local setup](README.md) and [fictional sample](static/demo.json). Check existing issues and pull requests for overlap. During license review, discuss ownership and reuse rights before supplying code, templates, fonts, screenshots or other assets.

## Report a problem

Include the candidate commit, OS, Python and browser versions, steps, expected behavior and observed behavior. State whether external services were disabled or mocked. Use invented names and `example.invalid` addresses. Never attach a real résumé, database, session cookie, provider response, access token or environment file.

For security or privacy concerns, use GitHub private vulnerability reporting if enabled, or contact the maintainer privately. Keep personal data and exploit details out of public issues.

## Prepare a focused change

1. Work on a separate branch. Keep deployment and dependency changes explicit.
2. Add a regression test. For account routes, prove that a second identity cannot read, overwrite or delete the first identity's resource. For AI routes, cover missing configuration, consent, invalid output and service failure without real credentials.
3. Run the commands below from a Python 3.12 checkout with `.venv`. For editor changes also run the [browser check](docs/acceptance.md).
4. Explain the behavior change, privacy impact, compatibility, exact test results and any unverified paths. Update the usage guide and unreleased changelog when behavior changes.

```bash
.venv/bin/python -m pip install -r requirements-dev.txt -c constraints-py312.txt
.venv/bin/python -m pip check
.venv/bin/python -m pytest -v
git diff --check
git diff --cached --check
```

Do not use network calls to paid providers in CI. Do not invent applicant achievements, benchmark results or adoption data.
