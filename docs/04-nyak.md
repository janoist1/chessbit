# NYÁK: szenzormodul és szenzorsáv

Az elsődleges építés a „chessbit node v1": egy 24 × 24 mm-es mezőnkénti modul, rajta egy DRV5032FA hall-kapcsoló és egy 74HC165 léptetőregiszter, amelynek csak a D7 bemenete használt. A modulok forrasztott vezetékekkel láncolódnak (csatlakozó nincs), és mivel a mezőtávolságot beépítéskor állítjuk be, **egyetlen dizájn illik bármilyen táblaméretre**. Az alternatíva a „chessbit strip v1" 8 mezős sáv — kevesebb kézi munka nagy szériánál, cserébe **mezőméretenként külön gerber-készlet kell**, míg a modul mezőméret-független.

Kapcsolódó anyagok: döntési jegyzőkönyv és kockázatok ([hardware/DECISIONS.md](../hardware/DECISIONS.md)), alkatrészlista ([hardware/bom.csv](../hardware/bom.csv)), bekötés ([03-elektronika.md](03-elektronika.md)), a firmware oldala ([06-firmware.md](06-firmware.md)).

## chessbit node v1 (elsődleges építés)

### Felépítés

24 × 24 mm-es, 2 rétegű négyzet; a hiteles geometriaforrás a [generátor](../hardware/generator/generate_node_pcb.py) docstringje. Alkatrészek modulonként:

- 1× DRV5032FA hall-kapcsoló (SOT-23, LCSC C140921) — **a NYÁK pontos közepén**, a mágnes célpontját szitanyomat-célkereszt jelöli
- 1× 74HC165 (SOIC-16, Nexperia 74HC165D-653, LCSC C5613) — csak a D7 bemenet használt, a D0–D6 és a CE a NYÁK-on GND-re kötve
- 2× 100n hidegítő kondenzátor + 1× 1u puffer (0603)
- 1× 100k lehúzó ellenállás a DATA_IN (DS) vonalon — az utolsó modul NEXT sora egyszerűen bekötetlen maradhat
- 2× 5 pados forrszem-sor a bal (CTRL) és jobb (NEXT) élen, 2,54 mm raszteren (x = 2 mm, illetve x = szélesség − 2 mm), fentről lefelé: 3V3 / GND / CLK / LOAD / DATA — csupasz padek a forrasztott vezetékekhez, opcionálisan 1×5 tüskesor is beültethető
- 2× földelt M2 szerelőfurat (2,2 mm) — **kizárólag nylon csavarral** (acél a szenzor mellett torzítja a teret)

A 3V3/CLK/LOAD buszok a B.Cu rétegen egyenesen futnak a pad-párok között (a csak-SMD szenzor alatt átférnek), GND-kiöntés mindkét rétegen. A szitanyomat minden padet feliratoz, a sorokat a `<CTRL` / `NEXT>` felirat különbözteti meg.

A felső oldal renderelt képe: ![chessbit node v1 felülnézet](../hardware/kicad/sensor-node/render-top.png)

A kapcsolási rajz: [hardware/kicad/sensor-node/sensor-node.kicad_sch](../hardware/kicad/sensor-node/sensor-node.kicad_sch).

### A parametrikus generátor

A modult a [hardware/generator/generate_node_pcb.py](../hardware/generator/generate_node_pcb.py) szkript generálja KiCad 9 alatt. A szkriptnek a KiCad-hez csomagolt Python kell (a `pcbnew` modul miatt) — a `hardware/generator/` könyvtárból futtatva:

```sh
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
    generate_node_pcb.py --size 24 --out ../kicad/sensor-node/sensor-node.kicad_pcb
```

Opciók:

| Opció | Alapérték | Jelentés |
|---|---|---|
| `--size` | `24` | a négyzet éle mm-ben; **minimum 24 mm** (alatta nem férnek el az alkatrészek) |
| `--sensor` | `drv5032-sot23` | csak push-pull szenzor; open-drain szenzorhoz a sávváltozat `--pullups` kapcsolója való |
| `--sensor-value` | `DRV5032FA` | a szenzor value-felirata |
| `--out` | `../kicad/sensor-node/sensor-node.kicad_pcb` | kimeneti fájl |

A generátor kimenete 24–30 mm-es lapméretre DRC-tiszta (kicad-cli 9.0.6 ellenőrizve). A mezőméret **nem** paramétere a modulnak — a 24 mm-es alapváltozat bármilyen mezőméret alá jó, a modulokat beépítéskor kell mezőtávolságra rögzíteni.

### DRC futtatása

Generálás után a `hardware/kicad/sensor-node/` könyvtárból:

```sh
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb drc \
    --format json --output drc.json \
    --severity-error --exit-code-violations \
    sensor-node.kicad_pcb
```

A parancs hibakóddal lép ki, ha szabálysértés van; a részletek a `drc.json`-ban. A referencia-kimenetben a `violations` és az `unconnected_items` lista is üres.

### Gerber export és JLCPCB-rendelés

```mermaid
flowchart LR
    G[generate_node_pcb.py] --> P[sensor-node.kicad_pcb]
    P --> D[kicad-cli pcb drc]
    D --> E[kicad-cli pcb export gerbers + drill]
    E --> Z[gerber .zip]
    Z --> J[JLCPCB rendelés]
```

Export a `hardware/kicad/sensor-node/` könyvtárból:

```sh
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb export gerbers \
    --output gerbers/ sensor-node.kicad_pcb
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb export drill \
    --output gerbers/ sensor-node.kicad_pcb
cd gerbers && zip ../sensor-node-24mm-gerbers.zip *
```

A kész csomag a repóban: [hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip](../hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip).

Rendelés lépésről lépésre:

1. [jlcpcb.com](https://jlcpcb.com) → *Order Now*, töltsük fel a zip-et (`sensor-node-24mm-gerbers.zip`).
2. Ellenőrizzük az automatikusan felismert méretet (24 × 24 mm) és a rétegszámot (2).
3. Beállítások: **2 réteg, 1,6 mm vastagság, HASL felület**; a kis panelt a JLCPCB panelizálva gyártja. Egy 8×8-as táblához 64 modul kell — **rendeljünk ~70 db-ot** a tartalékokkal együtt.
4. Várható ár: **~0,10 USD/db** (qty 70, panelizálva) + szállítás. Mivel egyetlen dizájn van, a mennyiség táblamérettől és mezőmérettől függetlenül összevonható — szemben a sávval, ahol mezőméretenként külön gerber-variáns (és külön rendelés) kell.

### Kézi beültetés

Javasolt sorrend — elsőként a legkényesebb, még üres NYÁK-on:

1. **U2, a 74HC165 (SOIC-16):** egy sarokpad megónozása, az IC pozicionálása csipesszel, a sarokláb leforrasztása, ellenőrzés, majd a többi láb. Bőven használjunk folyasztószert; a lábak közti ónhidat rézharisnyával szedjük le. Figyeljünk az 1-es láb jelölésére.
2. **U1, a szenzor (SOT-23):** ugyanaz az „egy pad ónozás → pozicionálás → többi láb" módszer. **A szenzornak pontosan a célkereszt közepén kell ülnie** — a tok minden oldalirányú eltolódása közvetlenül a mágneses tartalékot eszi. A SOT-23 nem forgásszimmetrikus, a tájolást a szitanyomat szerint ellenőrizzük.
3. **0603 passzívak:** C1–C2 (100n), C3 (1u), R1 (100k).
4. Csatlakozó nincs — a forrszem-sorokba a láncoló vezetékek (vagy az opcionális 1×5 tüskesorok) a tábla összeszerelésekor kerülnek, lásd [05-osszeszereles.md](05-osszeszereles.md).

Beültetés után gyors ellenőrzés: 3V3–GND záró mérése multiméterrel, majd a lánc élesztése a firmware `raw` parancsával ([06-firmware.md](06-firmware.md)) — mágnest húzogatva a mezők felett a `#` jeleknek követniük kell.

## Alternatíva: chessbit strip v1 (sávos építés)

A „chessbit strip v1" egy soronként egy darab, 8 mezős hall-szenzoros sáv: mezőnként egy DRV5032FA érzékeli a bábu mágnesét, egy 74HC165 léptetőregiszter pedig sorosítja a 8 kimenetet. Nagy szériánál kevesebb beültetést és kábelezést jelent, de a sáv hossza a mezőméret függvénye, ezért **minden mezőmérethez külön gerber-készlet készül**. A kapcsolási rajz: [hardware/kicad/sensor-strip/sensor-strip.kicad_sch](../hardware/kicad/sensor-strip/sensor-strip.kicad_sch) (ERC-ellenőrzött, a NYÁK-kal pad-szinten egyező netlista).

### Felépítés

Egy sáv 26 mm széles, hossza = mezőméret × mezőszám (50 mm-es mezőnél 400 × 26 mm). Alkatrészek sávonként:

- 8× DRV5032FA hall-kapcsoló (SOT-23, LCSC C140921) — omnipoláris, push-pull, mezőközéppontonként egy
- 1× 74HC165 (SOIC-16, Nexperia 74HC165D-653, LCSC C5613) — a CE (15-ös láb) a NYÁK-on van GND-re kötve
- 9× 100n hidegítő kondenzátor (minden szenzor és a regiszter VCC lábánál) + 1× 10u ömlesztett kondenzátor
- 1× 100k lehúzó ellenállás a lánc DATA_IN vonalán — emiatt az utolsó sáv J2 csatlakozója egyszerűen üresen maradhat, lezáró jumper nem kell
- 2× 6 tűs, oldalsó kivezetésű JST-XH (S6B-XH-A) a sáv két végén
- 2× földelt szerelőfurat (M2.5, 2,7 mm)

A felső oldal renderelt képe: ![chessbit strip v1 felülnézet](../hardware/kicad/sensor-strip/render-top.png)

#### Sávelrendezés (layout bandek)

A generátor rögzített y-koordinátájú vízszintes sávokba rendezi az áramkört (y a felső éltől, mm-ben; a [generátor](../hardware/generator/generate_strip_pcb.py) docstringje a hiteles forrás):

| y (mm) | Sáv |
|---|---|
| 5,0 | szenzorsor — **ez esik a mezők középvonalára**, ide céloz a mágnes |
| 9,8 | hidegítő kondenzátorok / opcionális felhúzó ellenállások |
| 11,0 | 3V3 busz (B.Cu, végigfutó) |
| 13,1–16,9 | szenzorkimeneti csatornák (B.Cu, a regiszterlábak saját y-magasságában) |
| 19,6 | GND stitch-via sor |
| 20,5 / 21,5 | CLK / LOAD busz (B.Cu, végigfutó) |
| 22,4 / 23,2 | DATA_OUT / DATA_IN futás (F.Cu) |

Mindkét rétegen kiöntött GND sík van (solid pad-csatlakozással), minden IC-nél és minden mezőpár között stitch-viákkal. A szitanyomaton mezőnként egy rövid függőleges vonal jelöli a mágnes célvonalát.

#### Szenzor–regiszter bekötés

A huzalozás konstrukciósan keresztezésmentes: S1..S4 (a J1 felőli fél) a D7..D4 bemenetekre, S5..S8 a D3..D0 bemenetekre megy. Mivel a regiszterből elsőként a D7 lép ki, az első kiléptetett bit a J1/CTRL végi szenzor. A firmware-ben ez a `BIT0_IS_FILE_H = True` beállításnak felel meg, ha a sávokat a J1 csatlakozóval az a-vonal felőli oldalon szereljük (lásd [06-firmware.md](06-firmware.md)).

#### Csatlakozók

Két azonos, 6 tűs, oldalsó kivezetésű JST-XH ül a sáv két végén, **a NYÁK alsó oldalán** (a szenzorok a felső oldalon vannak, a tábla alja felé néznek). A kiosztás mindkét csatlakozón azonos pozíciójú, ezért mindenhova ugyanaz az egyenes, 1:1 bekötésű, előkrimpelt 6P XH kábel jó:

| Tű | J1 „CTRL" (az ESP32 felé) | J2 „NEXT" (a következő sáv felé) |
|---|---|---|
| 1 | 3V3 | 3V3 |
| 2 | GND | GND |
| 3 | CLK | CLK |
| 4 | GND | GND |
| 5 | LOAD | LOAD |
| 6 | DATA_OUT | DATA_IN |

A CLK melletti GND tű szándékos: a kábelben a földvezető az órajel mellett fut (jelintegritás, [DECISIONS.md](../hardware/DECISIONS.md) D8). A lánc: ESP32 → strip1.J1, strip1.J2 → strip2.J1, … az utolsó sáv J2-je üresen marad.

**Tüskevágás (R2 kockázat):** forrasztás után a csatlakozók THT tüskéit a felső oldalon ≤ 1 mm-re kell visszavágni. A szenzor és a mágnes közötti minden plusz milliméter közvetlenül a mágneses tartalékot eszi — a tüskecsonk pont ilyen rejtett magasságnövelő.

### A parametrikus generátor

A sávot a [hardware/generator/generate_strip_pcb.py](../hardware/generator/generate_strip_pcb.py) szkript generálja KiCad 9 alatt, tetszőleges mezőmérethez — a `hardware/generator/` könyvtárból futtatva:

```sh
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
    generate_strip_pcb.py --pitch 50 --out ../kicad/sensor-strip/sensor-strip.kicad_pcb
```

Opciók:

| Opció | Alapérték | Jelentés |
|---|---|---|
| `--pitch` | `50` | mezőméret mm-ben; **minimum 36 mm** (alatta nem férnek el a cella alkatrészei) |
| `--squares` | `8` | mezők száma; **párosnak kell lennie** (a regiszter a sáv közepén ül) |
| `--sensor` | `drv5032-sot23` | szenzor-lábkiosztás; alternatíva: `ah1815-sot23` |
| `--sensor-value` | `DRV5032FA` | a szenzor value-felirata |
| `--pullups` | kikapcsolva | mezőnkénti 100k felhúzó ellenállások (lásd lent) |
| `--out` | `../kicad/sensor-strip/sensor-strip.kicad_pcb` | kimeneti fájl |

A generátor 40–57 mm-es mezőméretre ellenőrzött (DRC-tiszta); táblaméretenként egy-egy gerber-variánst készítünk.

#### Mikor kell a pullup-variáns?

Csak akkor, ha open-drain kimenetű szenzort használunk (pl. AH1815) — ilyenkor a `--pullups` kapcsoló mezőnként egy 100k felhúzó ellenállást tesz a kimenetre. Az alapértelmezett DRV5032FA **push-pull CMOS** kimenetű, közvetlenül hajtja a 74HC165 D-bemeneteit: felhúzó nem kell, még DNP footprintként sem ([DECISIONS.md](../hardware/DECISIONS.md) D4).

### DRC futtatása

Generálás után a `hardware/kicad/sensor-strip/` könyvtárból:

```sh
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb drc \
    --format json --output drc.json \
    --severity-error --exit-code-violations \
    sensor-strip.kicad_pcb
```

A parancs hibakóddal lép ki, ha szabálysértés van; a részletek a `drc.json`-ban. A referencia-kimenetben a `violations` és az `unconnected_items` lista is üres.

### Gerber export és JLCPCB-rendelés

Export a `hardware/kicad/sensor-strip/` könyvtárból:

```sh
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb export gerbers \
    --output gerbers/ sensor-strip.kicad_pcb
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb export drill \
    --output gerbers/ sensor-strip.kicad_pcb
cd gerbers && zip ../sensor-strip-pitch50-gerbers.zip *
```

Rendelés lépésről lépésre:

1. [jlcpcb.com](https://jlcpcb.com) → *Order Now*, töltsük fel a zip-et (pl. `sensor-strip-pitch50-gerbers.zip`).
2. Ellenőrizzük az automatikusan felismert méretet (50 mm-es mezőnél 400 × 26 mm) és a rétegszámot (2).
3. Beállítások: **2 réteg, 1,6 mm vastagság (nem vékonyabb!), HASL felület, 10 db** — a többi maradhat alapértelmezett. Az 1,6 mm és a hordozólapos szerelés együtt semlegesíti a hosszú panel megengedett meghajlását.
4. Várható ár: **~14 USD / 10 db** (400 × 26 mm-es variáns) + szállítás. A második táblától kezdve az SMT-oldalra a JLCPCB Economic PCBA is szóba jön ([DECISIONS.md](../hardware/DECISIONS.md) D7).
5. **R6 kockázat:** a ~400 mm hosszú, keskeny panel extrém oldalaránya miatt az azonnali árajánlat után a rendelés kézi mérnöki ellenőrzésre (manual audit) kerülhet, és vissza is dobhatják. Az előre beárazott tartalék a 230 mm-es fél-sáv (4 mezős) variáns.

### Kézi beültetés

Az első prototípus-sávokat érdemes kézzel beültetni (a sorozatot már PCBA-val). Javasolt sorrend — elsőként a legkényesebb, még üres NYÁK-on:

1. **U9, a 74HC165 (SOIC-16):** egy sarokpad megónozása, az IC pozicionálása csipesszel, a sarokláb leforrasztása, ellenőrzés, majd a többi láb. Bőven használjunk folyasztószert; a lábak közti ónhidat rézharisnyával szedjük le. Figyeljünk az 1-es láb jelölésére.
2. **U1–U8, a szenzorok (SOT-23):** padonként ugyanaz az „egy pad ónozás → pozicionálás → többi láb" módszer. A SOT-23 nem forgásszimmetrikus, elrontani nehéz, de a tájolást így is ellenőrizzük a szitanyomat szerint.
3. **0603 passzívak** (C1–C9 100n, R1 100k), majd a **0805 C10** (10u).
4. **J1/J2 JST-XH** utoljára, a NYÁK **alsó** oldalára, oldalsó kivezetéssel kifelé. Forrasztás után a tüskéket vágjuk vissza ≤ 1 mm-re (R2, lásd fent).

Beültetés után gyors ellenőrzés: 3V3–GND záró mérése multiméterrel, majd a lánc élesztése a firmware `raw` parancsával ([06-firmware.md](06-firmware.md)) — mágnest húzogatva a mezők felett a `#` jeleknek követniük kell.
