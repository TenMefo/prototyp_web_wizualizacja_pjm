# Literowanie PJM

Tryb **Słowa** odtwarza słowo lub frazę na modelu dłoni 3D. Wpisz do 60
znaków i wybierz **Odtwórz** lub naciśnij Enter. Aplikacja obsługuje polskie litery, Q, V, X
i dwuznaki CH, CZ, RZ, SZ zgodnie z planszą referencyjną. Zaznacza bieżący
znak, oddziela powtórzenia krótkim odskokiem i robi pauzy między słowami. Podgląd z przodu utrzymuje pionową oś dłoni, a widok pod kątem i z boku zachowuje orientację właściwej pozy. Kliknięcie znaku
na osi pozwala obejrzeć go osobno. 

## Uruchomienie

Z katalogu Repo uruchom `npm start`.

Otwórz [http://127.0.0.1:5180/alfabet/](http://127.0.0.1:5180/alfabet/).
Przeglądarka potrzebuje WebGL. Zależności są dołączone. Moduł korzysta ze wspólnego serwera Repo. Pliki źródłowe starszej wersji zachowano w Archiwum.

## Model i animacja

- `model-dloni.mjs` adaptuje zaokrągloną geometrię z dostarczonego
  prototypu Gemini. Każdy palec ma ciągłą powierzchnię wokół trzech
  sztywnych odcinków. Nadgarstek i śródręcze mają wspólny obrys, a
  paznokcie leżą po stronie grzbietowej. Kontur i ciepłe materiały
  dopasowano do stylu Migaj Lab.
- `dlon.json` zachowuje wyłącznie położenia stawów i końcówek z
  dotychczasowego szkieletu, żeby zachować długości i kierunki ruchu
  w istniejących animacjach.
- `pozy.mjs` opisuje pozycje 39 znaków. `literowanie.mjs` składa
  słowa z póz, ruchów własnych znaków i przejść. `choreografia.mjs`
  zawiera ręczne klatki pośrednie dla A ↔ B, A ↔ M i A ↔ F.
- `silnik.mjs` interpoluje stawy, obraca dłoń i rysuje scenę WebGL.
  Dla znaków Q i X wykorzystuje drugą, lustrzaną dłoń.

Pozy i przebiegi to ustawienia prototypowe według planszy referencyjnej.
Przy skrajnych zgięciach kontakt między palcami może wymagać kalibracji.

## Pochodzenie

Punkty szkieletu pochodzą z modelu `HairSample_Male.vrm` autorstwa pixiv
Inc. (VRoid Studio beta, CC0 1.0).
Moduł wykorzystuje geometrię własną geometrię, dostosowaną do
dotychczasowych osi. Licencja użytej biblioteki Three.js r180 znajduje
się w `vendor/LICENSE`.
