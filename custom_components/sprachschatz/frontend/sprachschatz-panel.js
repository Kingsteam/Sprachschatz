// Panel „Sprachschatz“: reines JavaScript ohne Build.
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const VERGLEICH = { ist: "ist", ist_nicht: "ist nicht", ueber: "über", unter: "unter", zwischen: "zwischen", vorhanden: "ist vorhanden", fehlt: "fehlt" };
const HERKUNFT = { haus: "H", homebrain: "B", kalender: "K", nachrichten: "N", zeit: "Z" };
const PLATZ = /\{([a-z0-9_]+)(?::([a-z0-9_]+))?\}/g;
// Wetter in Bedingungen: ein Wort steht für alle passenden Zustände
const LAGEN = { Regen: ["rainy", "pouring", "lightning-rainy", "snowy-rainy"], Schnee: ["snowy"], Sonne: ["sunny"], Wolken: ["cloudy", "partlycloudy"], Nebel: ["fog"], Gewitter: ["lightning", "lightning-rainy"], Wind: ["windy", "windy-variant"] };
const gleich = (a, b) => a.length === b.length && a.every((x) => b.includes(x));
const zeit = (iso) => (iso ? new Date(iso).toLocaleString("de-AT", { weekday: "short", day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" }) : "noch nie");
const kennung = (s) => s.toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss").replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");

const STIL = `
:host{display:flex;flex-direction:column;min-height:100vh;min-height:100dvh;background:var(--primary-background-color,#f3f5f7);color:var(--primary-text-color,#14202e);font-family:var(--paper-font-body1_-_font-family,system-ui);--l:var(--divider-color,#cdd5dd);--k:var(--card-background-color,#fff);--g:var(--secondary-text-color,#4c5a6a)}
*{box-sizing:border-box}button,input,select,textarea{font:inherit;color:inherit}
header{position:sticky;top:0;z-index:2;background:#0d2b33;color:#fff;display:flex;align-items:center;gap:6px;min-height:56px;padding:4px 10px}
header h1{font-size:19px;font-weight:600;margin:0;flex:1;overflow-wrap:anywhere}header span{font-size:13px;color:#cfe0e2;text-align:right}
header button{background:none;border:0;color:#fff;min-width:44px;min-height:44px;font-size:22px;cursor:pointer}
main{flex:1;width:100%;max-width:760px;margin:0 auto;padding:12px 12px 32px}
nav{position:sticky;bottom:0;z-index:2;background:var(--k);border-top:1px solid var(--l);display:grid;grid-template-columns:repeat(4,1fr);padding-bottom:env(safe-area-inset-bottom)}
nav{order:2}nav button{background:none;border:0;border-top:3px solid transparent;min-height:52px;font-weight:600;font-size:13px;color:var(--g);cursor:pointer}nav .an{border-color:#1d8f8a;color:var(--primary-text-color)}
.k{background:var(--k);border:1px solid var(--l);border-radius:12px;padding:12px 14px;margin:0 0 10px}button.k{display:block;width:100%;text-align:left;cursor:pointer}
.r{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}.r>b{flex:1;min-width:0}
.s{font-size:13.5px;color:var(--g);line-height:1.45}.big{font-size:19px;line-height:1.55;overflow-wrap:anywhere}
h2{font-size:15px;margin:20px 0 8px}h2:first-child{margin-top:4px}
.p{display:inline-block;border-radius:99px;padding:3px 10px;font-size:12.5px;font-weight:600;color:#fff;background:#3f4b59;white-space:nowrap;border:0}
.p.go{background:#1c7a3e}.p.w{background:#8a5a00}.p.no{background:#b3261e}.p.o{background:none;color:inherit;box-shadow:inset 0 0 0 1.5px #8794a3}button.p{cursor:pointer;min-height:36px;padding:3px 14px;margin:0 4px 6px 0}
.b{border:0;border-radius:10px;min-height:46px;padding:8px 16px;font-weight:600;background:#14202e;color:#fff;cursor:pointer;flex:1}
.b.go{background:#1c7a3e}.b.no{background:#b3261e}.b.o{background:none;color:inherit;box-shadow:inset 0 0 0 1.5px #8794a3}.zeile{display:flex;gap:8px;margin:10px 0;flex-wrap:wrap}
button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:3px solid #1d8f8a;outline-offset:2px}
label{display:block;font-size:13.5px;font-weight:600;color:var(--g);margin:12px 0 4px}label.h{display:flex;align-items:center;gap:10px;color:inherit;min-height:40px;font-size:15px;margin:6px 0}label.h input{width:22px;height:22px;min-height:0;flex:none}
input,select,textarea{width:100%;background:var(--k);border:1px solid #8794a3;border-radius:9px;padding:10px;min-height:44px;font-size:16px}textarea{min-height:96px;line-height:1.5;resize:vertical}
.bed{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:8px;padding-bottom:8px;border-bottom:1px solid var(--l)}
.v{color:#fff;border-radius:5px;padding:0 5px 1px;font-weight:600;box-decoration-break:clone;-webkit-box-decoration-break:clone}
.H{background:#0b6464}.B{background:#6236b0}.K{background:#a8400a}.N{background:#1a56b0}.Z{background:#3f4b59}button.v{border:0;min-height:36px;padding:4px 10px;margin:0 5px 6px 0;cursor:pointer}
.m{position:sticky;bottom:76px;order:1;z-index:3;width:calc(100% - 24px);max-width:736px;margin:-60px auto 12px;background:#14202e;color:#fff;border-radius:10px;padding:13px 16px;box-shadow:0 4px 20px #0006}.m.f{background:#b3261e}
`;

class SprachschatzPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.weg = [{ seite: "anlaesse" }];
    this.d = null;
    this.ort = localStorage.getItem("sprachschatz-ort") || "";
    this.shadowRoot.addEventListener("click", (e) => {
      const el = e.target.closest("[data-a]");
      if (el && !el.disabled) this.tu(el.dataset.a, el.dataset, el);
    });
    this.shadowRoot.addEventListener("input", (e) => {
      if (e.target.dataset.live) this.vorschau();
    });
    this.shadowRoot.addEventListener("change", (e) => {
      if (!e.target.classList.contains("wo")) return;
      this.ort = e.target.value;
      localStorage.setItem("sprachschatz-ort", this.ort);
      for (const x of this.shadowRoot.querySelectorAll(".wo")) x.value = this.ort;
    });
    this.shadowRoot.addEventListener("focusin", (e) => {
      if (e.target.classList.contains("rs")) this.stimmenListe(e.target);
    });
  }
  set hass(h) {
    const erst = !this._hass;
    this._hass = h;
    if (erst) this.lade();
  }
  set narrow(n) {
    const anders = n !== this._narrow;
    this._narrow = n;
    if (anders && this.d && this.weg.length === 1) this.zeichne();
  }
  get o() { return this.weg[this.weg.length - 1]; }
  ws(typ, daten = {}) { return this._hass.callWS({ type: `sprachschatz/${typ}`, ...daten }); }

  async tu(a, w, el) {
    try {
      await this[`a_${a}`](w, el);
    } catch (e) {
      this.melde(e?.message || String(e), true);
    }
  }
  melde(text, fehler = false) {
    this.shadowRoot.querySelector(".m")?.remove();
    const m = document.createElement("div");
    m.className = fehler ? "m f" : "m";
    m.setAttribute("role", fehler ? "alert" : "status");
    m.textContent = text;
    this.shadowRoot.append(m);
    setTimeout(() => m.remove(), fehler ? 7000 : 2500);
  }
  async lade() {
    try {
      this.d = await this.ws("alles");
      const o = this.o;
      if (o.seite === "fach") o.liste = await this.ws("bausteine", { fach_id: o.fach });
      if (o.seite === "werkstatt") {
        o.liste = await this.ws("bausteine", { zustand: "entwurf" });
        o.jetzt = await this.ws("werte_jetzt");
      }
      if (o.seite === "verlauf") o.liste = await this.ws("verlauf");
      if (o.seite === "werte") o.jetzt = await this.ws("werte_jetzt");
    } catch (e) {
      this.melde(e?.message || "Sprachschatz antwortet nicht", true);
    }
    this.zeichne();
  }
  geh(ziel) { this.weg.push(ziel); return this.lade(); }

  // --- kleine Helfer ---
  anlass(id) { return this.d.anlaesse.find((a) => a.id === id); }
  fach(id) { for (const a of this.d.anlaesse) for (const f of a.faecher) if (f.id === id) return { a, f }; return {}; }
  wert(name) { return this.d.werte.find((w) => w.name === name); }
  farbe(name) { return HERKUNFT[this.wert(name)?.herkunft || "zeit"]; }
  bunt(text) { return esc(text).replace(PLATZ, (_, n, f) => `<span class="v ${this.farbe(n)}">${n}${f ? ": " + f : ""}</span>`); }
  stuecke(st) { return st.map((s) => (s.wert ? `<span class="v ${HERKUNFT[s.herkunft] || "Z"}">${esc(s.text)}</span>` : esc(s.text))).join(""); }
  deutsch(notiz) { return notiz ? `<div class="s">Auf Deutsch: „${esc(notiz)}“</div>` : ""; }
  // „Hund ist daheim: ja“ statt „hund_da ist on“
  satz(b) {
    const name = this.wert(b.wert)?.titel || b.wert[0].toUpperCase() + b.wert.slice(1);
    if (b.vergleich === "vorhanden" || b.vergleich === "fehlt") return `${name} ${VERGLEICH[b.vergleich]}`;
    if (["ist", "ist_nicht"].includes(b.vergleich) && this.istWetter(b.wert)) return `${name} ${VERGLEICH[b.vergleich]} ${this.sollWort(b).replaceAll("; ", " oder ")}`;
    if (b.soll === "on" || b.soll === "off") return `${name}: ${(b.soll === "on") === (b.vergleich === "ist") ? "ja" : "nein"}`;
    const soll = Array.isArray(b.soll) ? b.soll.join(b.vergleich === "zwischen" ? " und " : " oder ") : b.soll;
    return `${name} ${VERGLEICH[b.vergleich]} ${soll}`;
  }
  istWetter(name) { return this.wert(name)?.umwandler === "wetter"; }
  // gespeicherter Vergleichswert -> was im Feld steht, und zurück
  sollWort(b) {
    const l = Array.isArray(b.soll) ? b.soll : [b.soll ?? ""];
    if (this.istWetter(b.wert)) return Object.keys(LAGEN).find((k) => gleich(LAGEN[k], l)) || l.map((x) => this.d.wetter[x] || x).join("; ");
    return l.map((x) => ({ on: "ja", off: "nein" })[x] || x).join("; ");
  }
  sollCode(name, teile) {
    if (!this.istWetter(name)) return teile.map((x) => ({ ja: "on", nein: "off" })[x.toLowerCase()] || x);
    return [...new Set(teile.flatMap((x) => {
      const k = x.toLowerCase();
      const lage = Object.keys(LAGEN).find((l) => l.toLowerCase() === k);
      if (lage) return LAGEN[lage];
      const code = Object.keys(this.d.wetter).find((c) => c === k || this.d.wetter[c] === k);
      if (!code) throw new Error(`Das Wetter „${x}“ kenne ich nicht. Möglich sind: ${Object.keys(LAGEN).join(", ")}, ${Object.values(this.d.wetter).join(", ")}`);
      return [code];
    }))];
  }
  titel(name) { return this.wert(name)?.titel || name[0].toUpperCase() + name.slice(1); }
  // Technische Gründe in Klartext
  grund(g) {
    const m = /^Bedingung „(.+)“ passt nicht$/.exec(g);
    if (m) return `Passt gerade nicht: ${this.titel(m[1])}`;
    const f = /^„(.+)“ fehlt$/.exec(g);
    return f ? `Dafür fehlt gerade: ${this.titel(f[1])}` : g;
  }
  // Was ein Wert gerade liefert
  jetztText(w, j) {
    if (w.art === "mitgegeben") return "Kommt erst mit der Ansage, zum Beispiel vom Heimkommen";
    if (w.art === "nachrichten") return j.formen.eine.startsWith("(") ? "Gerade keine passende Meldung, oder die Quelle antwortet nicht" : `„${j.formen.eine}“`;
    const quellen = w.quelle.split(",").map((x) => x.trim()).filter(Boolean);
    const weg = quellen.filter((q) => !this._hass.states[q]);
    if (weg.length) return `Diese Entität gibt es nicht: ${weg.join(", ")}`;
    if (w.art === "kalender") {
      if (j.roh === null) return "Der Kalender antwortet gerade nicht";
      if (j.roh === "[]") return "Heute steht nichts im Kalender";
    }
    if (w.art === "regen" && j.roh === null) return "Kein Regen oder Schnee in Sicht";
    if (j.roh === null) return "Diese Entität liefert gerade nichts";
    if (j.roh === "on" || j.roh === "off") return j.roh === "on" ? "ja" : "nein";
    const formen = Object.entries(j.formen);
    const gut = formen.filter(([, x]) => !x.startsWith("("));
    return (gut.length ? gut : formen).map(([f, t]) => `${f ? f + ": " : ""}„${t}“`).join(" · ");
  }
  alleWerte() { return [...this.d.werte.map((w) => w.name), ...this.d.zeitwerte]; }
  // Ein gespeicherter Wert, den die Liste gerade nicht kennt, bleibt wählbar und geht nicht still verloren
  auswahl(id, liste, gewaehlt, extra = "") {
    if (gewaehlt && !liste.some((x) => (Array.isArray(x) ? x[0] : x) === gewaehlt)) liste = [...liste, [gewaehlt, `${gewaehlt} (gerade nicht da)`]];
    return `<select id="${id}" ${extra}>${liste.map((x) => { const [v, t] = Array.isArray(x) ? x : [x, x]; return `<option value="${esc(v)}" ${v === gewaehlt ? "selected" : ""}>${esc(t)}</option>`; }).join("")}</select>`;
  }
  // Auswahl, wo eine Hörprobe erklingt. `leer` benennt die Vorgabe ohne Box
  wo(leer) {
    const boxen = this.entitaeten(["assist_satellite"]).map(([e, n]) => [e, n.replace(/ Assist[- ]Satellit(e)?$/i, "")]);
    const lautsprecher = Object.values(this.d.einstellungen.boxen || {}).filter((e) => e.startsWith("media_player."));
    for (const e of new Set(lautsprecher)) boxen.push([e, this._hass.states[e]?.attributes.friendly_name || e]);
    return `<label>Wo anspielen${this.auswahl("", [["", leer], ...boxen], this.ort, 'class="wo"')}</label>`;
  }
  entitaeten(domains) { return Object.keys(this._hass.states).filter((e) => domains.includes(e.split(".")[0])).sort().map((e) => [e, this._hass.states[e].attributes.friendly_name || e]); }
  feld(id) { return this.shadowRoot.getElementById(id); }
  bedingungen(liste) {
    return `<div id="beds">${liste.map((b) => this.bedZeile(b)).join("")}</div><button class="b o" data-a="bedNeu">Bedingung hinzufügen</button>`;
  }
  bedZeile(b) {
    const soll = this.sollWort(b);
    return `<div class="bed" data-extra="${esc(JSON.stringify({ name: b.name, ausser_rolle: b.ausser_rolle }))}">${this.auswahl("", this.alleWerte(), b.wert, 'class="bw" aria-label="Wert"')}${this.auswahl("", Object.entries(VERGLEICH), b.vergleich, 'class="bv" aria-label="Vergleich"')}<input class="bs" value="${esc(soll)}" placeholder="ja, Regen, 20 … mehrere mit ;" aria-label="Vergleichswert"><button class="b o" data-a="bedWeg">Entfernen</button></div>`;
  }
  liesBedingungen() {
    return [...this.shadowRoot.querySelectorAll(".bed")].map((z) => {
      const vergleich = z.querySelector(".bv").value;
      const roh = z.querySelector(".bs").value.trim();
      const teile = roh.split(";").map((s) => s.trim()).filter(Boolean);
      const b = { ...JSON.parse(z.dataset.extra), wert: z.querySelector(".bw").value, vergleich };
      if (vergleich !== "vorhanden" && vergleich !== "fehlt") {
        const l = this.sollCode(b.wert, teile);
        b.soll = l.length > 1 ? l : (l[0] ?? "");
      }
      return b;
    });
  }

  // --- Seiten ---
  zeichne() {
    if (!this.d) return;
    const o = this.o;
    const [titel, rechts, inhalt] = this[`s_${o.seite}`](o);
    const haupt = this.weg[0].seite;
    const reiter = [["anlaesse", "Anlässe"], ["werkstatt", "Werkstatt"], ["werte", "Werte"], ["verlauf", "Verlauf"]];
    const links = this.weg.length > 1 ? `<button data-a="zurueck" aria-label="Zurück">‹</button>` : this._narrow ? `<button data-a="menue" aria-label="Menü">☰</button>` : "";
    this.shadowRoot.innerHTML = `<style>${STIL}</style><header>${links}<h1>${esc(titel)}</h1><span>${esc(rechts)}</span></header><main>${inhalt}</main><nav>${reiter.map(([s, t]) => `<button data-a="reiter" data-s="${s}" class="${s === haupt ? "an" : ""}">${t}</button>`).join("")}</nav>`;
    if (o.seite === "baustein") this.vorschau();
  }
  s_anlaesse() {
    const alle = this.d.anlaesse;
    const frei = alle.flatMap((a) => a.faecher).reduce((n, f) => n + (f.zahlen.freigegeben || 0), 0);
    const karten = alle.map((a) => {
      const n = a.faecher.reduce((x, f) => x + (f.zahlen.freigegeben || 0), 0);
      const wenig = a.faecher.some((f) => (f.zahlen.freigegeben || 0) < 4);
      const p = !a.aktiv ? '<span class="p">aus</span>' : !n ? '<span class="p">leer</span>' : wenig ? '<span class="p w">wenig Auswahl</span>' : '<span class="p go">aktiv</span>';
      return `<button class="k" data-a="anlass" data-id="${esc(a.id)}"><div class="r"><b>${esc(a.name)}</b>${p}</div><div class="s">${a.faecher.length} ${a.faecher.length === 1 ? "Fach" : "Fächer"} · ${n} freigegeben · ${a.zuletzt ? "zuletzt " + esc(zeit(a.zuletzt)) : "noch nie gesagt"}</div></button>`;
    }).join("");
    const leer = `<div class="k"><b>Noch leer</b><p class="s">Lies in der Werkstatt ein Paket ein oder lege hier den ersten Anlass an.</p></div>`;
    return ["Sprachschatz", `${frei} Bausteine`, `${karten || leer}<div class="zeile"><button class="b" data-a="anlassNeu">Neuer Anlass</button><button class="b o" data-a="einstellungen">Einstellungen</button></div>`];
  }
  s_anlass(o) {
    const a = this.anlass(o.id);
    const entwuerfe = a.faecher.reduce((n, x) => n + (x.zahlen.entwurf || 0), 0);
    const f = a.faecher.map((x, i) => `<button class="k" data-a="fach" data-id="${esc(x.id)}"><div class="r"><b>${i + 1} ${esc(x.name)}</b><span class="p ${x.pflicht ? "" : "o"}">${x.pflicht ? "Pflicht" : x.chance < 100 ? `Chance ${Math.round(x.chance)} %` : "wenn möglich"}</span></div><div class="s">${x.zahlen.freigegeben || 0} freigegeben, ${x.zahlen.entwurf || 0} Entwürfe${x.bedingungen.length ? " · nur wenn " + esc(x.bedingungen.map((b) => this.satz(b)).join(", ")) : ""}</div></button>`).join("");
    const ruhe = a.ruhe.map((b) => `<span class="p">${esc(b.name || this.satz(b))}</span>`).join(" ") || '<span class="s">nie</span>';
    return [a.name, a.aktiv ? "aktiv" : "aus", `${a.beschreibung ? `<p class="s">${esc(a.beschreibung)}</p>` : ""}${f}<div class="zeile"><button class="b" data-a="probe" data-id="${esc(a.id)}">Probe</button><button class="b o" data-a="fachNeu" data-id="${esc(a.id)}">Fach hinzufügen</button></div>${entwuerfe ? `<div class="zeile"><button class="b go" data-a="alleFrei" data-id="${esc(a.id)}">Alle Entwürfe freigeben</button></div>` : ""}<h2>Schweigen bei</h2><p>${ruhe}</p>${a.fuer_andere ? '<p class="s">Hören andere: Private Werte bleiben gesperrt.</p>' : ""}${a.antworten.length ? `<h2>Mögliche Antworten</h2><p>${a.antworten.map((x) => `<span class="p o">${esc(x.id)}</span>`).join(" ")}</p>` : ""}<h2>An der Box ausprobieren</h2><p class="s">Spricht wirklich, mit freigegebenen Sätzen.</p>${this.wo(`in deinem Raum: ${this.boxName()}`)}${o.box ? `<div class="k">${o.box}</div>` : ""}<div class="zeile"><button class="b" data-a="anDieBox" data-id="${esc(a.id)}">${a.antworten.length ? "Frage stellen" : "Jetzt sprechen"}</button></div><div class="zeile"><button class="b o" data-a="anlassAendern" data-id="${esc(a.id)}">Anlass ändern</button><button class="b o" data-a="schalten" data-id="${esc(a.id)}">${a.aktiv ? "Ausschalten" : "Einschalten"}</button></div>`];
  }
  s_anlassForm(o) {
    const a = o.id ? this.anlass(o.id) : { name: "", beschreibung: "", sprache: "de", tts: "", stimme: "", ruhe: [], pause_min: 0, fuer_andere: false, antworten: [], nachfrage: "" };
    return [o.id ? "Anlass ändern" : "Neuer Anlass", "", `<label for="name">Name</label><input id="name" value="${esc(a.name)}"><label for="beschreibung">Beschreibung</label><input id="beschreibung" value="${esc(a.beschreibung)}"><label for="sprache">Sprache</label>${this.auswahl("sprache", [["de", "Deutsch"], ["hr-HR", "Kroatisch"], ["en-GB", "Englisch, britisch"]], a.sprache)}<label for="tts">Sprachausgabe</label>${this.auswahl("tts", [["", "wie das Haus"], ...this.entitaeten(["tts"])], a.tts)}<label for="stimme">Stimme</label><input id="stimme" value="${esc(a.stimme)}"><label for="pause_min">Mindestpause in Minuten</label><input id="pause_min" type="number" min="0" value="${a.pause_min}"><label class="h"><input type="checkbox" id="fuer_andere" ${a.fuer_andere ? "checked" : ""}>Hören andere: nichts Privates sagen</label><h2>Antworten</h2><p class="s">Nur für Fragen. Eine Zeile je Antwort: Name, Doppelpunkt, dann was man sagen kann, mit Strichpunkt getrennt.</p><textarea id="antworten" aria-label="Antworten" placeholder="ja: ja; ja bitte; gern">${esc(a.antworten.map((x) => `${x.id}: ${x.saetze.join("; ")}`).join("\n"))}</textarea><label for="nachfrage">Einmal nachfragen, wenn unklar</label><input id="nachfrage" value="${esc(a.nachfrage)}" placeholder="leer lassen, dann nicht"><h2>Schweigen, wenn eines davon zutrifft</h2>${this.bedingungen(a.ruhe)}<div class="zeile"><button class="b go" data-a="anlassSpeichern">Speichern</button></div>`];
  }
  s_fach(o) {
    const { a, f } = this.fach(o.fach);
    const namen = { freigegeben: "Freigegeben", entwurf: "Entwürfe", abgelehnt: "Abgelehnt" };
    const teile = Object.keys(namen).map((z) => {
      const l = o.liste.filter((b) => b.zustand === z);
      return l.length ? `<h2>${namen[z]} (${l.length})</h2>${l.map((b) => `<button class="k" data-a="baustein" data-id="${b.id}"><div style="line-height:1.6">${this.bunt(b.text)}</div>${this.deutsch(b.notiz)}<div class="s">${b.rolle ? `Rolle ${esc(b.rolle)} · ` : ""}${b.bedingungen.length ? "nur wenn " + esc(b.bedingungen.map((x) => this.satz(x)).join(", ")) + " · " : ""}${b.gesagt ? b.gesagt + " mal gesagt" : "noch nie gesagt"}</div></button>`).join("")}` : "";
    }).join("");
    return [f.name, a.name, `<div class="zeile"><button class="b" data-a="bausteinNeu">Neuer Baustein</button><button class="b o" data-a="fachAendern">Fach ändern</button></div>${teile || '<p class="s">Noch kein Baustein.</p>'}`];
  }
  s_fachForm(o) {
    const f = o.fach ? this.fach(o.fach).f : { name: "", pflicht: false, chance: 100, sperre_tage: 3, notsatz: "", notiz: "", bedingungen: [], reihenfolge: this.anlass(o.anlass).faecher.length + 1 };
    return [o.fach ? "Fach ändern" : "Neues Fach", "", `<label for="name">Name</label><input id="name" value="${esc(f.name)}"><label for="reihenfolge">Platz in der Ansage</label><input id="reihenfolge" type="number" min="1" value="${f.reihenfolge}"><label class="h"><input type="checkbox" id="pflicht" ${f.pflicht ? "checked" : ""}>Pflicht: kommt immer</label><label for="chance">Sonst Chance in Prozent</label><input id="chance" type="number" min="0" max="100" value="${f.chance}"><label for="sperre_tage">Tage, bis ein Satz wiederkommen darf</label><input id="sperre_tage" type="number" min="0" step="0.5" value="${f.sperre_tage}"><label for="notsatz">Notsatz für Pflichtfächer</label><input id="notsatz" value="${esc(f.notsatz)}">${this.anlass(o.anlass || this.fach(o.fach).a.id).sprache.startsWith("de") ? `<input id="notiz" type="hidden" value="${esc(f.notiz)}">` : `<label for="notiz">Notsatz auf Deutsch</label><input id="notiz" value="${esc(f.notiz)}">`}<h2>Nur, wenn alles davon zutrifft</h2>${this.bedingungen(f.bedingungen)}<div class="zeile"><button class="b go" data-a="fachSpeichern">Speichern</button></div>`];
  }
  s_baustein(o) {
    const b = o.b;
    const knoepfe = this.alleWerte().flatMap((n) => {
      const formen = this.d.umwandler[this.wert(n)?.umwandler] || [""];
      return formen.map((f) => `<button class="v ${this.farbe(n)}" data-a="einfuegen" data-w="${n}${f ? ":" + f : ""}">${n}${f ? ": " + f : ""}</button>`);
    }).join("");
    const rollen = [["", "Haus"], ...this.d.einstellungen.rollen.map((r) => [r.id, r.name])];
    if (b.rolle && !rollen.some(([r]) => r === b.rolle)) rollen.push([b.rolle, b.rolle]);
    const fremd = !this.fach(b.fach_id).a.sprache.startsWith("de");
    return ["Baustein", this.fach(b.fach_id).f.name, `<label for="text">Text</label><textarea id="text" data-live="1">${esc(b.text)}</textarea><div class="k" id="vor" style="line-height:1.6"></div><label for="notiz">${fremd ? "Übersetzung auf Deutsch" : "Notiz"}</label><input id="notiz" value="${esc(b.notiz)}"><details><summary style="min-height:40px;cursor:pointer">Wert einfügen</summary>${knoepfe}</details><h2>Nur sagen, wenn</h2>${this.bedingungen(b.bedingungen)}<label for="ton">Ton</label><input id="ton" value="${esc(b.ton)}" placeholder="zum Beispiel frech"><label for="rolle">Wer spricht</label>${this.auswahl("rolle", rollen, b.rolle)}<label for="gewicht">Wie oft</label>${this.auswahl("gewicht", [["0.5", "selten"], ["1", "normal"], ["2", "oft"], ["4", "sehr oft"], ...([0.5, 1, 2, 4].includes(b.gewicht) ? [] : [[String(b.gewicht), `Gewicht ${b.gewicht}`]])], String(b.gewicht))}<label for="zustand">Zustand</label>${this.auswahl("zustand", [["freigegeben", "Freigegeben"], ["entwurf", "Entwurf"], ["abgelehnt", "Abgelehnt"]], b.zustand)}${this.wo("auf diesem Gerät")}<div class="zeile"><button class="b o" data-a="hoerText">Anhören</button><button class="b go" data-a="bausteinSpeichern">Speichern</button></div>`];
  }
  s_werkstatt(o) {
    const paket = `<h2>Paket</h2><p class="s">Ein Paket ist eine Datei mit Bausteinen, zum Beispiel von Claude. Neues kommt als Entwurf herein, Vorhandenes bleibt unverändert.</p><div class="zeile"><button class="b o" data-a="paketLaden">Paket einlesen</button><button class="b o" data-a="paketHolen">Alles sichern</button></div>`;
    const b = o.liste[0];
    if (!b) return ["Werkstatt", "nichts offen", `<div class="k"><b>Alles durchgesehen</b><p class="s">Es wartet kein Entwurf auf dich.</p></div>${paket}`];
    const { a, f } = this.fach(b.fach_id);
    return ["Werkstatt", `noch ${o.liste.length}`, `<p class="s">${esc(a.name)} · ${esc(f.name)}${b.ton ? " · " + esc(b.ton) : ""}${b.rolle ? " · Rolle " + esc(b.rolle) : ""}</p><div class="k"><div class="big">${this.bunt(b.text)}</div>${this.deutsch(b.notiz)}${b.bedingungen.length ? `<p>${b.bedingungen.map((x) => `<span class="p o">nur wenn ${esc(this.satz(x))}</span>`).join(" ")}</p>` : ""}</div>${b.text.includes("{") ? `<div class="k"><div class="s">So klingt es</div>${esc(this.mitWerten(b.text, o.jetzt))}${this.nurBeispiel(b.text, o.jetzt)}</div>` : ""}${this.wo("auf diesem Gerät")}<div class="zeile"><button class="b o" data-a="hoer" data-n="${esc(a.id)}" data-r="${esc(b.rolle)}" data-t="${esc(this.mitWerten(b.text, o.jetzt))}">Anhören</button><button class="b o" data-a="baustein" data-id="${b.id}">Ändern</button></div><div class="zeile"><button class="b no" data-a="urteil" data-id="${b.id}" data-z="abgelehnt">Weg damit</button><button class="b go" data-a="urteil" data-id="${b.id}" data-z="freigegeben">Behalten</button></div>${paket}`];
  }
  s_werte(o) {
    const karten = this.d.werte.map((w) => {
      const j = o.jetzt[w.name];
      return `<button class="k" data-a="wertForm" data-n="${esc(w.name)}"><div class="r"><b><span class="v ${HERKUNFT[w.herkunft]}">${esc(w.name)}</span></b><span class="s">${esc(w.titel)}${w.privat ? " · privat" : ""}</span></div><div class="s">${esc(this.jetztText(w, j))}</div></button>`;
    }).join("");
    return ["Werte", `${this.d.werte.length} eingerichtet`, `<p class="s">So klingen die Platzhalter gerade jetzt. Uhrzeit, Wochentag, Datum und Tageszeit gibt es immer.</p>${karten}<div class="zeile"><button class="b" data-a="wertForm" data-n="">Neuer Wert</button></div>`];
  }
  s_wertForm(o) {
    const w = this.wert(o.name) || { name: "", titel: "", art: "zustand", quelle: "", attribut: "", umwandler: "text", herkunft: "haus", privat: false };
    const arten = { zustand: "Zustand einer Entität", attribut: "Attribut einer Entität", seit: "Minuten seit der letzten Änderung", kalender: "Termine aus Kalendern", regen: "Beginn des nächsten Regens", vorhersage: "Wettervorhersage für heute und morgen", nachrichten: "Schlagzeilen aus dem Internet (RSS)", mitgegeben: "Kommt von der Automation" };
    return [o.name || "Neuer Wert", "", `<label for="name">Name des Platzhalters</label><input id="name" value="${esc(w.name)}" ${o.name ? "disabled" : ""}><label for="titel">Beschreibung</label><input id="titel" value="${esc(w.titel)}"><label for="art">Woher</label>${this.auswahl("art", this.d.wert_arten.map((a) => [a, arten[a] || a]), w.art)}<label for="quelle">Entität oder Adresse, auch mehrere mit Beistrich</label><input id="quelle" list="ents" value="${esc(w.quelle)}"><datalist id="ents">${Object.keys(this._hass.states).sort().map((e) => `<option value="${esc(e)}">`).join("")}</datalist><label for="attribut">Attribut (bei der Vorhersage: hoch, tief, zustand, wind, regenmenge, morgen_hoch, morgen_tief, morgen_zustand)</label><input id="attribut" value="${esc(w.attribut)}"><label for="umwandler">Umwandler</label>${this.auswahl("umwandler", Object.keys(this.d.umwandler), w.umwandler)}<label for="herkunft">Farbe</label>${this.auswahl("herkunft", [["haus", "Haus und Wetter"], ["homebrain", "HomeBrain"], ["kalender", "Kalender"], ["nachrichten", "Nachrichten"], ["zeit", "Zeit, berechnet"]], w.herkunft)}<label class="h"><input type="checkbox" id="privat" ${w.privat || (!o.name && w.art === "kalender") ? "checked" : ""}>Privat: nie sagen, wenn andere zuhören</label><div class="zeile"><button class="b go" data-a="wertSpeichern">Speichern</button></div>`];
  }
  s_verlauf(o) {
    const karten = o.liste.map((v) => `<div class="k"><div class="r"><b>${esc(zeit(v.zeit))}</b><span class="s">${esc(this.anlass(v.anlass_id)?.name || v.anlass_id)}</span></div>${v.gesprochen ? `<p>„${esc(v.text)}“</p>${this.deutsch(v.notiz)}<div class="zeile" style="margin:0"><button class="p o" data-a="bewerte" data-b="${v.bausteine.join()}" data-u="mehr">Mehr davon</button><button class="p o" data-a="bewerte" data-b="${v.bausteine.join()}" data-u="weniger">Weniger</button>${v.bausteine.length === 1 ? `<button class="p o" data-a="bewerte" data-b="${v.bausteine.join()}" data-u="nie">Nie wieder</button>` : ""}</div>` : `<p class="s">Nicht gesprochen: ${esc(v.grund)}</p>`}</div>`).join("");
    return ["Verlauf", "", karten || '<div class="k"><b>Noch nichts gesagt</b></div>'];
  }
  s_probe(o) {
    const a = this.anlass(o.id);
    const rollen = [["", "Haus"], ...this.d.einstellungen.rollen.map((r) => [r.id, r.name])];
    const e = o.ergebnis;
    const teile = e ? e.teile.map((t) => `<div class="k"><div class="s">${esc(t.name)}</div>${t.text ? `<div style="line-height:1.6">${this.stuecke(t.stuecke)}</div>${this.deutsch(t.notiz)}` : `<div class="s">${esc(this.grund(t.grund))}</div>`}${t.grund === "Notsatz" ? '<div class="s">Notsatz, weil kein anderer Satz freigegeben ist oder passt</div>' : ""}</div>`).join("") : "";
    const weg = e ? e.teile.flatMap((t) => t.kandidaten.filter((k) => k.grund).map((k) => `<li>${this.bunt(k.text)}<br><span class="s">${esc(this.grund(k.grund))}</span></li>`)).join("") : "";
    const zeilen = this.d.werte.map((w) => {
      const id = `w_${w.name}`, v = o.werte[w.name] ?? "", d = `data-wert="${esc(w.name)}"`;
      const roh = o.jetztWerte?.[w.name]?.roh;
      const feld = w.art === "nachrichten" ? `<textarea id="${id}" ${d} placeholder="wie jetzt, sonst eine Schlagzeile je Zeile">${esc(v)}</textarea>` : w.art === "kalender" ? `<textarea id="${id}" ${d} placeholder="wie jetzt, sonst eine Zeile je Termin: 9:30 Zahnarzt">${esc(v)}</textarea>`
        : w.umwandler === "ab_wann" || w.umwandler === "uhrzeit" ? `<input id="${id}" ${d} type="time" value="${esc(v)}">`
        : w.umwandler === "wetter" ? this.auswahl(id, [["", "wie jetzt"], ...Object.entries(this.d.wetter)], v, d)
        : roh === "on" || roh === "off" ? this.auswahl(id, [["", "wie jetzt"], ["on", "ja"], ["off", "nein"]], v, d)
        : `<input id="${id}" ${d} value="${esc(v)}" placeholder="${w.umwandler === "dauer" ? "wie jetzt, sonst Minuten" : "wie jetzt"}">`;
      return `<label for="${id}">${esc(w.titel || w.name)}</label>${feld}`;
    }).join("");
    return ["Probe", a.name, `<label for="jetzt">Stell dir vor, es ist</label><input id="jetzt" type="datetime-local" value="${esc(o.jetzt)}"><label for="prolle">Wer spricht</label>${this.auswahl("prolle", rollen, o.rolle)}<label class="h"><input type="checkbox" id="entwuerfe" ${o.entwuerfe ? "checked" : ""}>Auch Entwürfe mitnehmen</label><details ${o.offen ? "open" : ""} id="mehr"><summary style="min-height:40px;padding-top:10px;cursor:pointer">Andere Werte annehmen</summary>${zeilen}</details>${this.wo("auf diesem Gerät")}<div class="zeile"><button class="b" data-a="wuerfeln">${e ? "Neu würfeln" : "Ansage bauen"}</button><button class="b o" data-a="beispiel">Beispielwerte</button>${e?.text ? `<button class="b o" data-a="hoer" data-n="${esc(a.id)}" data-r="${esc(o.rolle)}" data-t="${esc(e.text)}">Anhören</button>` : ""}</div>${teile}${weg ? `<details><summary style="min-height:40px;cursor:pointer">Was nicht infrage kam</summary><ul>${weg}</ul></details>` : ""}`];
  }
  s_einstellungen() {
    const e = this.d.einstellungen;
    const boxen = [["", "keine"], ...this.entitaeten(["assist_satellite", "media_player"])];
    const zeile = (raum, box) => `<div class="bed box"><input class="xr" value="${esc(raum)}" placeholder="Raum, wie die Entität ihn nennt" aria-label="Raum">${this.auswahl("", boxen, box, 'class="xb" aria-label="Box"')}</div>`;
    return ["Einstellungen", "", `<h2>Wo gesprochen wird</h2><label for="raum_quelle">Entität, die den Raum nennt</label><input id="raum_quelle" list="ents" value="${esc(e.raum_quelle)}"><datalist id="ents">${this.entitaeten(["sensor", "input_select", "input_text"]).map(([x]) => `<option value="${esc(x)}">`).join("")}</datalist><label>Box je Raum</label>${[...Object.entries(e.boxen), ["", ""], ["", ""]].map(([r, b]) => zeile(r, b)).join("")}<label for="standard_box">Sonst</label>${this.auswahl("standard_box", boxen, e.standard_box)}<h2>Stimme zum Anhören und für Lautsprecher</h2><label for="tts">Sprachausgabe</label>${this.auswahl("tts", [["", "keine"], ...this.entitaeten(["tts"])], e.tts)}<label for="stimme">Stimme</label><input id="stimme" value="${esc(e.stimme)}"><h2>Schlagzeilen aussortieren</h2><label for="sperrwoerter">Meldungen mit diesen Wörtern kommen nie vor, mit Beistrich getrennt</label><textarea id="sperrwoerter">${esc(e.sperrwoerter.join(", "))}</textarea><h2>Rollen</h2><datalist id="stimmen"></datalist><p class="s">Eine Rolle, zum Beispiel ein Butler, hat eigene Bausteine und eine eigene Stimme.</p>${e.rollen.map((r) => this.rolleForm(r)).join("")}<div id="neueRollen"></div><button class="b o" data-a="rolleNeu">Rolle hinzufügen</button><div class="zeile"><button class="b go" data-a="einstellungenSpeichern">Speichern</button></div>`];
  }

  rolleForm(r) {
    const w = r.wenn || { wert: "", soll: "on" };
    return `<div class="k rolle" data-id="${esc(r.id)}"><label>Name<input class="rn" value="${esc(r.name)}"></label><label>Sprachausgabe${this.auswahl("", [["", "wie das Haus"], ...this.entitaeten(["tts"])], r.tts || "", 'class="rt"')}</label><label>Stimme<input class="rs" list="stimmen" value="${esc(r.stimme)}" placeholder="antippen, dann erscheint die Liste"></label><label>Sprechweise (kann nicht jede Sprachausgabe)<textarea class="ri" maxlength="1500" placeholder="zum Beispiel: tief, gemächlich, trockener Humor">${esc(r.sprechweise || "")}</textarea></label><label>Tempo (1 ist normal)<input class="rt2" type="number" min="0.5" max="2" step="0.05" value="${esc(String(r.tempo ?? 1))}"></label><label>Stimme tiefer machen, in Prozent<input class="rh" type="number" min="0" max="20" step="1" value="${esc(String(r.tiefer ?? 0))}"></label><label>Aussprache${this.auswahl("", [["", "wie der Anlass"], ["de", "Deutsch"], ["en-GB", "Englisch, britisch"], ["hr-HR", "Kroatisch"]], r.sprache || "", 'class="rl"')}</label><label>Spricht, solange dieser Wert „ja“ ist${this.auswahl("", [["", "nur auf Befehl"], ...this.d.werte.map((x) => [x.name, x.titel || x.name])], w.wert, 'class="rw"')}</label><label class="h"><input type="checkbox" class="ra" ${r.fuer_andere ? "checked" : ""}>Spricht vor Gästen: nichts Privates sagen</label>${this.wo("auf diesem Gerät")}<div class="zeile"><button class="b o" data-a="rolleHoeren">Stimme anhören</button><button class="b o" data-a="rolleWeg">Rolle entfernen</button></div></div>`;
  }

  // --- Vorschau und Ton ---
  mitWerten(text, jetzt) {
    const z = new Date();
    const fest = { uhrzeit: z.toLocaleTimeString("de-AT", { hour: "2-digit", minute: "2-digit" }), wochentag: z.toLocaleDateString("de-AT", { weekday: "long" }), datum: z.toLocaleDateString("de-AT", { day: "numeric", month: "long" }), tageszeit: "Tag" };
    return text.replace(PLATZ, (ganz, n, f, pos) => {
      const t = jetzt?.[n]?.formen?.[f || ""] ?? fest[n];
      const s = !t || t.startsWith("(") ? jetzt?.[n]?.beispiel?.[f || ""] || "…" : t;
      return pos === 0 || /[.!?]\s+$/.test(text.slice(0, pos)) ? s[0].toUpperCase() + s.slice(1) : s;
    });
  }
  nurBeispiel(text, jetzt) {
    const fehlt = [...new Set([...text.matchAll(PLATZ)].filter(([, n, f]) => jetzt?.[n] && jetzt[n].formen[f || ""]?.startsWith("(")).map(([, n]) => this.titel(n)))];
    return fehlt.length ? `<div class="s">Mit Beispiel für: ${esc(fehlt.join(", "))}. Im Alltag bleibt der Satz dann weg.</div>` : "";
  }
  async vorschau() {
    if (!this.feld("vor")) return;
    this.o.jetzt ??= await this.ws("werte_jetzt");
    const v = this.feld("vor");
    if (!v) return;
    const text = this.feld("text").value;
    const fremd = [...text.matchAll(PLATZ)].map((m) => m[1]).filter((n) => !this.alleWerte().includes(n));
    v.innerHTML = !text ? '<span class="s">Hier erscheint die Vorschau.</span>' : fremd.length ? `Diesen Wert gibt es nicht: ${esc(fremd.join(", "))}` : esc(this.mitWerten(text, this.o.jetzt)) + this.nurBeispiel(text, this.o.jetzt);
  }
  // Stimme wie beim echten Sprechen: Rolle vor Anlass vor Haus
  async a_hoer({ t, n, r: rollenId }) {
    const a = this.anlass(n);
    const rolle = this.d.einstellungen.rollen.find((x) => x.id === rollenId);
    const e = [rolle, a].find((x) => x?.tts) || this.d.einstellungen;
    if (!e.tts) throw new Error("Wähle zuerst in den Einstellungen eine Sprachausgabe");
    return this.spiele({ ...e, sprache: rolle?.sprache || a?.sprache || "de" }, t);
  }
  async spiele({ tts, stimme, sprechweise, tempo, tiefer, sprache }, text) {
    const pfad = await this.ws("hoeren", { tts, text, sprache: sprache || "de", stimme: stimme || "", sprechweise: sprechweise || "", tempo: tempo || 1, tiefer: tiefer || 0, ziel: this.ort });
    if (pfad) await new Audio(pfad).play();
  }
  async a_hoerText() { return this.a_hoer({ n: this.fach(this.o.b.fach_id).a.id, r: this.feld("rolle").value, t: this.mitWerten(this.feld("text").value, await this.ws("werte_jetzt")) }); }

  // --- Handlungen ---
  a_zurueck() { this.weg.pop(); return this.lade(); }
  a_menue() { this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true })); }
  a_reiter({ s }) { this.weg = [{ seite: s }]; return this.lade(); }
  a_anlass({ id }) { return this.geh({ seite: "anlass", id }); }
  a_anlassNeu() { return this.geh({ seite: "anlassForm" }); }
  a_anlassAendern({ id }) { return this.geh({ seite: "anlassForm", id }); }
  a_einstellungen() { return this.geh({ seite: "einstellungen" }); }
  a_fach({ id }) { return this.geh({ seite: "fach", fach: id }); }
  a_fachNeu({ id }) { return this.geh({ seite: "fachForm", anlass: id }); }
  a_fachAendern() { return this.geh({ seite: "fachForm", fach: this.o.fach }); }
  a_wertForm({ n }) { return this.geh({ seite: "wertForm", name: n }); }
  async a_probe({ id }) {
    const frei = this.anlass(id).faecher.some((f) => f.zahlen.freigegeben);
    return this.geh({ seite: "probe", id, werte: {}, rolle: "", jetzt: "", entwuerfe: !frei, jetztWerte: await this.ws("werte_jetzt") });
  }
  async a_alleFrei({ id }) {
    const n = await this.ws("freigeben", { anlass_id: id });
    await this.lade();
    this.melde(n ? `${n} Sätze freigegeben` : "Übrig sind nur Sätze für eigene Rollen, die gibst du in der Werkstatt frei");
  }
  a_beispiel() {
    const o = this.o;
    const nach = { wetter: "rainy", grad: "4", dauer: "90", ab_wann: "15:00", uhrzeit: "09:30", zahl: "3", meldungen: "Tiergarten zeigt Nachwuchs\nNeue Ausstellung eröffnet" };
    this.liesProbe();
    for (const w of this.d.werte) if (!o.werte[w.name]) o.werte[w.name] = w.art === "kalender" ? (/m(ue|ü)ll/i.test(w.name) ? "Restmüll" : /feiertag/i.test(w.name) ? "" : "9:30 Zahnarzt\n17:00 Einkaufen") : nach[w.umwandler] || "";
    o.offen = true;
    return this.wuerfle();
  }
  // Eingabe -> Wert, wie ihn der Kern erwartet
  probeWert(w, v) {
    if (w.art === "nachrichten") return v.split("\n").map((z) => z.trim()).filter(Boolean);
    if (w.art === "kalender" || w.umwandler === "ab_wann" || w.umwandler === "uhrzeit") {
      const t = this.o.jetzt ? new Date(this.o.jetzt) : new Date();
      const tag = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
      if (w.art !== "kalender") return `${tag}T${v}:00`;
      return v.split("\n").map((z) => z.trim()).filter(Boolean).map((z) => {
        const m = /^(\d{1,2})[:.](\d{2})\s+(.+)$/.exec(z);
        return m ? { titel: m[3], beginn: `${tag}T${m[1].padStart(2, "0")}:${m[2]}:00`, ganztags: false } : { titel: z, beginn: tag, ganztags: true };
      });
    }
    return ["grad", "dauer", "zahl"].includes(w.umwandler) ? v.replace(",", ".") : v;
  }
  a_baustein({ id }) { return this.geh({ seite: "baustein", b: this.o.liste.find((b) => b.id === Number(id)) }); }
  a_bausteinNeu() { return this.geh({ seite: "baustein", b: { fach_id: this.o.fach, text: "", bedingungen: [], ton: "", rolle: "", gewicht: 1, zustand: "freigegeben" } }); }
  a_bedNeu() { this.feld("beds").insertAdjacentHTML("beforeend", this.bedZeile({ wert: this.alleWerte()[0], vergleich: "ist", soll: "" })); }
  a_rolleNeu() { this.feld("neueRollen").insertAdjacentHTML("beforeend", this.rolleForm({ id: "", name: "" })); }
  async stimmenListe(el) {
    const z = el.closest(".rolle");
    const engine_id = z.querySelector(".rt").value;
    if (!engine_id) return;
    const r = await this._hass.callWS({ type: "tts/engine/voices", engine_id, language: z.querySelector(".rl").value || "de" }).catch(() => ({}));
    this.feld("stimmen").innerHTML = (r.voices || []).map((s) => `<option value="${esc(s.voice_id)}">${esc(s.name)}</option>`).join("");
  }
  async a_rolleHoeren(_, el) {
    const g = (k) => el.closest(".rolle").querySelector(k).value.trim();
    if (!g(".rt")) throw new Error("Wähle zuerst eine Sprachausgabe");
    return this.spiele({ tts: g(".rt"), stimme: g(".rs"), sprache: g(".rl"), sprechweise: g(".ri"), tempo: Number(g(".rt2")), tiefer: Number(g(".rh")) }, "Guten Morgen. Darf ich darauf hinweisen, dass der Kaffee bereitsteht?");
  }
  a_rolleWeg(_, el) { el.closest(".rolle").remove(); }
  a_bedWeg(_, el) { el.closest(".bed").remove(); }
  a_einfuegen({ w }) { const t = this.feld("text"); t.setRangeText(`{${w}}`, t.selectionStart, t.selectionEnd, "end"); t.focus(); this.vorschau(); }
  async speichern(art, daten) { const r = await this.ws("speichern", { art, daten }); this.weg.pop(); await this.lade(); this.melde("Gespeichert"); return r; }
  boxName() {
    const e = this.d.einstellungen;
    const box = e.boxen[this._hass.states[e.raum_quelle]?.state] || e.standard_box;
    return box ? this._hass.states[box]?.attributes.friendly_name || box : "noch keine Box eingestellt";
  }
  async a_anDieBox({ id }, el) {
    const o = this.o, frage = this.anlass(id).antworten.length > 0;
    el.disabled = true;
    el.textContent = frage ? "Die Box fragt und hört zu …" : "Die Box spricht …";
    try {
      const r = await this.ws("ausprobieren", { anlass_id: id, ziel: this.ort });
      const worte = { stille: "Ich habe nichts gehört.", unklar: `Gehört: „${esc(r.satz)}“, das passt zu keiner Antwort.`, keine: "" };
      o.box = r.gesprochen ? `Gesagt: „${esc(r.text)}“${frage ? `<br><b>${worte[r.antwort] ?? `Antwort: ${esc(r.antwort)} (gehört: „${esc(r.satz)}“)`}</b>` : ""}` : `Nicht gesprochen: ${esc(this.grund(r.grund))}`;
    } finally {
      if (this.o === o) this.zeichne();
    }
  }
  a_schalten({ id }) { return this.ws("speichern", { art: "anlass", daten: { id, aktiv: !this.anlass(id).aktiv } }).then(() => this.lade()); }
  a_anlassSpeichern() {
    const name = this.feld("name").value.trim();
    const id = this.o.id || kennung(name);
    if (!this.o.id && this.anlass(id)) throw new Error("Diesen Anlass gibt es schon");
    const antworten = this.feld("antworten").value.split("\n").map((z) => z.trim()).filter(Boolean).map((z) => {
      const i = z.indexOf(":");
      if (i < 1) throw new Error(`In der Antwort „${z}“ fehlt der Doppelpunkt`);
      return { id: kennung(z.slice(0, i)), saetze: z.slice(i + 1).split(";").map((s) => s.trim()).filter(Boolean) };
    });
    return this.speichern("anlass", { fuer_andere: this.feld("fuer_andere").checked, antworten, nachfrage: this.feld("nachfrage").value.trim(), id, name, beschreibung: this.feld("beschreibung").value, sprache: this.feld("sprache").value, tts: this.feld("tts").value, stimme: this.feld("stimme").value.trim(), pause_min: Number(this.feld("pause_min").value), ruhe: this.liesBedingungen() });
  }
  a_fachSpeichern() {
    const name = this.feld("name").value.trim();
    const anlass_id = this.o.anlass || this.fach(this.o.fach).a.id;
    const id = this.o.fach || `${anlass_id}.${kennung(name)}`;
    if (!this.o.fach && this.fach(id).f) throw new Error("Dieses Fach gibt es schon");
    const zahl = (x) => Number(this.feld(x).value);
    return this.speichern("fach", { id, anlass_id, name, reihenfolge: zahl("reihenfolge"), pflicht: this.feld("pflicht").checked, chance: zahl("chance"), sperre_tage: zahl("sperre_tage"), notsatz: this.feld("notsatz").value, notiz: this.feld("notiz").value.trim(), bedingungen: this.liesBedingungen() });
  }
  a_bausteinSpeichern() {
    const b = this.o.b;
    const d = { fach_id: b.fach_id, text: this.feld("text").value.trim(), bedingungen: this.liesBedingungen(), notiz: this.feld("notiz").value.trim(), ton: this.feld("ton").value.trim(), rolle: this.feld("rolle").value, gewicht: Number(this.feld("gewicht").value), zustand: this.feld("zustand").value };
    return this.speichern("baustein", b.id ? { id: b.id, ...d } : d);
  }
  a_wertSpeichern() {
    const f = (x) => this.feld(x).value.trim();
    return this.speichern("wert", { name: this.o.name || kennung(f("name")), titel: f("titel"), art: f("art"), quelle: f("quelle"), attribut: f("attribut"), umwandler: f("umwandler"), herkunft: f("herkunft"), privat: this.feld("privat").checked });
  }
  async a_einstellungenSpeichern() {
    const boxen = {};
    for (const z of this.shadowRoot.querySelectorAll(".box")) {
      const r = z.querySelector(".xr").value.trim();
      if (r && z.querySelector(".xb").value) boxen[r] = z.querySelector(".xb").value;
    }
    const rollen = [...this.shadowRoot.querySelectorAll(".rolle")].map((z) => {
      const g = (k) => z.querySelector(k).value.trim();
      return { id: z.dataset.id || kennung(g(".rn")), name: g(".rn"), tts: g(".rt"), stimme: g(".rs"), sprechweise: g(".ri"), tempo: Number(g(".rt2")) || 1, tiefer: Number(g(".rh")) || 0, sprache: g(".rl"), fuer_andere: z.querySelector(".ra").checked, wenn: g(".rw") ? { wert: g(".rw"), vergleich: "ist", soll: "on" } : null };
    });
    const f = (x) => this.feld(x).value.trim();
    await this.ws("einstellen", { daten: { raum_quelle: f("raum_quelle"), boxen, standard_box: f("standard_box"), tts: f("tts"), stimme: f("stimme"), rollen, sperrwoerter: f("sperrwoerter").split(",").map((w) => w.trim()).filter(Boolean) } });
    this.weg.pop();
    await this.lade();
    this.melde("Gespeichert");
  }
  async a_urteil({ id, z }) { await this.ws("speichern", { art: "baustein", daten: { id: Number(id), zustand: z } }); return this.lade(); }
  async a_bewerte({ b, u }) { await this.ws("bewerten", { bausteine: b.split(",").map(Number), urteil: u }); this.melde({ mehr: "Kommt öfter", weniger: "Kommt seltener", nie: "Kommt nie wieder" }[u]); }
  a_wuerfeln() { this.liesProbe(); return this.wuerfle(); }
  liesProbe() {
    const o = this.o;
    o.entwuerfe = this.feld("entwuerfe").checked;
    o.jetzt = this.feld("jetzt").value;
    o.rolle = this.feld("prolle").value;
    o.offen = this.feld("mehr").open;
    o.werte = {};
    for (const i of this.shadowRoot.querySelectorAll("[data-wert]")) if (i.value.trim()) o.werte[i.dataset.wert] = i.value.trim();
  }
  async wuerfle() {
    const o = this.o;
    const werte = Object.fromEntries(Object.entries(o.werte).filter(([, v]) => v).map(([n, v]) => [n, this.probeWert(this.wert(n), v)]));
    o.ergebnis = await this.ws("probe", { anlass_id: o.id, werte, rolle: o.rolle, entwuerfe: o.entwuerfe, ...(o.jetzt ? { jetzt: o.jetzt } : {}) });
    this.zeichne();
  }
  a_paketLaden() {
    const i = document.createElement("input");
    i.type = "file";
    i.accept = ".json,application/json";
    i.onchange = async () => {
      try {
        const r = await this.ws("einlesen", { paket: JSON.parse(await i.files[0].text()) });
        await this.lade();
        this.melde(`${r.neu} neu, ${r.doppelt} schon da${r.fehler.length ? `, ${r.fehler.length} fehlerhaft: ${r.fehler[0]}` : ""}`, r.fehler.length > 0);
      } catch (e) {
        this.melde(e?.message || "Die Datei ist nicht lesbar", true);
      }
    };
    i.click();
  }
  async a_paketHolen() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(await this.ws("ausgeben"), null, 1)], { type: "application/json" }));
    a.download = `sprachschatz-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  }
}
// Nach einem Update lädt der Browser das Modul ein zweites Mal, der Name ist dann schon vergeben
if (!customElements.get("sprachschatz-panel")) customElements.define("sprachschatz-panel", SprachschatzPanel);
