# Security policy

## Reporting a vulnerability

Please do not open a public issue for security problems.

Report them privately through GitHub: go to the repository's **Security** tab and choose **Report a vulnerability** (GitHub security advisories). Include what you found, how to reproduce it, and what an attacker could do with it.

You should get a first reply within a week. Once the problem is confirmed we will work on a fix, and credit you in the advisory unless you prefer otherwise.

## Supported versions

Only the latest release on `main` receives security fixes.

## Running your own instance

OpenDine is self-hosted, so the security of an instance is also in the operator's hands. Before going to production, at least:

- set a random `SECRET_KEY` (32+ characters) and `ENVIRONMENT=production`;
- change the database password from the example value;
- serve the web app and the API over HTTPS;
- set `TRUSTED_PROXY_CIDRS` to your reverse proxy only;
- keep the optional integrations (Twilio, WhatsApp, Anthropic, email) off unless you use them, and keep their keys out of version control.
