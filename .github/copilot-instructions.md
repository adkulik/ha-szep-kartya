# SZÉP Kártya

A Home Assistant custom integration (domain `szep_kartya_hu`) that shows the balance of Hungarian SZÉP cards. Distributed through HACS.

## Layout

- `custom_components/szep_kartya_hu/banks/`: one module per bank. A client returns `{pocket: forints}` or raises a `BankError`.
- `ledger.py`: works out spending and top-ups; no Home Assistant code.
- `coordinator.py`: schedule, back-off, storage and repair issues.
- `tests/`: pytest tests. `CHANGELOG.md`: one section per version, written for users.

## Rules for changes

- Card numbers, TeleKóds and answers of the bank must never reach logs, diagnostics, issues or test files.
- Never add code that gets around a CAPTCHA or reads one-time codes from a mailbox.
- Never repeat a query with credentials the bank has refused, and do not query more often than once an hour.
- Everything on the event loop is async. No new dependencies unless a bank needs one.
- Texts live in `strings.json`, mirrored in `translations/en.json` and `translations/hu.json`. Keep them in step.
- A release is a new `version` in `manifest.json` with a matching `## <version>` section in `CHANGELOG.md`; pushing it to `main` publishes it.
- Checks that must pass: `pip install -r tests/requirements.txt && pytest -q`, plus hassfest and HACS validation.
