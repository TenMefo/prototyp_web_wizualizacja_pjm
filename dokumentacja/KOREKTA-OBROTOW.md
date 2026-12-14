# Korekta obrotów gestów całego ciała - v3

## Zakres i sposób uruchomienia

- Wszystkie 1562 warianty nagrań (767 nazw), tj. 75 972 pierwotne klatki.
- Źródłowa biblioteka v2, pomiary MediaPipe, nagrania i referencje alfabetu są
  zachowane. Nowa biblioteka w `dane/biblioteka/korekta-obrotow-v3/` ma te same
  identyfikatory, nazwy i powiązania źródłowe. Odtwarzacz oraz edytor pobierają
  tę wersję przez dotychczasowy endpoint; po przeliczeniu należy przeładować
  serwer. Klatki spoczynkowe są identyczne geometrycznie.
- Algorytm: transport orientacji przedramienia, rekonstrukcja orientacji w
  niewiarygodnych lub brakujących pomiarach, minimalna korekta zgięcia z
  zachowaniem skrętu dłoni, usuwanie izolowanych przeskoków, poprawa biegunów
  łokci oraz dostosowanie czasu gwałtownych przejść. Render postaci rozprowadza
  pronację i supinację wzdłuż przedramienia, a nie tylko w nadgarstku.
- W 18 przedziałach dodano po trzy klatki syntetyczne (54 w sumie), oznaczone
  jako interpolowane, bez fikcyjnego czasu źródłowego.
- Wygenerowano per-klip diagnostykę `rotationCorrection`, zbiorczy raport
  `dane/raport-obrotow.json` i arkusz `dane/raport-obrotow.csv`.

## Pomiary

| Wskaźnik (klatki kluczowe) | Przed | Po |
|---|---:|---:|
| Maksymalne zgięcie dłoni względem przedramienia | 176,42° | 72,03° |
| Klipy ze zgięciem > 85° | 529 | 0 |
| Maks. prędkość orientacji dłoni | 2970,41°/s | 500,00°/s |
| Klipy z prędkością orientacji dłoni > 600°/s | 1424 | 0 |
| Maks. prędkość kierunku kości ciała | 2283,57°/s | 450,00°/s |
| Maks. prędkość lokalna kierunku członu palca | 4480,69°/s | 1000,00°/s |

Weryfikacja rzeczywistej interpolacji odtwarzacza w 60 Hz: 372 094 próbki,
maksymalne zgięcie 79,05°, maksymalna prędkość orientacji 500°/s,
zero przekroczeń progów 85°/600°/s i zero błędów geometrii.
Osobno sprawdzono renderowanie i zmianę pozy MIGAĆ, RADOSNY, WOLNE POKOJE
i WYJŚĆ Z DOMU w dwóch widokach modelu.
Mediana wydłużenia klipu wyniosła 0,255 s, maksimum 1,854 s.

## Status

Korekta dotyczy jakości technicznej, nie certyfikacji PJM. Progi mają
charakter kontrolny i nie stanowią norm językowych. W 342 klipach znacznie
zmieniono zmierzoną orientację lub biegun ramienia bądź wykryto niepewną
geometrię. Są oznaczone `needsVisualReview` do oceny przez osobę znającą PJM;
pozostałe również zachowują pierwotny status weryfikacji językowej. Przy
nieobserwowanej dłoni nie da się odzyskać oryginalnej orientacji z pewnością.

## Testy i ponowne przeliczenie

```sh
npm run korekta:obrotow
npm run test:biblioteka
npm run test:migracja
# Po uruchomieniu serwera:
npm run test:avatar
npm run test:obroty:web
npm run test:llm:web
```

Planowanie zamienników grupuje całe wyrażenia przed wyszukiwaniem pojedynczych
wyrazów. Przykładowo „boli głowa” wybiera BÓL GŁOWY i zachowuje oba źródłowe
wyrazy w napisie, zamiast odtwarzać osobno BÓL i GŁOWA. Jest to regresja
sprawdzana w testach jednostkowych, endpointu i przeglądarki.
