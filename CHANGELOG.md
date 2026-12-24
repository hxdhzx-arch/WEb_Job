# Changelog

## v0.1.0

Based on [0bf2af3](https://github.com/hxdhzx-arch/WEb_Job/commit/0bf2af3280d31b1bb867040c3ef0562c04dbae74). The changes below were tested locally on 2026-12-24.

- Added the missing Stripe dependency, a Python 3.12 constraint snapshot, a virtual environment launcher and automatic local table creation. Removed the startup requirement for a Gemini key.
- Added a fictional résumé, configuration notices and a confirmation step before AI transmission. Removed device fingerprint loading from the editor, diagnosis and JD pages.
- Switched active PDF text extraction from PyMuPDF to pypdf. Added request, page, text and source-excerpt checks. Malformed analysis responses now return errors.
- Bound legacy résumé access to a verified session. Added server-side credit checks for diagnosis and JD matching, shared AI limits, scoped verification code tags and restrictions on simulated payments and direct subscription activation.
- Moved résumé text and password-protected access tokens out of navigation URLs. Added tests for account boundaries, optional integrations and browser export.
- Added a Python CI workflow, bilingual documentation and a [local verification record](docs/acceptance.md).
- Added the [MIT License](LICENSE) for original code and assets. Third-party materials retain their existing licenses.

Existing production deployment scripts are unchanged.
