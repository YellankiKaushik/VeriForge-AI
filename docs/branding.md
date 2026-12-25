# Branding and compatibility

Previously developed as LakeGuard AI; some internal identifiers and historical evidence retain that name. VeriForge AI is the public product name. The intended repository slug is `VeriForge-AI`.

| Location | Retained occurrence | Reason | Migration risk |
|---|---|---|---|
| `backend/lakeguard/` and `backend/pyproject.toml` | Python import and distribution name | Existing scripts, tests and locked dependencies | High, import and lock compatibility |
| `backend/lakeguard/config.py`, scripts, environment examples and CI | `LAKEGUARD_*` | Existing operator configuration | High, deployments silently change settings |
| `backend/lakeguard/orchestration/` and `agents/` | `lakeguard-agent-v1` | Persisted graph and prompt versions | High, checkpoint resume and provenance |
| `backend/lakeguard/lakehouse/` | Catalog namespace and snapshot properties | Existing tables, lineage and reconciliation | High, historical queries and recovery |
| `backend/lakeguard/quality/export.py` | `_lakeguard_*` quarantine column names | Existing export schema | High, downstream CSV consumers |
| `frontend/next.config.ts` and `frontend/e2e/` | Environment names and test identifiers | Stable local startup and test contracts | Medium, scripts and CI |
| `docs/evidence/`, original design documents, Git history and `docs/portfolio/` historical images | Original product name and original results | Preserve provenance and actual outputs | High, rewriting would misrepresent history |

The operator UI, API title, demo heading, download filenames and current setup messages use VeriForge AI. Agent version labels display the version suffix while raw reports retain their original identifiers. Internal API routes, storage and runtime identifiers remain compatible. Historical evidence is preserved verbatim. The new geometric mark is original and does not use Google assets.

## Design references

The workspace uses a light neutral canvas, blue selected navigation, system fonts and compact surfaces. The [Material 3](https://m3.material.io/) page required JavaScript in the reference review. [Google Workspace](https://workspace.google.com/) and the [chart gallery](https://developers.google.com/chart/interactive/docs/gallery) provided publicly accessible guidance. [Drive](https://drive.google.com/) redirected to sign-in, so no signed-in Drive interface was inspected. The [Analytics help index](https://support.google.com/analytics/) and [WCAG quick reference](https://www.w3.org/WAI/WCAG22/quickref/) were consulted. The [Material Symbols](https://fonts.google.com/icons) page returned no readable text. Existing Lucide icons are used. No Google assets or runtime font services are used.
