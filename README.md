# Toshiba B-FP3D BLE Printer for Home Assistant

<p align="center">
  <img src="custom_components/toshiba_bfp3d/icon.png" alt="Toshiba B-FP3D integration icon" width="160">
</p>

A custom Home Assistant integration for Toshiba B-FP3D Bluetooth Low Energy label printers.

> **Hardware testing:** the maintainer has confirmed that the integration works with a physical Toshiba B-FP3D printer, including through an ESPHome Bluetooth Proxy. Hardware testing is maintainer-reported; the exact printer/HA/ESPHome versions and test matrix are not yet documented.

## Features

The integration source currently includes:
- Bluetooth LE connection to a Toshiba B-FP3D printer, including ESPHome Bluetooth Proxy (maintainer-tested);
- Home Assistant config flow and options flow;
- printer status and connection entities;
- text, QR-code and CODE128 printing services;
- editable print-draft settings and a Lovelace label-editor card;
- Polish translations.

The Lovelace card is included in `www/toshiba-bfp3d-label-card.js`. HACS installs the integration under `custom_components`; it does **not** automatically copy this card into Home Assistant's `/config/www` directory. To use the card, copy the JavaScript file manually to `/config/www/toshiba-bfp3d-label-card.js`, then add the resource `/local/toshiba-bfp3d-label-card.js` as a JavaScript module.

## Screenshots

### Label editor and print preview

![Toshiba B-FP3D label editor](docs/images/label-editor.webp)

### Printer controls and print actions

![Toshiba B-FP3D printer controls](docs/images/printer-controls.webp)

### Sensors and diagnostics

![Toshiba B-FP3D sensors and diagnostics](docs/images/printer-sensors.webp)

## Installation with HACS

1. In HACS, open **Integrations**.
2. Open the three-dot menu and select **Custom repositories**.
3. Add this repository URL and choose category **Integration**.
4. Find **Toshiba B-FP3D BLE Printer** and download it.
5. Restart Home Assistant.
6. Add the integration from **Settings → Devices & services → Add integration** and enter the printer's Bluetooth address.

## Manual Lovelace card installation

1. Copy `www/toshiba-bfp3d-label-card.js` to `/config/www/toshiba-bfp3d-label-card.js`.
2. In **Settings → Dashboards → Resources**, add `/local/toshiba-bfp3d-label-card.js` with type **JavaScript module**.
3. Add the card using the example in `examples/dashboard-card.yaml`.
4. Refresh the browser or Home Assistant app if the old card is cached.

## Services

The integration registers these services:
- `toshiba_bfp3d.print_text`
- `toshiba_bfp3d.print_qr`
- `toshiba_bfp3d.print_code128`
- `toshiba_bfp3d.print_test`
- `toshiba_bfp3d.set_draft_text`

Service fields and examples are documented in `custom_components/toshiba_bfp3d/services.yaml` and `examples/dashboard-card.yaml`.

## Documentation

- Polish installation and migration notes: [README-INSTALL-PL.md](README-INSTALL-PL.md)
- Integration-specific notes: [custom_components/toshiba_bfp3d/README.md](custom_components/toshiba_bfp3d/README.md)

## Compatibility and testing

The integration declares `bleak-retry-connector>=3.5.0` and uses Home Assistant's Bluetooth integration. The maintainer reports successful operation with a physical printer both directly and through ESPHome Bluetooth Proxy. No minimum Home Assistant version is declared in the manifest; supported HA and ESPHome versions should be documented as the project test matrix is established.

The preview fix improves the browser-side text preview typography. It is an approximation of the printer fonts, not a pixel-accurate rendering of the printer firmware.
