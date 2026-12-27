# SZÉP Kártya integration – design (approved 2026-12-27)

**Why:** `ofalvai/home-assistant-szep-kartya` has not changed since January 2023, reads one pocket only, hides failures and is
set up in YAML. It has no licence, so this is written from scratch.

**Goals (v1.0):** OTP SZÉP cards, set up in the UI, several cards; a sensor per pocket (accommodation, Active Hungarians) and a
total; time of the last successful reading; spending and top-ups worked out from balance changes (last change, monthly totals,
event entity); the last value survives failures and restarts, but the failure shows; Hungarian and English.

**Non-goals:** transaction history, K&H and MBH in v1.0, getting around a CAPTCHA, reading one-time codes from a mailbox.

**Constraints:** domain `szep_kartya_hu` (the old one is `szep_kartya`); one reading an hour, less often after failures;
restarts must not cause extra readings; card number and TeleKód never reach logs or diagnostics.

**Approaches:**
1. Quick balance query, card number + TeleKód (chosen): no login, works unattended.
2. Customer portal login: gives transactions, but needs the portal password; whether it can be automated is not known.
3. K&H and MBH in v1.0: both send a one-time code by e-mail, and there is no card to test with. They come later, each as its own
   module in `banks/`, once testers are found.
