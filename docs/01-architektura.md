# Rendszerarchitektúra

A chessbit egy utólag felszerelhető elektronika, amely egy meglévő fa sakktáblát tesz „okossá”: a tábla alól érzékeli a bábuk helyzetét, felismeri a lépéseket, és JSON eseményeket küld USB soros porton a hosztgépnek. Ez a dokumentum a rendszer felépítését, a fő tervezési döntéseket és azok indoklását foglalja össze; a részletes bekötést a [03-elektronika.md](03-elektronika.md) írja le.

## Mi a chessbit?

- **Retrofit rendszer:** a táblát felülről nem kell megbontani. A tábla alá egy 4–6 mm-es MDF/rétegelt lemez hordozólap kerül, rajta minden mező alatt egy-egy „chessbit node v1” szenzormodul (8×8-as táblánál 64 db), pontos mezőosztásra rögzítve. A modulokat forrasztott drótok fűzik láncba, csatlakozók nélkül.
- **Minden bábu talpába** egy 8×3 mm-es NdFeB (N42/N45) korongmágnes kerül, a filc alá ragasztva, pólussal lefelé.
- **Egy ESP32 DevKitC** olvassa ki a szenzorláncot MicroPython (>= 1.22) firmware-rel, és USB-n szolgálja ki a hosztot (pl. [`tools/monitor.py`](../tools/monitor.py)).

## Működési elv

A jelút négy lépcsős: **mágnes → hall-szenzor → léptetőregiszter-lánc → ESP32**.

1. **Mágnes a bábuban.** 8×3 mm axiális NdFeB korong (N42 minimum), minden bábuban azonos pólussal lefelé, epoxival egy 8,5×3,5 mm-es süllyesztékbe ragasztva a filc alatt. Az azonos pólus konvenció semmibe sem kerül, és nyitva hagyja a későbbi polaritás-kódolás lehetőségét.
2. **Hall-szenzor mezőnként.** Egy-egy TI DRV5032FA (SOT-23) hall-kapcsoló ül minden mező középpontja alatt. Omnipoláris (a mágnes polaritása szereléskor közömbös), push-pull CMOS kimenetű, és mágneses térre **aktív-alacsony** — ezért a firmware-ben `INVERT_BITS = True`.
3. **74HC165 lánc.** Modulonként egy 74HC165 párhuzamos-be/soros-ki (PISO) léptetőregiszter ül; a szenzort a D7 bemenet olvassa, a D0–D6 bemenetek és a CE a modulon földelve vannak. A 64 modul Q7→DS láncolása 64 bájtos foglaltsági képet ad — minden bájtban a 7-es bit (az elsőként kiléptetett bit) a mező szenzora, a többi bit 0.
4. **ESP32.** 50 Hz-en latch-eli és SPI-n kiolvassa a láncot (64 bájt 1 MHz-en ~0,5 ms), debounce-ol, lépést ismer fel, és JSON-sor eseményeket ír a soros konzolra.

## Lánc-topológia

Az elsődleges felépítés: **64 azonos „chessbit node v1” modul, kígyózó (serpentine) láncban.** Minden modul 24×24 mm, a DRV5032FA pontosan a lap közepén ül (szitanyomott célkereszt segíti a pozicionálást), mellette a 74HC165, 2× 100 nF + 1 µF hidegítés és a 100k lehúzó ellenállás. A modul két M2 furattal rögzíthető — **NYLON csavarral**, mert a szenzor melletti acél torzítja a mágneses teret.

A modul két szélén egy-egy 5 pozíciós, 2,54 mm osztású forrasztási pontsor van: a bal oldali **„CTRL”** a master felé néz, a jobb oldali **„NEXT”** a következő modul felé. A szomszédos modulok öt pontját 1:1 drótozzuk össze (AWG 24–26 huzal); a pontsorokba opcionálisan 1×5-ös tüskesor is forrasztható.

| Pont | Jel | Megjegyzés |
|---|---|---|
| 1 | 3V3 | |
| 2 | GND | |
| 3 | CLK | 74HC165 CP |
| 4 | LOAD | 74HC165 /PL |
| 5 | DATA | CTRL oldalon: Q7 kimenet a master felé · NEXT oldalon: DS bemenet a következő modultól |

```mermaid
flowchart LR
    E["ESP32 DevKitC<br>GPIO18=CLK · GPIO5=LOAD · GPIO19=MISO"]
    N1["node 1<br>CTRL · NEXT"]
    N2["node 2"]
    N8["node 8<br>(sor vége)"]
    N9["node 9<br>(következő sor,<br>visszafelé)"]
    N64["node 64<br>NEXT szabadon marad"]
    E ---|"5 forrasztott ér<br>(3V3 GND CLK LOAD DATA)"| N1
    N1 --- N2
    N2 -.- N8
    N8 ---|"sorváltás"| N9
    N9 -.- N64
```

- A lánc **kígyózva** halad végig a táblán: minden második sor fordított irányban van bekötve, így a szomszédos modulok közti drótok mindig rövidek. A firmware ezt a `NODE_SERPENTINE`, `NODES_FROM_RANK8` és `NODE_FIRST_IS_FILE_H` kapcsolókkal képezi le mezőkre ([`firmware/lib/board_state.py`](../firmware/lib/board_state.py), `build_node_map`).
- A 3V3 / GND / CLK / LOAD vonalak multi-drop buszként minden modulon végigfutnak; modulról modulra csak a DATA vonal „lépked” (az előző modul DS bemenete a következő modul Q7 kimenetéről jön).
- Az utolsó modul NEXT pontsora szabadon marad: a modulon lévő 100k lehúzó ellenállás zárja le a DS bemenetet, lezárás nem kell.
- Gyakorlati SPI-plafon a ~4 m összhosszú forrasztott láncon: 1 MHz az üzemi érték, instabilitás esetén 250–500 kHz-re kell visszaváltani; 4 MHz fölé sohasem szabad menni.
- A bekötési részleteket lásd: [03-elektronika.md](03-elektronika.md).

### Alternatív felépítés: chessbit strip

Nagyobb szériához megmaradt a soronkénti **„chessbit strip v1”** sáv: egy 8 mezős NYÁK egyetlen 74HC165-tel, két 6 tűs JST-XH csatlakozóval (J1 „CTRL” a master felé, J2 „NEXT” tovább), előkrimpelt 1:1 kábelekkel. Generátora: [`hardware/generator/generate_strip_pcb.py`](../hardware/generator/generate_strip_pcb.py), gyártatás: [04-nyak.md](04-nyak.md).

A két felépítés **protokoll-kompatibilis**: a master szemszögéből a sáv egyszerűen egy olyan bájt a láncban, amelynek mind a 8 bitje használt, míg a node bájtjából csak a 7-es bit él. Vegyes lánc (node-ok és sávok egy füzérben) is építhető.

### Elvetett optimalizáció: sor-almester

Felmerült egy soronkénti gyűjtőmodul (sor-almester / row collector) gondolata: egy modul olvasna 8 mezőt, mezőnként csak egy csupasz szenzorlapka maradna. Ez az optimalizáció **elvetve**, mert:

- **alig spórol:** a 74HC165 darabja ~$0,06 — a megtakarítás táblánként csak ~$4 lenne;
- **második modultípust** hozna a rendszerbe (a „minden modul azonos” elv sérül);
- **csillagpontos kábelezést** igényelne a mezők és az almester között, több forrasztási ponttal, a mostani rövid, szomszédtól szomszédig futó drótok helyett.

## Adatfolyam

```mermaid
flowchart LR
    A["LOAD (/PL)<br>impulzus: latch"] --> B["SPI shift<br>64 bájt (node mód), mód 2, 1 MHz"]
    B --> C["invertálás +<br>mezőleképezés<br>(INVERT_BITS, NODE_* kapcsolók)"]
    C --> D["debounce<br>125 ms"]
    D --> E["lépésfelismerés<br>(final-state matching,<br>300 ms nyugalom)"]
    E --> F["JSON esemény<br>USB soros porton"]
```

- **Ütemezés:** a szenzor belső mintavétele 13,3–37 Hz (legrosszabb esetben ~75 ms), a lánc 50 Hz-en fut, a debounce 125 ms — a legrosszabb eset ~200 ms észlelési késleltetés, ami élő (akár blitz) játékhoz is elegendő. Ennél gyorsabb szkennelés semmit sem nyerne, mert a szenzor mintavételi periódusa a padló. Maga a kiolvasás gyors: 64 bájt 1 MHz-en ~0,5 ms szkennenként (strip módban 8 bájt).
- **Lépésfelismerés:** végállapot-illesztés (LiBoard-algoritmus: állás + foglaltsági bittábla + nemrég felemelt bábuk halmaza). Így az ütésütemezés és a sáncolás mozdulatsorrendje közömbös. A 10 s-nál tovább illesztetlen eltérés `desync` figyelmeztetést ad.
- **Események** (JSON-sor, `ev` mező): `boot`, `move` (uci + fen + capture + flags), `pending`, `desync`, `newgame`, `undo`, `synced`, `fen`, `error`. A gyalogátváltozás alapértelmezése vezér, a `promote <qrbn>` paranccsal módosítható.
- **Konzolparancsok:** `fen`, `board`, `raw`, `undo`, `sync`, `reset`, `promote <qrbn>` — lásd [`firmware/main.py`](../firmware/main.py).
- Minden időzítés és leképezési kapcsoló a [`firmware/config.py`](../firmware/config.py)-ban állítható.

## Skálázhatóság

- **Bármekkora tábla, új hardver nélkül.** Node módban a tábla mérete a firmware-ben két konstans: `NODE_ROWS` és `NODE_COLS` a [`firmware/config.py`](../firmware/config.py)-ban — 6×6, 8×8 vagy 10×10 tábla ugyanazzal a modullal épül, mert a mezőosztást nem a NYÁK, hanem a hordozólapon való elhelyezés rögzíti. A protokoll és a lépéskövetés változatlan.
- **Mezőméret:** a node ettől független (a 24×24 mm-es modul minden szokásos mező alá befér; a generátor 24–30 mm-es lapméretre DRC-tiszta). A sávos alternatívánál a mezőosztás gyártási paraméter: a strip-generátor ([`hardware/generator/generate_strip_pcb.py`](../hardware/generator/generate_strip_pcb.py)) 40–57 mm-re parametrizálható, mezőosztásonként egy gerber-variánssal.
- **Mágnesméret a geometriához:** ≤45 mm-es mezőknél 6×3 N42 (áthallási tartalék), >10 mm fánál 3–4 mm mart zseb vagy 10×3 mm N42 (ehhez ≥45 mm-es mező kell).
- **Szerelési variációk:** node módban a `NODE_SERPENTINE`, `NODES_FROM_RANK8` és `NODE_FIRST_IS_FILE_H`, strip módban a `STRIPS_FROM_RANK8`, `BIT0_IS_FILE_H` és `SERPENTINE` kapcsolók lefedik a tükrözött/forgatott beépítéseket is.

## Fő tervezési döntések és indoklásuk

A teljes, kötelező érvényű döntési jegyzőkönyv: [`hardware/DECISIONS.md`](../hardware/DECISIONS.md). A lényeg:

### Miért a DRV5032FA?

- **Omnipoláris:** a mágnes polaritása szereléskor sohasem számít — 32+ mágnes kézi ragasztásánál ez a legnagyobb hibaforrás kiiktatása.
- **Push-pull CMOS kimenet:** közvetlenül hajtja a 74HC165 D bemeneteit, **nulla felhúzó ellenállás** kell (64 alkatrész és a hozzá tartozó NYÁK-terület megspórolva).
- **1,6 µA átlagfogyasztás,** 1,65–5,5 V tápfeszültség, Bop legfeljebb ±4,8 mT, ~$0,18/db (100 db-nál), JLCPCB által beültethető (LCSC C140921).
- A 8×3-as mágnessel 6 mm fánál 6,1×, 10 mm fánál 2,4× tartalék van a legrosszabb Bop-ra vetítve.

### Elvetett alternatívák

| Alternatíva | Miért lett elvetve |
|---|---|
| **A3144** (és klónjai) | Unipoláris: a mágnes-polaritás fegyelem betartatása dokumentáltan sok házi építést vitt zsákutcába. Az omnipoláris DRV5032FA ezt gyökerénél szünteti meg. |
| **DRV5032DU** (korábbi ajánlás) | SOT-23-ban a DU változat unipoláris (csak déli pólus) — ugyanazt a polaritás-fegyelmet hozná vissza. A 80 Hz-es DG változat csak X2SON tokban létezik. Az FA marad. |
| **AH1815** | Open-drain kimenet: mezőnként felhúzó ellenállást igényelne. Csak tartalékként él (a generátor `--pullups` kapcsolója támogatja, ha az elsődleges beszerezhetetlenné válna — lásd R9). |
| **Reed-cső** | Mechanikus érintkező: nagy tokozás, tájolás-érzékeny szerelés, pergés (bounce), és nem SMT-beültethető — egy 64 érzékelős retrofitnél gyártási és megbízhatósági zsákutca. |
| **Mátrix-multiplex + power-gating** | A korábbi nyílt projektek két legrosszabb, dokumentált hibamódja: a ki-be kapcsolgatott szenzorok beállási ideje (settle time) és a mátrix-szellemképek (ghosting). A folyamatosan táplált digitális szenzor + 74HC165 lánc mindkettőt megkerüli — 1,6 µA/szenzor mellett a power-gatingnek nincs is értelme. |

### Miért léptetőregiszter-lánc, és miért nem I2C expander?

- **Címzésmentes bővítés:** a 74HC165 láncban nincs eszközcím — akárhány modul (vagy sáv) fűzhető össze azonos bekötéssel, firmware-oldalon csak a `NODE_ROWS`×`NODE_COLS` (illetve `NUM_STRIPS`) nő.
- **Egyszerű, robusztus jelzés:** a lánc egyirányú, órajelvezérelt shift — nincs open-drain busz, nincs ACK/arbitráció, amely többméteres, csatlakozókkal szabdalt kábelen bizonytalanná válna. Az 1 MHz-es SPI 3,5× időzítési tartalékkal fut a 4 m-es láncon.
- **Költség:** a 74HC165D sávonként ~$0,06 (LCSC C5613, JLCPCB basic part), egy I2C expander ennek többszöröse lenne, plusz buszfelhúzók és címkonfiguráció.
- **Egész sáv, nem fél:** a JLCPCB-árak szerint a fél sávnak nincs költségelőnye ($13,90/10 egész vs. $14,20/20 fél), viszont megduplázná a csatlakozókat és kábelkötéseket — soronként egy teljes, 8 mezős sáv készül.

### További kulcsdöntések (röviden)

- **SPI mód 2 (polarity=1, phase=0), 1 MHz** — indoklás és jelintegritás: [03-elektronika.md](03-elektronika.md).
- **Gyártás:** JLCPCB, 2 rétegű FR4, 1,6 mm, HASL, 10 db/mezőosztás; a 1,6 mm-es vastagság + hordozólapos rögzítés semlegesíti a 460 mm-es sáv megengedett kb. 3,45 mm-es vetemedését.
- **Hordozólap:** minden sáv furata egyetlen CAD-sablonból készül — a mező–szenzor regisztrációt mechanikán rögzítjük, mert minden mm plusz légrés közvetlenül a mágneses tartalékot eszi.

## Ismert kockázatok (R1–R10)

Tömör összefoglaló; a teljes szöveg a [`hardware/DECISIONS.md`](../hardware/DECISIONS.md) végén.

| # | Kockázat | Lényeg / teendő |
|---|---|---|
| R1 | **Laterális pozíciótűrés (fő kockázat)** | Minden tartalékszám tengelyre vonatkozik; 10–15 mm-rel a középponttól a tér többszörösére esik, az 57 mm-es mező pedig csábít a pontatlan bábuletételre. A legrosszabb esetet (legvastagabb fa, bábu a mezősarkon) egymezős próbapadon kell mérni, mielőtt 8 sávot rendelünk. Az acéltárcsás fluxusterelő nem bevált alap, csak kísérlet. |
| R2 | Rétegvastagság-kúszás | Minden plusz mm (filc, csatlakozóláb-csonk, laza hordozó) 2–3 mm-enként felezi a tartalékot. Lábak ≤1 mm-re vágva, a valós rétegrend táblánként újramérendő. |
| R3 | Bop-szórás | A példányok 1,5–4,8 mT között szórnak: tipikus alkatrészekkel átmenő tábla is produkálhat néma vagy „ragadós” mezőt. A D2/D3 tervezési szabályokat pár szenzoros padmérés alapján nem szabad lazítani. |
| R4 | SPI mód master-függő | Földelt tesztbemenettel egyszer ellenőrizendő; ha a kép bitekkel elforgatott, mód 2 ↔ 0 váltás. |
| R5 | 74HC165 3,3 V-os adatai interpoláltak | Az adatlapok 2/4,5/6 V-ra jellemeznek; 1 MHz biztonságos, az órajelet vaktában emelni tilos. |
| R6 | JLCPCB kézi audit | A 460×26 mm ~18:1 oldalarányú; az azonnali árajánlat átment, de a mérnöki ellenőrzés visszadobhatja. Tartalék: az előre beárazott 230 mm-es fél sáv. |
| R7 | Rejtett acél | Tűzőkapocs/csavar a táblában, acélsúly a bábutalpban torzítja vagy elszívja a fluxust — egy feláldozható bábut szét kell szedni, a táblát végig kell pásztázni. |
| R8 | Firmware-peremhelyzetek | Elévült „felemelt” halmaz miatti fantomütések, csúsztatott bábu köztes mezői, lassú sánc akár 4 stabil köztes állása, játék-helyreállítás áramszünet után. |
| R9 | Beszerzési pillanatképek | LCSC-készlet/-árak, JLCPCB-ajánlatok és mágnesosztályok (az olcsó forgalmazók túloznak) 2026-07-23-i állapotúak — rendeléskor újra ellenőrizendők. |
| R10 | Tábla alatti hely | Az oldalbekötésű XH-nak ~9–10 mm mélység kell a széleknél; ha nincs, JST PH 2,0 mm (6 tűs) a tartalék, vékonyabb vezetékkel. (Csak a sávos alternatívát érinti — a node-lánc csatlakozó nélküli.) |

> **Megjegyzés a kábelezési kockázathoz:** az elsődleges node-építésben a forrasztott drótlánc kiváltja a krimpelt kábelek/csatlakozók megbízhatósági aggályát — a forrasztott kötés hosszú távon megbízhatóbb, cserébe ~700 forrasztási pontnyi szerelési munka egy 8×8-as táblánál.

## Kapcsolódó dokumentumok

- [03-elektronika.md](03-elektronika.md) — áramkör, csatlakozók, bekötés, jelintegritás
- [`hardware/DECISIONS.md`](../hardware/DECISIONS.md) — döntési jegyzőkönyv (kötelező érvényű)
- [`hardware/bom.csv`](../hardware/bom.csv) — alkatrészlista LCSC-számokkal és árakkal
- [`firmware/config.py`](../firmware/config.py) — minden firmware-beállítás
