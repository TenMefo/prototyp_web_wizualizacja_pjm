# Lokalny planista gestów

Model: [Qwen3-4B-GGUF](https://huggingface.co/Qwen/Qwen3-4B-GGUF), kwantyzacja Q4_K_M, licencja Apache 2.0. Plik `modele/Qwen3-4B-Q4_K_M.gguf` (2 497 280 256 bajtów) pozostał lokalnie w projekcie. SHA-256: `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5`. Licencja `modele/Qwen-LICENSE.txt`. Wagi są ignorowane przez Git i nie są serwowane w aplikacji webowej.

Na tym komputerze model działa w już zainstalowanym LM Studio (llama.cpp, Metal). `npm run llm:start` sprawdza rejestrację i uruchamia model o identyfikatorze `migaj-qwen3-4b` oraz API na `127.0.0.1:12346`. Główna aplikacja próbuje uruchomić ten model również automatycznie przy pierwszej analizie. Można zmienić port przez `MIGAJ_LLM_PORT` i ścieżkę CLI przez `MIGAJ_LMS`, ale host połączenia pozostaje lokalny. Nie używa się chmury ani klucza API zewnętrznego dostawcy.

## Konfiguracja po pobraniu repozytorium

Plik wag GGUF nie jest przechowywany w Git ze względu na rozmiar. Na nowym
komputerze zainstaluj LM Studio i jego CLI, pobierz nazwany wyżej plik
z oficjalnego repozytorium Qwen3-4B-GGUF do katalogu `modele/`, a następnie
uruchom z katalogu projektu `npm run llm:start`. W razie potrzeby ustaw
`MIGAJ_LMS`. Można sprawdzić sumę wag poleceniem
`shasum -a 256 moduly/llm/modele/Qwen3-4B-Q4_K_M.gguf` na macOS/Linux.
Bez wag aplikacja zachowuje podstawowy słownik, odtwarzanie i literowanie,
ale nie uruchamia pełnego lokalnego modelu językowego.

## Przebieg analizy

1. Dokładny słownik i wielowyrazowe zwroty są dopasowywane najpierw.
2. Model otrzymuje całe polskie zdanie, fragmenty, pewne dopasowania i małą listę pomocniczych kandydatów leksykalnych. Wybiera formy podstawowe oraz proponuje kolejność glos. Nie jest uprawniony do wymyślania animacji.
3. Formy są ograniczane do realnego słownika. Proste morfologiczne dopasowania i jawnie zdefiniowane bliskie pary aspektowe (np. przeczytam → przeczytać → czytać, gdy brak dokładniejszego gestu) stanowią mechanizm uzupełniający; niepewne synonimy są osobno oceniane przez model. Imiona i nieznane wyrazy bez odpowiedników przechodzą do alfabetu. W trybie awaryjnym działa słownik z niektórymi jednoznacznymi zamiennikami i literowaniem.
4. Przy prostych zdaniach z jednoznacznym określeniem czasu plan może prezentować je przed komentarzem; zachowujemy wszystkie fragmenty i nie usuwamy negacji ani liczb. Nie jest to pełna gramatyka PJM.
5. W czasie odtwarzania napisy przedstawiają aktualnie pokazywany gest, a przy zamienniku również oryginalny tekst. Przy literowaniu napisy pokazują słowo i bieżącą literę. Postać VRM automatycznie przełącza się na kadr dłoni; po literowaniu powraca do wybranego przez użytkownika trybu obrazu. Dłoń jest orientowana względem przedramienia, z ograniczeniem gwałtownych obrotów, płynnym unoszeniem i opuszczaniem oraz rozłożeniem części skrętu na przedramię. Ograniczenia dotyczą jedynie generowanego literowania.

## Granice

Mały model ogólnego przeznaczenia nie jest specjalistycznym, wytrenowanym na PJM tłumaczem. Automatycznie proponowane glosy, fleksja, szyk i semantyka wymagają odrębnej oceny językowej. PJM wykorzystuje przestrzeń, mimikę i środki niemanualne, których nie można sprowadzić do kolejności słów. Dane wizualizują nagrane pojedyncze znaki i alfabet, a nie kompletną gramatykę przestrzenną. Model nie przekształca prywatnych filmów i nie modyfikuje biblioteki źródłowej.

Podstawa językowa: [Korpus PJM – Pracownia Lingwistyki Migowej UW](https://www.plm.uw.edu.pl/projekty/korpus-pjm/), [Argument Linearization in a Three-Dimensional Grammar](https://www.sejongjul.org/archive/view_article_pubreader?pid=jul-17-1-109), [Przestrzeń a czas – linia czasowa w komunikacji migowej](https://www.plm.uw.edu.pl/wp-content/uploads/2012/07/Lozinska-Rutkowski-Przestrzen-a-czas-Linia-czasowa-w-komunikacji-migowej.pdf). API lokalnego silnika: [LM Studio Structured Output](https://lmstudio.ai/docs/developer/openai-compat/structured-output).

Testy: `npm run test:llm`, `npm run test:spelling` oraz `npm run test:llm:web` na działającym lokalnym serwerze i modelu.
