# WEb_Job

Build a Chinese-language résumé in a browser, switch between 14 layouts and download an editable Word document. The editor and Word export work without an account or API key. Optional Google Gemini features can review a résumé against a job description.

[中文使用说明](docs/zh-CN.md) · [Acceptance report](docs/acceptance.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

**Review status.** These instructions describe the local `maintenance/local-first` candidate. Public `main` at `0bf2af3` predates these fixes. No release or formal license file accompanies this candidate. Keep the development server on your computer.

![The editor showing the fictional applicant 林星舟, a selected template and a live preview](docs/builder.png)

## Run locally

Use Python 3.12 with `venv` and pip. The launcher uses Bash. The first install requires package downloads or a populated package cache.

The public source is available with the following commands. During review, apply the complete patch supplied separately to the indicated base. **Skip this block if you already have the candidate checkout.**

```bash
git clone https://github.com/hxdhzx-arch/WEb_Job.git
cd WEb_Job
git switch -c review-local 0bf2af3280d31b1bb867040c3ef0562c04dbae74
git apply --check ../WEb_Job-full.diff
git apply ../WEb_Job-full.diff
```

From the candidate root, run the launcher. It creates `.venv`, installs runtime dependencies and starts Flask. No `.env` file is required.

```bash
PYTHON=python3.12 ./run.sh
```

Open [the editor](http://127.0.0.1:5000/builder). If port 5000 is busy, run `PORT=51874 PYTHON=python3.12 ./run.sh` and use that port. Stop with Ctrl+C. The default database is `data/resume_ai.db` and tables are created at startup. A process-generated signing key invalidates local sessions on restart. No administrator is seeded by the launcher.

For a manual install with the versions used in the acceptance run, use a fresh directory and run the following instead.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -c constraints-py312.txt
.venv/bin/python app.py
```

### Try a fictional résumé

1. In a fresh browser profile, select **载入虚构示例**. Confirm only if you can replace the current draft. The [sample](static/demo.json) uses fictional people and organizations.
2. Change **目标职位** to `自动化测试工程师`. Choose **清新** and reload. Check the title and selected layout.
3. Click **导出 Word**. The DOCX contains editable sections and bullets. Its typography can differ from the browser preview. For the web layout, use browser print preview and inspect page breaks.

## What works

| Entry point | Local behavior | Dependencies and gaps |
| --- | --- | --- |
| `/builder` | Edit, preview, save a browser draft, import/export JSON, export DOCX and open print UI | Layout selection is local. Word export uses Flask and python-docx. Multi-page printing needs manual checks. |
| PDF import | pypdf reads selectable text on the Flask host | Filling the form requires Gemini. No OCR or standalone text download. Encrypted, empty and malformed files are rejected. |
| `/resume` | Enter a résumé and validate input | Diagnosis, summaries and rewriting require Gemini. A score is advisory. |
| `/jd` | Enter a job description or select an example | Matching, keyword suggestions and career advice require Gemini. No measured hiring or ATS pass probability. |
| `/career-tools` | Calculate a rough salary estimate in JavaScript | Offer comparison requires Gemini. Calculation accuracy has not been audited. |
| `/dashboard` | Account registration, password login and saved projects use v1 APIs | Account isolation tested via API. Full account lifecycle, email delivery and live billing remain unverified. |
| `/personal-site` and `/web-resume` | Existing presets, conversion and publishing routes remain | AI generation requires Gemini. Review visibility and access controls before publishing. No hosting service is provided. |
| `/healthz` | Checks the database with `SELECT 1` | External service flags report configuration only. |

![Career tools with a sample salary input and an unconfigured AI notice](docs/career.png)

## Data flow

```mermaid
flowchart LR
  B[Browser] --> L[Local draft storage]
  B --> F[Flask on loopback]
  F --> D[(SQLite by default)]
  F --> W[python-docx]
  W --> B
  F --> P[pypdf text extraction]
  P --> A[AI consent and limits]
  F --> A
  A --> M[Pattern masking]
  M --> G[Google Gemini]
  F -. optional .-> S[SMTP and Stripe]
```

`app.py` wires pages, export and legacy routes. `backend/api/` contains versioned account, project and billing endpoints. `services/` contains AI, verification and legacy SQLite code. `templates/` and `static/` serve the UI.

### Optional services and privacy

Copy [.env.example](.env.example) to `.env` only if needed. Keep secrets out of source control. Set `GEMINI_API_KEYS` on the server and restart to enable AI. Actual requests may incur costs. Use a provider-side spending limit. The default model name is configurable with `GEMINI_MODEL`. Live availability has not been verified.

- The browser asks before sending AI input. The server requires `X-AI-Consent: gemini` for configured AI processing. This header records a client assertion. It does not authenticate the caller.
- Résumé text, job descriptions, extracted PDF text, salary or offer details may reach Google. Pattern masking can miss names, employers and contact details. Remove sensitive information first. The editor uses up to 4,000 extracted characters for AI import and site generation uses up to 5,000 résumé characters.
- Prompts forbid fabricated qualifications or achievements. Selected rewrites reject new numbers and common credential terms. PDF fields must match source excerpts. Review every proposed change against the original. Semantic errors and false rejections remain possible.
- Word export sends the résumé to the running Flask server. Signed-in editing may save projects to the database. Browser drafts persist across reloads. Clearing browser data leaves server records intact. Avoid shared devices and never publish a real résumé during tests.
- The default request cap is 5 MiB including multipart overhead. PDF input is limited to 10 pages and 30,000 extracted characters. Parsing runs in the web process. Use trusted fixtures only.
- AI routes share in-memory limits of 10 requests per IP per minute and 50 per process per day. Restarting resets counters. Multiple workers do not share them. Diagnosis and JD matching also debit 100 legacy credits per accepted attempt before model execution, including attempts that later fail.
- Legacy résumé endpoints require a verified session. v1 projects use bearer tokens. The two stores have separate identities. SMTP is needed for real email codes. Legacy tables still use local SQLite even when `DATABASE_URL` changes the ORM database.

The defaults target single-machine use. Before any network deployment, review untrusted HTML and uploads, token storage, logging and retention, migrations, shared limits, backups, real email and payment workflows. `requirements-server.txt` lists optional server dependencies. Existing deployment scripts are outside this acceptance run.

## Verify and contribute

```bash
.venv/bin/python -m pip install -r requirements-dev.txt -c constraints-py312.txt
.venv/bin/python -m pip check
.venv/bin/python -m pytest -v
```

The tests use isolated databases, synthetic files and mocked providers. [CI](.github/workflows/test.yml) runs the Python checks. [Reproduction steps](docs/acceptance.md) include the separate Chrome test and individual results.

### Maintenance priorities

1. Compare the overlapping [career tools PR #1](https://github.com/hxdhzx-arch/WEb_Job/pull/1) and [PR #2](https://github.com/hxdhzx-arch/WEb_Job/pull/2) against current behavior. Add contract tests before adopting any missing APIs.
2. Add multilingual PDF fixtures, isolate document parsing, improve draft validation and check print layouts on long résumés.
3. Plan migration of legacy identities, shared spending controls and a retention policy. Verify sandbox services separately before evaluating public hosting.

### License status

The previous README mentioned MIT. The repository has no formal `LICENSE` file. Copyright ownership, third-party materials and redistribution permissions remain under review. This candidate adds no license grant.
