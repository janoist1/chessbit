# Wokwi szimuláció — node + ESP32 együtt

Ez a Wokwi-projekt egy **chessbit node-láncot futtat az emulált ESP32-vel**:
a valódi firmware-driver (`boardlink.ShiftChain`) egy sor egyedi 74HC165
chipet olvas ki, node-onként egy nyomógombbal a hall-szenzor helyett.
Gombot nyomsz (mágnes a mezőn) → a mező „foglalt”-ra vált a soros monitoron.
Ez a **node ↔ ESP32 olvasási út élőben**, emulált szilíciummal.

Alapból egy 8 node-os sor (egy rank) — a legkisebb elrendezés, ami a teljes
láncot megmutatja. Nagyobb tábla: `python3 generate_wokwi.py 16`.

## Mit mutat meg — és mit nem

- ✅ A node-lánc **logikai** működése az ESP32-vel: latch → kiléptetés →
  bit-sorrend → mező-leképezés, a **valódi driverkóddal**.
- ✅ A láncolás (Q7→DS) és a szerpentin/leképezés szemléletesen.
- ⚠️ **Nem** az analóg időzítés/ellenállások — azt a `hardware/sim/`
  ngspice-modell fedi. A demó SoftSPI mód 0-t használ (a Wokwi
  időzítésmodelljéhez a legrobusztusabb); a valódi HW alapértelmezése
  hardveres SPI mód 2. Ha egy-mezős elcsúszást látsz a szimulációban, az
  pont az `R4` mód-függőség — élőben. (lásd [`../DECISIONS.md`](../DECISIONS.md),
  [`../../docs/03-elektronika.md`](../../docs/03-elektronika.md))

A teljes pipeline helyességét CPython-on a
[`firmware/tests/test_boardlink.py`](../../firmware/tests/test_boardlink.py)
bizonyítja; a Wokwi a **demonstráció**.

## Fájlok

| Fájl | Szerep |
|---|---|
| `chip-74hc165.chip.c` / `.chip.json` | egyedi 74HC165 PISO regiszter (a chip logikája + lábai) |
| `generate_wokwi.py` | a `diagram.json` generátora (parametrikus N node) + a firmware-modulok pillanatképe |
| `diagram.json` | az áramkör (ESP32 + N chip + N gomb + CLK/LOAD busz + DATA-lánc) |
| `main.py` | MicroPython demó — a valódi `boardlink`/`board_state` modulokat hajtja |
| `config.py`, `board_state.py`, `boardlink.py` | a `firmware/`-ből másolt valódi modulok (a generátor frissíti — ne szerkeszd itt) |
| `wokwi.toml` | VS Code Wokwi extension / wokwi-cli konfig |

## Futtatás

### A) Böngésző — wokwi.com (nincs lokális függőség, ez a legegyszerűbb)

1. [wokwi.com](https://wokwi.com) → **New Project** → *MicroPython on ESP32*.
2. A `diagram.json` tartalmát másold be a projekt „diagram.json” fülére.
3. Hozd létre a `main.py`-t, és másold be ennek a mappának a `main.py`,
   `config.py`, `board_state.py`, `boardlink.py` fájljait (mind a négy `.py`).
4. **Add custom chip**: töltsd fel a `chip-74hc165.chip.c` és
   `chip-74hc165.chip.json` fájlt (a wokwi.com szerveroldalon fordítja).
5. **Start** → a soros monitoron megjelenik a fejléc; nyomj egy gombot, és
   a hozzá tartozó mező `#`-re vált.

### B) VS Code Wokwi extension / wokwi-cli

1. Szerezz egy ESP32 MicroPython image-et
   ([micropython.org](https://micropython.org/download/ESP32_GENERIC/)),
   és állítsd be a `wokwi.toml` `firmware`/`elf` mezőit.
2. A `.py` fájlokat flash-eld a MicroPython fájlrendszerre (pl. `mpremote`),
   vagy tedd a Wokwi flash-image-be.
3. Nyisd meg a mappát VS Code-ban a Wokwi extensionnel, vagy `wokwi-cli .`.

## Regenerálás

```bash
python3 generate_wokwi.py [N]   # N = node-ok száma (alap 8)
```

A generátor újraírja a `diagram.json`-t **és** frissíti a másolt firmware-
modulokat a `firmware/` forrásból — így a demó mindig a valódi drivert futtatja.
