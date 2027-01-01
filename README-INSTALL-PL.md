# Toshiba B-FP3D — v5.0.1

## Co nowego

- Jeden edytor wielowierszowy zamiast ośmiu pól tekstowych.
- Treść z v4 jest automatycznie migrowana: dotychczasowe osiem wierszy zostanie połączone znakami nowej linii.
- Automatyczne zawijanie tekstu według szerokości etykiety i wybranej czcionki.
- Kontrola, czy tekst mieści się w aktualnej długości nośnika; wydruk zostanie zatrzymany, jeśli układ wykracza poza etykietę.
- Czujnik `sensor.toshiba_b_fp3d_podglad_etykiety` przekazuje dane układu do karty Lovelace.
- Dołączona karta Lovelace ma edytor `textarea` i podgląd proporcji etykiety.
- QR i CODE128, ustawienia BLE, rozmiary, font, korekcja, przyciski i usługi zachowują dotychczasowy mechanizm v4.

Podgląd tekstu odtwarza podział wierszy obliczany przez integrację. Kształt liter jest poglądowy. Podgląd QR/CODE128 pokazuje przewidywane położenie i wymiary; wzór symbolu jest schematyczny, ponieważ ostateczny symbol generuje firmware drukarki.

## Aktualizacja z v4

1. Zrób kopię katalogu `/config/custom_components/toshiba_bfp3d`.
2. Rozpakuj ZIP w katalogu `/config`, tak aby katalog `custom_components` trafił do `/config/custom_components`, a katalog `www` do `/config/www`.
3. Zastąp istniejący katalog `toshiba_bfp3d` plikami z paczki. Nie twórz zagnieżdżonego katalogu `toshiba_bfp3d/toshiba_bfp3d`.
4. W Home Assistant otwórz **Ustawienia → Panele** (lub Dashboardy) → menu z trzema kropkami → **Zasoby**.
5. Dodaj zasób:
   - URL: `/local/toshiba-bfp3d-label-card.js`
   - Typ: `JavaScript module`
6. Zrestartuj Home Assistant i odśwież aplikację/przeglądarkę (na iOS zamknij całkowicie aplikację i uruchom ponownie, jeśli stara karta zostaje w pamięci).
7. Wklej `examples/dashboard-card.yaml` jako kartę ręczną Lovelace.

Nie usuwaj i nie dodawaj ponownie integracji. Nie zmieniaj adresu Bluetooth drukarki. Wartości z v4 zostają zachowane.

## Nowe encje

- `sensor.toshiba_b_fp3d_podglad_etykiety` — status i atrybuty podglądu, w tym pełny tekst roboczy.
- usługa `toshiba_bfp3d.set_draft_text` — zapisuje wielowierszowy tekst o długości do 3000 znaków do magazynu integracji.

Tekst nie jest przechowywany w stanie encji `text`, ponieważ stany encji Home Assistant mają ograniczenia długości. Karta zapisuje go bezpośrednio do magazynu integracji przez usługę. Pole tekstowe zapisuje automatycznie po krótkiej chwili bez pisania lub po opuszczeniu pola. Dostępny jest też przycisk „Zapisz tekst”.

## Stare encje i helpery

Po aktualizacji v5 integracja nie tworzy już ośmiu encji tekstowych:

- `text.toshiba_b_fp3d_tekst_wiersz_1`
- `text.toshiba_b_fp3d_tekst_wiersz_2`
- `text.toshiba_b_fp3d_tekst_wiersz_3`
- `text.toshiba_b_fp3d_tekst_wiersz_4`
- `text.toshiba_b_fp3d_tekst_wiersz_5`
- `text.toshiba_b_fp3d_tekst_wiersz_6`
- `text.toshiba_b_fp3d_tekst_wiersz_7`
- `text.toshiba_b_fp3d_tekst_wiersz_8`

Jeżeli po restarcie HA nadal będą widoczne jako niedostępne/stare wpisy, można usunąć je z **Ustawienia → Urządzenia i usługi → Encje**. To są stare encje integracji, a nie helpery.

Integracja nie korzysta z ręcznie utworzonego `input_text.tekst_etykiety_toshiba` ani ze starego `script.toshiba_drukuj_etykiete`. Można je usunąć dopiero po upewnieniu się, że żadna inna automatyzacja, skrypt lub dashboard ich nie używa. Nowa karta i przyciski v5 nie wymagają tych obiektów.

Pozostaw:
- `text.toshiba_b_fp3d_dane_kodu_qr_code128`
- `select.toshiba_b_fp3d_tryb_drukowania`
- `select.toshiba_b_fp3d_czcionka`
- `select.toshiba_b_fp3d_korekcja_qr`
- wszystkie encje `number.*`, `switch.*`, `button.*` i czujniki statusu drukarki.

## Bezpieczeństwo aktualizacji

Nie usuwaj ręcznie plików magazynu integracji ani wpisu urządzenia. Wartości ustawień i draft są przechowywane w Home Assistant Storage. Migracja z v4 do v5 zachowuje zapisane linie tekstu, dane kodu, tryb, czcionkę, marginesy i parametry kodów.

## Walidacja

Przed instalacją należy sprawdzić składnię Pythona, JSON, YAML, JavaScript oraz migrację zapisanego draftu i obliczenia podglądu. Autor potwierdził działanie integracji na fizycznej drukarce, również przez ESPHome Bluetooth Proxy. Szczegółowa macierz wersji sprzętu i oprogramowania nie została jeszcze opisana.
