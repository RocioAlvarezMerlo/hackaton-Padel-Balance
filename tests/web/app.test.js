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

test("el tema queda guardado en cada perfil: los que no se tocaron siguen igual", async () => {
  const a = await open();
  const theme = () => a.d.documentElement.dataset.theme;
  a.click('[data-a="acc"][data-id="nuevo"]');
  a.click('[data-a="menu"]'); a.click('#accmenu [data-a="theme"][data-id="dark"]');
  assert.equal(theme(), "dark");
  a.click('#accmenu [data-a="accopen"]'); a.click('#accmenu [data-a="acc"][data-id="habitual"]');
  assert.equal(theme(), undefined);
  a.as("nuevo");
  assert.equal(theme(), "dark");
  assert.deepEqual(a.errors, []);
});

test("encuesta al terminar el turno: por la hora y cuando el club lo cierra, una sola vez", async () => {
  const a = await open();
  const moods = () => (a.text().match(/¿Cómo te fue en Club Tacurú\?/g) || []).length;
  a.click('[data-a="acc"][data-id="nuevo"]'); a.click('[data-a="tab"][data-id="avisos"]');
  const before = moods();
  const now = Date.now(); a.w.Date.now = () => now + 2 * 864e5; // pasa la hora del turno 1 (mañana 8 a 10)
  a.click('[data-a="tab"][data-id="avisos"]');
  assert.equal(moods(), before + 1);
  a.as("club"); // el club lo cierra después: no se repite la encuesta
  const close = a.q('[data-a="closeturno"][data-id="1"]');
  if (close) close.dispatchEvent(new a.w.MouseEvent("click", { bubbles: true }));
  a.as("nuevo"); a.click('[data-a="tab"][data-id="avisos"]');
  assert.equal(moods(), before + 1);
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

test("organizar: ofrece los próximos días con fecha real, no solo dos", async () => {
  const a = await open();
  a.click('[data-a="acc"][data-id="nuevo"]');
  a.click('[data-a="tab"][data-id="turnos"]'); a.click('[data-a="organizar"]');
  const next = () => a.q('[data-a="oday"][aria-label="Día siguiente"]');
  let steps = 0;
  while (!next().disabled) { next().dispatchEvent(new a.w.MouseEvent("click", { bubbles: true })); steps++; }
  assert.ok(steps >= 3, `solo ${steps + 1} días`);
  const d = new Date(); d.setDate(d.getDate() + 4);
  assert.equal(a.q('[data-a="oslot"]'), null, "sin club elegido no se muestran canchas");
  a.click('[data-a="oclub"][data-id="tac"]');
  const slots = [...a.d.querySelectorAll('[data-a="oslot"]')].map(b => T(b.textContent));
  assert.ok(a.text('[aria-label="Día"] [aria-live]').includes(` ${d.getDate()}`));
  assert.ok(slots.length && slots.every(t => /Cancha \d/.test(t)), slots.join(" | "));
  assert.deepEqual(a.errors, []);
});

test("quien organiza elige: cancelar el turno para todos o solo su lugar", async () => {
  const a = await open();
  a.click('[data-a="acc"][data-id="nuevo"]');
  a.click('[data-a="tab"][data-id="turnos"]'); a.click('[data-a="organizar"]');
  assert.equal(a.q('[data-a="orm"]'), null, "nadie invitado por defecto");
  a.click('[data-a="oinv"]'); a.click('[data-a="oclub"]:not([disabled])'); a.click('[data-a="publish"]');
  a.click('[data-a="cancelask"]');
  assert.ok(a.q('[data-a="cancelall"]'));
  assert.match(a.text(), /Cancelar solo mi lugar/);
  const turno = a.text(".pad h1.t");
  a.click('[data-a="cancelall"]');
  assert.equal(a.q('[data-a="cancelall"]'), null);
  a.click('[data-a="organizar"]'); a.click('[data-a="oclub"]:not([disabled])');
  assert.ok(a.text().includes(turno.split(" a ")[0]), "el horario vuelve a estar libre para organizar");
  assert.match(a.q("#toast").textContent, /Cancelaste el turno/);
  assert.deepEqual(a.errors, []);
});

test("reloj real: encabezado con la fecha de hoy y horas que faltan contadas desde ahora", async () => {
  const a = await open();
  a.click('[data-a="acc"][data-id="nuevo"]');
  const now = new Date();
  assert.match(a.text(".pad .eyebrow"), new RegExp(`${now.getDate()} de `));
  a.click('[data-a="tab"][data-id="turnos"]'); a.click('[data-a="seg"][data-id="mios"]');
  a.click('[data-a="turno"][data-id="1"]'); a.click('[data-a="cancelask"]');
  const tomorrow8 = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 8);
  const h = Math.floor((tomorrow8 - now) / 36e5);
  assert.match(a.text("#cancelBox"), new RegExp(`Faltan ${h} horas`));
  assert.deepEqual(a.errors, []);
});

test("avisos: turno nuevo en tus horarios, alguien se suma y alguien se baja de tu turno", async () => {
  const a = await open();
  a.click('[data-a="acc"][data-id="nuevo"]');
  a.click('[data-a="tab"][data-id="turnos"]'); a.click('[data-a="organizar"]');
  a.click('[data-a="oclub"]:not([disabled])'); a.click('[data-a="publish"]');
  a.as("habitual"); a.click('[data-a="tab"][data-id="avisos"]');
  assert.match(a.text(), /Hay un turno en tus horarios libres/);
  const ver = [...a.d.querySelectorAll('#scroll [data-a="turno"]')].find(b => /Hay un turno en tus horarios/.test(b.closest(".av-item")?.textContent || ""));
  ver.dispatchEvent(new a.w.MouseEvent("click", { bubbles: true }));
  a.click('[data-a="join"]');
  a.click('[data-a="cancelask"]'); a.click('[data-a="cancel"]');
  a.as("nuevo"); a.click('[data-a="tab"][data-id="avisos"]');
  assert.match(a.text(), /Mica se sumó a tu turno/);
  assert.match(a.text(), /Mica se bajó de tu turno/);
  assert.deepEqual(a.errors, []);
});
