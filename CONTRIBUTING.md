# Contributing to OpenDine

Thanks for taking the time. Bug reports, fixes, translations and small features are all welcome.

## Before you start

- For anything bigger than a bug fix, open an issue first so we can agree on the approach before you write the code.
- Security problems go through [SECURITY.md](SECURITY.md), not public issues.

## Setup

Follow "Local development" in the [README](README.md). In short: PostgreSQL from `docker compose up -d postgres`, the API from `apps/api`, the web app with `pnpm dev:web`.

## Making a change

1. Fork the repository and create a branch from `main`.
2. Keep the change focused: one fix or feature per pull request.
3. Add or update tests for what you change.
4. Run the checks:

   ```bash
   cd apps/api && ruff check . && ruff format --check . && pytest tests/ -q
   pnpm --filter @opendine/web lint
   pnpm --filter @opendine/web type-check
   pnpm --filter @opendine/web test
   pnpm --filter @opendine/mobile type-check
   ```

5. Open a pull request that says what changed and why, and how you tested it.

## Conventions

- Code, comments, identifiers and docs are in English.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/): `fix: ...`, `feat: ...`, `docs: ...`.
- User-facing web text goes in the message catalogs (`apps/web/messages/*.json`). Add new keys to every language; English is the default.
- Database changes need an Alembic migration in `apps/api/alembic/versions`.
- Never commit real credentials, `.env` files or personal data. Test data uses `example.com` addresses.

## License

By contributing you agree that your contribution is licensed under the same terms as the project ([LICENSE](LICENSE), FSL-1.1-ALv2).
