# Dane projektu

## Pliki potrzebne do uruchomienia repozytorium

- `biblioteka/index.json` i `biblioteka/l*.json` - pierwotna biblioteka v2:
  1562 warianty animacji; stan odniesienia do ponownego przeliczenia korekty.
- `biblioteka/korekta-obrotow-v3/index.json` i pliki animacji w tym katalogu -
  aktualna działająca biblioteka: 1562 warianty, 767 nazw. Odtwarzacz i
  edytor automatycznie wybierają ją po sprawdzeniu indeksu.
- `RAPORT.md`, `raport-obrotow.json` i `raport-obrotow.csv` - podsumowania
  techniczne i wykaz korekt.

Te pliki JSON i raporty są dozwolone w `.gitignore`, aby pobrana kopia
projektu mogła od razu odtwarzać przygotowane przykłady. Nie trzeba
ponownie analizować filmów.

## Pliki lokalne, wykluczone z Git

- `zrodla/Migaj` - 47 filmów i 40 plików SRT; obecnie potwierdzona zgoda na
  przetwarzanie niekomercyjne, bez potwierdzonej zgody na dystrybucję.
- `pomiary` - surowe pomiary ruchu MediaPipe (47 plików gzip JSON).
- `raporty-lekcji`, `do-weryfikacji.csv`, `migracja.json` - lokalne raporty,
  sumy kontrolne i dane diagnostyczne.
- Zrzuty ekranu, dzienniki, pliki tymczasowe i inne wyniki robocze.

Serwer eksponuje na 127.0.0.1 wyłącznie indeks i animacje JSON, a nie
nagrania czy pomiary. Zgoda na przetwarzanie materiału źródłowego nie jest
automatycznie zgodą na udostępnianie animacji pochodnych. Przed przekazaniem
repozytorium zawierającego te klipy innym osobom należy potwierdzić zakres
zgody właścicieli nagrań.
