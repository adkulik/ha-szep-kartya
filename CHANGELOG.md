# Változások / Changelog

Minden itt szereplő verzió egy kiadás. / Every version here is a release.

## 1.0.3

- README: új fejléc (logó és egy sor jelvény) és Támogatás rész Buy Me a Coffee és GitHub Sponsors gombbal. Más nem változott. / README: new header and a Support section. Nothing else has changed.

## 1.0.2

- Ha a bank magát a kártyát utasítja el, az integráció ezt mondja, és nem azt, hogy ismeretlen választ kapott. A bank hibakódja a
  naplóba kerül, kártyaadat nélkül. / When the bank refuses the card itself, the integration now says so. The bank's error code goes
  to the log, without any card data.
- Azt a választ is elfogadja, amelyben csak az egyik zseb szerepel. / It also accepts an answer with only one of the pockets.

## 1.0.1

- A HACS mostantól a kiadáshoz csatolt zip fájlból telepít, így a letöltések száma is látszik. A működés nem változott. / HACS now
  installs from a zip file attached to the release, so downloads are counted. Nothing else has changed.

## 1.0.0

Az első végleges kiadás. Valódi OTP SZÉP Kártyával is kipróbálva; a működése a 0.9.0-hoz képest nem változott. / The first stable
release. Tried with a real OTP SZÉP card; nothing has changed since 0.9.0.

## 0.9.0

Próbakiadás OTP SZÉP Kártyához. / Trial release for OTP SZÉP cards.

- Beállítás a felületről, több kártyával is. / Set up in the UI, with as many cards as you like.
- Külön szenzor a Szálláshely és az Aktív Magyarok zsebhez, és egy az összegüknek. / A sensor for each pocket and one for the total.
- Havi költés és feltöltés, utolsó változás, és esemény az automatizálásokhoz. / Monthly spending and top-ups, the last change, and an event for automations.
- Hiba esetén megmarad az utolsó egyenleg, és látszik, hogy régi. / The last balance stays when a reading fails, and you can see that it is old.
