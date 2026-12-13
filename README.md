# Wizyty na cohesion-project.eu (GitHub Actions)

Automatyczne wejścia na https://cohesion-project.eu w celu nabijania licznika odwiedzin w Google Analytics (G-NJ33CNN8Z4). Uruchamia się na maszynach GitHuba co 5 minut, więc Twój komputer nie musi być włączony.

## Jak to działa

- Harmonogram: `*/5 5-21 * * *` (UTC), czyli co 5 minut między 6:00 a 22:55 czasu polskiego.
- Jedno uruchomienie = losowa paczka 8-12 wejść na losowe podstrony, w tym czasem drugie kliknięcie w ramach sesji.
- Nagłówki User-Agent, język i rozdzielczość losowane z czterech profili (Windows, macOS, Android).
- Gdy strona nie odpowiada, skrypt przechodzi w tryb awaryjny (Chromium + gtag.js) i nadal wysyła pingi.
- Limit bezpieczeństwa: `DAILY_GOAL = 2000` w `visit_ci.py`. Około 200 uruchomień x 10 wejść = 2000.

## Uwaga

To ruch syntetyczny, nie prawdziwi użytkownicy. Adresy IP pochodzą z centrów danych GitHuba (Azure), więc w Google Analytics zobaczysz je jako ruch z USA/Europy, nie z Polski. Do raportów projektu UE lepiej opisać to jako „ruch testowy/pingi”.

## Zmiany

- Liczba wejść na paczkę: `BATCH_CHOICES` w `visit_ci.py` (gałąź `CI`).
- Godziny działania: `cron` w `.github/workflows/wizyty.yml` (pamiętaj, że to UTC).
- Ręczne uruchomienie: zakładka Actions -> „Wizyty Cohesion” -> Run workflow.

## Wyłączenie

Actions -> „Wizyty Cohesion” -> `...` -> Disable workflow.
