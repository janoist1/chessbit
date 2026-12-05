# Firmware

A chessbit firmware MicroPython alatt fut az ESP32-n: 50 Hz-cel olvassa a 74HC165 láncot, debounce-ol, a mezőfoglaltság változásaiból sakklépéseket rekonstruál, és JSON-sor eseményeket ír az USB soros konzolra — ugyanott egysoros szöveges parancsokat fogad. A lánc kétféle hardverből épülhet: mezőnkénti **node modulokból** (az alapértelmezett építés) vagy 8 mezős **sávokból** — a `CHAIN_MODE` beállítás választ köztük, minden más (protokoll, parancsok, események) azonos. Ez a dokumentum a telepítést, a [config.py](../firmware/config.py) beállításait, a teljes soros protokollt és a lépésfelismerés viselkedését írja le.

A hardver oldala: [04-nyak.md](04-nyak.md); az elektromos döntések háttere: [hardware/DECISIONS.md](../hardware/DECISIONS.md).

## MicroPython telepítése az ESP32-re

Kell: ESP32 DevKitC (WROOM-32), a hivatalos `ESP32_GENERIC` MicroPython build (**legalább 1.22**) a [micropython.org](https://micropython.org/download/ESP32_GENERIC/) oldalról, és az `esptool`:

```sh
pip install esptool
# a port macOS-en pl. /dev/tty.usbserial-0001, Linuxon /dev/ttyUSB0
esptool.py --chip esp32 --port /dev/tty.usbserial-0001 erase_flash
esptool.py --chip esp32 --port /dev/tty.usbserial-0001 --baud 460800 \
    write_flash -z 0x1000 ESP32_GENERIC-v1.22.x.bin
```

(A `.bin` fájlnevet a ténylegesen letöltött verzióra cseréljük.)

## A chessbit fájlok feltöltése

Az `mpremote` a hivatalos eszköz; a repó `firmware/` könyvtárából:

```sh
pip install mpremote
cd firmware
mpremote cp config.py main.py :
mpremote cp -r lib :
mpremote reset
```

A `main.py` bootoláskor automatikusan elindul, és onnantól az USB soros konzolon (115200 baud) ömlenek a JSON események. Interaktív nézelődéshez `mpremote repl` (kilépés: `Ctrl-]`), vagy a kényelmesebb [tools/monitor.py](../tools/monitor.py) (lásd lent). Ha a tábla épp fut, az `mpremote` a másoláshoz magától megszakítja.

## A config.py beállításai

Minden hangolható érték a [firmware/config.py](../firmware/config.py)-ban van — a saját huzalozáshoz és szereléshez ezt kell igazítani:

| Beállítás | Alapérték | Mit csinál |
|---|---|---|
| `CHAIN_MODE` | `"node"` | `"node"`: mezőnkénti node modulok lánca, forrasztott drótokkal (az alapértelmezett építés); `"strip"`: 8 mezős sávok |
| `NODE_ROWS` / `NODE_COLS` | `8` / `8` | node mód: a tábla mérete modulokban (sor × oszlop) — tetszőleges méret (6×6, 10×10) megy új hardver nélkül |
| `NODE_SERPENTINE` | `True` | node mód: minden második sor fordított vonal-sorrendben van drótozva (a lánc kígyózik) |
| `NODES_FROM_RANK8` | `False` | node mód: `True`, ha az 1. modul (az ESP32-höz kötött) sora a 8. sor, nem az 1. |
| `NODE_FIRST_IS_FILE_H` | `False` | node mód: `True`, ha az 1. modul a saját sorának h-vonal felőli végén ül |
| `NUM_STRIPS` | `8` | sáv mód: 8 mezős sávok száma a láncban (normál táblán 8) |
| `STRIPS_FROM_RANK8` | `False` | sáv mód: `True`, ha a strip #1 (az ESP32-höz legközelebbi) a 8. sor alatt van, nem az 1. alatt |
| `BIT0_IS_FILE_H` | `True` | sáv mód: a regiszter `D0` bemenete a h-vonal felőli oldalon ül — a strip v1 NYÁK-nál ez az alapeset, ha J1 az a-vonal felől van |
| `SERPENTINE` | `False` | sáv mód: `True`, ha minden második sáv 180°-kal elforgatva van szerelve (a lánc kígyózik) |
| `PIN_SCK` | `18` | CLK minden modulra/sávra (74HC165 `CP`); 47–100 Ω soros ellenállás az ESP32 felőli végen |
| `PIN_MISO` | `19` | DATA — node módban az 1. modul CTRL padsoráról, sáv módban a strip #1 J1-éről (74HC165 `Q7`) |
| `PIN_MOSI` | `23` | a lánc nem használja, de a hardveres SPI-hez ki kell jelölni |
| `PIN_LOAD` | `5` | LOAD minden modulra/sávra (74HC165 `/PL`); 47–100 Ω soros ellenállás |
| `SPI_BAUD` | `1_000_000` | 1 MHz; többméteres kábelezésen/drótláncon soha ne menjünk 4 MHz fölé — ha a forrasztott lánc instabil, 250–500 kHz-re váltsunk vissza |
| `SPI_POLARITY` / `SPI_PHASE` | `1` / `0` | SPI mode 2 — a betöltött Q7 bitet még az első léptető él előtt mintavételezi; ha egybites rotáció látszik, a dokumentált tartalék a mode 0 ≤ 2 MHz-en (R4) |
| `USE_SOFT_SPI` | `False` | `True` → `machine.SoftSPI` tetszőleges lábakon (lassabb) |
| `INVERT_BITS` | `True` | a hall-kapcsolók aktív-alacsonyak (alacsony kimenet = mágnes van); maradjon `True` |
| `SCAN_HZ` | `50` | láncolvasási frekvencia |
| `DEBOUNCE_MS` | `125` | egy változásnak ennyi ideig folyamatosan fenn kell állnia, hogy elfogadjuk (a DRV5032FA maga is ad hozzá max. ~75 ms mintavételi késleltetést) |
| `COMMIT_DELAY_MS` | `300` | ennyi csendes idő után commitolódik egy felismert lépés |
| `PENDING_TIMEOUT_MS` | `10000` | ha egy eltérés ennyi ideig nem áll össze lépéssé → `desync` esemény |
| `AUTO_NEWGAME` | `True` | ha a fizikai állás visszaáll a kezdőállásra, a játszma automatikusan újraindul |
| `VERBOSE_EVENTS` | `False` | `True` → a nyers `lift`/`place` események is kimennek JSON-ként |

Node módban a lánc modulonként **egy bájtot** ad (csak a bit 7 — az elsőként kiléptetett `D7` bit — hordoz szenzoradatot, a többi 0-t olvas): a 8×8-as tábla 64 bájtja 1 MHz-en ~0,5 ms alatt fordul. Sáv módban 8 bájt jön, mind a 8 bit használt (~64 µs). Mindkettő bőven belefér az 50 Hz-es scan-ciklusba; a leképezést a [`lib/board_state.py`](../firmware/lib/board_state.py) `build_node_map` / `build_square_map` függvénye végzi.

## Soros JSON protokoll — referencia

Kimenő irányban minden esemény egy-egy sor JSON, `ev` kulccsal. Bemenő irányban egysoros szöveges parancsok (newline-nal zárva).

### Események

**`boot`** — induláskor. Ha a tábla nem kezdőállásban van, figyelmeztet, és a pillanatnyi foglaltságot fogadja el igazságnak:

```json
{"ev": "boot", "occupied": 32}
{"ev": "boot", "warning": "board is not in the start position", "occupied": 31}
```

**`move`** — commitolt lépés. `uci`: a lépés UCI-ban (promóciónál `q/r/b/n` utótaggal); `color`: a lépő fél (`w`/`b`); `piece`: a lépő bábu FEN-betűje; `capture`: a leütött bábu FEN-betűje vagy `null`; `flags`: lista, lehetséges elemei `castle`, `en_passant`, `promotion_assumed_queen`, `geometry_suspect` (a lépés geometriailag gyanús, pl. csúsztatott bábu); `fen`: az állás a lépés után.

```json
{"ev": "move", "uci": "e2e4", "color": "w", "piece": "P", "capture": null, "flags": [], "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"}
{"ev": "move", "uci": "e4d5", "color": "w", "piece": "P", "capture": "p", "flags": [], "fen": "rnbqkbnr/ppp1pppp/8/3P4/8/8/PPPP1PPP/RNBQKBNR b KQkq - 0 2"}
{"ev": "move", "uci": "e1g1", "color": "w", "piece": "K", "capture": null, "flags": ["castle"], "fen": "r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQ1RK1 b kq - 5 4"}
{"ev": "move", "uci": "e5d6", "color": "w", "piece": "P", "capture": "p", "flags": ["en_passant"], "fen": "rnbqkbnr/1pp1pppp/p2P4/8/8/8/PPPP1PPP/RNBQKBNR b KQkq - 0 3"}
{"ev": "move", "uci": "e7e8q", "color": "w", "piece": "P", "capture": null, "flags": ["promotion_assumed_queen"], "fen": "k3Q3/8/8/8/8/8/8/4K3 b - - 0 42"}
```

**`pending`** — a tábla eltér az utolsó commitolt állástól, de az eltérés (még) nem áll össze lépéssé; a csendes idő letelte után egyszer jelenik meg. `vacated`: kiürült mezők, `filled`: megtelt mezők:

```json
{"ev": "pending", "vacated": ["e2"], "filled": []}
```

**`desync`** — a függő eltérés `PENDING_TIMEOUT_MS` alatt sem oldódott fel:

```json
{"ev": "desync", "vacated": ["e2"], "filled": ["e5"], "hint": "unmatched board change; fix pieces or send 'sync'"}
```

**`newgame`** — a játszma újraindult (`reset` parancs, vagy `AUTO_NEWGAME` mellett a kezdőállás visszaállítása):

```json
{"ev": "newgame", "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"}
```

**`undo`** — az utolsó lépés visszavonva (az `undo` parancs válasza):

```json
{"ev": "undo", "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"}
```

**`synced`** — a `sync` parancs válasza: a fizikai foglaltság lett az igazság. Az `unknown` azok a mezők, ahová úgy került bábu, hogy a kiléte nem tudható — ezek a belső táblán `?`-ként szerepelnek:

```json
{"ev": "synced", "unknown": ["e4"]}
```

**`fen`** — a `fen` parancs válasza:

```json
{"ev": "fen", "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"}
```

**`promotion_amended`** — a `promote` parancs válasza:

```json
{"ev": "promotion_amended", "square": "e8", "piece": "R", "fen": "k3R3/8/8/8/8/8/8/4K3 b - - 0 42"}
```

**`error`** — hibás vagy nem értelmezhető parancs:

```json
{"ev": "error", "msg": "unknown command: foo"}
{"ev": "error", "msg": "nothing to undo"}
{"ev": "error", "msg": "last move was not a promotion"}
```

**`lift` / `place`** — csak `VERBOSE_EVENTS = True` mellett, minden debounce-olt nyers átmenetre:

```json
{"ev": "lift", "sq": "e2"}
{"ev": "place", "sq": "e4"}
```

### Parancsok

| Parancs | Hatás | Válasz |
|---|---|---|
| `fen` | aktuális állás lekérése | `fen` esemény |
| `board` | belső tábla bábubetűkkel | **nyers ASCII, nem JSON** (több soros rajz) |
| `raw` | debounce-olt fizikai foglaltság (`#` = foglalt) — a szenzortérkép belövéséhez | **nyers ASCII, nem JSON** |
| `undo` | utolsó commitolt lépés visszavonása (előbb a bábukat kell visszarakni!) | `undo` vagy `error` |
| `sync` | a pillanatnyi fizikai foglaltság elfogadása igazságnak | `synced` |
| `reset` | játszma vissza a normál kezdőállásba | `newgame` |
| `promote <qrbn>` | az utolsó promóció bábutípusának javítása (pl. `promote r`) | `promotion_amended` vagy `error` |

## A lépésfelismerés viselkedése

A hardver csak foglaltságot lát (mágnes van / nincs). A tracker a kezdőállásból indulva teljes bábutérképet vezet, így a bábuk kiléte mindig ismert — az egyetlen kivétel a promóció. Egy felismert lépésminta csak azután commitolódik, hogy a tábla `COMMIT_DELAY_MS` (300 ms) ideig csendes volt — ezért nem commitolódik félkész sánc, és ezért nem zavarnak a mezőkön átcsúsztatott bábuk tranziensei.

```mermaid
stateDiagram-v2
    state "Nyugalom" as N
    state "Függőben" as P
    state "Desync" as D
    [*] --> N
    N --> P: LIFT/PLACE esemény
    P --> N: minden érintett mező visszaállt — igazítás, nincs esemény
    P --> N: minta illeszkedik + 300 ms csend — move esemény
    P --> D: 10 s után sincs illeszkedés — desync esemény
    D --> N: bábuk rendezése vagy sync parancs
```

- **Egyszerű lépés:** egy saját mező kiürül, egy üres mező megtelik.
- **Igazítás:** ha minden megérintett mező visszaáll a commitolt állapotába, a függő állapot esemény nélkül törlődik — a bábuk megigazítása nem generál lépést.
- **Ütés — bármelyik sorrendben:** a célmezőnek egy LIFT-et kell látnia, és a végén foglaltnak kell lennie. Mindegy tehát, hogy előbb vesszük le a leütött bábut és utána tesszük rá a sajátunkat, vagy előbb emeljük fel a sajátunkat; ha több ütésjelölt is van, a bábu geometriai elérhetősége dönt.
- **Sánc:** a király kétmezős lépése önmagában szándékosan nem commitolódik — a firmware megvárja a bástyát, és csak a teljes minta (pl. e1+h1 kiürül, f1+g1 megtelik, élő sáncjog mellett) után jön a `move` a `castle` flaggel, `uci` a király lépése (pl. `e1g1`). A sakkszabály szerint a királlyal kezdjük; lassú sánc közben előfordulhat egy `pending` esemény, ez ártalmatlan.
- **En passant:** a gyalog átlós lépése üres mezőre csak akkor commitolódik, ha a célmező a szabályos en-passant mező és a leütött gyalog már lekerült a tábláról — addig a firmware vár.
- **Promóció:** a beérő gyalog fizikailag felismerhetetlen bábuvá alakul, ezért alapból vezér lesz (`promotion_assumed_queen` flag, `q` utótag az UCI-ban). Ha más lett, a `promote <qrbn>` paranccsal utólag javítható — csak a legutóbbi lépésre, és csak ha az promóció volt.
- **Visszavonás menete:** először a bábukat rakjuk vissza fizikailag a lépés előtti helyükre, és csak utána küldjük az `undo` parancsot — fordított sorrendben a tracker a visszapakolást próbálná lépésként értelmezni.
- **Desync után:** vagy a bábukat igazítjuk az utolsó commitolt álláshoz (`board` paranccsal ellenőrizhető), vagy `sync`-kel a fizikai állapotot fogadtatjuk el — utóbbinál az ismeretlen bábuk `?` jelet kapnak.
- **Automatikus új játszma:** `AUTO_NEWGAME = True` mellett, ha játszma közben/után a teljes kezdőállás visszakerül a táblára, `newgame` esemény jön és a számláló nullázódik.

## A tools/monitor.py használata

Gazdagép-oldali soros monitor: szépen kirajzolja az állást minden lépés után, gyűjti az UCI lépéslistát, és továbbítja a beírt parancsokat a táblának. `pyserial` kell hozzá:

```sh
pip install pyserial
python3 tools/monitor.py /dev/tty.usbserial-0001 115200
```

Argumentumok nélkül `/dev/ttyUSB0` és 115200 baud az alapértelmezés. A fenti táblaparancsokon (`fen`, `board`, `raw`, `undo`, `sync`, `reset`, `promote <qrbn>`) túl egy helyi parancsa van: a `moves` kiírja az eddigi UCI lépéslistát (bármely motorba/GUI-ba beilleszthető, vagy python-chess-szel konvertálható). Kilépés: `Ctrl-C`.

## Unit tesztek futtatása

A lépésfelismerés (`lib/tracker.py`) és a bit-leképezés/debounce (`lib/board_state.py`) tiszta Python, MicroPython-függőség nélkül, így a tesztek sima CPythonon futnak:

```sh
cd firmware
python3 -m unittest discover -s tests
```

Elvárt eredmény: `Ran 41 tests ... OK`. A `config.py` vagy a `lib/` módosítása után ezt mindig futtassuk le feltöltés előtt.

## Szimuláció hardver nélkül

A [tools/simulate.py](../tools/simulate.py) a **teljes elektronika→szoftver láncot** végigjátssza fizikai tábla nélkül: egy megadott játszmából legenerálja a mágnes-foglaltságot, azt a hall-szenzorok aktív-alacsony jelévé, majd 74HC165 lánc-bájtokká kódolja (pontosan úgy, ahogy a hardver tenné), végül a *valódi* firmware-modulokkal olvassa vissza (`unpack_bits` → mezőleképezés → `Debouncer` → `Tracker`). A végén ellenőrzi, hogy a rekonstruált lépéssor megegyezik-e a bemenettel — így a lánc-kódolás és a lépésfelismerés együtt is bizonyítottan helyes. A fizikai SPI-átvitel és az analóg mágnesesség az egyetlen, ami nem modellezett (utóbbi tartalékait a [DECISIONS.md](../hardware/DECISIONS.md) analitikusan fedi).

```sh
python3 tools/simulate.py                       # node lánc, Ruy Lopez játszma
python3 tools/simulate.py --mode strip          # ugyanaz sávos topológiában
python3 tools/simulate.py --game promo          # promóció (vezérré)
python3 tools/simulate.py --moves "e2e4 e7e5 g1f3"   # saját lépéssor (UCI)
python3 tools/simulate.py --fen "<FEN>" --moves "..."  # tetszőleges kezdőállás
python3 tools/simulate.py --json                # nyers JSON-esemény folyam (mint az eszközön)
```

A `--capture-order attacker|victim` kapcsolóval a két reális ütési sorrend (előbb az ütő, vagy előbb a levett bábu) is kipróbálható — mindkettőt helyesen ismeri fel.

## Központi build: Makefile

A repó gyökerében lévő [Makefile](../Makefile) egy helyről vezérli a generálást, ellenőrzést és szimulációt (a KiCad elérési utak macOS-alapértelmezettek, más rendszeren felülírhatók):

| Parancs | Mit csinál |
|---|---|
| `make test` | Firmware unit tesztek (41 db) |
| `make sim` / `sim-strip` / `sim-promo` | A teljes lánc szimulációja |
| `make pcb` | Mindkét NYÁK újragenerálása (node 24 mm, sáv 50 mm) |
| `make drc` / `drc-all` | DRC a két lapra / minden méret- és osztásváltozatra |
| `make erc` | ERC mindkét kapcsolási rajzra |
| `make netcheck` | Rajz↔NYÁK netlista pad-szintű egyezés-ellenőrzés |
| `make gerbers` | Gyártási gerberek + ZIP mindkét laphoz |
| `make renders` | Felülnézeti PNG mindkét lapról |
| `make status` | Áttekintés: melyik állomány (NYÁK, rajz, gerber, render, doksi) hol van, mikor frissült |
| `make all` | `pcb + drc + erc + netcheck + test + sim` egyben, a végén állapot-áttekintéssel |
| `make clean` | Generált gerberek, ZIP-ek, riportok törlése |
