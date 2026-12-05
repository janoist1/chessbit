# Elektronika és bekötés

Ez a dokumentum a „chessbit node v1" mezőnkénti szenzormodul áramkörét, a modulok forrasztott láncolását és az ESP32 DevKitC bekötését írja le, a tápellátási és jelintegritási szabályokkal együtt. Az elsődleges felépítés: **minden mező alatt egy saját kis NYÁK** (modul), a szomszédok között forrasztott vezetékekkel — csatlakozó nincs. A korábbi 8 mezős sávos felépítés nagyobb szériákhoz továbbra is támogatott alternatíva, lásd [lent](#alternatíva-sávos-felépítés-chessbit-strip-v1). A rendszerszintű áttekintés a [01-architektura.md](01-architektura.md)-ban, a döntések indoklása a [`hardware/DECISIONS.md`](../hardware/DECISIONS.md)-ben található.

## A modul áramköre (chessbit node v1)

Egy modul tartalma (teljes lista LCSC-számokkal: [`hardware/bom.csv`](../hardware/bom.csv)):

| Ref | Db | Alkatrész | Megjegyzés |
|---|---|---|---|
| U1 | 1 | DRV5032FADBZR hall-kapcsoló (SOT-23, LCSC C140921) | a NYÁK pontos közepén, szitanyomat-célkereszt jelöli; aktív-alacsony, push-pull |
| U2 | 1 | 74HC165D,653 (SOIC-16, LCSC C5613) | PISO léptetőregiszter; **csak a D7 bemenet használt**, D0–D6 és a CE a NYÁK-on földelve |
| C1–C2 | 2 | 100 nF X7R (0603, C1591) | hidegítés a szenzor és a regiszter VCC lábánál |
| C3 | 1 | 1 µF X5R (0603, C15849) | modulonkénti puffer a szenzor aszinkron mintavételi impulzusaira |
| R1 | 1 | 100 kΩ (0603, C25803) | lehúzó a lánc DATA_IN (DS) bemenetén — minden modulon rajta van |
| J1–J2 | 2 | 5 pozíciós forrszem-sor, 2,54 mm raszter | csupasz padek a forrasztott vezetékekhez; opcionálisan 1×5 tüskesor is beültethető ugyanoda |
| H1–H2 | 2 | M2 szerelőfurat (2,2 mm, földelt) | **nylon csavar vagy ragasztás** — acél csavar a szenzor közelében torzítja a mágneses teret |

Alkatrészköltség ~0,55 USD/modul; egy 8×8-as táblához 64 modul ≈ 35 USD + ~12 m vezeték ([`hardware/bom.csv`](../hardware/bom.csv)).

Kulcspontok:

- **Szenzor → D7:** a szenzorkimenet a regiszter D7 bemenetére megy — ez az elsőként kiléptetett bit, így minden modul bájtjából a legfelső bit (bit 7) hordozza a mezőállapotot, a többi 0-t ad.
- **D0–D6 és a CE (15. láb) a NYÁK-on keményen földelve** — nincs lebegő bemenet, és a CE-t soha nem kapcsolgatjuk.
- **100k lehúzó a DATA_IN-en minden modulon:** az utolsó modul NEXT sora egyszerűen bekötetlenül marad, lezárás nem kell.
- **Felhúzó ellenállás a szenzorkimeneten NINCS** (a DRV5032FA push-pull CMOS). A modulnak nincs pullup-változata; nyílt nyelőjű (open-drain) szenzorhoz (pl. AH1815) a sávváltozat `--pullups` kapcsolója való — lásd [`hardware/generator/generate_strip_pcb.py`](../hardware/generator/generate_strip_pcb.py).
- GND-kiöntés mindkét rétegen; a 3V3/CLK/LOAD buszok a B.Cu rétegen egyenesen futnak át a két pad-sor között (a részletes geometria a [`hardware/generator/generate_node_pcb.py`](../hardware/generator/generate_node_pcb.py) docstringjében dokumentált).

```mermaid
flowchart LR
    JL["J1 „CTRL” pad-sor<br>(a master felé)<br>5: DATA_OUT"]
    JR["J2 „NEXT” pad-sor<br>(a következő modul felé)<br>5: DATA_IN"]
    S["U1 DRV5032FA<br>(a NYÁK közepén)"]
    U2["U2 74HC165<br>CE, D0–D6 = GND"]
    R1["R1 100k lehúzó"]
    S -->|"D7"| U2
    U2 -->|"Q7"| JL
    JR -->|"DS"| U2
    R1 --- JR
    JL ---|"3V3 · GND · CLK · LOAD busz átfut"| JR
```

## A forrszem-sorok kiosztása

Mindkét élen ugyanaz az 5 pados, 2,54 mm raszterű sor ül, fentről lefelé azonos sorrendben (a szitanyomat minden padet feliratoz, a sorokat a `<CTRL` és `NEXT>` felirat különbözteti meg):

| Pad | Jel | Bal sor „CTRL" (a master felé) | Jobb sor „NEXT" (a következő modul felé) |
|---|---|---|---|
| 1 | 3V3 | tápbusz, átfut a modulon | tápbusz |
| 2 | GND | | |
| 3 | CLK | 74HC165 CP, átfutó busz | átfutó busz |
| 4 | LOAD | 74HC165 /PL, átfutó busz | átfutó busz |
| 5 | DATA | **DATA_OUT** — a Q7 kimenet a master felé | **DATA_IN** — a DS bemenet a következő modultól (+ 100k lehúzó) |

A szomszédos modulok között az öt padet 1:1 kell átkötni (bal modul NEXT sora → jobb modul CTRL sora, pad 1 → pad 1, … pad 5 → pad 5).

## 74HC165 lábkiosztás (SOIC-16) a modulon

| Láb | Jel | Funkció | Bekötés a modulon |
|---|---|---|---|
| 1 | /PL | párhuzamos betöltés (latch) | LOAD busz (4. pad) |
| 2 | CP | órajel | CLK busz (3. pad) |
| 3–5 | D4–D6 | párhuzamos bemenet | **a NYÁK-on földelve** |
| 6 | D7 | párhuzamos bemenet (elsőként kiléptetett bit) | U1 szenzorkimenet — az egyetlen használt adatbemenet |
| 7 | /Q7 | invertált soros kimenet | nincs bekötve |
| 8 | GND | föld | GND |
| 9 | Q7 | soros kimenet | CTRL sor 5. pad (DATA_OUT) |
| 10 | DS | soros bemenet | NEXT sor 5. pad (DATA_IN) + 100k lehúzó |
| 11–14 | D0–D3 | párhuzamos bemenet | **a NYÁK-on földelve** |
| 15 | /CE | órajel-engedélyezés | **keményen GND-re kötve** |
| 16 | VCC | táp | 3V3 + 100 nF hidegítés |

## Modulok láncolása (forrasztott kígyólánc)

A modulok között nincs csatlakozó: minden szomszédpárt **5 db forrasztott behuzalozó vezeték** köt össze (AWG 24–26), hossza nagyjából a mezőméret + kis ráhagyás. Egy 8×8-as táblán ez 63 átkötés × 5 ér ≈ 12 m vezeték; öt szín használata erősen ajánlott, hogy a pad-sorrend (3V3/GND/CLK/LOAD/DATA) ránézésre ellenőrizhető legyen. Aki bontható láncot akar, ugyanezekbe a padekbe 1×5 tüskesort forraszthat.

A lánc kígyózva (szerpentin) járja be a táblát: a páros sorok fordított mezősorrendben vannak bekötve, így a sorváltó átkötés is csak ~1 mezőnyi hosszú.

```mermaid
flowchart TB
    E["ESP32 DevKitC"]
    R1["1. modulsor: 1 → 2 → … → 8"]
    R2["2. modulsor: 16 ← 15 ← … ← 9 (fordítva)"]
    R3["3. modulsor: 17 → 18 → … → 24"]
    RX["… kígyózva tovább …"]
    L["utolsó (64.) modul:<br>NEXT sora bekötetlen<br>(a 100k lehúzó lezárja)"]
    E -->|"5 ér: 3V3 GND CLK LOAD DATA<br>CLK+LOAD soros 47–100 Ω az ESP32-nél"| R1
    R1 --> R2
    R2 --> R3
    R3 -.-> RX
    RX -.-> L
```

Szabályok:

- Az ESP32 öt vezetéke **mindig az 1. modul bal („CTRL")** pad-sorára megy.
- Minden modul **NEXT** sora a **következő modul CTRL** sorára, 1:1 átkötéssel.
- Az **utolsó modul NEXT sora bekötetlenül marad** — a modulon lévő 100k lehúzó lezárja a DS-t.
- A 3V3/GND/CLK/LOAD vonalak multi-drop buszként futnak végig a láncon; csak a DATA lépked modulról modulra: minden modul DS bemenete a rákövetkező modul Q7 kimenetéről érkezik, az 1. modul Q7-je pedig az ESP32 MISO-jára megy.

Mivel minden modul azonos, **tetszőleges sorok × oszlopok méretű tábla** (6×6, 8×8, 10×10) megépíthető új hardver nélkül — a firmware-ben a `NODE_ROWS` / `NODE_COLS` / `NODE_SERPENTINE` / `NODES_FROM_RANK8` / `NODE_FIRST_IS_FILE_H` kapcsolók írják le az elrendezést ([`firmware/config.py`](../firmware/config.py), leképezés: `build_node_map` a [`firmware/lib/board_state.py`](../firmware/lib/board_state.py)-ban). Egy soronkénti gyűjtőmodulos (sub-master) változatot megvizsgáltunk és elvetettünk: táblánként csak ~4 USD-t hozna (a 74HC165 ára 0,06 USD), cserébe második modultípust és csillagpontos kábelezést.

### Kiolvasási protokoll

A master modulonként **egy bájtot** léptet ki; minden bájtból a bit 7 (az elsőként kiléptetett bit, a regiszter D7 bemenete) a szenzor, a többi bit 0. 64 modul = 64 bájt, ami 1 MHz-es SPI-n (mód 2) **~0,5 ms letapogatásonként**. A modulok protokoll-kompatibilisek a sávokkal — egy sáv csak egy olyan bájt, amelynek mind a 8 bitje használt —, így vegyes (modul + sáv) lánc is építhető.

## ESP32 DevKitC bekötés

A firmware a klasszikus ESP32 VSPI-jét használja (`SPI(2)` a [`firmware/lib/boardlink.py`](../firmware/lib/boardlink.py)-ban); a lábak a [`firmware/config.py`](../firmware/config.py)-ban állíthatók. A bekötés mindkét felépítésnél azonos:

| ESP32 láb | Jel | Irány | Modul pad | Sáv-kábel tű | Megjegyzés |
|---|---|---|---|---|---|
| GPIO18 | CLK (SCK) | ki | 3 | 3 | **47–100 Ω soros ellenállás** az ESP32 felőli vezetékvégen |
| GPIO19 | MISO ← DATA | be | 5 | 6 | az 1. modul CTRL soráról (74HC165 Q7) |
| GPIO5 | LOAD (/PL) | ki | 4 | 5 | **47–100 Ω soros ellenállás**; alaphelyzetben HIGH, ~1–2 µs-os LOW impulzus latch-el |
| GPIO23 | MOSI | – | – | – | a lánc nem használja, de a HW SPI-hez hozzá kell rendelni |
| 3V3 | táp | ki | 1 | 1 | a DevKitC 3,3 V-os szabályzójáról |
| GND | föld | – | 2 | 2 és 4 | |

## Tápellátás

Minden a DevKitC USB-portjáról megy, külső táp nem kell:

- **64 db DRV5032FA:** 64 × 1,6 µA ≈ **0,1 mA** átlag. Mintavételkor egy-egy szenzor ~2,7 mA-t vesz fel ~40 µs-ra; a 64 szenzor impulzusai szinkronizálatlanok, és a modulonkénti 1 µF puffer + a 100 nF hidegítések nyelik el őket.
- **64 db 74HC165:** statikus CMOS fogyasztás, µA nagyságrend — elhanyagolható.
- **ESP32 DevKitC:** messze a domináns fogyasztó (nagyságrendileg néhányszor tíz mA, Wi-Fi-adáskor csúcsban több száz mA). Az 500 mA-es USB-keret így is bőven elég, a lánc terhelése a kerekítési hibában eltűnik.

## Jelintegritás

- **SPI mód 2 (polarity=1, phase=0), 1 MHz, MSB-first.** A mód 2 az előre betöltött Q7 bitet még az első léptetőél előtt mintavételezi — nincs indítás/mintavétel versenyhelyzet. 1 MHz-en ~3,5× a tartalék a ~4 m-es lánc ~140 ns-os legrosszabb (vezeték + tpd) késleltetésére.
- **Gyakorlati plafon a ~4 m összhosszú forrasztott láncon: 1 MHz névlegesen; ha instabil, 250–500 kHz-re kell visszaváltani** (`SPI_BAUD` a [`firmware/config.py`](../firmware/config.py)-ban). **4 MHz fölé soha** — a 74HC165 3,3 V-os időzítési adatai ráadásul csak interpoláltak (az adatlapok 2/4,5/6 V-ra jellemeznek), tehát az órajel „bemérés alapján" sem emelhető.
- **Dokumentált tartalék üzemmód:** ha bit-elforgatás látszik a képben (a mód master-függő, lásd R4 a [01-architektura.md](01-architektura.md)-ban), váltás mód 0-ra (polarity=0, phase=0), legfeljebb 2 MHz-en — `SPI_POLARITY` / `SPI_PHASE` a [`firmware/config.py`](../firmware/config.py)-ban.
- **Hosszú szakaszokon sodord össze a CLK-t egy tartalék GND érrel** — ez a forrasztott lánc megfelelője a sávkábel CLK melletti GND tűjének, és a dupla órajelezés (double-clocking) elleni fő védelem.
- **47–100 Ω soros ellenállás a CLK és LOAD vonalon** az ESP32 felőli vezetékvégen: éltompítás és visszaverődés-csillapítás.
- Ellenőrzés élesztéskor: a `raw` konzolparanccsal (lásd [`firmware/main.py`](../firmware/main.py)) egy nyers foglaltsági kép kérhető a leképezés és a bitrend ellenőrzéséhez.

## Alternatíva: sávos felépítés (chessbit strip v1)

Nagyobb szériához a mezőnkénti modulok helyett soronként egy 8 mezős sáv is használható: 8× DRV5032FA + 1× 74HC165 + 9× 100 nF + 10 µF + 100k DS-lehúzó egy hosszú NYÁK-on, a két végén 6 tűs JST XH csatlakozóval (J1 „CTRL", J2 „NEXT"). Kevesebb forrasztás és kábelezés, cserébe mezőméretenként külön gerber-készlet kell (részletek: [04-nyak.md](04-nyak.md)). A firmware-ben `CHAIN_MODE = "strip"` és a `NUM_STRIPS` / `STRIPS_FROM_RANK8` / `BIT0_IS_FILE_H` / `SERPENTINE` kapcsolók tartoznak hozzá.

Kulcspontok (a moduléval közös elvek — CE földelve, DS-lehúzó, nincs felhúzó — itt is érvényesek):

- **Szenzor → D bemenet huzalozás keresztezésmentes:** S1…S4 (a J1 felőli fél) a D7…D4, S5…S8 a D3…D0 bemenetre megy. Az elsőként kiléptetett bit (D7) tehát a J1/„CTRL" végi szenzor — a firmware-ben ez `BIT0_IS_FILE_H = True`, ha a sávok J1-gyel az a-vonal felé vannak beépítve.
- **A lánc előkrimpelt kábelekből áll:** ESP32 → 1. sáv J1; minden sáv J2-je a következő sáv J1-ébe; az utolsó sáv J2-je szabadon marad. Kábelhosszak: sávok között 10–15 cm, az ESP32 → 1. sáv szakaszra 30–50 cm.
- Mindkét csatlakozó kiosztása azonos, ezért **minden kábel ugyanaz az egyenes, 1:1 bekötésű, előkrimpelt 6P XH kábel** — nincs keresztezett változat:

| Tű | Jel | Megjegyzés |
|---|---|---|
| 1 | 3V3 | tápbusz minden sávon végigfut |
| 2 | GND | |
| 3 | CLK | 74HC165 CP; **mellette a 4. tű GND-je fut** (jelintegritás) |
| 4 | GND | árnyékoló visszavezetés a CLK mellett |
| 5 | LOAD | 74HC165 /PL, alaphelyzetben HIGH |
| 6 | DATA | J1-en DATA_OUT (Q7, az ESP32 felé), J2-n DATA_IN (DS, a következő sávtól) |

## Mit NE csinálj

- **Ne használj acél csavart a modul rögzítésére** — a szerelőfuratokba nylon csavar való, vagy rögzíts ragasztással/habszalaggal; az acél a szenzor mellett torzítja a mágneses teret.
- **Ne kösd sehova az utolsó modul NEXT sorát** — a modulon lévő 100k lehúzó lezárja a DS-t, kész. (Sávnál ugyanígy: az utolsó sáv J2-je marad üresen, jumper nem kell.)
- **Ne kapcsolgasd a /CE-t (15. láb)** — a NYÁK-on keményen földelve van és úgy is marad; kapuzgatása csak órajel-glitch forrás.
- **Ne hagyj lebegő bemenetet:** minden nem használt D bemenet földre kötendő — a modulon a D0–D6 gyárilag földelt, ezen ne változtass; CMOS bemenet lebegve oszcillál és zajt szed.
- **Ne tegyél felhúzót a szenzorkimenetekre** — a DRV5032FA push-pull, a felhúzó csak áramot és helyet pazarolna.
- **Ne emeld az SPI órajelet** 1 MHz fölé „mert úgy is megy" — a hosszú forrasztott láncon inkább lefelé (250–500 kHz) van mozgástér, a 4 MHz pedig kemény plafon (a 3,3 V-os regiszteradatok interpoláltak).
- **Ne köss 5 V-ot a láncra** — a busz 3V3, és az ESP32 GPIO-i nem 5 V-tűrők.
- **Ne power-gate-eld a szenzorokat** — 1,6 µA-nél nincs mit megspórolni, a beállási idő viszont dokumentált hibamód (lásd [01-architektura.md](01-architektura.md)).
- Sávos felépítésnél továbbá: **ne rendeld meg az 5 tűs S5B-XH-A-t (C263757)** a 6 tűs S6B-XH-A helyett; **ne használj keresztezett vagy fordított bekötésű kábelt** (kizárólag egyenes 1:1, azonos irányú, előkrimpelt 6P XH); **ne hagyd 1 mm-nél hosszabbra a csatlakozólábakat** — minden plusz mm légrés a mágneses tartalékot felezi (R2).

## Kapcsolódó dokumentumok

- [01-architektura.md](01-architektura.md) — rendszerarchitektúra, döntések indoklása, kockázatok (R1–R10)
- [04-nyak.md](04-nyak.md) — NYÁK-generálás, DRC, gerber, rendelés, beültetés
- [`hardware/DECISIONS.md`](../hardware/DECISIONS.md) — döntési jegyzőkönyv
- [`hardware/bom.csv`](../hardware/bom.csv) — teljes alkatrészlista (node/strip/közös sorok)
- [`hardware/generator/generate_node_pcb.py`](../hardware/generator/generate_node_pcb.py) — modul-NYÁK-generátor (áramkör, pad-sorok, protokoll a docstringben)
- [`hardware/generator/generate_strip_pcb.py`](../hardware/generator/generate_strip_pcb.py) — sáv-NYÁK-generátor (alternatív építés)
- [`firmware/config.py`](../firmware/config.py) — lábkiosztás, üzemmód- és SPI-beállítások
