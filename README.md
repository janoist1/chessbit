# chessbit

Utólag beépíthető, mezőnkénti érzékelésű okos-sakktábla rendszer meglévő fa sakktáblákhoz. Minden mező alá egy-egy apró „chessbit node" modul kerül (24×24 mm, egyetlen hall-szenzorral), ezeket drótokkal láncba kötjük, a lánc végén pedig egy ESP32 master olvassa ki az egészet. A bábuk aljába egy-egy mágnes kerül — az ESP32 minden lépést felismer, és JSON-eseményként adja tovább a gépnek. A tábla kívülről semmit sem változik: nincs fúrás a játékfelületen, nincs látható elektronika.

## Fő jellemzők

- **Utólagos beépítés** — a modulok egy 4–6 mm-es hordozólapon a tábla alá kerülnek, a mágnesek a bábuk aljába a filc alá; a tábla visszafordíthatóan marad eredeti állapotában.
- **Mezőnként egy modul** — a „chessbit node v1" egy 24×24 mm-es NYÁK: TI DRV5032FA omnipoláris hall-kapcsoló pontosan a lap közepén (a mágnes polaritása szereléskor nem számít) és egy 74HC165 léptetőregiszter; nincs mátrix, nincs szellemkép (ghosting).
- **Forrasztott drótlánc, csatlakozók nélkül** — a szomszédos modulok 5-5 forrasztási pontját (1=3V3, 2=GND, 3=CLK, 4=LOAD, 5=DATA) 1:1 drótozzuk össze (AWG 24–26 huzal); nincs krimpelt kábel vagy csatlakozó, ami kilazulhatna. Egy 8×8-as táblához ~64 modul kell, alkatrészköltségük összesen ~$35 + ~12 m drót.
- **Egyetlen NYÁK-dizájn bármekkora táblához** — a modulok egyformák, a mezőosztást beépítéskor a hordozólapon állítjuk be; 6×6, 8×8 vagy 10×10 tábla ugyanazzal a hardverrel megy, a firmware-ben csak a `NODE_ROWS`/`NODE_COLS` konstans változik.
- **MicroPython firmware** — ESP32 DevKitC-n fut, 50 Hz-es letapogatás, időbélyeges pergésmentesítés, végállapot-alapú legális-lépés-egyeztetés; az események JSON-sorokként érkeznek USB soros porton.
- **Nyílt hardver** — KiCad-generátorok, teljes alkatrészlista LCSC-számokkal, dokumentált döntési jegyzőkönyv ([hardware/DECISIONS.md](hardware/DECISIONS.md)).

Nagyobb szériás építéshez alternatívaként megmaradt a soronkénti, 8 mezős „chessbit strip" sáv is (protokoll-kompatibilis a node-okkal) — lásd [docs/04-nyak.md](docs/04-nyak.md).

## Rendszer-áttekintés

```mermaid
flowchart LR
    B["Bábu<br/>8x3 mm NdFeB mágnes a talpban"] -->|mágneses tér a fán át| CHAIN
    subgraph CHAIN["chessbit node v1 — minden mező alatt egy modul, 64 db kígyózó láncban"]
        N1["node 1<br/>DRV5032FA + 74HC165"] --- N2["node 2"] --- NX["…"] --- N64["node 64"]
    end
    E["ESP32 DevKitC<br/>MicroPython firmware"] -->|"CLK, LOAD"| CHAIN
    CHAIN -->|"DATA (Q7 → DS lánc)"| E
    E -->|"USB soros, JSON-sor események"| H["Hoszt gép<br/>tools/monitor.py"]
```

A szomszédos modulok között öt rövid drót fut (1=3V3, 2=GND, 3=CLK, 4=LOAD, 5=DATA), a két szélső forrasztási pontsor 1:1 kötésével; az utolsó modul „NEXT" oldala üresen marad, a DS bemenetet a beépített 100k lehúzó ellenállás zárja le. A master modulonként egy bájtot olvas (a szenzor a 7-es bit): a teljes 8×8-as tábla 64 bájtja 1 MHz-es SPI-vel ~0,5 ms alatt fordul.

## A repó felépítése

```
chessbit/
├── docs/                  # magyar nyelvű dokumentáció (01–07)
├── hardware/
│   ├── DECISIONS.md       # kötelező érvényű döntési jegyzőkönyv (D1–D10, R1–R10 kockázatok)
│   ├── bom.csv            # alkatrészlista LCSC-számokkal és árakkal (node + strip építés)
│   ├── generator/         # generate_node_pcb.py és generate_strip_pcb.py — paraméteres KiCad 9 NYÁK-generátorok
│   └── kicad/
│       ├── sensor-node/   # chessbit node v1 — az elsődleges dizájn, kész gerberekkel
│       └── sensor-strip/  # chessbit strip v1 — alternatív, sávos építés
├── firmware/              # MicroPython (ESP32): main.py, config.py, lib/, tests/
├── tools/                 # monitor.py (soros monitor), simulate.py (lánc-szimuláció)
└── Makefile               # központi generálás / ellenőrzés / szimuláció
```

Minden legenerálható és ellenőrizhető egy helyről: `make` a célok listájáért, `make all` a teljes ellenőrzésért (NYÁK-generálás + DRC + ERC + netlista-egyezés + tesztek + szimuláció). Hardver nélkül is kipróbálható a teljes lánc: `make sim` egy játszmát végigfuttat a valódi firmware-logikán (részletek: [docs/06-firmware.md](docs/06-firmware.md)).

## Gyors kezdés

1. **Próbapad** — a teljes rendelés előtt érdemes egy 1 mezős tesztet építeni (szenzor + mágnes + a valódi tábla fájának vastagsága), lásd az R1 kockázatot a [hardware/DECISIONS.md](hardware/DECISIONS.md)-ben.
2. **Node NYÁK-ok gyártatása** — egyetlen dizájn, bármekkora táblához! Kész gerberek: [hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip](hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip); 8×8-hoz ~70 db-ot érdemes rendelni (JLCPCB, panelizálva ~$0,10/db). Részletek: [docs/04-nyak.md](docs/04-nyak.md).
3. **Alkatrészek és mágnesek beszerzése** — a [hardware/bom.csv](hardware/bom.csv) alapján; részletek: [docs/02-alkatreszek.md](docs/02-alkatreszek.md).
4. **Hordozólemez + forrasztás** — mágnesek beragasztása a bábukba, modulok rögzítése a hordozólapra mezőosztásra, majd a drótlánc forrasztása: [docs/05-osszeszereles.md](docs/05-osszeszereles.md).
5. **Firmware** — MicroPython (>= 1.22) telepítése az ESP32-re, a [firmware/config.py](firmware/config.py) beállítása (`CHAIN_MODE = "node"` az alapértelmezés): [docs/06-firmware.md](docs/06-firmware.md).
6. **Játék** — `python3 tools/monitor.py` a hoszt gépen, és indulhat a parti: [docs/06-firmware.md](docs/06-firmware.md).

## Dokumentáció

| Doksi | Tartalom |
|---|---|
| [docs/01-architektura.md](docs/01-architektura.md) | Rendszerarchitektúra és működési elv |
| [docs/02-alkatreszek.md](docs/02-alkatreszek.md) | Alkatrészek beszerzése (BOM, mágnesek, források) |
| [docs/03-elektronika.md](docs/03-elektronika.md) | Elektronika, bekötés, kábelezés |
| [docs/04-nyak.md](docs/04-nyak.md) | NYÁK generálás és gyártatás (JLCPCB) |
| [docs/05-osszeszereles.md](docs/05-osszeszereles.md) | Összeszerelés és beépítés a tábla alá |
| [docs/06-firmware.md](docs/06-firmware.md) | Firmware telepítése és beállítása |
| [docs/07-tovabbfejlesztes.md](docs/07-tovabbfejlesztes.md) | Továbbfejlesztési irányok |

A firmware egységtesztjei a fejlesztőgépen futnak: `cd firmware && python3 -m unittest discover -s tests` (41 teszt).

## Állapot

**v1 — prototípus.** A node NYÁK-generátor kimenete DRC-tiszta (kicad-cli 9.0.6-tal ellenőrizve, 24–30 mm-es lapméreteken), a gerberek exportálva, a firmware egységtesztelt, de teljes tábla még nem épült belőle. A 64 modul legyártatása előtt erősen ajánlott az 1 mezős próbapad a saját tábla fájával és bábuival — a mezőn kívülre tett bábu és a vastag fa a két fő kockázat (R1, R2 a [hardware/DECISIONS.md](hardware/DECISIONS.md)-ben).

## Licenc

TODO
