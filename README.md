<p align="center"><img src="https://raw.githubusercontent.com/adkulik/ha-szep-kartya/main/custom_components/szep_kartya_hu/brand/icon.png" alt="SZÉP Kártya logo" width="128"></p>

# SZÉP Kártya

[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=adkulik&repository=ha-szep-kartya&category=integration)
[![GitHub release](https://img.shields.io/github/v/release/adkulik/ha-szep-kartya)](https://github.com/adkulik/ha-szep-kartya/releases)
[![License](https://img.shields.io/github/license/adkulik/ha-szep-kartya)](LICENSE)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-adkulik-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/adkulik)
[![GitHub Sponsors](https://img.shields.io/badge/GitHub%20Sponsors-adkulik-EA4AAA?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/adkulik)

A SZÉP Kártyád egyenlege a Home Assistantban. *([English below](#english))*

| Bank | Állapot |
| --- | --- |
| OTP | Működik, belépés nélkül: kártyaszám és telekód kell hozzá |
| K&H, MBH | Még nem. Mindkettő e-mailes kódot kér a belépéshez.

Ez egy független, nem hivatalos projekt, egyik bankhoz sincs köze.

## Mit kapsz

| Entitás | Mi ez |
| --- | --- |
| Szálláshely zseb, Aktív Magyarok zseb | A két zseb egyenlege |
| Teljes egyenleg | A kettő együtt |
| Havi költés, Havi feltöltés | A naptári hónap összegei, a telepítéstől számolva |
| Utolsó változás | Az utolsó költés (mínusz) vagy feltöltés (plusz) |
| Tranzakció (esemény) | `spending` vagy `top_up`, az összeggel (`amount`), a zsebbel (`pocket`) és az új egyenleggel (`balance`) |
| Lekérdezési hiba | Bekapcsol, ha a látható egyenleg régi lehet; az okot is mutatja |
| Utolsó sikeres lekérdezés, Lekérdezés most | Időpont és gomb |

A költést az egyenleg változásából számolja, ezért azt nem tudja, **hol** vásároltál. Az egy órán belüli tételek
összevonva látszanak: ha ugyanabban az órában feltöltés és költés is történt, csak a különbségük.

## Telepítés

1. Nyisd meg a Marketplace-t (2026.11 előtt: HACS), és keress rá: **SZÉP Kártya**, vagy használd ezt a gombot:

   [![Nyisd meg a SZÉP Kártya-t a saját Home Assistantod Marketplace-ében.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=adkulik&repository=ha-szep-kartya&category=integration)

   Ha még nem találod, mert a felvétele a katalógusba folyamatban van: jobb felső menü → **Egyéni tárolók** →
   `https://github.com/adkulik/ha-szep-kartya`, típus: **Integráció**.
2. Telepítsd, és indítsd újra a Home Assistantot.
3. **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → SZÉP Kártya**, vagy használd ezt a gombot:

   [![Nyisd meg a saját Home Assistantodat, és kezdd el a SZÉP Kártya beállítását.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=szep_kartya_hu)
4. Add meg a 16 jegyű kártyaszámot és a 3 jegyű telekódot. Ha nem változtattad meg, ez a kártyaszám utolsó három számjegye.

Új kártyát vagy telekódot kaptál? Az integráció menüjében válaszd az **Újrakonfigurálást**; az előzmények megmaradnak.
Ha eddig az `ofalvai/home-assistant-szep-kartya` integrációt használtad, azt kapcsold ki, hogy ne kérdezze le kettő az egyenleget.

## Példa: értesítés költésről

```yaml
triggers:
  - trigger: state
    entity_id: event.otp_szep_kartya_1234_tranzakcio
    not_from: unavailable
conditions:
  - condition: state
    entity_id: event.otp_szep_kartya_1234_tranzakcio
    attribute: event_type
    state: spending
actions:
  - action: notify.mobile_app_telefonom
    data:
      message: >
        SZÉP Kártya: {{ trigger.to_state.attributes.amount }} Ft költés,
        maradt {{ trigger.to_state.attributes.balance }} Ft.
```

## Hogyan működik

- Óránként egyszer kérdez, az OTP nyilvános egyenleglekérdező oldalán. Hiba után ritkábban. Újraindításkor a tárolt értéket
  használja, ha az még egy óránál frissebb.
- Ha a bank captchát kér, 12 órát vár, és szól. A captchát nem kerüli meg.
- Hibás telekóddal nem próbálkozik újra, hanem bekéri a jót.
- A kártyaszámot és a telekódot a saját Home Assistantod tárolja, és csak a banknak küldi el. A naplóba és a diagnosztikába nem
  kerülnek bele. A Home Assistant a beállításokat nem titkosítja, ezért védd a hozzáférést: használj kétlépcsős belépést és
  titkosított biztonsági mentést. Lejárati dátumot és CVC-kódot az integráció nem kér.

## Támogatás

Az integráció ingyenes, és az is marad. Ha hasznosnak találod, támogathatod a további fejlesztést:

<a href="https://buymeacoffee.com/adkulik"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="50"></a>
<a href="https://github.com/sponsors/adkulik"><img src="https://raw.githubusercontent.com/adkulik/ha-szep-kartya/main/images/github-sponsors-button.png" alt="Sponsor on GitHub" height="50"></a>

## English

Shows the balance of Hungarian OTP SZÉP cards: a sensor per pocket, the total, monthly spending and top-ups, and an event for
automations. Search for it in the Marketplace (HACS before 2026.11), or add this
repository there as a custom one while it is not in the catalog yet. Restart, then add **SZÉP Kártya** and enter the 16 digits of the card
and the 3-digit TeleKód. It reads the balance once an hour, less often after failures, and does not get around CAPTCHAs.
Spending is worked out from balance changes, so it cannot tell where you paid. The card number and the TeleKód are
stored in your own Home Assistant, which does not encrypt its settings, and are sent only to the bank; the expiry date and the CVC
are never asked for. K&H and MBH cards are not supported yet; testers
are welcome. This is an unofficial project with no connection to the banks.

[![Open your Home Assistant instance and open SZÉP Kártya in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=adkulik&repository=ha-szep-kartya&category=integration)
[![Open your Home Assistant instance and start setting up SZÉP Kártya.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=szep_kartya_hu)

### Support

This integration is free and will stay free. If you find it useful, you can support further development:

<a href="https://buymeacoffee.com/adkulik"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="50"></a>
<a href="https://github.com/sponsors/adkulik"><img src="https://raw.githubusercontent.com/adkulik/ha-szep-kartya/main/images/github-sponsors-button.png" alt="Sponsor on GitHub" height="50"></a>
