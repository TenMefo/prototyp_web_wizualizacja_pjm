# Integracja projektu

## Architektura

```mermaid
flowchart TD
    N[Node.js - port 5180] --> P[Portal]
    P --> W[Odtwarzacz szkieletu]
    P --> E[Edytor szkieletu]
    P --> A[Alfabet 3D, osobny model dłoni]
    P --> I[Instrukcja narzędzia Python]
    N --> B[Indeks i klipy JSON]
    S[Nagrania MKV/SRT, stopklatki, kamera] --> C[Python / MediaPipe]
    C --> R[Pomiary ruchu]
    R --> K[Retargeting / korekcja]
    K --> B
    B --> W
    B --> E
    E --> W
```

### Moduły

| Katalog | Rola | Punkt wejścia |
| --- | --- | --- |
| `moduly/szkielet` | Wspólny szkielet, odtwarzacz i edytor | `/odtwarzacz/`, `/edytor/`, `/wspolne/` |
| `moduly/alfabet` | Samodzielne literowanie WebGL, 39 pozycji | `/alfabet/` |
| `moduly/przygotowanie` | Importer natywny (Python/MediaPipe), masowe przygotowanie i korekcja | `npm run przygotowanie`, `npm run pomiar`, `npm run biblioteka` |
| `dane` | Prywatne nagrania i pomiary; klipy i raporty | `/biblioteka/` udostępnia tylko indeks i klipy |
| `testy` | Testy Python, JS, WebGL, geometrii i GUI | `npm test`, `npm run test:web`, `npm run test:native` |

Wspólny serwer zachowuje port 5180 i poprzednie adresy odtwarzacza/edytora, więc utrzymuje również dotychczasową przestrzeń localStorage w przeglądarce.
Alfabet jest osobnym modułem obliczeniowym, bez zmiany geometrii dłoni, póz, choreografii lub animacji; w aktywnej.
## Wspólna szata graficzna i model postaci 3D

Portal i wszystkie moduły webowe korzystają ze wspólnego `wspolne/theme.css`: biały motyw,
centralny navbar, logo `migaj.`, fioletowy stan aktywny i przyciski. W odtwarzaczu
biblioteka jest po lewej, podgląd po prawej, zgodnie z układem alfabetu.

W podglądach szkieletu dostępne są trzy tryby: szkielet, postać z nakładką szkieletu,
sama postać. Lokalny przykładowy model VRoid (CC0) jest ładowany na żądanie.
`wspolne/avatar.mjs` przenosi poprawione stawy i orientacje na kości modelu,
wszystkie widoki korzystają z tego samego układu współrzędnych. Mimika wykorzystuje
dostępne w modelu ekspresje (nie wszystkie współczynniki MediaPipe).
Test rzeczywistego renderowania VRM, obu projekcji, zmiany klatek, odtwarzania
i edycji zakończył się poprawnie (`npm run test:avatar`); test pięciu widoków
wspólnej nawigacji, motywu i układu szerokości 390 px również (`npm run test:theme`).
Model jest przykładową wizualizacją, nie weryfikacją językową animacji.
