# Migaj
## Prototyp rozwiązania webowego do wizualizacji gestów PJM

Trzy lokalne narzędzia szkieletu (importer, edytor, odtwarzacz) pracują na jednym formacie klatek. Osobny moduł alfabetu korzysta z własnego modelu dłoni i jest dostępny przez ten sam portal. Punktem odniesienia jest szkielet całego ciała. Zawiera miednicę, kręgosłup, klatkę piersiową, szyję, głowę, ręce, stopy i pięć palców każdej dłoni, łącznie 61 stawów.
Długości kości są zapisane raz w definicji szkieletu i pozostają stałe także między klatkami.


## Organizacja repozytorium

```text
Repo/
├── package.json, package-lock.json, serwer.mjs
├── Web.command, Stopklatki.command
├── moduly/
│   ├── szkielet/         # odtwarzacz, edytor, wspólna geometria
│   ├── alfabet/          # literowanie 3D, 39 znaków, źródła SVG
│   ├── przygotowanie/   # GUI Python, MediaPipe, korekcja, segmentacja
│   └── llm/             # lokalny planista językowy i wagi Qwen3
├── dane/                # lokalne źródła, pomiary, biblioteka i raporty
├── skrypty/             # uruchomienie Pythona przez npm
├── testy/               # jednostkowe, geometrii, webowe i natywne
└── dokumentacja/        # opis organizacji i testy migracji
```

Node.js 22.15+ (sprawdzono 24) obsługuje wszystkie widoki przez wspólny serwer;
nie trzeba uruchamiać osobnego serwera alfabetu. `npm ci` nie pobiera pakietów
JavaScript: biblioteka Three.js modułu alfabetu jest lokalnie dołączona do
`moduly/alfabet/vendor`. Python 3.13 i `.venv` obsługują przygotowanie animacji.
`npm run przygotowanie` uruchamia program natywny; strona `/przygotowanie/`
zawiera instrukcję. Dodatkowe instalacje: FFmpeg do osadzonych napisów,
Chrome + Playwright do testów webowych (`.venv/bin/python -m pip install playwright==1.58.0`).

Podstawowe polecenia: `npm start`, `npm run przygotowanie`, `npm run pomiar -- --workers 4`,
`npm run biblioteka`, `npm run korekta:obrotow`, `npm test` (dane lokalne), `npm run test:web`, `npm run test:native` i `npm run test:migracja` (sprawdzenie lokalnych sum SHA-256 po przeniesieniu).

Szczegóły: [raport integracji i mapa modułów](dokumentacja/INTEGRACJA.md).

## Technologie, biblioteki i architektura

Poniższy wykaz opisuje rzeczywiście używane komponenty bieżącego prototypu
(`0.6.0`) oraz wersje sprawdzone w lokalnym środowisku projektu na macOS.
Wersje zainstalowane lokalnie nie są równoznaczne z minimalnymi wymaganiami.
Nie jest to monolityczna aplikacja Python ani aplikacja typu SPA oparta na
frameworku: jeden serwer Node.js udostępnia kilka widoków webowych, a osobny
program Python przygotowuje dane ruchu. Lokalny silnik LLM jest odrębnym
procesem dostępnym przez HTTP na tym samym komputerze.

### 1. Podział architektury: klient, serwer i przetwarzanie lokalne

```mermaid
flowchart LR
    subgraph PREP["Program natywny / przetwarzanie offline"]
        INPUT["Stopklatki, kamera, film MKV/SRT"]
        PY["Python + Tkinter + OpenCV + Pillow"]
        MP["MediaPipe: ciało, dłonie, mimika"]
        RET["Retargeting, segmentacja, korekta i JSON"]
        INPUT --> PY --> MP
    end
    subgraph DATA["Lokalny system plików"]
        RAW["Nagrania / pomiary JSON.gz"]
        LIB["Biblioteka JSON + indeks (v2 / v3)"]
        MP --> RAW
        RAW --> RET
        RET --> LIB
    end
    subgraph SERVER["Backend na 127.0.0.1:5180"]
        NODE["Node.js: HTTP, pliki, API /api/plan"]
        PLAN["Słownik, fleksja, walidacja planu"]
        NODE <--> PLAN
    end
    subgraph LLM["Proces lokalny na 127.0.0.1:12346"]
        LMS["LM Studio / llama.cpp / Metal"]
        QWEN["Qwen3-4B GGUF Q4_K_M"]
        LMS --- QWEN
    end
    subgraph CLIENT["Frontend w przeglądarce użytkownika"]
        WEB["HTML + CSS + JavaScript ES Modules"]
        PLAY["Odtwarzacz i edytor"]
        ALF["Alfabet / literowanie"]
        VIEW["Canvas 2D / Three.js / WebGL / VRM"]
        STORAGE["localStorage / eksport JSON"]
        WEB --> PLAY
        WEB --> ALF
        PLAY --> VIEW
        ALF --> VIEW
        PLAY <--> STORAGE
    end
    LIB --> NODE
    NODE <-->|HTTP i JSON| WEB
    PLAN <-->|Lokalne API HTTP| LMS
    RET -.->|Import pliku JSON| PLAY
```

| Warstwa | Zadanie | Gdzie działa |
|---|---|---|
| Frontend | Nawigacja, wyszukiwanie, odtwarzanie, edycja klatek, napisy, wizualizacja 2D/3D, literowanie, import/eksport | Przeglądarka użytkownika |
| Backend | Udostępnianie statycznych plików, indeksu i klipów; walidacja oraz planowanie zamienników; komunikacja z LLM | Lokalny proces Node.js |
| LLM | Wnioskowanie językowe: lematy, bliskie odpowiedniki i propozycja kolejności glos | Lokalny proces LM Studio, nie przeglądarka |
| Narzędzie przygotowania | Odczyt obrazu, detekcja landmarków, segmentacja, retargeting, filtracja, zapis klatek | Osobny program Python/CLI na komputerze |
| Składowanie | Źródła, pomiary, biblioteka klipów, modele, raporty | Lokalny system plików; niezależnie poprawki użytkownika w `localStorage` |

### 2. Frontend - technologie webowe

Frontend jest napisany bez Reacta, Vue, Angulara, Svelte, Tailwinda czy
Bootstrapa. Widoki to osobne dokumenty HTML z natywnymi modułami JavaScript.
Nie jest wymagany etap kompilacji frontendu ani serwer deweloperski Vite.

| Technologia / API | Funkcja | Pliki lub moduły |
|---|---|---|
| HTML5 | Struktura stron, formularze, nawigacja, kontrolki, `canvas`, dostępne etykiety | `moduly/szkielet/index.html`, `odtwarzacz/index.html`, `edytor/index.html`, `moduly/alfabet/index.html`, `moduly/przygotowanie/index.html` |
| CSS3 (Flexbox, Grid, zmienne CSS, Media Queries) | Wspólny responsywny interfejs, biała i fioletowa paleta, panele, stan aktywny, podpowiedzi oraz podkreślenia słów | `moduly/szkielet/wspolne/style.css`, `theme.css`, `moduly/alfabet/styl.css` |
| JavaScript ECMAScript / ES Modules (`.mjs`) | Logika interfejsu i animacji, wyszukiwanie słów i zwrotów, obsługa zdarzeń, sekwencje, kinematyka | `player.mjs`, `editor.mjs`, `core.mjs`, `aplikacja.mjs`, `literowanie.mjs` |
| DOM i Pointer Events | Edycja stawów przez przeciąganie, przyciski, paski czasu i aktualizacja napisów | `editor.mjs`, `player.mjs`, `aplikacja.mjs` |
| Fetch API, HTTP, JSON, AbortController | Pobieranie plików i katalogu, wysłanie tekstu do `/api/plan`, anulowanie nieaktualnej analizy | `core.mjs`, `player.mjs`, `fingerspelling.mjs` |
| Canvas 2D | Rysowanie punktów i kości w rzutach z przodu, z boku i pod kątem; nakładka na model oraz wizualizacja mimiki | `moduly/szkielet/wspolne/canvas.mjs` |
| `requestAnimationFrame`, `performance.now()` i czas klatek | Zegar odtwarzania i płynne odświeżanie lokalnej sceny | Odtwarzacz, edytor, alfabet |
| WebGL | Sprzętowe renderowanie 3D przez przeglądarkę; model dłoni i postać VRM | `silnik.mjs`, `avatar.mjs` |
| Web Storage API (`localStorage`) | Zapis/import własnych klipów w tym samym profilu przeglądarki; klucz `migaj-szkielet-library-v1` | `core.mjs` |
| File API, Blob i Object URL | Lokalny import i eksport JSON bez przesyłania plików animacji na serwer | `core.mjs`, odtwarzacz, edytor |
| Web Crypto (`crypto.randomUUID()`) | Identyfikatory nowych ręcznie tworzonych gestów | `core.mjs` |

Font deklarowany w CSS to **DM Sans** z fallbackiem `system-ui` i innymi
systemowymi krojami bezszeryfowymi. Projekt aktualnie nie dołącza plików fontu
ani nie pobiera go z Google Fonts, dlatego w zależności od instalacji
przeglądarka może używać kroju systemowego.

#### Biblioteki graficzne przeglądarki i zależności dołączone do kodu

| Biblioteka / standard | Wersja | Zastosowanie i lokalizacja |
|---|---|---|
| Three.js (MIT) | r180 | Silnik grafiki 3D: kamery ortograficzne zgodnie z konfiguracją sceny, światła, materiały, geometria siatki i obroty. Alfabet: `moduly/alfabet/vendor/three.module.min.js` i `three.core.min.js`; szkielet: osobny bundle `moduly/szkielet/wspolne/vendor/vrm.mjs` |
| Three.js OutlineEffect (dodatek Three.js, MIT) | r180 | Kontur proceduralnego modelu dłoni, `moduly/alfabet/vendor/OutlineEffect.js`, używany w `silnik.mjs` |
| Three.js GLTFLoader | r180 | Wczytanie binarnej sceny modelu postaci w formacie glTF/GLB/VRM, dołączony do `vrm.mjs` |
| `@pixiv/three-vrm` (MIT) | 3.5.5 | `VRMLoaderPlugin`, `VRMUtils`, kości humanoidalne i ekspresje modelu; `wspolne/avatar.mjs` korzysta z prekompilowanego `wspolne/vendor/vrm.mjs` |
| glTF 2.0 / VRM | format | Model 3D z siatką, materiałami, teksturami, hierarchią kości i ekspresjami; `moduly/szkielet/modele/HairSample_Male.vrm` |

Licencje kodu dostawców znajdują się w `moduly/alfabet/vendor/LICENSE`
oraz `moduly/szkielet/wspolne/vendor/LICENSE-three.txt` i
`LICENSE-vrm.txt`. Plik `wspolne/vendor/entry.mjs` opisuje wejście
do gotowego bundla. Zależności są przechowywane lokalnie; nie korzystamy
z CDN i nie są one zadeklarowane jako zależności npm projektu produkcyjnego.

#### Podział odpowiedzialności wewnątrz frontendu

| Moduł | Odpowiedzialność |
|---|---|
| `szkielet/odtwarzacz/player.mjs` | Katalog unikalnych nazw, wybór najlepszego wariantu, analiza wpisanego tekstu, podpowiedzi, sekwencja, wywołanie API LLM, napisy, tryb awaryjnego literowania |
| `szkielet/edytor/editor.mjs` | Równoległe rzuty przód/bok, edycja stawów, czasu, obrotów i mimiki, undo/redo, import/eksport |
| `szkielet/wspolne/core.mjs` | Wspólny format i walidacja klatek, pozycje stawów, stałe długości kości, interpolacja kierunków i kwaternionów, ograniczenia przestrzenne, biblioteka lokalna, wyszukiwanie najdłuższych zwrotów |
| `szkielet/wspolne/canvas.mjs` | Render 2D, projekcje szkieletu i nakładki |
| `szkielet/wspolne/avatar.mjs` | Retargeting szkieletu na model VRM w przeglądarce, rozłożenie skrętu przedramienia, sterowanie palcami i ekspresjami, kamera |
| `szkielet/wspolne/fingerspelling.mjs` | Adaptacja istniejących póz alfabetu do szkieletu całego ciała, zbliżenie dłoni i płynne przejścia |
| `alfabet/aplikacja.mjs` | UI literowania i wyboru znaków, oś animacji |
| `alfabet/silnik.mjs`, `model-dloni.mjs` | Scena 3D z proceduralną siatką dłoni, interpolacja ruchu i renderowanie |
| `alfabet/pozy.mjs`, `choreografia.mjs`, `literowanie.mjs` | 39 opracowanych znaków, ręczne przejścia, podział tekstu, dwuznaki, ruch i powtórzenia |
| `przygotowanie/index.html` | Strona informacyjna z instrukcją uruchomienia natywnego narzędzia (nie uruchamia MediaPipe w przeglądarce) |

### 3. Backend - serwer Node.js

| Technologia | Wersja / zastosowanie |
|---|---|
| Node.js | Wymagane >=22.15; lokalnie 24.12.0. Wbudowany serwer HTTP i środowisko JavaScript; `serwer.mjs` |
| npm | Lokalnie 11.6.2; uruchamianie i grupowanie skryptów w `package.json`, blokada wersji projektu w `package-lock.json` |
| `node:http` | Obsługa metod GET, HEAD i POST; routing bez frameworka Express |
| `node:fs`, `node:fs/promises`, `node:path`, `node:url` | Odczyt dozwolonych plików i rozwiązywanie ścieżek |
| `node:crypto` | SHA-256 indeksu źródłowego w `skrypty/active-library.mjs`, weryfikacja aktualności biblioteki po korekcie |
| Fetch (wbudowany w Node.js), `AbortSignal` | Lokalne zapytania do LM Studio |
| `node:child_process`, `node:util`, `node:os` | Uruchamianie CLI LM Studio i procesów Python przez `moduly/llm/runtime.mjs` i `skrypty/python.mjs` |

Serwer jest uruchamiany przez `npm start` i domyślnie nasłuchuje tylko na
`127.0.0.1:5180`. Nie ma Express, NestJS, zewnętrznego backendu w Pythonie,
systemu logowania, zdalnej bazy danych ani chmurowego systemu składowania.
`package-lock.json` nie zawiera zewnętrznych pakietów npm.

#### Interfejs HTTP

| Metoda i ścieżka | Co jest udostępniane |
|---|---|
| `GET /`, `/alfabet/`, `/odtwarzacz/`, `/edytor/`, `/przygotowanie/` | Dokumenty HTML, dozwolone skrypty, style i zasoby klienta |
| `GET /biblioteka/index.json` | Katalog i metadane klipów. Serwer wybiera aktualną bazę v3 lub pierwotną v2 |
| `GET /biblioteka/<id>.json` | Dane klatek pojedynczego klipu |
| `GET /wspolne/szkielet.json` | Definicja kości i mimiki wspólnego szkieletu |
| `GET /alfabet/dlon.json` i `GET /modele/HairSample_Male.vrm` | Dane dłoni i model postaci (model ładowany na żądanie) |
| `POST /api/plan` | Tekst użytkownika, katalog identyfikatorów/nazw i segmenty -> plan kolejności gestów z identyfikatorami lub wskazaniem literowania |
| `GET /health` | Kontrola działania serwera |

Routing jest oparty na jawnej liście publicznych plików i wzorcu ścieżek
biblioteki JSON. Handler planowania sprawdza format, pochodzenie żądania
i jego rozmiar oraz waliduje dane. Nagrania, surowe pomiary, środowisko Python
i wagi LLM nie mają publicznych tras. Edycja w przeglądarce **nie zapisuje**
pliku do katalogu serwera: pozostaje w `localStorage` lub w wyeksportowanym JSON.

### 4. Lokalna sztuczna inteligencja - planista językowy

| Komponent | Wersja / typ | Rola |
|---|---|---|
| Qwen3-4B | Qwen3 4B, ok. 4 mld parametrów | Mały model ogólnego przeznaczenia: propozycje polskich lematów, zamienników i kolejności glos PJM, weryfikacja niepewnych synonimów |
| GGUF, kwantyzacja Q4_K_M | `Qwen3-4B-Q4_K_M.gguf`, ok. 2,50 GB | Lokalny format i skompresowane wagi modelu; `moduly/llm/modele/` |
| LM Studio | Zainstalowane 0.4.24+1 | Ładowanie i uruchamianie modelu, CLI `lms`, lokalny endpoint HTTP |
| llama.cpp i Metal | Silnik w LM Studio / macOS | Lokalne wnioskowanie modelu z akceleracją sprzętową, zarządzane przez LM Studio |
| API kompatybilne z OpenAI, JSON Schema | `127.0.0.1:12346/v1/models`, `/v1/chat/completions` | Lokalny protokół komunikacji i ustrukturyzowany wynik; nie jest to usługa OpenAI ani zdalne API |
| Własny planista regułowy / walidator | `moduly/llm/plan.mjs` | Wstępne scalanie zwrotów (np. „boli głowa” -> BÓL GŁOWY), fleksja, pary aspektowe, wybór dostępnych klipów, ochrona nazw i negacji, fallback |
| Integracja serwerowa | `moduly/llm/runtime.mjs` | Uruchamianie i sprawdzanie modelu, budowanie zapytań, odbiór i kontrola wyniku |

Model jest używany do **analizy tekstu**, a nie do generowania modelu 3D,
śledzenia ruchu lub tworzenia klatek. Plan z identyfikatorami istniejących
gestów wraca do przeglądarki. Jeśli LLM jest niedostępny, pozostaje słownik
i regułowy mechanizm zamienników; nierozpoznane słowa mogą zostać przeliterowane.
Nie przesyłamy danych do chmury. Nie jest to zweryfikowany tłumacz pełnej
gramatyki PJM; ograniczenia opisano w [README LLM](moduly/llm/README.md).

### 5. Python - natywny importer i analiza ruchu

Program `moduly/przygotowanie/app.py` jest osobną aplikacją desktopową
uruchamianą poleceniem `npm run przygotowanie`; npm jedynie uruchamia
interpreter za pośrednictwem `skrypty/python.mjs`. Przeliczanie całego korpusu
i korekta obrotów są osobnymi poleceniami CLI. Nie wymagają przeglądarki.

| Technologia / biblioteka | Wersja lokalna | Zastosowanie |
|---|---|---|
| Python, `venv`, pip | Python 3.13.12, pip 25.3 | Środowisko obliczeń i GUI, izolacja zależności w `.venv` |
| Tkinter / ttk (Tcl/Tk) | Tk 8.6 | Natywne okno, formularze, tryby stopklatki/kamera/film, dialogi plików i podgląd 2D; `app.py`, `*_ui.py`, `skeleton_preview.py` |
| MediaPipe Tasks Vision | 0.10.32 | Detekcja 33 punktów ciała, 21 punktów na każdej z dwóch dłoni, landmarki twarzy oraz współczynniki blendshape i macierz transformacji głowy; `convert.py` |
| NumPy | 2.5.5 | Tablice liczbowe, wektory, macierze, iloczyny, estymacja jakości, filtracja, interpolacja i analiza aktywności; `convert.py`, `motion.py`, `segment_corpus.py`, `rotation_correction.py` |
| OpenCV (pakiet `opencv-contrib-python`, import `cv2`) | 5.1.0.95 | Odczyt klatek z kamery i plików wideo przez VideoCapture, dekodowanie, znaczniki czasu i konwersja obrazu BGR/RGB; `camera.py`, `video.py`, `corpus.py` |
| Pillow (PIL) | 13.0.0 | Odczyt stopklatek, EXIF, odbicie, zmiana rozmiaru obrazu, konwersja RGB i prezentacja obrazów w Tkinter; `convert.py`, `app.py`, `camera_ui.py`, `video_ui.py` |
| FFmpeg / ffprobe | 9.1 | Narzędzia zewnętrzne w PATH; wykrywanie ścieżek napisów w MKV, eksport napisów tekstowych oraz odczyt metadanych kontenera; `subtitles.py`, `segment_corpus.py` |

`requirements.txt` deklaruje dokładnie MediaPipe i Pillow. NumPy i OpenCV
są instalowane jako zależności MediaPipe, ale są również **bezpośrednio
używane** w naszym kodzie. Ich powyższe wersje są odczytane z bieżącego
środowiska i nie są osobno przypięte w `requirements.txt`.

**Biblioteka standardowa Pythona**: `math`, `statistics`, `copy`,
`bisect`, `itertools`, `functools`, `dataclasses`, `re`,
`unicodedata`, `uuid`, `json`, `csv`, `gzip`, `hashlib`,
`argparse`, `pathlib`, `os`, `sys`, `time`, `tempfile`,
`shutil`, `html`, `contextlib`, `collections`, `threading`,
`queue`, `concurrent.futures` i `subprocess`. Odpowiada m.in. za
operacje matematyczne i na plikach, raporty, kompresję pomiarów, równoległe
obliczenia, obsługę procesów FFmpeg i komunikację z wątkami GUI.

#### Własne moduły i algorytmy przetwarzania

| Plik | Zadanie |
|---|---|
| `app.py`, `camera_ui.py`, `video_ui.py`, `subtitles_ui.py` | Interfejs Tkinter, kolejność stopklatek, odliczanie, zakres filmu, podział napisów, zapis JSON |
| `camera.py`, `video.py` | Źródła obrazu, czas próbek, kontrola urządzenia i dekodowanie filmu |
| `convert.py` | Detektory MediaPipe, przypisanie dłoni do strony ciała, kierunki kości i kwaterniony, konwersja i składanie klatek |
| `motion.py`, `geometry.py` | Normalizacja do wspólnego szkieletu, interpolacja i wygładzanie, odwrotna kinematyka ramienia, przestrzenne ograniczenia dłoni i palców |
| `subtitles.py`, `segment_corpus.py` | Import SRT/osadzonych napisów tekstowych, nazwy gestów, segmentacja czasowa i wykrywanie powtórzeń na podstawie aktywności |
| `corpus.py` | Wsadowa detekcja ruchu całego korpusu i kompresowane pomiary JSON.gz; równoległe procesy Python |
| `build_library.py` | Budowanie klipów, jakości pomiaru, powiązań źródłowych i indeksu |
| `rotation_correction.py`, `rotation_corpus.py` | Minimalna korekta zgięcia względem przedramienia, transport orientacji, usuwanie skoków, adaptacja czasu i biblioteka v3 |
| `skeleton_preview.py` | Natywny podgląd szkieletu w Tk Canvas, oparty na tej samej definicji i geometrii co frontend |

#### Modele MediaPipe (nie są modelami językowymi)

Wszystkie trzy zasoby są dołączone do `moduly/przygotowanie/model/`
i ładowane lokalnie przez MediaPipe Tasks. `manifest.json` zawiera ich
oficjalne adresy źródłowe i sumy SHA-256.

| Zasób | Model i zastosowanie |
|---|---|
| `pose_landmarker.task` | Pose Landmarker Lite float16 v1 - pozycja i orientacja sylwetki |
| `hand_landmarker.task` | Hand Landmarker float16 v1 - orientacja nadgarstka i stawy palców |
| `face_landmarker.task` | Face Landmarker float16 v1 - mimika, rotacja głowy |

### 6. Assety, formaty danych, źródła i licencje

| Asset / format | Lokalizacja / pochodzenie | Użycie |
|---|---|---|
| Model postaci VRoid `HairSample_Male.vrm` | `moduly/szkielet/modele/`; pixiv Inc., VRoid Studio beta, CC0 1.0 wg metadanych i [PROVENANCE.md](moduly/szkielet/modele/PROVENANCE.md) | Opcjonalny model humanoidalny w odtwarzaczu i edytorze; baza punktów szkieletu użytych przez alfabet |
| `dlon.json` | `moduly/alfabet/`, zachowane położenia stawów i końcówek palców z dotychczasowego modelu | Szkielet dłoni i jego proporcje dla alfabetu oraz generowanego literowania |
| Geometria proceduralna dłoni | `model-dloni.mjs`, adaptacja dostarczonego prototypu Gemini; własne powierzchnie, materiały i paznokcie Three.js | Render 3D alfabetu; nie jest osobnym zewnętrznym plikiem modelu 3D |
| Pozy i choreografie alfabetu | `pozy.mjs`, `choreografia.mjs`, `literowanie.mjs` | Ręcznie opracowane pozy 39 znaków, przejścia i odstępy |
| Plansza SVG i 39 osobnych grafik SVG | `moduly/alfabet/referencje/Migaj_Lab_PJM_alfabet_wyrazny_kontur.svg`, `Znaki SVG/` | Materiały referencyjne dla kształtów dłoni (plansza „Alfabet polskiego języka migowego”, Towarzystwo GEST, według `O plikach.txt`); nie są renderowane jako właściwe animacje 3D ani serwowane w witrynie |
| `szkielet.json` | `moduly/szkielet/wspolne/` | Własny rig `migaj-full-body-v1`: 61 stawów, długości, pozycja neutralna i parametry mimiki; wspólny kontrakt Python/JavaScript |
| `migaj-keyframes` v1 (JSON) | Pliki w `dane/biblioteka/`, skorygowana wersja `korekta-obrotow-v3/`, eksport użytkownika | 1562 warianty, 767 nazw; czas, orientacje, mimika, jakość, źródło. Po przeliczeniu v3: 76 026 klatek, w tym 54 syntetyczne |
| Indeks JSON | `dane/biblioteka/index.json` i indeks v3 | Słownik, warianty, parametry jakości, powiązania z nagraniami, wybór animacji |
| Nagrania MKV i napisy SRT | `dane/zrodla/Migaj/` - 47 filmów, 40 plików SRT (pozostałe nazwy wyprowadzono z metadanych filmów) | Lokalny materiał do analizy PJM, na podstawie przekazanej przez użytkownika zgody właścicieli wyłącznie na przetwarzanie niekomercyjne; brak potwierdzenia prawa dystrybucji |
| Pomiary JSON.gz | `dane/pomiary/`, 47 skompresowanych zestawów | Dane ruchu MediaPipe do odtwarzalnego ponownego retargetingu bez powtarzania detekcji |
| Raporty JSON, CSV, Markdown i logi | `dane/raporty-lekcji/`, `raport-obrotow.json`, `raport-obrotow.csv`, `kontrola-biblioteki.json`, `migracja.json` | Kontrola jakości, statusy weryfikacji i integralność danych |
| Modele MediaPipe `.task` | `moduly/przygotowanie/model/` (manifest źródeł) | Modele detekcji ciała, dłoni i twarzy; ewentualna dystrybucja wag wymaga sprawdzenia warunków dystrybucji konkretnych modeli |
| Model Qwen3 4B `.gguf` | `moduly/llm/modele/Qwen3-4B-Q4_K_M.gguf`, Apache 2.0 wg lokalnego pliku `Qwen-LICENSE.txt` | Wnioskowanie lokalne; plik nie jest serwowany ani wersjonowany przez Git |
| Elementy interfejsu | HTML/CSS, logo tekstowe „migaj.”, favicon SVG w adresie `data:` | Własny interfejs, nie wymaga zewnętrznych paczek ikon |

Zasoby referencyjne SVG i nagrania nie są automatycznie licencjonowane jako
kod projektu. Informacja o pochodzeniu nie oznacza prawa do publicznego
udostępnienia. Szczegółowe licencje bibliotek 3D i LLM znajdują się obok
zasobów; dla nagrań należy zachować ograniczenia zgody użytkownika.

### 7. Przechowywanie i przepływ danych

- **Lokalny dysk**: filmy MKV/SRT -> pomiar MediaPipe (`JSON.gz`) ->
  segmenty -> klatki w podstawowej bibliotece -> techniczna korekta v3 ->
  indeks i poszczególne JSON. Podstawowe pliki, nagrania i pomiary pozostają
  nienaruszone. Za wybór aktualnej skorygowanej wersji odpowiada
  `skrypty/active-library.mjs`.
- **Serwer**: udostępnia indeks i klipy przez HTTP; nie przesyła obrazów
  ani pomiarów do LLM. API planowania dostaje tekst, nazwy/identyfikatory
  dostępnych animacji i rozpoznane fragmenty. Do lokalnego modelu trafia
  tekst i pomocniczy kontekst słownikowy.
- **Klient**: pobiera klatki tylko potrzebnych gestów, sam interpoluje,
  pozycjonuje szkielet i renderuje postać. Modyfikacje edytora pozostają na
  urządzeniu w `localStorage`; można je przenieść przez eksport/import JSON.
- **Brak klasycznej bazy danych**: nie ma SQL, SQLite, MongoDB, ORM ani
  bazy wektorowej. Słownik to indeks JSON, dane klipów są osobnymi plikami.
- `.gitignore` wyłącza środowisko Python, nagrania, surowe pomiary,
  modele GGUF oraz pliki robocze. Gotowe klipy JSON i indeksy v2/v3 są
  jawnie dozwolone jako dane uruchomieniowe. Przed publicznym lub prywatnym
  udostępnieniem tych plików należy potwierdzić zakres zgody na dystrybucję
  animacji pochodnych.

### 8. Narzędzia testowe i deweloperskie

| Narzędzie | Gdzie i do czego |
|---|---|
| Git (lokalnie 2.54.0, Apple Git-157) | Kontrola wersji kodu; reguły prywatnych danych w `.gitignore` |
| Node.js `node:test`, `node:assert/strict` | Testy jednostkowe JavaScript: alfabet, frazy, LLM, literowanie i serwer; `testy/*.test.mjs` |
| Python `unittest` | Testy przetwarzania ruchu i napisów; `testy/test_*.py` |
| Playwright 1.58.0 (Python) i Google Chrome (lokalnie 159.0.8154.58) | Test end-to-end stron, motywu, edytora, alfabetu, modeli 3D i planera LLM; zwykle Chrome headless z ANGLE/SwiftShader do sprawdzenia WebGL |
| Własne testy geometrii | `testy/check_library.mjs`: wszystkie klipy i próbki 60 Hz, długości kości, granice gestów, pozycję i obroty dłoni |
| SHA-256 | `testy/migracja.py` i indeks aktywnej biblioteki: integralność chronionych danych i kontrola aktualności pochodnej wersji |
| Zsh, skrypty macOS `.command`, `curl`, `open` | `Web.command` i `Stopklatki.command` uruchamiają odpowiednie skrypty npm; pierwszy otwiera lokalną stronę |

#### Zależności pośrednie środowiska Python

Dla odtwarzalności wykazu poniżej znajdują się dodatkowe pakiety odczytane
z lokalnego `.venv`. Pojawiają się jako zależności MediaPipe, NumPy/OpenCV,
matplotlib, dźwięku lub Playwrighta; aplikacja nie importuje ich bezpośrednio
i nie należy mylić ich z własnymi funkcjami aplikacji.

| Pakiet | Wersja | Rola w środowisku |
|---|---|---|
| absl-py | 2.5.1 | Zależność MediaPipe |
| flatbuffers | 25.12.19 | Zależność MediaPipe, format struktur binarnych |
| sounddevice | 0.5.6 | Zależność MediaPipe; aplikacja nie analizuje dźwięku |
| cffi / pycparser | 2.1.1 / 3.12 | Zależności sounddevice / CFFI |
| matplotlib | 3.11.2 | Zależność MediaPipe; nie jest silnikiem wizualizacji w aplikacji |
| contourpy / cycler | 1.4.0 / 0.12.1 | Zależności matplotlib |
| fonttools / kiwisolver | 4.69.1 / 1.5.1 | Zależności matplotlib |
| packaging / pyparsing | 26.4 / 3.3.3 | Zależności matplotlib |
| python-dateutil / tzdata | 4.0.0 / 2026.6 | Obsługa dat i stref czasowych w środowisku zależności |
| pyee / greenlet | 13.0.1 / 3.5.6 | Zależności Playwright |
| typing_extensions | 4.16.0 | Rozszerzenia typowania używane przez pakiety zależne |

## Uruchomienie na nowym komputerze po pobraniu repozytorium

### Aplikacja webowa (z gotowymi animacjami)

Wymagane są Node.js >=22.15 i aktualna przeglądarka obsługująca WebGL.
W katalogu pobranego projektu uruchom:

```sh
npm ci
npm start
```

Otwórz [http://127.0.0.1:5180/](http://127.0.0.1:5180/).
Po uwzględnieniu plików dozwolonych przez `.gitignore` repozytorium zawiera
gotową bibliotekę 1562 wariantów / 767 nazw, aktualną korektę ruchu v3,
model VRM, alfabet 3D, modele MediaPipe i lokalne biblioteki JavaScript.
Nie trzeba mieć filmów źródłowych, osobnego serwera frontendu ani Pythona,
żeby odtwarzać przykłady, edytować klatki i literować w przeglądarce.

Biblioteka pierwotna v2 i aktywna korekta v3 zajmują razem ok. 571 MiB
na dysku (Git może je skompresować). Pierwsza jest potrzebna do ponownego
przeliczenia korekty; odtwarzacz i edytor używają v3, gdy indeks jest zgodny.
Pliki źródłowe MKV/SRT, surowe pomiary, lokalne raporty diagnostyczne,
środowisko `.venv` i wagi GGUF nie są częścią gotowej kopii uruchomieniowej.

**Ważne:** odblokowanie gotowych klipów JSON w `.gitignore` nie oznacza
uzyskania zgody na ich publiczną dystrybucję. Przed udostępnieniem
repozytorium zawierającego animacje oparte na nagraniach potwierdź z
właścicielami materiału, że zgoda obejmuje również przekazywanie animacji
pochodnych innym osobom. Oryginalne nagrania pozostają wykluczone.

### Narzędzie Python do przygotowania i korekty animacji

Zainstaluj Python 3.13 z Tkinter/Tk oraz opcjonalnie FFmpeg (wraz z ffprobe
w PATH, do napisów osadzonych i metadanych filmów). Na macOS / Linux:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r moduly/przygotowanie/requirements.txt
npm run przygotowanie
```

Na Windows użyj `py -3.13 -m venv .venv` i
`.venv\Scripts\python.exe -m pip install -r moduly/przygotowanie/requirements.txt`,
a następnie również `npm run przygotowanie`. Dostępność dekodowania filmów
i kamery zależy od systemu i zainstalowanych kodeków. Modele MediaPipe
są już w projekcie. Możesz przygotować własne gesty i importować pliki
JSON do odtwarzacza bez posiadania oryginalnego korpusu.

### Opcjonalne uruchomienie pełnego planisty LLM

1. Zainstaluj LM Studio oraz jego CLI `lms` i upewnij się, że działa lokalnie.
2. Pobierz plik `Qwen3-4B-Q4_K_M.gguf` ze
   [zbioru oficjalnych wag Qwen3-4B-GGUF](https://huggingface.co/Qwen/Qwen3-4B-GGUF)
   do `moduly/llm/modele/Qwen3-4B-Q4_K_M.gguf` (ok. 2,50 GB; suma SHA-256
   i licencja w [README LLM](moduly/llm/README.md)).
3. Uruchom `npm run llm:start`. W razie niestandardowej lokalizacji CLI
   ustaw `MIGAJ_LMS` zgodnie z instrukcją modułu.

Bez LM Studio i wag GGUF aplikacja nadal działa: dostępne gesty i regułowe
zamienniki odtwarzają się normalnie, a nieznane słowa są literowane.
Semantyczny planista Qwen3 wymaga powyższego dodatkowego kroku.

Testy webowe wymagają Chrome i `playwright==1.58.0` w środowisku Python.
`npm run test:migracja` jest kontrolą historycznej migracji przeznaczoną
wyłącznie dla komputera z oryginalnymi danymi i katalogiem `Archiwum`.
Nie jest wymagany do uruchomienia sklonowanego projektu.

## Szybki start - gotowa biblioteka nagrań

- `Web.command` lub `npm start` uruchamia jeden lokalny serwer Node.js. [Start](http://127.0.0.1:5180/) · [Odtwarzacz](http://127.0.0.1:5180/odtwarzacz/) · [Alfabet](http://127.0.0.1:5180/alfabet/) · [Edytor](http://127.0.0.1:5180/edytor/).
- Wyszukaj słowo lub zwrot. Odtwarzacz proponuje najlepszy dostępny wariant.
  Naciśnij **Graj**, aby odtworzyć nagraną animację, albo **Edytuj**, by otworzyć
  ją bezpośrednio w korektorze.
- Wpisz np. `Dzień dobry, cześć` i naciśnij **Odtwórz tekst**.
- `Stopklatki.command` uruchamia narzędzie Python do przygotowania nowych
  animacji z obrazów, kamery oraz filmu / napisów.

Wbudowana biblioteka zawiera 1562 warianty o 767 różnych nazwach, przygotowane
z 47 lokalnych lekcji `dane/zrodla/Migaj/`. Wszystkie działają bez dostępu do Internetu.
Nagrania źródłowe nie są serwowane w aplikacji webowej. Raport z przetwarzania
oraz testów znajduje się w [dane/RAPORT.md](dane/RAPORT.md). Zapis pracy ma
charakter niekomercyjny — właściciele nagrań udzielili użytkownikowi zgody
na przetwarzanie; odrębne prawo do dystrybucji nie jest potwierdzone.

## Przygotowanie gestu ze stopklatek

Uruchom `Stopklatki.command` z Findera albo `npm run przygotowanie` z tego katalogu. Równoważne polecenie:
`.venv/bin/python moduly/przygotowanie/app.py`. Środowisko na tym komputerze jest
gotowe. Na innym Macu można je odtworzyć poleceniami:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r moduly/przygotowanie/requirements.txt
```

1. Wpisz nazwę jednego słowa lub zwrotu i dodaj obrazy przedstawiające **kolejne pozy tego samego gestu**.
2. Sprawdź podgląd i kolejność. Zmień ją przyciskami „W górę” i „W dół”.
   Ustaw czasy ręcznie albo zastosuj równy odstęp. Pierwsza klatka ma czas 0 s.
3. Wybierz „Przygotuj i zapisz JSON…”. Każde następne słowo przygotuj w osobnym pliku.
   Podsumowanie pokazuje, ile klatek ma niepełny pomiar.

Obsługiwane są popularne obrazy, m.in. JPEG, PNG, WebP, BMP i TIFF.
Program poprawia obrót EXIF. Włącz „Odwróć lustrzane wejście”, jeśli obraz
został zapisany w odbiciu lustrzanym. MediaPipe analizuje każdy obraz
niezależnie. Najlepszy materiał pokazuje jedną osobę, całe ciało i widoczne
palce. Plik wynikowy zawiera nazwę obrazu, czas i status detekcji, a sam obraz
pozostaje na dysku.

## Nagrywanie z kamery

W tym samym programie wybierz zakładkę **Kamera**. Włącz kamerę,
ustaw kadr obejmujący sylwetkę i wpisz nazwę jednego gestu. Wybierz
**Nagraj gest**. Na obrazie pojawi się odliczanie **3–2–1**. Wykonaj ruch
po rozpoczęciu nagrania. Po geście opuść ręce,
wybierz **Zatrzymaj**, a następnie **Zapisz JSON…**. Jeśli masz kilka kamer,
zmień numer przed włączeniem podglądu. Przy pierwszym użyciu macOS może
poprosić o dostęp do kamery.

Program mierzy ruch w trakcie nagrania i używa rzeczywistych odstępów czasu
między próbkami. Próbkuje do 15 klatek na sekundę. Jedno nagranie trwa do
60 sekund. Wskaźniki pokazują bieżącą jakość pomiaru ciała, dłoni i twarzy.
Zapis obejmuje klatki szkieletu. Obraz służy wyłącznie do lokalnego podglądu
i pomiaru. Obok obrazu widać szkielet z aktualnego pomiaru. Po zakończeniu
wybierz **Odtwórz szkielet**, aby obejrzeć wynikową animację. Opuszczenie
zakładki Kamera wyłącza urządzenie i kończy rozpoczęte
nagranie. Gotowy wynik można zapisać po powrocie do zakładki Kamera.

## Przygotowanie gestu z fragmentu filmu

1. W zakładce **Fragment filmu** wybierz **Otwórz film…**.
2. Przeciągnij znaczniki początku i końca, wpisz czasy w sekundach albo
   ustaw znacznik w miejscu kursora przyciskiem **Ustaw tutaj**.
3. Wybierz **Odtwórz fragment**. Podgląd obrazu zacznie się na zaznaczonym
   początku i zatrzyma na końcu. Ten podgląd jest bez dźwięku.
4. Wpisz nazwę i wybierz **Przygotuj szkielet**. Program przeliczy wybrany
   zakres do 60 s. **Odtwórz szkielet** pokazuje wynik obok zsynchronizowanego
   filmu. **Zapisz JSON…** udostępnia animację edytorowi i odtwarzaczowi.

Program zapisuje czasy fragmentu i klatek źródłowych w JSON. Rozpoznawanie
odbywa się lokalnie i obejmuje tylko próbki z zaznaczenia. Przejścia do pozy
spoczynkowej są częścią wynikowej animacji szkieletu.

## Osobne gesty z napisów

W zakładce **Fragment filmu** otwórz film i wybierz **Gesty z napisów…**.
Dla MKV program wyszuka osadzone ścieżki tekstowe. Przy kilku ścieżkach
można wybrać właściwą z listy. Przycisk **Otwórz SRT…** wczytuje osobny
plik napisów do aktualnego filmu. Napisy osadzone odczytują `ffprobe` i
`ffmpeg` z pakietu FFmpeg. Zewnętrzny SRT można wczytać także bez FFmpeg.
Napisy obrazkowe, np. PGS, wymagają osobnego pliku tekstowego.

Każdy wiersz ma własne czasy i nazwę. **Pokaż w filmie** ustawia zaznaczenie
do odtworzenia. Z listy można zmienić nazwę i granice, pominąć wiersz albo
ustawić kursor w podglądzie filmu i wrócić do listy, aby podzielić wiersz
w tym miejscu. Wielowyrazowy podpis, np. „Dzień dobry”, jest domyślnie
jednym fragmentem. Jeśli obejmuje kilka niezależnych gestów, wskaż ich
granice ręcznie. Program zachowuje powtórzenia z osobnych wpisów.

**Eksportuj gesty do JSON…** tworzy podfolder z osobnym plikiem dla każdego
uwzględnionego fragmentu w kolejności czasowej. W nazwie pliku jest także
numer powtórzenia. JSON zawiera nazwę filmu, zakres i informację o ścieżce
napisów lub nazwie pliku SRT. Jeśli któryś fragment nie da się przygotować,
pozostałe są przetwarzane dalej, a szczegóły trafiają do `bledy.txt`.

## Wspólny start i koniec gestów

Program we wszystkich trzech trybach dopisuje na początku i końcu gestu tę samą pozę całego
ciała z rękami opuszczonymi. Domyślne przejście między tą pozą a nagranym
ruchem trwa 0,30 s. W edytorze klatki „Spoczynek” mają zablokowaną pozę.
Odtwarzacz przechodzi do następnego gestu w chwili, gdy poprzedni dociera
do wspólnego spoczynku. Starsze animacje w formacie Szkielet otrzymują
takie klatki przy wczytaniu. W nagraniach lub stopklatkach warto także
pokazać naturalne uniesienie i opuszczenie rąk.

Wariant bez okna, z równym odstępem:

```sh
.venv/bin/python moduly/przygotowanie/convert.py --word "Słowo" --step 0.20 \
  --output slowo.json klatka01.png klatka02.png klatka03.png
```

Wymagany jest co najmniej jeden czytelny pomiar barków. Głębia pochodzi
z estymacji jednokamerowej. Między zdjęciami odtwarzacz interpoluje ruch.
Brakujące krótkie odcinki są interpolowane, a długie niepewne odcinki stopniowo
prowadzą do pozy neutralnej. Filtr czasowy kierunków i kwaternionów ogranicza
drgania. Odwrotna kinematyka ramienia zachowuje długości kości i orientację
nadgarstków, zapobiega przechodzeniu dłoni za płaszczyznę tułowia i przez jego
przednią powierzchnię oraz ogranicza nienaturalne wygięcia palców. Przy
zbliżeniach do twarzy orientacyjne położenie dłoni jest korygowane na podstawie
obrazu. W zapisie pozostaje lista `unmeasuredBones` oraz miary jakości.
Braki, orientację dłoni i rzeczywisty kontakt z twarzą należy skontrolować
na materiale źródłowym. To estymacja z jednej kamery, nie zmierzona geometria 3D.

## Edytor i odtwarzacz

Uruchom `Web.command` albo `npm start` z katalogu Repo. Obie
aplikacje działają pod **http://127.0.0.1:5180/**. Na potrzeby wspólnej
biblioteki otwieraj je pod tym samym adresem i w tej samej przeglądarce.

- **Edytor** `/edytor/`. Otwórz JSON lub rozpocznij od neutralnego szkieletu.
  Wybierz klatkę i przeciągnij staw w zsynchronizowanym widoku z przodu albo
  z boku. Dla palców użyj powiększenia dłoni, a do precyzyjnej korekty wpisz
  współrzędne stawu. Nadgarstek prowadzi całe ramię z zachowaniem długości
  obu segmentów. Osobne sterowanie obraca dłonie lub głowę i pozwala ustawić
  mimikę. Możesz przewijać czas, wstawiać, powielać i usuwać klatki oraz cofać
  edycje. „Eksportuj JSON” tworzy przenośny plik. „Zapisz w bibliotece” udostępnia
  aktualną wersję odtwarzaczowi w tej przeglądarce.
- **Odtwarzacz** `/odtwarzacz/`. Odtwórz pojedynczy gest lub wpisz sekwencję.
  Dopasowywanie pomija wielkość liter i znaki przestankowe. Szuka pełnego
  pokrycia tekstu i uwzględnia zwroty, np. „dzień dobry”. Brakujące słowa są
  wskazane przed rozpoczęciem odtwarzania. Planista LLM i słownik mogą
  proponować zamienniki, podstawowe formy i szyk glos, a brakujące słowa
  są literowane. Nie jest to pełny tłumacz gramatyki PJM.

Biblioteka startuje z katalogiem nagrań. Przy wyborze gestu przez tekst
odtwarzacz preferuje wariant o najwyższej jakości pomiaru. **Edytuj** otwiera
konkretny wariant z jego źródłem. **Zapisz w bibliotece** zapisuje poprawioną
wersję w przeglądarce; jeśli ma ten sam identyfikator, będzie użyta zamiast
wbudowanego wariantu. Eksportuj JSON, aby zachować poprawki poza przeglądarką.
„Dobry pomiar techniczny” i „Do korekty pomiaru” nie są ocenami poprawności PJM.
Dla siedmiu lekcji nazwy pochodzą z opisów MKV, a granice są oszacowane z ruchu.
Wszystkie klipy zachowują status oceny PJM: robocza.

## Lokalny model językowy i literowanie automatyczne

Odtwarzacz wykorzystuje lokalny Qwen3 4B do propozycji znaczeniowych i szyku glos
przy odtwarzaniu polskich zdań. Dokładne dopasowania są zachowywane, model nie
może używać nieistniejących animacji. Przy braku trafienia odtwarzany jest
alfabet na postaci VRM z automatycznym kadrem dłoni. Napisy opisują pokazywany
znak, oryginalny wyraz przy zamianie oraz literę podczas literowania. Model
oraz dane pozostają lokalne. Instrukcja i ograniczenia: [moduł LLM](moduly/llm/README.md).

## Podgląd postaci 3D

W Odtwarzaczu i Edytorze pole **Postać** pozwala przełączyć: `Szkielet`,
`Postać + szkielet` lub `Postać 3D`. Wszystkie tryby korzystają z tych samych
poprawionych klatek ruchu. Model jest lokalnym przykładem VRoid
`moduly/szkielet/modele/HairSample_Male.vrm` (CC0, zachowano plik pochodzenia
PROVENANCE.md); jest ładowany dopiero po wybraniu postaci. Oparty na Three.js
r180 i three-vrm 3.5.5 podgląd przenosi ruch ciała, orientację nadgarstków,
palce i dostępne ekspresje na skórę modelu. W obu projekcjach model i punkty
szkieletu używają tej samej kamery ortograficznej. Model nie zmienia źródłowego
JSON. Uproszczone proporcje i dostępne blendshape'y wciąż wymagają kontroli
wizualnej; bez WebGL pozostaje normalny podgląd szkieletu.

Test przeglądarkowy realnego modelu: `npm run test:avatar` (lokalny serwer,
Chrome i Playwright). Wspólna szata graficzna jest w `wspolne/theme.css`.

## Wspólny format

`migaj-keyframes` v1 wykorzystuje definicję
`moduly/szkielet/wspolne/szkielet.json` (`migaj-full-body-v1`). Czas w sekundach,
jednostki w metrach, X w prawo na widoku z przodu, Y w górę, Z w stronę
kamery. Lewa i prawa strona są stronami osoby migającej. Każda klatka zawiera
położenie miednicy, jednostkowe kierunki kości ciała, lokalne kierunki
segmentów palców, kwaterniony dłoni i głowy oraz współczynniki mimiki.
Pliki z poprzedniego prototypu mają inny schemat i wymagają przygotowania
stopklatek do nowego formatu.

Modele w `moduly/przygotowanie/model` pochodzą z oficjalnych adresów zapisanych w
tamtejszym manifeście. Dokumentacja [badań pozy](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker?tab=Python),
[śledzenia dłoni](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python)
i [mimiki](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker?tab=Python).

`testy/smoke.py` sprawdza import JSON, korektę, historię, oś czasu, eksport,
stałe długości kości, bibliotekę i sekwencję. Wymaga Playwrighta i Chrome
oraz uruchomionego serwera. Wejściem jest plik utworzony przez program Python.


## Ponowne przeliczenie i testy

Z katalogu `Repo` (opcjonalnie po dodaniu nowych nagrań):

```sh
.venv/bin/python moduly/przygotowanie/corpus.py --workers 4
.venv/bin/python moduly/przygotowanie/build_library.py
npm run korekta:obrotow
.venv/bin/python -m unittest discover -s testy -p 'test_*.py'
node testy/check_library.mjs
# Po uruchomieniu serwera Web.command (w drugim Terminalu):
.venv/bin/python testy/smoke.py dane/biblioteka/l01-001-02-czesc.json
.venv/bin/python testy/catalog_smoke.py
# Okno programu, odtwarzanie wycinka i podgląd ruchu bez fizycznej kamery:
.venv/bin/python testy/native_smoke.py
```

`dane/pomiary` zawiera skompresowane pomiary z MediaPipe (ciało, dłonie, twarz),
`dane/biblioteka` — osobne klipy JSON i indeks słownikowy, a
`dane/raporty-lekcji` — powiązania ze źródłem i diagnostykę każdej lekcji.
Pomiar wznawia się z istniejących wyników. Model korekcji można przeliczać
bez ponownego rozpoznawania filmów. Odtwarzacz i edytor automatycznie korzystają z wersji technicznej w
`dane/biblioteka/korekta-obrotow-v3/`, jeśli istnieje pełny indeks dla aktualnej
biblioteki źródłowej. Test całej biblioteki sprawdza również pozycje i obroty
interpolowane w 60 Hz i zapisuje `dane/kontrola-biblioteki.json`.
Wyniki i ograniczenia: [korekta obrotów](dokumentacja/KOREKTA-OBROTOW.md).
