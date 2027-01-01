# Toshiba B-FP3D BLE Printer dla Home Assistant

Niestandardowa integracja Home Assistant dla drukarek etykiet Toshiba B-FP3D komunikujących się przez Bluetooth Low Energy.

> **Test sprzętowy:** autor potwierdził działanie integracji z fizyczną drukarką Toshiba B-FP3D, również przez ESPHome Bluetooth Proxy. Jest to test zgłoszony przez autora; dokładne wersje drukarki, Home Assistant i ESPHome oraz pełna macierz testów nie są jeszcze udokumentowane.

## Funkcje

Kod integracji zawiera obecnie:
- komunikację Bluetooth LE z drukarką Toshiba B-FP3D, również przez ESPHome Bluetooth Proxy (test autora);
- kreator konfiguracji i opcje integracji;
- encje statusu drukarki i połączenia;
- usługi drukowania tekstu, kodów QR i CODE128;
- ustawienia roboczego projektu etykiety;
- kartę Lovelace do edycji etykiet;
- polskie tłumaczenia.

Karta Lovelace znajduje się w `www/toshiba-bfp3d-label-card.js`. HACS instaluje integrację w `custom_components`, ale **nie kopiuje automatycznie** karty do katalogu `/config/www`. Aby korzystać z karty, skopiuj plik ręcznie do `/config/www/toshiba-bfp3d-label-card.js`, a następnie dodaj zasób `/local/toshiba-bfp3d-label-card.js` jako moduł JavaScript.

## Instalacja przez HACS

1. W HACS otwórz **Integracje**.
2. Otwórz menu z trzema kropkami i wybierz **Niestandardowe repozytoria**.
3. Wklej adres repozytorium i wybierz kategorię **Integration**.
4. Znajdź **Toshiba B-FP3D BLE Printer** i pobierz integrację.
5. Uruchom ponownie Home Assistant.
6. Przejdź do **Ustawienia → Urządzenia i usługi → Dodaj integrację** i podaj adres Bluetooth drukarki.

## Ręczna instalacja karty Lovelace

1. Skopiuj `www/toshiba-bfp3d-label-card.js` do `/config/www/toshiba-bfp3d-label-card.js`.
2. W **Ustawienia → Panele → Zasoby** dodaj `/local/toshiba-bfp3d-label-card.js` jako **JavaScript module**.
3. Dodaj kartę według przykładu `examples/dashboard-card.yaml`.
4. Odśwież przeglądarkę lub aplikację Home Assistant, jeśli używana jest stara wersja z pamięci podręcznej.

## Usługi

Integracja rejestruje usługi:
- `toshiba_bfp3d.print_text`
- `toshiba_bfp3d.print_qr`
- `toshiba_bfp3d.print_code128`
- `toshiba_bfp3d.print_test`
- `toshiba_bfp3d.set_draft_text`

Pola usług i przykłady znajdują się w `custom_components/toshiba_bfp3d/services.yaml` oraz `examples/dashboard-card.yaml`.

## Dokumentacja

- Instrukcja instalacji i migracji: [README-INSTALL-PL.md](README-INSTALL-PL.md)
- Notatki dotyczące integracji: [custom_components/toshiba_bfp3d/README.md](custom_components/toshiba_bfp3d/README.md)

## Zgodność i testy

Integracja deklaruje zależność `bleak-retry-connector>=3.5.0` i korzysta z integracji Bluetooth Home Assistant. Autor potwierdził działanie z fizyczną drukarką zarówno bezpośrednio, jak i przez ESPHome Bluetooth Proxy. Manifest nie określa minimalnej wersji Home Assistant; obsługiwane wersje HA i ESPHome warto udokumentować wraz z rozwojem macierzy testów.

Poprawka podglądu zmienia typografię tekstu w przeglądarce. Jest to przybliżenie wyglądu fontów drukarki, a nie dokładne odwzorowanie firmware.
