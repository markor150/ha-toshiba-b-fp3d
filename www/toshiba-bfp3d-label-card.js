/* Toshiba B-FP3D multiline label editor and approximate live label preview.
 * Install as /config/www/toshiba-bfp3d-label-card.js and register as a module resource.
 */
class ToshibaBfp3dLabelCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._saveTimer = null;
    this._draftText = null;
    this._lastEntityText = null;
    this._hass = null;
    this._build();
  }

  setConfig(config) {
    this._config = {
      preview_entity: "sensor.toshiba_b_fp3d_podglad_etykiety",
      ...config,
    };
    this._updateFromHass();
  }

  set hass(hass) {
    this._hass = hass;
    this._updateFromHass();
  }

  getCardSize() {
    return 7;
  }

  _build() {
    this.shadowRoot.innerHTML = `
      <style>
        :host { display:block; }
        ha-card { overflow:hidden; }
        .header { padding:16px 16px 4px; font-size:20px; font-weight:600; }
        .sub { padding:0 16px 12px; color:var(--secondary-text-color); font-size:13px; }
        .body { padding:0 16px 16px; display:grid; grid-template-columns:minmax(0,1fr); gap:12px; }
        label { font-size:14px; color:var(--secondary-text-color); display:block; margin:0 0 6px; }
        textarea { box-sizing:border-box; width:100%; min-height:170px; resize:vertical; padding:12px;
          border:1px solid var(--outline-color,var(--divider-color)); border-radius:8px;
          background:var(--input-fill-color, var(--secondary-background-color));
          color:var(--primary-text-color); font:16px/1.45 var(--paper-font-body1_-_font-family, inherit); }
        textarea:focus { outline:2px solid var(--primary-color); outline-offset:1px; }
        .meta { display:flex; justify-content:space-between; gap:8px; flex-wrap:wrap;
          color:var(--secondary-text-color); font-size:12px; margin-top:6px; }
        .preview-shell { border:1px solid var(--divider-color); border-radius:10px; padding:12px;
          background:var(--secondary-background-color); }
        .preview-heading { font-size:14px; font-weight:600; margin-bottom:8px; }
        .preview-stage { min-height:180px; display:flex; align-items:center; justify-content:center; overflow:hidden; }
        svg { display:block; max-width:100%; max-height:440px; height:auto; width:auto; filter:drop-shadow(0 2px 3px rgba(0,0,0,.22)); }
        .status { font-size:13px; margin-top:8px; color:var(--secondary-text-color); }
        .status.bad { color:var(--error-color); }
        .status.good { color:var(--success-color,var(--primary-color)); }
        .note { font-size:11px; line-height:1.4; color:var(--secondary-text-color); margin-top:5px; }
        .actions { display:flex; justify-content:flex-end; align-items:center; gap:10px; }
        button { border:0; border-radius:8px; padding:10px 16px; min-height:40px; cursor:pointer;
          background:var(--primary-color); color:var(--text-primary-color,#fff); font-weight:600; }
        button[disabled] { opacity:.5; cursor:default; }
        .saved { color:var(--secondary-text-color); font-size:12px; }
        @media (min-width: 760px) {
          .body { grid-template-columns:minmax(0,1.05fr) minmax(260px,.95fr); align-items:start; }
        }
      </style>
      <ha-card>
        <div class="header">Edytor etykiety</div>
        <div class="sub">Wpisz tekst jak w zwykłym edytorze. Długie wiersze zostaną automatycznie zawinięte.</div>
        <div class="body">
          <section>
            <label for="draft">Treść etykiety</label>
            <textarea id="draft" spellcheck="false" placeholder="Wpisz tekst etykiety…"></textarea>
            <div class="meta"><span id="counter">0 / 3000 znaków</span><span id="save-state">Zmiany zapisywane automatycznie</span></div>
            <div class="note">Enter tworzy nowy wiersz. Zawijanie jest dopasowane do szerokości etykiety i wybranej czcionki.</div>
          </section>
          <section class="preview-shell">
            <div class="preview-heading">Podgląd etykiety</div>
            <div class="preview-stage" id="stage"></div>
            <div class="status" id="status">Oczekiwanie na dane drukarki…</div>
            <div class="note" id="note">Podgląd pokazuje układ i proporcje. Ostateczny wygląd zależy od fontu drukarki i kalibracji nośnika.</div>
          </section>
          <div class="actions" style="grid-column:1/-1">
            <span class="saved" id="action-message"></span>
            <button id="save" type="button">Zapisz tekst</button>
          </div>
        </div>
      </ha-card>`;

    this._textarea = this.shadowRoot.getElementById("draft");
    this._textarea.addEventListener("input", () => {
      this._draftText = this._textarea.value;
      this._updateCounter();
      this._renderPreview();
      this._scheduleSave();
    });
    this._textarea.addEventListener("blur", () => this._saveNow());
    this.shadowRoot.getElementById("save").addEventListener("click", () => this._saveNow());
  }

  _state(entityId) {
    return this._hass && entityId ? this._hass.states[entityId] : undefined;
  }

  _updateFromHass() {
    if (!this._hass || !this._config || !this._textarea) return;
    const previewState = this._state(this._config.preview_entity);
    const entityText = typeof previewState?.attributes?.text === "string" ? previewState.attributes.text : "";
    if (this._draftText === null || (!this._textarea.matches(":focus") && entityText !== this._lastEntityText)) {
      this._draftText = entityText;
      this._textarea.value = entityText;
    }
    this._lastEntityText = entityText;
    this._updateCounter();
    this._renderPreview();
  }

  _updateCounter() {
    const text = this._draftText ?? "";
    this.shadowRoot.getElementById("counter").textContent = `${text.length} / 3000 znaków`;
    this.shadowRoot.getElementById("save").disabled = text.length > 3000;
  }

  _scheduleSave() {
    if (this._saveTimer) clearTimeout(this._saveTimer);
    this.shadowRoot.getElementById("save-state").textContent = "Niezapisane zmiany…";
    this._saveTimer = setTimeout(() => this._saveNow(), 650);
  }

  async _saveNow() {
    if (this._saveTimer) clearTimeout(this._saveTimer);
    this._saveTimer = null;
    if (!this._hass || !this._config || this._draftText === null) return;
    if (this._draftText.length > 3000) return;
    if (this._draftText === this._lastEntityText) {
      this.shadowRoot.getElementById("save-state").textContent = "Zapisano";
      return;
    }
    try {
      if (!this._config.device_id) throw new Error("Brak device_id w konfiguracji karty.");
      const textBeingSaved = this._draftText;
      await this._hass.callService("toshiba_bfp3d", "set_draft_text", {
        device_id: this._config.device_id,
        text: textBeingSaved,
      });
      this._lastEntityText = textBeingSaved;
      this.shadowRoot.getElementById("save-state").textContent = "Zapisano";
    } catch (err) {
      this.shadowRoot.getElementById("save-state").textContent = "Błąd zapisu — sprawdź encję tekstową";
      this.shadowRoot.getElementById("action-message").textContent = String(err?.message || err);
    }
  }

  _escape(value) {
    return String(value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  }

  _fontWidth(font) {
    const widths = {A:2.5,B:3,C:3,D:3.4,E:3.9,F:3.4,G:1.8,H:2.8,I:3.2,J:3.2,K:3.8,L:3.2,M:4.8,N:2.7,O:2.3,P:2.8,Q:2.8,R:3.2,S:2.4,T:2.4};
    return widths[font] || 2.8;
  }

  // Toshiba built-in fonts are selected by letter. Their nominal point sizes
  // are converted to SVG user units (the preview viewBox is expressed in mm).
  _fontStyle(font) {
    const definitions = {
      A: { family: "Times New Roman,serif", size: 12, weight: 500, style: "normal" },
      B: { family: "Times New Roman,serif", size: 15, weight: 500, style: "normal" },
      C: { family: "Times New Roman,serif", size: 15, weight: 700, style: "normal" },
      D: { family: "Times New Roman,serif", size: 18, weight: 700, style: "normal" },
      E: { family: "Times New Roman,serif", size: 21, weight: 700, style: "normal" },
      F: { family: "Times New Roman,serif", size: 18, weight: 500, style: "italic" },
      G: { family: "Arial,sans-serif", size: 9, weight: 500, style: "normal" },
      H: { family: "Arial,sans-serif", size: 15, weight: 500, style: "normal" },
      I: { family: "Arial,sans-serif", size: 18, weight: 500, style: "normal" },
      J: { family: "Arial,sans-serif", size: 18, weight: 700, style: "normal" },
      K: { family: "Arial,sans-serif", size: 21, weight: 700, style: "normal" },
      L: { family: "Arial,sans-serif", size: 18, weight: 500, style: "italic" },
      M: { family: "Arial,sans-serif", size: 27, weight: 700, style: "normal" },
      N: { family: "monospace", size: 14.3, weight: 500, style: "normal" },
      O: { family: "monospace", size: 10.5, weight: 500, style: "normal" },
      P: { family: "monospace", size: 15, weight: 700, style: "normal" },
      Q: { family: "monospace", size: 15, weight: 500, style: "normal" },
      R: { family: "monospace", size: 18, weight: 700, style: "normal" },
      S: { family: "monospace", size: 12, weight: 500, style: "normal" },
      T: { family: "monospace", size: 12, weight: 500, style: "normal" },
    };
    const selected = definitions[font] || definitions.H;
    return {
      family: selected.family,
      sizeMm: selected.size * 25.4 / 72,
      weight: selected.weight,
      style: selected.style,
    };
  }

  _wrap(text, attrs) {
    const width = Number(attrs.label_width_mm || 70);
    const x = Number(attrs.x_mm || 0);
    const chars = Math.max(1, Math.floor((width - x - 2) / this._fontWidth(attrs.font || "H")));
    const inputLines = String(text || "").replace(/\r\n?/g, "\n").split("\n");
    const out = [];
    for (const raw of inputLines) {
      const line = raw.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").replace(/\s+/g, " ").trim();
      if (!line) { out.push(""); continue; }
      const words = line.split(" ");
      let current = "";
      for (const word of words) {
        if (word.length > chars) {
          if (current) { out.push(current); current = ""; }
          for (let i = 0; i < word.length; i += chars) out.push(word.slice(i, i + chars));
        } else if (!current) current = word;
        else if ((current + " " + word).length <= chars) current += " " + word;
        else { out.push(current); current = word; }
      }
      if (current) out.push(current);
    }
    return out;
  }

  _renderPreview() {
    if (!this._config || !this._draftText && this._draftText !== "") return;
    const sensor = this._state(this._config.preview_entity);
    const attrs = sensor?.attributes || {};
    const width = Math.max(20, Number(attrs.label_width_mm || 70));
    const length = Math.max(7, Math.min(995, Number(attrs.label_length_mm || 80)));
    const mode = attrs.mode || "text";
    const scale = Math.min(5, 420 / Math.max(width, length));
    const font = attrs.font || "H";
    let drawing = "";
    let message = attrs.message || "Podgląd orientacyjny";
    let fits = attrs.fits !== false;
    const codePayload = attrs.code_data || "";

    if (mode === "text") {
      const lines = (attrs.text === this._draftText && Array.isArray(attrs.preview_lines))
        ? attrs.preview_lines : this._wrap(this._draftText, { ...attrs, label_width_mm: width, font });
      const spacing = Number(attrs.line_spacing_mm || 8);
      const x = Number(attrs.x_mm ?? 5);
      const y = Number(attrs.y_mm ?? 10);
      const lastY = y + Math.max(0, lines.length - 1) * spacing;
      if (!String(this._draftText).trim()) message = "Wpisz treść, aby zobaczyć podgląd.";
      else if (lines.length > 20) { fits = false; message = `Tekst po zawinięciu ma ${lines.length} wierszy; limit wynosi 20.`; }
      else if (lastY >= length) { fits = false; message = `Tekst wymaga ${lines.length} wierszy i nie mieści się na etykiecie ${length} mm.`; }
      else if (attrs.message) message = attrs.message;
      const typography = this._fontStyle(font);
      const baseline = typography.sizeMm * 0.82;
      drawing = lines.map((line, i) => line
        ? `<text x="${x}" y="${(y + i * spacing + baseline).toFixed(2)}" font-family="${typography.family}" font-size="${typography.sizeMm.toFixed(3)}" font-weight="${typography.weight}" font-style="${typography.style}" fill="#111">${this._escape(line)}</text>`
        : "").join("");
    } else if (mode === "qr") {
      const x = Number(attrs.x_mm || 0), y = Number(attrs.y_mm || 0);
      const size = Number(attrs.matrix_mm || 0), quiet = Number(attrs.quiet_zone_mm || 0);
      if (!codePayload) { fits = false; message = "Wpisz dane w polu QR / CODE128."; }
      else if (!size) { fits = false; message = attrs.message || "Nie można obliczyć rozmiaru QR."; }
      else {
        drawing = `<rect x="${Math.max(0,x-quiet)}" y="${Math.max(0,y-quiet)}" width="${size+2*quiet}" height="${size+2*quiet}" fill="#fff" stroke="#777" stroke-dasharray="1 1"/><rect x="${x}" y="${y}" width="${size}" height="${size}" fill="#111"/><text x="${x+size/2}" y="${y+size/2}" text-anchor="middle" dominant-baseline="middle" font-size="5" fill="#fff">QR</text>`;
        message = attrs.message || `QR ${size} × ${size} mm · wersja ${attrs.version || "?"}`;
      }
    } else if (mode === "code128") {
      const x = Number(attrs.x_mm || 0), y = Number(attrs.y_mm || 0);
      const w = Number(attrs.bars_width_mm || 0), h = Number(attrs.height_mm || 0);
      if (!codePayload) { fits = false; message = "Wpisz dane w polu QR / CODE128."; }
      else if (!w || !h) { fits = false; message = attrs.message || "Nie można obliczyć rozmiaru CODE128."; }
      else {
        let bars = ""; let cursor = x; const unit = Math.max(.15, w / Math.max(36, String(codePayload).length * 11));
        const seed = String(codePayload).split("").reduce((n,c)=>((n*33)^c.charCodeAt(0))>>>0,5381);
        let n = seed;
        while (cursor < x + w - unit) { n = (n * 1664525 + 1013904223) >>> 0; const bw = unit * (1 + (n % 4)); if ((n & 1) === 0) bars += `<rect x="${cursor.toFixed(2)}" y="${y}" width="${Math.min(bw,x+w-cursor).toFixed(2)}" height="${h}" fill="#111"/>`; cursor += bw + unit; }
        drawing = bars;
        message = attrs.message || `CODE128 · ${w} × ${h} mm`;
      }
    }

    const svgWidth = Math.round(width * 5);
    const svgHeight = Math.round(length * 5);
    const label = `<svg xmlns="http://www.w3.org/2000/svg" width="${svgWidth}" height="${svgHeight}" viewBox="0 0 ${width} ${length}" role="img" aria-label="Podgląd etykiety ${width} na ${length} milimetrów"><rect x="0" y="0" width="${width}" height="${length}" fill="#fff" stroke="#222" stroke-width=".5"/>${drawing}</svg>`;
    this.shadowRoot.getElementById("stage").innerHTML = label;
    const status = this.shadowRoot.getElementById("status");
    status.textContent = message;
    status.className = `status ${fits ? "good" : "bad"}`;
    this.shadowRoot.getElementById("note").textContent = mode === "text"
      ? "Podgląd tekstu korzysta z tego samego podziału wierszy co wydruk; wygląd znaków jest orientacyjny."
      : "Podgląd kodu pokazuje położenie i przewidywany rozmiar. Wzór symbolu jest schematyczny — kod generuje firmware drukarki.";
  }
}

if (!customElements.get("toshiba-bfp3d-label-editor-card")) {
  customElements.define("toshiba-bfp3d-label-editor-card", ToshibaBfp3dLabelCard);
}

window.customCards = window.customCards || [];
window.customCards.push({
  type: "toshiba-bfp3d-label-editor-card",
  name: "Toshiba B-FP3D Label Editor",
  description: "Edytor wieloliniowego tekstu z podglądem układu etykiety Toshiba B-FP3D.",
});
