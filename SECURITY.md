# Security

## Reporting

If you find a vulnerability, please email the maintainer instead of opening a public issue. Include reproduction steps and the affected version.

## Tenant boundary

WenLan is a multi-tenant demo. Every conversation, message, run, document, and chunk carries a `tenant_id`, and all reads are filtered in SQL. Retrieval only loads chunks for the active tenant.

The demo uses an `X-Tenant-Id` header to switch workspaces. **This is not authentication.** Deploy behind a trusted gateway that authenticates users, resolves their tenant, and overwrites the header. Do not expose the demo directly to the public internet with writable data.

## Model data

When an LLM key is configured, prompts include the topic, framework, and retrieved source snippets. Do not put classified or personal data into a workspace connected to a third-party model. Use a local or approved model endpoint for sensitive material.

## Secrets

- `.env` is ignored by git.
- API keys are read from environment variables only.
- The frontend never receives the model key.
