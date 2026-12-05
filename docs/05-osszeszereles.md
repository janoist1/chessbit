# Összeszerelés és kalibrálás

A node modulok beépítése egy meglévő fatábla alá, lépésről lépésre: próbapad, mágnesek a bábukba, hordozólemez fúrósablonnal, a modulok rögzítése, a forrasztott drótlánc, első bekapcsolás és a mezőleképezés (mapping) beállítása. Az alkatrészek beszerzését az [alkatrészlista](02-alkatreszek.md) tárgyalja, a döntések hátterét és az R1–R10 kockázatokat a [döntési jegyzőkönyv](../hardware/DECISIONS.md). A sávos (strip) építés eltérő lépéseit a fejezet végi [alfejezet](#alternatíva-sávos-strip-építés) foglalja össze.

## Próbapad: egy mezős teszt a teljes kiépítés ELŐTT

**Ez a projekt legfontosabb kockázatcsökkentő lépése (R1).** A tervezés összes mágneses tartaléka a mező közepére (tengelyre) számolt érték; a tér 10–15 mm-rel a középponttól oldalra többszörösére esik. Az 57 mm-es mezők kifejezetten csábítanak a bábu félrerakására — pont ott, ahol a tartalék a legkisebb.

A próbapad a node építéssel egyszerűbb, mint valaha: **egyetlen node modul + ESP32**, és kész. A modul öt CTRL padját kötjük az ESP32-re (lásd a [bekötési táblát](#esp32-bekötés) lent), a [`firmware/config.py`](../firmware/config.py)-ban `NODE_ROWS = 1` és `NODE_COLS = 1`, majd a monitor `raw` parancsával figyeljük az a1 mezőt. Ha még NYÁK sincs kéznél, a hagyományos út is jó: egy DRV5032FALPG (TO-92, kézzel forrasztható — lásd [alternatívák](02-alkatreszek.md#alternatívák)) + 100 nF hidegítés breadboardon, kimenetén LED-del vagy multiméterrel.

Mielőtt elköteleződnénk a teljes, 64 modulos kiépítés mellett:

1. A szenzort a **valódi tábla alá** tegyük, a tábla **legvastagabb** pontján, a valódi rétegrenddel (fa + filc + 1 mm habszalag + tokozás ≈ fa + 2–3 mm légrés).
2. Egy valódi, mágnessel már felszerelt bábuval teszteljünk — és nem csak a mező közepén: **tegyük a bábut a mező sarkába** is.
3. Ha a sarokra tett bábu nem kapcsol megbízhatóan: nagyobb mágnes (10×3 mm) vagy zsebmarás kell, MIELŐTT a teljes tábla mellett elköteleződünk. A régebbi projektekben látott 12×1 mm-es acél fluxusterelő korong retrofitre nem igazolt kísérlet (el is szívhatja a teret a szenzortól) — ne alapozzunk rá.

## Rejtett fém ellenőrzése (R7)

Szintén az elköteleződés előtt:

- **Tábla:** erős mágnessel pásztázzuk végig a tábla alját — ahol ránt vagy tapad, ott tűzőkapocs, csavar vagy egyéb acél van, ami torzítja vagy elszívja a fluxust. Az érintett mezőket a próbapadon külön ellenőrizzük.
- **Bábuk:** a súlyozott bábuk talpában gyakran acélbetét van. Áldozzunk fel egy bábut (bontsuk meg a talpát), és nézzük meg, mi van benne. A mágnes a süllyesztésben a betét *alá* kerül, de az acélgyűrű így is söntölheti a teret — súlyozott bábut mindenképp teszteljünk a próbapadon.

## Mágnes beépítése a bábukba

Bábunként egy 8×3 mm-es NdFeB korong (N42, vagy N45, ahol kapható) kerül a talpba, a filc alá. 32 bábu + tartalékok — a mágnesbeszerzést lásd az [alkatrészlistában](02-alkatreszek.md#beszerzési-források).

1. **Filc lefejtése** a talpról, óvatosan, hogy visszaragasztható maradjon.
2. **Süllyesztés fúrása:** 8,5 mm átmérőjű, 3,5 mm mély zseb a talp közepébe (a 8×3 mágnesnek 0,5 mm-es illesztési hézaggal). Forstner- vagy csapfúró, mélységütközővel vagy maszkolószalag-jelöléssel. A furat legyen a talp **közepén** — a mágnes-szenzor együttállás számít.
3. **Pólusellenőrzés:** minden mágnes **azonos pólussal lefelé** kerüljön be. Praktikus módszer: a mágnesrudat egyben hagyva jelöljük meg filctollal az összes korong azonos oldalát, és csak utána szedjük szét őket.
4. **Ragasztás:** kétkomponensű epoxival, a mágnest a felülettel egy síkba vagy kissé az alá nyomva. A mágnes **nem állhat ki** — minden kiálló milliméter légréssé válik a tábla felett álló bábunál (R2).
5. **Filc vissza.** Vékony filcet használjunk: a rétegvastagság-kúszás (vastag filckorong, kiálló mágnes) 2–3 mm-enként **felezi** a mágneses tartalékot (R2).

**Miért azonos pólus lefelé, ha a szenzor omnipoláris?** A DRV5032FA-nak tényleg mindegy a polaritás — a tábla vegyes pólusokkal is működne. Az egységes konvenció viszont semmibe se kerül, és nyitva hagyja a jövőbeli fejlesztést: polaritás-kódolt bábuk (pl. világos/sötét megkülönböztetés unipoláris vagy latch szenzorokkal) csak akkor lehetségesek, ha a pólusok most fegyelmezetten kerülnek be.

## Vastag tábla szabály

**10 mm-nél vastagabb fa** a mezőközéppontnál: a 8×3 mágnes 15 mm-es össztávolságnál már csak 1,35× tartalékot ad — a 2× tervezési küszöb alatt. Két megoldás (D3 döntés):

| Megoldás | Feltétel |
|---|---|
| 3–4 mm mély zsebmarás a tábla aljába minden mezőközéppont alatt | bármilyen mezőméret |
| 10×3 mm N42 mágnes a 8×3 helyett | csak ≥45 mm-es mezőknél (áthallás!) |

≤45 mm-es mezőknél eleve 6×3 N42 jár (áthallási tartalék) — ott vastag fánál csak a zsebmarás marad.

## Hordozólemez és fúrósablon

A modulok nem közvetlenül a táblára, hanem egy merev hordozólemezre kerülnek (D9): ez rögzíti mechanikusan a mező–szenzor együttállást.

1. **Anyag:** 4–6 mm MDF vagy rétegelt lemez, a tábla alatti üreg méretére vágva.
2. **Fúrósablon a mezőközéppontokra:** mind a 64 mezőközéppontot és a modulonkénti rögzítőfuratokat **egyetlen** CAD-sablonról jelöljük ki, pontosan a mezőosztásnak megfelelően — így nem halmozódik a hiba. A node modulon a szenzor a NYÁK pontos közepén ül (szitanyomott célkereszt jelöli); a 24 mm-es panelen a két M2 furat (H1–H2, 2,2 mm) a középponthoz képest vízszintesen ±6,4 mm-re, függőlegesen 9,0 mm-rel a középpont felett van — a pontos pozíciók a [NYÁK-generátorból](../hardware/generator/generate_node_pcb.py) származtathatók.
3. **Referenciavonalak:** a tábla széléhez képest jelöljük be a mezőrács vonalait, mielőtt bármit rögzítünk.

## Node modulok rögzítése

- **Szenzorral (célkereszttel) felfelé**, a célkereszt essen a mezőközéppontra.
- Rögzítés **nylon M2 csavarral** vagy ragasztással / 1 mm-es kétoldalas habszalaggal. **Acél csavar TILOS** a szenzor mellett — torzítja vagy elszívja a mágneses teret (ugyanaz az elv, mint a rejtett fémnél, R7).
- A padsorokba forrasztott drótvégek és az opcionális tűsorlábak ≤1 mm-re vágva maradjanak (rétegvastagság-kúszás, R2).

## Drótozás: a forrasztott lánc

Minden modul két 5 pados forrasztási sort visel, azonos kiosztással (fentről lefelé, 2,54 mm osztás):

| Pad | Jel | Megjegyzés |
|---|---|---|
| 1 | 3V3 | táp, minden modulon átmenő |
| 2 | GND | föld, minden modulon átmenő |
| 3 | CLK | közös órajel (74HC165 `CP`) |
| 4 | LOAD | közös latch (74HC165 `/PL`) |
| 5 | DATA | bal „CTRL" sor: `Q7` kimenet a master felé · jobb „NEXT" sor: `DS` bemenet a következő modultól |

A szomszédos modulok között az öt pad **1:1** kötendő: az n. modul NEXT sora → az n+1. modul CTRL sora, jelről jelre azonos sorrendben. Kereszteződés nincs, a DATA jelirányt a két sor szerepe adja.

```mermaid
flowchart LR
    ESP32 -->|"5 ér<br/>47–100 Ω a CLK és LOAD vonalon"| A["1. modul · CTRL"]
    A2["1. modul · NEXT"] --> B["2. modul · CTRL"]
    B2["2. modul · NEXT"] --> C["… · CTRL"]
    C2["… · NEXT"] --> H["64. modul · CTRL"]
    H2["64. modul · NEXT"] -.-> X["üresen marad<br/>(a beépített 100k lehúzó lezárja a DS-t)"]
```

Sorrend:

1. **Drótok méretre vágása:** átkötésenként 5 ér, egy ér hossza ≈ a mezőosztás + 2–3 cm ráhagyás; a sorváltó (kanyar) átkötésekhez kicsit több. Egy 8×8-as táblához 63 átkötés × 5 ér ≈ 12 m huzal (AWG 24–26). **Jelenként külön szín** — a hibakeresés múlik rajta.
2. **Forrasztás soronként, kígyóvonalban:** az 1. sor modulja balról jobbra, a 2. sor jobbról balra, és így tovább — a lánc kígyózik (ez a firmware alapértelmezése: `NODE_SERPENTINE = True`). Mindig az n. modul NEXT sorától az n+1. modul CTRL soráig, 5 pad 1:1.
3. **Folytonosság-mérés minden sor után:** multiméterrel ellenőrizzük, hogy a 3V3, GND, CLK és LOAD végigér a soron, a DATA a szomszédok közt folytonos, és nincs zárlat 3V3–GND között. Soronként mérve egy hiba nyolc modulra szűkíthető — a kész, 64 modulos láncban keresgélni sokkal fájdalmasabb.
4. **ESP32 → 1. modul CTRL sora** öt érrel (hosszabb szakasz megengedett). A 47–100 Ω-os soros ellenállások a CLK és LOAD vonalba az **ESP32 felőli** végre kerülnek. Hosszú vezetésnél a CLK-t sodorjuk össze egy tartalék GND érrel.
5. **Az utolsó (64.) modul NEXT sora üresen marad** — a modulba épített 100 k lehúzó ellenállás lezárja a `DS` bemenetet, lezáró drót vagy jumper nem kell.

A teljes, ~4 m-es forrasztott láncon az SPI-t 1 MHz-en futtatjuk; ha instabil, 250–500 kHz-re váltunk vissza — 4 MHz fölé soha ne menjünk (lásd [firmware](06-firmware.md)).

### ESP32 bekötés

ESP32 DevKitC bekötés (a [`firmware/config.py`](../firmware/config.py) alapértelmezései):

| ESP32 láb | Funkció |
|---|---|
| GPIO18 | CLK (SCK) → minden modul 74HC165 `CP` |
| GPIO19 | MISO ← DATA az 1. modul CTRL soráról (74HC165 `Q7`) |
| GPIO5 | LOAD (`/PL`) → minden modul |
| GPIO23 | MOSI — a lánc nem használja, de a hardveres SPI-hoz ki kell osztani |
| 3V3, GND | tápellátás a láncnak |

## Első bekapcsolás és a mapping beállítása

1. **Firmware:** MicroPython ≥ 1.22 az ESP32-re, majd a `main.py`, `config.py` és a `lib/` könyvtár felmásolása (pl. `mpremote cp main.py config.py :` és `mpremote cp -r lib :`, vagy Thonny). A gazdagépen a tesztek előtte lefuttathatók: `cd firmware && python3 -m unittest discover -s tests` (41 teszt). A `config.py`-ban maradjon `CHAIN_MODE = "node"` (ez az alapértelmezés); nem 8×8-as táblánál a `NODE_ROWS` / `NODE_COLS` állítandó — a firmware bármilyen sor×oszlop méretet kezel új hardver nélkül.
2. **Monitor indítása:** `python3 tools/monitor.py /dev/tty.usbserial-0001 115200` (a portot értelemszerűen cserélve; lásd [`tools/monitor.py`](../tools/monitor.py)). Bekapcsolás után `{"ev": "boot", ...}` JSON-sor érkezik; üres táblánál a `board is not in the start position` figyelmeztetés normális.
3. **SPI-ellenőrzés (R4):** ha az olvasott kép egy bittel „elforgatva" jelenik meg (minden mező eggyel arrébb csúszik a láncban), a dokumentált tartalék az SPI mode 2 → mode 0 váltás: a `config.py`-ban `SPI_POLARITY = 0`, és a `SPI_BAUD` maradjon ≤ 2 MHz.
4. **Mapping hangolása:** tegyünk **egyetlen** bábut egy ismert mezőre (pl. a1), és írjuk be a monitorba a `raw` parancsot — ASCII-táblát kapunk a nyers foglaltságról. A [`firmware/config.py`](../firmware/config.py) node-flagjei állítandók a látottak szerint:

   | Tünet a `raw` kimeneten | Állítandó flag |
   |---|---|
   | A sorok fordítva: az a1-re tett bábu a 8. soron látszik | `NODES_FROM_RANK8` |
   | Az oszlopok tükrözve: a1 helyett h1-en látszik | `NODE_FIRST_IS_FILE_H` |
   | Minden második sor tükrözve | `NODE_SERPENTINE` átállítása (alapból `True` — kígyózó drótozás) |

   Az alapértelmezés (`NODE_SERPENTINE = True`, `NODES_FROM_RANK8 = False`, `NODE_FIRST_IS_FILE_H = False`) arra az esetre igaz, amikor az ESP32-höz kötött 1. modul az a1 mező alatt ül, a lánc az 1. soron a h-vonal felé halad, majd soronként visszafordulva kígyózik felfelé.
5. **Mezőnkénti ellenőrzés:** mágneses bábuval végigjárva mind a 64 mezőt, a `raw` minden mezőn mutasson foglaltságot. Kimaradó („halott") mezőnél gyanús a rétegvastagság, a rejtett fém, egy hideg forrasztás a láncban (folytonosság-mérés!) — vagy a szenzorpéldány-szórás (R3: a kapcsolási küszöb 1,5–4,8 mT között szór, ezért néhány szenzoron mért jó eredmény nem jogosít fel a tervezési szabályok lazítására).
6. **Kezdőállás-felismerés:** állítsuk fel a teljes kezdőállást. Az `AUTO_NEWGAME` beállítással a firmware felismeri (`newgame` esemény), és onnantól minden lépés `move` eseményt ad `uci` + `fen` mezőkkel. Várható késleltetés: legrosszabb esetben ~200 ms az érzékelésig (szenzor-mintavétel ~75 ms + 125 ms debounce), plusz 300 ms nyugalmi idő a lépés véglegesítéséig (`COMMIT_DELAY_MS`).
7. **Konzolparancsok** a monitorból: `fen`, `board`, `raw`, `undo`, `sync`, `reset`, `promote <qrbn>` (a gyalogátváltozás alapból vezérre történik).

## Alternatíva: sávos (strip) építés

A 8 mezős sávokkal épített tábla ([alkatrészek](02-alkatreszek.md#bom--sáv-strip-építés-alternatíva)) ugyanezt a folyamatot követi, az alábbi eltérésekkel:

- **Rögzítés:** a sáv két végén M2,5 furat van (H1–H2, 2,7 mm); M2 csavar + alátét vagy habszalag, szenzorokkal felfelé. A csatlakozók a sáv alsó oldalán vannak, a lábak ≤1 mm-re vágva (R2). A szenzorsor (a sáv felső élétől 5,0 mm) essen a mezőközéppontok vonalára; a furatpozíciók a [sáv-generátor](../hardware/generator/generate_strip_pcb.py) osztásparaméteréből származtathatók.
- **Kábelezés forrasztás helyett:** mindenhova azonos, egyenes 1:1 bekötésű, előszerelt 6P JST XH kábel kerül — a J1 „CTRL" és a J2 „NEXT" pinout megegyezik: 1=3V3, 2=GND, 3=CLK, 4=GND, 5=LOAD, 6=DATA (J1: DATA_OUT az ESP32 felé, J2: DATA_IN a következő sávtól). Sorrend: ESP32 → sáv 1 J1 a hosszú (30–50 cm) kábellel, majd sáv n J2 → sáv n+1 J1 a rövid kábelekkel (7 átkötés); a sáv 8 J2 szabadon marad (a 100 k lehúzó itt is lezár).
- **Helyigény a széleken (R10):** az oldalsó bekötésű XH csatlakozó + kábel kb. 9–10 mm mélységet kér a tábla peremén. Ha ennyi nincs, a dokumentált tartalék terv a JST PH 2,0 mm (6P) — vékonyabb vezetékkel.
- **Firmware:** `CHAIN_MODE = "strip"` és `NUM_STRIPS` a [`config.py`](../firmware/config.py)-ban; a mapping-hangolás tünetei ugyanazok, de a sávos flagekkel: `STRIPS_FROM_RANK8` (sorok fordítva), `BIT0_IS_FILE_H` (oszlopok tükrözve — sáv v1 NYÁK-nál `True` az alapeset, ha J1 az a-vonal felől van), `SERPENTINE` (minden második sáv 180°-kal elforgatva szerelve).
