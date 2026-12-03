# CVE Discovery Evidence

This folder contains the evidence for the 30 CVEs reported in the paper.

## Structure

- `CVE_list.csv` — the 30 CVEs (ID, CVSS, project, per-application run mapping)
- `cve_evidence_logs.zip` — all run logs (78 files), organized per application:
  `<app>/<run_id>_terminal.log` + `<run_id>_meta.json`

## Notes

- The logs are the historical SQLiPecker runs (runs 000021–000541) against the
  vulnerable applications (CodeAstro Real Estate, Campcodes Hospital,
  PHPGurukul Fire Reporting, code-projects NEWS-BUZZ, Projectworlds Life
  Insurance, Jasmin Ransomware).
- The Refugee Food Management System CVEs (CVE-2025-15209…15212) were
  discovered against the live deployment (not included in the local Docker
  lab); their evidence is documented in the paper's CVE-verification section.
- Only terminal logs and run metadata are included; no model API keys or
  unrelated experiment outputs are shipped.
