# Alkatrészlista és beszerzés

A chessbit elsődleges kiépítése a mezőnkénti **node modul**: minden mező alá egy-egy 24×24 mm-es „chessbit node" NYÁK kerül, a modulokat forrasztott drótok fűzik láncba — csatlakozó nincs. A 8 mezős **szenzorsáv (strip)** dokumentált alternatíva marad nagyobb szériás építéshez; a kettő protokoll-kompatibilis (egy sáv a lánc szemszögéből csak egy bájt, amelynek mind a 8 bitje használt), így hardverszinten akár vegyes lánc is építhető. A gépileg olvasható forrás a [`hardware/bom.csv`](../hardware/bom.csv) — a `Build` oszlop mondja meg, hogy egy tétel a `node`, a `strip` vagy mindkét (`both`) építéshez kell. A döntések indoklása a [döntési jegyzőkönyvben](../hardware/DECISIONS.md), a beépítés menete az [összeszerelési útmutatóban](05-osszeszereles.md) található.

## BOM — node építés (elsődleges)

Egységárak 100 db-os LCSC mennyiségnél, 2026-07-23-i pillanatkép (lásd a [rendelési tippeket](#rendelési-tippek-csapdák)). Darabszámok egy teljes 8×8-as táblára = 64 modulra.

| Ref | Db/modul | Db/tábla | Alkatrész | Tokozás | Típus (MPN) | LCSC | Egységár (USD) | Megjegyzés |
|---|---|---|---|---|---|---|---|---|
| U1 | 1 | 64 | Hall-kapcsoló, omnipoláris, push-pull | SOT-23 | DRV5032FADBZR | C140921 | 0,18 | Mágneses térre aktív-alacsony kimenet; ~70 db-ot rendeljünk a tartalékokkal |
| U2 | 1 | 64 | 8 bites PISO léptetőregiszter | SOIC-16 | 74HC165D,653 (Nexperia) | C5613 | 0,06 | Csak a D7 bemenet használt; D0–D6 és CE a NYÁK-on GND-re kötve; JLCPCB „basic" alkatrész, nincs tekercsdíj |
| C1–C2 | 2 | 128 | 100 nF X7R 16 V | 0603 | CL10B104KB8NNNC | C1591 | 0,004 | Hidegítés a szenzor és a regiszter VCC lábánál |
| C3 | 1 | 64 | 1 µF X5R 10 V | 0603 | CL10A105KP8NNNC | C15849 | 0,006 | Modulonkénti puffer a szenzor mintavételi áramlökéseihez |
| R1 | 1 | 64 | 100 kΩ 1% | 0603 | 0603WAF1003T5E | C25803 | 0,002 | Lehúzó ellenállás a DS (DATA_IN) vonalon — az utolsó modul így nem igényel lezárást |
| J1–J2 | 2 | – | 5 pozíciós forrasztási padsor, 2,54 mm | THT | – | – | 0 | Csupasz padok a forrasztott drótoknak; opcionálisan 1×5 tűsor is ugyanezekbe a padokba forrasztható |
| H1–H2 | 2 | 128 | M2 rögzítőfurat | 2,2 mm PTH | – | – | 0 | **NYLON csavar** vagy habszalag — acél csavar a szenzor mellett torzítja a teret |
| PCB | 1 | 64 | chessbit node v1, 2 rétegű FR4, 1,6 mm, HASL | 24×24 mm | – | – | ~0,10 | JLCPCB, ~70 db panelosítva; egyetlen NYÁK-terv minden táblamérethez |
| Huzal | – | ~12 m | Bekötőhuzal AWG 24–26, 5 színben | – | – | – | ~5,00 (össz.) | 63 átkötés × 5 ér × ~osztásnyi hossz + ráhagyás; hosszú szakaszokon a CLK-t sodorjuk össze egy tartalék GND érrel |

A szenzorkimeneteken **nincs** felhúzó ellenállás: a DRV5032FA push-pull CMOS kimenete közvetlenül hajtja a 74HC165 D7 bemenetét (a döntési jegyzőkönyv D4 pontja). A node NYÁK-on felhúzó-opció nincs is — nyitott kollektoros szenzorhoz a sáv-változat való (lásd [alternatívák](#alternatívák)).

## BOM — sáv (strip) építés (alternatíva)

Nagyobb szériához vagy összeszerelési munka minimalizálásához: soronként egy 8 mezős sáv, előszerelt kábeles átkötésekkel. Darabszámok egy 8×8-as táblára = 8 sávra.

| Ref | Db/sáv | Db/tábla | Alkatrész | Tokozás | Típus (MPN) | LCSC | Egységár (USD) | Megjegyzés |
|---|---|---|---|---|---|---|---|---|
| U1–U8 | 8 | 64 | Hall-kapcsoló, omnipoláris, push-pull | SOT-23 | DRV5032FADBZR | C140921 | 0,18 | Ugyanaz a szenzor, mint a node építésben |
| U9 | 1 | 8 | 8 bites PISO léptetőregiszter | SOIC-16 | 74HC165D,653 (Nexperia) | C5613 | 0,06 | CE a NYÁK-on GND-re kötve |
| C1–C9 | 9 | 72 | 100 nF X7R 16 V | 0603 | CL10B104KB8NNNC | C1591 | 0,004 | Hidegítés minden szenzor- és regiszter-VCC lábnál |
| C10 | 1 | 8 | 10 µF X5R 10 V | 0805 | CL21A106KPFNNNE | C15850 | 0,02 | Sávonkénti puffer a szenzorok összehangolatlan mintavételi áramlökéseihez |
| R1 | 1 | 8 | 100 kΩ 1% | 0603 | 0603WAF1003T5E | C25803 | 0,002 | Lehúzó ellenállás a lánc DATA_IN vonalán — az utolsó sáv nem igényel lezáró jumpert |
| J1–J2 | 2 | 16 | JST XH 6P, oldalsó bekötésű | XH 2,5 mm | S6B-XH-A(LF)(SN) | C160404 | 0,10 | **6 tűs S6B kell, nem az 5 tűs S5B (C263757)!** |
| PCB | 1 | 8 | chessbit strip v1, 2 rétegű FR4, 1,6 mm, HASL | 40–57 mm osztás | – | – | ~1,40 | Mezőosztásonként külön gerber-készlet; 10 db-ot rendelünk (JLCPCB), 8 kell |
| Kábel | 7 | 8 | JST XH 6P, kétvégű, egyenes 1:1, előszerelt, 10–15 cm | XH 2,54 | – | – | 0,50 | Sávok közti átkötések; +1 hosszabb (30–50 cm) az ESP32 és az 1. sáv közé |

## Közös tételek (mindkét építéshez)

| Ref | Db/tábla | Alkatrész | Típus | Egységár (USD) | Megjegyzés |
|---|---|---|---|---|---|
| MCU | 1 | ESP32 DevKitC (WROOM-32) | devkit | 4,00 | MicroPython ≥ 1.22; 47–100 Ω soros ellenállás a CLK és LOAD vonalra az ESP32 felőli végen |
| Mágnes | 32 + 8 tartalék | NdFeB korong 8×3 mm, N42/N45, axiális | S-08-03-N (supermagnete) | ~0,40 | HU: MagnetPlanet.hu / Neomagnet.hu ~91–119 Ft/db; 6×3 N42 a ≤45 mm-es mezőkhöz; 10×3 N42 vagy zsebmarás >10 mm-es fánál — lásd [összeszerelés](05-osszeszereles.md#vastag-tábla-szabály) |
| Hordozó | 1 | MDF/rétegelt lemez, 4–6 mm | – | TODO | Méretre vágva a tábla alatti üreghez; a modulok/sávok pontos mezőosztásban rögzítve, 1 mm habszalag a tábla aljához |

## Költségbecslés — node építés, teljes 8×8 tábla

| Tétel | Mennyiség | Költség (USD) |
|---|---|---|
| Modul-alkatrészek (szenzor, regiszter, kondenzátorok, ellenállás) | 64 modulhoz, ~70 készletnyit rendelve | ~18 |
| NYÁK-gyártás (chessbit node v1, 24×24 mm, JLCPCB panelosítva) | ~70 db | ~7 |
| Bekötőhuzal AWG 24–26, 5 szín | ~12 m | ~5 |
| ESP32 DevKitC | 1 | ~4 |
| Mágnesek | 32 + 8 tartalék = 40 | ~16 |
| Hordozólemez (MDF 4–6 mm) | 1 | TODO |
| **Összesen (szállítás nélkül)** | | **~50 USD ≈ 17–18 ezer Ft** |

A forintérték kb. 350 Ft/USD árfolyammal számolt közelítés. A fenti összeg a 100 db-os LCSC listaárakból adódik; a szállítással, a minimális rendelési mennyiségekkel és a selejt-tartalékkal együtt **modulonként ~0,55 USD alkatrészköltséggel** (64 modulra ~35 USD) érdemes kalkulálni — ezzel a konzervatív kerettel a teljes tábla **~67 USD ≈ 23–24 ezer Ft**. A mágneseket magyar boltból véve a tétel olcsóbb: 40 db × 91–119 Ft ≈ 3 600–4 800 Ft.

Összehasonlításul a sáv-alternatíva: ~14 USD sáv-alkatrész + ~14 USD NYÁK (10 db) + ~4,5 USD kábel + a közös tételek ≈ **~52 USD**. A két építés ára tehát azonos nagyságrendű — a node építés az egyetlen, minden táblamérethez jó NYÁK-tervvel és a forrasztott (hosszú távon megbízhatóbb) kötésekkel fizet a több kézi munkáért. Egy soronkénti „al-master" gyűjtőmodul ötletét megvizsgáltuk és elvetettük: táblánként csak ~4 USD-t hozna (a 74HC165 0,06 USD), miközben második modultípust és csillagpontos kábelezést hozna be.

## Beszerzési források

- **LCSC + JLCPCB** — az összes elektronikai alkatrész és a NYÁK egy rendelésben. A 2. táblapéldánytól kezdve a JLCPCB Economic PCBA is megéri az SMT-oldalra (D7 döntés); tartalék gyártó: PCBWay.
- **Mágnesek, magyar források:** [MagnetPlanet.hu](https://magnetplanet.hu), [Neomagnet.hu](https://neomagnet.hu), [Borsmagnet.hu](https://borsmagnet.hu) — 8×3 mm N42 korong kb. 91–119 Ft/db.
- **Mágnesek, külföldi forrás:** [supermagnete.de](https://www.supermagnete.de) S-08-03-N (N45 — ahol elérhető, az N45-öt érdemes venni).
- **ESP32 DevKitC:** bármely forgalmazó (~4 USD); WROOM-32 modulos DevKitC változat.

## Rendelési tippek (csapdák)

1. **DRV5032 variáns-suffix.** A teljes rendelési szám **DRV5032FADBZR** — az „FA" a lényeg: omnipoláris, push-pull, SOT-23. A korábbi projektekben ajánlott **DU** változat SOT-23-ban unipoláris (csak déli pólusra kapcsol), ami visszahozná a mágnes-polaritás fegyelmet, ami az A3144-es építéseket megölte; a gyorsabb **DG** pedig csak X2SON tokozásban létezik. Csak FA-t rendeljünk.
2. **S6B vs. S5B csatlakozócsapda — már csak a sáv-alternatívát érinti.** A node modulon nincs csatlakozó: a drótok közvetlenül a forrasztási padsorokra kerülnek. Ha viszont sávot építünk: a **6 tűs**, oldalsó bekötésű **S6B**-XH-A(LF)(SN) kell. A C263757 kód az **5 tűs S5B** — azt ne rendeljük meg. Rendeléskor az LCSC kódot (C160404) és a gyártói típusjelet együtt ellenőrizzük.
3. **LCSC kódok és árak újraellenőrzése (R9 kockázat).** Minden itt szereplő LCSC kód, ár és készletadat 2026-07-23-i pillanatkép. Rendelés előtt kódonként ellenőrizzük, hogy a kód még ugyanazt az alkatrészt jelöli, és az ár/készlet stimmel. A mágnes-minőségi osztályt (N42/N45) is érdemes fenntartással kezelni: az olcsó boltok hajlamosak túlbecsülni.
4. **NYÁK-paraméterek.** *Node:* 24×24 mm, 2 rétegű FR4, 1,6 mm, HASL, ~70 db panelosítva (~0,10 USD/db); a kis, kompakt panelnél nincs hajlás- vagy oldalarány-kockázat, a DRC-ellenőrzött gerberek készen állnak: [`hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip`](../hardware/kicad/sensor-node/sensor-node-24mm-gerbers.zip). *Strip:* 2 rétegű FR4, **1,6 mm** (vékonyabbat ne — a hosszú sáv hajlása miatt), HASL, 10 db osztásvariánsonként; az 57 mm-es osztásnál ~460 mm hosszú sáv ~18:1 (460×26 mm) oldalaránya miatt a JLCPCB mérnöki ellenőrzése visszadobhatja a rendelést (R6 kockázat) — az előre beárazott tartalék terv a 230 mm-es fél-sáv.
5. **Huzal és kábel.** *Node:* AWG 24–26 bekötőhuzal, **5 külön színben** (jelenként egy szín — a forrasztási hibakeresés múlik rajta), összesen ~12 m egy 8×8-as táblához. *Strip:* egyenes, 1:1 bekötésű (azonos irányú), előszerelt 6P XH kábelek kellenek mindenhova — a J1 és J2 pinout azonos, ezért nem kell keresztkötés.

## Alternatívák

- **TO-92 kézi építéshez:** DRV5032FA**LPG** (LCSC C3716252) — a SOT-23 változat furatszerelt testvére, kizárólag kézzel épített prototípushoz és az [1 mezős próbapadhoz](05-osszeszereles.md#próbapad-egy-mezős-teszt-a-teljes-kiépítés-előtt) jóváhagyva.
- **AH1803 (második helyezett szenzor):** csak akkor releváns, ha a DRV5032FA beszerezhetetlenné válik. Adatlapja (DS31193) a kiválasztáskor nem lett ellenőrizve (R9) — váltás előtt kötelező átnézni. Nyitott kollektoros (open-drain) szenzorhoz csak a sáv-változat használható: a sáv-generátor `--pullups` kapcsolója mezőnkénti 100 k felhúzó ellenállásokat ad a panelra (lásd [`hardware/generator/generate_strip_pcb.py`](../hardware/generator/generate_strip_pcb.py)); a node NYÁK-on ([`generate_node_pcb.py`](../hardware/generator/generate_node_pcb.py)) felhúzó-opció nincs.
