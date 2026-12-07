# Security

## Reporting a problem

Please report security problems privately. If GitHub private vulnerability reporting is available, use
[**Report a vulnerability**](https://github.com/WillyBuilds/TGX-1.0-release/security/advisories/new)
in the repository's **Security** tab. While the repository is private, contact a maintainer through an existing
private channel.

Project contact email: [Maintainer to provide a project email before publication.]

Examples of what to report: a way to make TGX run code from a table or a file name, read or write files outside
its folders, leak per-patient data into a report, or accept a downloaded file that does not match its recorded
fingerprint.

## What TGX does to stay safe

- It reads tables as data only: no `eval`, no pickle files, no shell commands built from input.
- The public research input scripts use HTTPS and check downloaded files against recorded SHA-256 fingerprints.
- Text from a table (column names, group names) is escaped before it goes into an HTML page, so a browser shows
  it as text and never runs it. A test checks this.
- Reports contain aggregate findings, counts and rates. The brief applies the small-count rules described in
  [the grading rules](docs/grading-rules.md).
- The documented local setup requires no key or password.
- `requirements.txt` pins Python package versions. The GitHub workflows pin actions by commit and run checks
  with synthetic fixtures and saved aggregate results.

## Supported versions

Only the newest release is supported.
