// Pruebas de la app en el navegador (jsdom): recorren pantallas como lo haría una persona.
// Correr: cd tests/web && npm ci && npm test
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { JSDOM } = require("jsdom");

const HTML = fs.readFileSync(path.join(__dirname, "..", "..", "web", "index.html"), "utf8");
const T = s => s.replace(/\s+/g, " ").trim();

// Abre la app en una URL y espera a que arranque. Sin API la app usa los datos de ejemplo.
async function open(url = "https://x.test/", beforeParse) {
  const dom = new JSDOM(HTML, {
    runScripts: "dangerously", pretendToBeVisual: true, url,
    beforeParse(w) { w.matchMedia = () => ({ matches: false }); if (beforeParse) beforeParse(w); },
  });
  const w = dom.window, d = w.document, errors = [];
  w.addEventListener("error", e => errors.push(e.message));
  await new Promise(r => setTimeout(r, 300));
  const q = s => d.querySelector(s);
  const click = s => { const e = q(s); assert.ok(e, `no está ${s}`); e.dispatchEvent(new w.MouseEvent("click", { bubbles: true })); };
  const submit = f => q(`[data-form="${f}"]`).dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
  const text = (s = "#scroll") => T(q(s).textContent);
  const as = id => { // cambia de cuenta desde el menú, sea jugador o club
    const club = q("#clubp") && !q("#clubp").hidden;
    click(club ? '#clubp [data-a="menu"]' : '[data-a="menu"]');
    const m = club ? ".clubmenu" : "#accmenu";
    click(`${m} [data-a="accopen"]`); click(`${m} [data-a="acc"][data-id="${id}"]`);
  };
  const promos = () => { click('[data-a="ctab"][data-id="precios"]'); click('[data-a="psub"][data-id="promo"]'); };
  return { w, d, q, click, submit, text, as, promos, errors };
}

test("pantalla inicial, cambiar cuenta y cerrar sesión", async () => {
  const a = await open();
  assert.match(a.text(), /¿Con qué cuenta querés entrar\?/);
  a.click('[data-a="acc"][data-id="nuevo"]');
  a.as("club_cos");
  assert.equal(a.q("#clubp h1").textContent, "Pádel Costanera");
  a.click('#clubp [data-a="menu"]'); a.click('.clubmenu [data-a="logout"]');
  assert.match(a.text(), /¿Con qué cuenta querés entrar\?/);
  assert.deepEqual(a.errors, []);
});

test("/club entra directo al mostrador", async () => {
  const a = await open("https://x.test/club");
  assert.ok(a.q("#clubp h1"));
  assert.deepEqual(a.errors, []);
});

test("instalar: pasos sin aviso del navegador, aviso nativo si existe, nota si ya está instalada", async () => {
  const a = await open();
  a.click('#scroll [data-a="install"]');
  assert.match(a.text("#scroll .install"), /Instalar app/);
  let prompted = 0;
  const ev = new a.w.Event("beforeinstallprompt");
  ev.prompt = () => { prompted++; }; ev.userChoice = Promise.resolve({ outcome: "accepted" });
  a.w.dispatchEvent(ev);
  a.click('#scroll [data-a="install"]');
  assert.equal(prompted, 1);

  const b = await open("https://x.test/", w => w.localStorage.setItem("pb-installed", "1"));
  assert.equal(b.q('[data-a="install"]'), null);
  assert.match(b.text("#scroll .install"), /Ya tenés la app instalada/);
});

test("promociones: valida, guarda, registra quién y lo ve el jugador", async () => {
  const a = await open();
  a.click('[data-a="acc"][data-id="nuevo"]');
  a.click('[data-a="tab"][data-id="turnos"]'); a.click('[data-a="turno"][data-id="4"]');
  assert.match(a.text(), /Primer partido gratis/);

  a.as("club_cos"); a.promos();
  a.submit("promo");
  assert.equal(a.q("#pmErr").textContent, "No hay cambios para guardar.");
  a.q("#pm-baja").value = "99"; a.submit("promo");
  assert.match(a.q("#pmErr").textContent, /de 0 a 50%/);
  a.q("#pm-gratis").checked = false; a.q("#pm-baja").value = "20"; a.submit("promo");
  assert.match(a.text("#clubp"), /Primer partido gratis: desactivado/);

  a.as("nuevo");
  a.click('[data-a="tab"][data-id="turnos"]'); a.click('[data-a="turno"][data-id="4"]');
  assert.doesNotMatch(a.text(), /Primer partido gratis/);
  assert.deepEqual(a.errors, []);
});

test("paleta: veces y días configurables, el jugador ve los préstamos que le quedan", async () => {
  const a = await open();
  a.click('[data-a="acc"][data-id="club"]'); a.promos();
  a.q("#pm-palv").value = "0"; a.submit("promo");
  assert.notEqual(a.q("#pmErr").textContent, "");
  a.q("#pm-palv").value = "5"; a.q("#pm-pald").value = "45"; a.submit("promo");
  a.as("nuevo"); a.click('[data-a="tab"][data-id="nivel"]');
  assert.match(a.text(), /de 5 préstamos/);
  assert.deepEqual(a.errors, []);
});

test("beneficios propios: tipos, nivel al que van dirigidos e historial", async () => {
  const a = await open();
  const set = (id, v) => { const e = a.q(id); e.value = v; e.dispatchEvent(new a.w.Event("change", { bubbles: true })); };
  a.click('[data-a="acc"][data-id="club"]'); a.promos();

  set("#px-n", "Tubo de pelotas gratis"); set("#px-para", "nuevo"); set("#px-cada", "5"); a.submit("extra");
  set("#px-cond", "siempre"); set("#px-n", "2x1 en bebidas"); set("#px-para", "todos"); a.submit("extra");
  set("#px-tipo", "desc"); set("#px-cond", "evento"); set("#px-pct", "10"); a.submit("extra");
  assert.match(a.q("#pxErr").textContent, /cargalo como premio/);
  assert.equal(a.d.querySelectorAll('[data-a="xdel"]').length, 2);
  assert.match(a.text("#clubp"), /Agregó: Tubo de pelotas gratis/);

  a.as("habitual"); a.click('[data-a="tab"][data-id="nivel"]');
  const mica = a.text().match(/Además, en este club:[^.]*\./)?.[0] || "";
  assert.match(mica, /2x1 en bebidas/);
  assert.doesNotMatch(mica, /Tubo de pelotas/);
  assert.deepEqual(a.errors, []);
});
