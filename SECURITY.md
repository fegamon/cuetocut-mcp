# Security Policy

## Scope and support

This is a local Windows media-processing tool, not a sandbox. Only the current `main` revision is considered for fixes; no maintained older release line or response-time commitment is offered. Use trusted media in a private workspace, keep Python and FFmpeg patched, and review code before connecting an MCP client. Client permissions and approval prompts are not security boundaries implemented by this project.

Potential issues include path escapes, unintended file access or execution, unsafe subprocess arguments, privacy leaks, capture without consent and hostile-media handling. Do not test against systems or data you do not own or have explicit permission to test.

## Report privately

On the repository's **Security → Advisories** page, choose **Report a vulnerability**. This requires the repository owner to enable GitHub private vulnerability reporting. Include the affected revision, a minimal synthetic reproduction, expected and actual behavior, and likely impact. Redact credentials, personal information, machine paths and media metadata. Do not include a weaponized sample when a harmless explanation is sufficient.

If the private button is missing, do not post exploit details in a public issue. Open a minimal issue asking maintainers to enable private vulnerability reporting, without disclosing the vulnerability, and wait for a private channel. No security email address is provided or implied.

Coordinate disclosure with maintainers through the private report. Maintainers should acknowledge when able, assess impact, reproduce safely, prepare a fix and regression test, and discuss an advisory and disclosure timing with the reporter. No bounty or guaranteed timeline is offered. If a credential was exposed, its owner must revoke or rotate it; deleting a file or rewriting history does not revoke access.
