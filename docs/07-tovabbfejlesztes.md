# Továbbfejlesztési irányok

A v1 tudatosan minimalista: mezőnkénti foglaltság-érzékelés, USB soros JSON-kimenet, semmi több. Ez a doksi azt gyűjti össze, merre lehet továbblépni, és — ami fontosabb — hogy az egyes irányokhoz elég-e a mostani hardver, vagy új NYÁK kell.

Kiindulási alap: a [firmware/config.py](../firmware/config.py) és a [hardware/DECISIONS.md](../hardware/DECISIONS.md) több helyen már előkészítette a bővítést — ezekre az alábbiakban konkrétan hivatkozunk.

## Rövid táv — csak szoftver

Ezekhez semmilyen hardvermódosítás nem kell, a mostani v1 node modulokkal és az ESP32 DevKitC-vel mennek.

- **WiFi/BLE esemény-streamelés.** Az ESP32-WROOM-32 modulban a WiFi és a BLE eleve benne van, a MicroPython mindkettőt támogatja. A firmware minden eseményt egyetlen `emit()` függvényen keresztül ír ki JSON-sorként ([firmware/main.py](../firmware/main.py)) — a transzport lecserélése (TCP/WebSocket a soros port mellett vagy helyett) ezen az egy ponton történik, a lépésfelismerő logikát nem érinti.
- **Lichess-integráció a Board API-val.** A hoszt oldali híd a soros JSON-eseményekből (a `move` esemény `uci` + `fen` mezőt is ad, lásd [06-firmware.md](06-firmware.md)) közvetlenül táplálhatja a lichess Board API-t. A chess.com-nak nincs nyilvános board API-ja — ott TODO marad, amíg ez nem változik.
- **python-chess a hoszt oldalon.** A [tools/monitor.py](../tools/monitor.py) már most UCI-lépéslistát gyűjt, amiből python-chess-szel PGN készíthető; ugyanez a könyvtár másodlagos legalitás-ellenőrzésként is futtatható a tábláról érkező lépéseken. Tiszta hoszt oldali fejlesztés, a firmware-hez nem kell nyúlni.

## Közép táv — kiegészítő hardver, a v1 modulok maradnak

- **Mezőnkénti LED lépésjavaslathoz.** WS2812 LED-szalag a node modulok *mellé*, a hordozólapra ragasztva (a mezőközéppontokhoz igazítva, a LED-ek felfelé világítanak a fán/keret résein át — a fény útját táblánként ki kell kísérletezni, TODO). Vezérléshez egy szabad ESP32 GPIO és külön 5 V táp kell; a modul-lánc öt ere foglalt, ezért a LED-adat külön vezetéken fut. A modulba *integrált* LED viszont már új NYÁK-ot (v2 node) jelentene.
- **Óra / DGT-kompatibilis kimenet.** A JSON-eseményfolyamból a hoszt oldalon emulálható a DGT táblaprotokoll, így a meglévő DGT-kompatibilis óra- és közvetítőszoftverek (pl. sakkórák, live board) bekötése hídprogrammal megoldható. Alternatíva: második UART az ESP32-n közvetlenül egy órához. Konkrét protokollválasztás: TODO.
- **Akkumulátoros üzem.** A szenzoroldal erre kifejezetten alkalmas: a DRV5032FA átlagfogyasztása 1,6 µA ([hardware/DECISIONS.md](../hardware/DECISIONS.md) D1), 64 darab is csak ~0,1 mA, a 74HC165 statikus fogyasztása elhanyagolható. A domináns fogyasztó az ESP32: a letapogatás aktív CPU-t igényel, ezért a stratégia a ciklusos üzem (light/deep sleep a szkennelések között, alacsonyabb `SCAN_HZ`). A DevKitC USB-UART hídja és LDO-ja miatt igazi akkus üzemhez csupasz WROOM modul vagy takarékos fejlesztőpanel kell — ez az ESP32 oldali hordozót érinti, a szenzormodulokat nem.

## Hosszú táv — új NYÁK vagy új architektúra

- **Bábu-azonosítás polaritás-kódolással.** Az előkészítés már megtörtént: a D2 döntés szerint *minden mágnes azonos pólussal lefelé* kerül a bábukba, pont azért, hogy a polaritás később információhordozó lehessen (pl. világos = északi, sötét = déli pólus lefelé). A mostani DRV5032FA viszont omnipoláris, tehát a polaritást elvből nem látja — ehhez v2 modul kell polaritásérzékeny (unipoláris/latch) szenzorral vagy szenzorpárral. A respin olcsó: a szenzor-lábkiosztás a generátorokban konfigurálható (`SENSOR_PINOUTS` a [generate_node_pcb.py](../hardware/generator/generate_node_pcb.py)-ban; open-drain szenzorhoz a sáv-változat, a [generate_strip_pcb.py](../hardware/generator/generate_strip_pcb.py) ad felhúzót a `--pullups` kapcsolóval).
- **Analóg hall / több küszöbszint.** Bábufajtánként eltérő mágnesméret (térerősség) + analóg hall-szenzor vagy több küszöb = részleges bábufajta-azonosítás. Új NYÁK kell (analóg jelút, ADC vagy multiplexer 64 csatornára), és az R3 kockázat ide hatványozottan érvényes: a szenzor- és mágnestűrések miatt mezőnkénti kalibráció nélkül nem életképes.
- **NFC.** Teljes értékű bábu-azonosítás (minden bábuban tag, mezőnként vagy pásztázva antenna) — teljesen új hardverréteg, nagyságrendekkel nagyobb fogyasztással és költséggel. Csak akkor éri meg, ha a polaritás- és térerősség-alapú megoldások kevésnek bizonyulnak.

## Mit tud a mostani hardver — mihez kell új NYÁK

| Funkció | v1 hardverrel megy? | Megjegyzés |
|---|---|---|
| WiFi/BLE streamelés | igen | ESP32-ben beépítve, csak firmware |
| Lichess Board API | igen | hoszt oldali híd a soros JSON-ból |
| python-chess PGN / legalitás | igen | csak hoszt oldal |
| WS2812 LED-szalag a modulok mellett | igen | +1 GPIO, +5 V táp, külön vezeték |
| Modulba integrált LED | nem | v2 NYÁK |
| Óra / DGT-kompatibilis kimenet | igen | hídprogram vagy második UART |
| Akkumulátoros üzem | részben | szenzorlánc igen; ESP32 hordozót cserélni kell |
| Polaritás-kódolt bábu-azonosítás | nem | mágnesek előkészítve (D2), de v2 modul kell polaritásérzékeny szenzorral |
| Analóg hall / több küszöb | nem | új NYÁK + kalibráció (R3) |
| NFC | nem | teljesen új hardver |

Kapcsolódó doksik: [01-architektura.md](01-architektura.md) (architektúra), [03-elektronika.md](03-elektronika.md) (bekötés), [06-firmware.md](06-firmware.md) (konfiguráció és JSON protokoll), valamint a [hardware/DECISIONS.md](../hardware/DECISIONS.md) döntési jegyzőkönyv.
