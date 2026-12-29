# Store Organizer

GitHub is authoritative for the active branch and its history. Start with
[UAHP](.handoff/PROTOCOL.md), [HANDOFF.md](HANDOFF.md) and the JSON files in
[.handoff](.handoff/). Check the remote SHA, recent commits, Actions, issues and
pull requests. Preserve concurrent edits. The Library handoff is a recovery copy.

- Keep inventory writes behind permissions, CSRF and explicit confirmation. Keep vision opt-in. Never commit photos of users, credentials, data dumps, OCR output from private labels or downloaded weights.
- Update the two guides in Markdown and PDF together when operator steps change. Keep the InvenTree procedure in both. Update app/metadata.py and the project notes in skill/store_organizer_skill.md for new builds.
- See [docs/RC.md](docs/RC.md) for reproduction. Compare correct, incorrect and empty primary fields on the same fixtures. Do not mask errors by dropping difficult inputs.
- Validate the handoff with `python3 .handoff/validate.py` on a full checkout. Keep Git messages concise, cumulative and in English. Use only authorizations granted for the current cycle. Tags, publication and deployment are separate actions.
