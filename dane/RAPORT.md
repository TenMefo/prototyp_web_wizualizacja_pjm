# Migaj / Szkielet — raport przygotowania biblioteki

**Data:** 12 grudnia 2026 · **Algorytm:** `fixed-rig-front-contact-v2`

## Materiał

| Etap | Wynik |
| --- | ---: |
| Lokalne MKV z `dane/zrodla/Migaj` | 47/47 |
| Lekcje z SRT | 40 |
| Lekcje z listą nazw w opisie MKV | 7 |
| Próbki MediaPipe (15 Hz) | 113 063 |
| Osobne animacje JSON | 1562 |
| Różne nazwy (bez rozróżnienia wielkości liter) | 767 |
| Warianty z SRT | 1380 |
| Warianty z opisu MKV, granice oszacowane | 182 |
| Warianty z dobrym pomiarem technicznym | 1321 |
| Warianty do korekty/weryfikacji technicznej | 241 |
| Nieprzetworzone fragmenty | 0 |

Przy osobnych powtórzeniach zachowano oba wykonania, o ile podobieństwo i
aktywność ruchu pozwalały na bezpieczne rozdzielenie. Zwroty będące jednym
znakiem nie są dzielone ze względu na liczbę słów w podpisie. W siedmiu lekcjach
bez SRT liczba wykrytych wykonanych sekwencji odpowiadała dwukrotnemu
powtórzeniu każdej nazwy z opisu; dopasowanie pozostaje oszacowaniem.

241 wariantów o niższym zaufaniu ma osobną listę [do-weryfikacji.csv](do-weryfikacji.csv)
ze źródłowymi czasami oraz bezpośrednim odsyłaczem do edytora. Należy zacząć
od 108 nazw bez alternatywnego wykonania o dobrym pomiarze. Spośród 241 klipów
182 wymagają weryfikacji granic z opisu, a 59 dodatkowej kontroli pomiaru
fragmentów z SRT. Odtwarzacz przy
wpisywaniu tekstu automatycznie wybiera wariant o najwyższym wyniku jakości.

## Korekta wykonana automatycznie

- Szkielet całego ciała o stałych długościach kości; nogi i miednica pozostają
  stabilne dla ujęć od pasa w górę. Głowa i tułów nie kopiują drgań pomiarowych.
- Stabilizowane kierunki, orientacja nadgarstków, pozycje stawów palców, ruch
  głowy, współczynniki wyrazu twarzy; krótkie braki interpolowane, dłuższe
  oznaczane. Surowe pomiary (w tym 52 składowe mimiki) zachowano osobno.
- Ograniczenia stawów palców, odwrotna kinematyka ramion, ograniczenie przejścia
  dłoni i palców za płaszczyznę oraz przez przednią powierzchnię tułowia.
- Orientacyjna korekta położenia dłoni przy zbliżeniach do twarzy.
- Wspólna poza początkowa/końcowa: ręce opuszczone; bez teleportacji stawów
  przy przechodzeniu do kolejnego gestu. Ograniczenia są stosowane również
  podczas odtwarzania między klatkami.

## Sprawdzenie techniczne

| Test | Wynik |
| --- | --- |
| Testy jednostkowe geometrii i napisów | 6/6 OK |
| Walidacja indeksu i klipów oraz powiązań czasowych | 1562/1562 OK |
| Klatki zapisane | 75 972 OK |
| Próbki interpolowane przy 60 Hz | 341 703 OK |
| Maksymalna różnica długości kości | 0,000000027 m |
| Maks. naruszenie modelowanej przedniej powierzchni w interpolacji | 0,00000986 m (poniżej tolerancji 0,0001 m) |
| Wykryte przekroczenia progu kontrolnego prędkości nadgarstka 5 m/s | 0 |
| Integracja przeglądarkowa: import, korekta, cofnięcie, eksport, zapis, odtwarzanie, sekwencje | OK |
| Start na czystej sesji przeglądarki: katalog, filtr, rzeczywisty gest, sekwencja, edycja | OK |
| Ponowny import fragmentu lokalnego MKV | 55 klatek, OK |
| Uruchomienie GUI Python: 3 tryby, MKV/SRT, podglądy i odliczanie | OK (symulowana kamera na pomiarze z pliku) |
| Porównanie obrazów źródłowych i podglądu szkieletu wybranych 8 gestów | wykonane (nie jest oceną PJM) |
| Pliki chronione ze starszego prototypu (w tym literowanie) | 57/57 zgodnych z SHA-256 |

Szczegółowy maszynowy [raport geometrii](kontrola-biblioteki.json) oraz
[raporty lekcji](raporty-lekcji/) są w tym katalogu. Podgląd rzeczywistej
biblioteki: [podglad.png](podglad.png).

## Granice weryfikacji

Ten prototyp mierzy film z jednej kamery, w rozdzielczości 480×320 i głównie
od pasa w górę. Nie jest pomiarem przestrzennym dolnej części ciała, kontaktu
palców ani położenia dłoni za zasłonięciem. Techniczny status „prepared” nie
potwierdza poprawności językowej. Wszystkie gesty mają status PJM „draft”
i wymagają konsultacji z kompetentnym użytkownikiem PJM przed zastosowaniem
edukacyjnym. Odtwarzanie nazwanego tekstu to sekwencja słownikowych gestów,
nie automatyczne tłumaczenie gramatyki polskiej na PJM.

Nagrania pozostawiono bez zmian. Podstawa przetwarzania: zgoda prywatna
właścicieli nagrań na niekomercyjne przetwarzanie, przekazana przez użytkownika.
Licencja na dalszą dystrybucję nie została potwierdzona. Ani filmy, ani dane
pomiarowe nie zostały opublikowane; serwer wiąże się wyłącznie z `127.0.0.1`.
