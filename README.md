# Padel Balance

Pádel en tus horarios libres, en canchas de baja demanda. Una app contra el sedentarismo laboral, el aislamiento y el burnout, que ataca la excusa más común para no jugar: "no tengo con quién".

- **Jugadores (celular):** https://padel-balance-3kcu3qpm7a-rj.a.run.app
- **Clubes (computadora):** https://padel-balance-3kcu3qpm7a-rj.a.run.app/club
- **Versión de presentación, con explicación al costado:** https://rocioalvarezmerlo.github.io/hackaton-Padel-Balance/

## Qué hace

**Para quien juega**, la app cruza sus horarios libres con las canchas libres de los clubes y le ofrece turnos en sus huecos. Los horarios se cargan a mano en una grilla semanal (Configuración) o se toman del calendario conectado. Puede sumarse a un turno armado, organizar uno propio e invitar a gente que use la app o no. También registra consejos para moverse durante el día y los minutos activos contra la meta de 150 de la OMS. Al terminar cada partido responde una encuesta corta de bienestar (emoción, cuerpo, lo social, desconexión del trabajo y si volvería con el grupo), y en Mi semana ve sus promedios por semana, mes y total, con sus récords. En Nivel ve en qué nivel está en cada club, qué beneficios tiene y cuánto le falta para el próximo, incluidos los beneficios propios del club (por ejemplo, cuántos partidos le faltan para el próximo tubo de pelotas).

**Para el club**, el mostrador (hay dos clubes de ejemplo: Club Tacurú y Pádel Costanera) muestra:

- la grilla de canchas: toda cancha libre se publica sola, y el club marca las que reservan por otro medio;
- los turnos fijos de cada semana;
- los turnos armados desde la app, con cuánto cobrarle a cada jugador y el registro de asistencia;
- los cobros pendientes por cancelaciones tardías;
- precios y promociones: los precios por franja y qué beneficios da el club a quien usa la app (primer partido gratis, cuántas veces y en cuántos días se presta la paleta, turno gratis al llegar a Habitual, descuentos de De la casa). El club también suma beneficios propios: un premio o un descuento, para qué nivel, y cuándo se gana (cada X partidos, por traer personas nuevas, al llegar a un nivel, en un evento o siempre). Cada cambio queda en un historial con quién lo hizo;
- estadísticas de fidelización: cuántos jugadores vuelven y suben de nivel.

### Reglas

- **Niveles por club:** Nuevo, Habitual (10 partidos) y De la casa (24). Cada club define sus beneficios; los valores de abajo son los de ejemplo.
- **Primer partido gratis** si en el turno hay al menos 4 personas nuevas en el club.
- **Paleta prestada** hasta 3 veces en los primeros 30 días. La app muestra cuántos préstamos quedan.
- **Habitual:** un turno gratis al subir de nivel y prioridad en sus horarios.
- **De la casa:** 15% de descuento en baja demanda y 5% en alta (18 a 22 h). Puede apadrinar turnos de principiantes.
- **Cancelar con menos de 24 h:** se le abona al club el 50% de la parte, en persona o por transferencia, o se consigue reemplazo. Si no se paga en 7 días, se pierde la prioridad en los siguientes 10 turnos, en todos los clubes.
- **Asistencia:** cuenta cuando el club registra el pago.
- **Sin cobros en la app:** no se paga nada desde ahí. Los beneficios se aplican solo a la parte de quien usa la app.

## Cómo probarla

Abrí el link de jugadores en el celular y el de clubes en una computadora. Lo que hace uno aparece en el otro a los pocos segundos.

Al entrar, la app pregunta con qué cuenta: Rocio Alvarez (Nuevo), Mica Sosa (Habitual), Yuliano Markevichi (De la casa), Club Tacurú o Pádel Costanera. Es el inicio de sesión simulado.

El avatar de arriba a la derecha abre el menú de la cuenta:

- **Cambiar cuenta**, sin volver a la pantalla inicial.
- **Configuración:** la grilla de horarios libres y la conexión con el calendario.
- **Tema** claro, oscuro o el del sistema.
- **Cerrar sesión.** En la cuenta del club, además, **Restaurar datos de ejemplo**.

El botón Atrás del celular vuelve a la pantalla anterior y cierra menús y ventanas, en lugar de salir de la app. Los avisos de turnos que ya no existen no se muestran.

**Avisos en el celular.** En el menú de la cuenta, **Activar avisos en el celular** los manda aunque la app esté cerrada (en iPhone, con la app instalada en la pantalla de inicio). Llegan cuando:

- alguien organiza un turno que entra en tus horarios libres;
- alguien se suma o se baja de un turno que organizaste;
- quien organizó un turno en el que estás lo cancela;
- en días hábiles, a las 10, 12, 14 y 16 h, con un consejo para moverte.

Cada celular recibe los avisos de la última cuenta que usó.

Cuando el club cierra un turno ("Terminó el partido"), a los jugadores les llega el aviso para responder la encuesta de bienestar.

Para instalarla en el celular está el botón **Instalar la app en el celular**, en la pantalla inicial y en el menú de la cuenta. En Chrome o Edge para Android la instala con un toque; en iPhone muestra los pasos de Safari (Compartir > Agregar a inicio). Si ya está instalada, avisa que se abre desde el ícono.

Antes de grabar o presentar, conviene entrar como club y tocar **Restaurar datos de ejemplo**, para borrar lo que quedó de las pruebas.

## Qué está simulado

- **Inicio de sesión:** no hay contraseñas. Se elige la cuenta en la pantalla inicial.
- **Datos de ejemplo:** clubes, precios, personas e historial de cada cuenta. A partir de ahí, todo lo que se hace queda guardado.
- **Calendario y reemplazos:** la conexión con el calendario y que alguien tome tu lugar están simulados.
- **La fecha:** la app usa la fecha y la hora reales. Los turnos de ejemplo se corren cada día a los próximos días, así la demo nunca queda vacía.

## Arquitectura

```
celular / computadora ──> Cloud Run (Python, FastAPI) ──> Firestore
                            sirve la web y la API
```

- **Web** (`web/index.html`): HTML, CSS y JavaScript, sin frameworks. Calcula en pantalla precios, beneficios y niveles, y guarda cada cambio en la API. Cada 4 segundos trae lo que cambió en otro dispositivo.
- **Avisos** (`app/push.py`, `web/sw.js`): cuando a un jugador le aparece un aviso nuevo, la API se lo manda al celular por Web Push. La clave privada está en Secret Manager (`padel-balance-vapid`). Los recordatorios los dispara Cloud Scheduler con un token de su cuenta de servicio, que la API verifica.
- **API** (`app/main.py`): `GET /api/state` devuelve los datos y `PUT /api/state` los guarda. Cada guardado es una transacción con número de versión: si dos personas guardan a la vez, la segunda recibe lo último en lugar de pisar al primero. Rechaza turnos con más jugadores que lugares, un jugador repetido o dos turnos en la misma cancha y horario.
- **Firestore** (São Paulo): un documento por usuario, uno con los datos del club y uno de control de versión. Tiene protección contra borrado, copia diaria guardada 14 días y recuperación a cualquier momento de los últimos 7 días.
- **Despliegue:** cada push a `main` dispara Cloud Build, que corre las pruebas, arma la imagen y la despliega en Cloud Run. Cloud Run usa una cuenta de servicio con acceso solo a Firestore, sin claves en el código.

En producción, las reglas de precio y beneficios pasarían a la API, para que no se puedan alterar desde el navegador.

```
mockup/padel-balance.html   la fuente de la app: se edita acá
scripts/build_web.py        arma web/index.html e index.html desde el mockup
web/                        la app que sirve Cloud Run (jugador y mostrador)
index.html                  versión de presentación para GitHub Pages
app/main.py                 API y acceso a Firestore
tests/test_api.py           pruebas de la API (pytest)
tests/web/                  pruebas de la app en un navegador simulado (Node y jsdom)
Dockerfile                  imagen de Cloud Run
cloudbuild.yaml             pruebas, imagen y despliegue
```

Para cambiar la app: editar `mockup/padel-balance.html`, correr `python scripts/build_web.py` y probar con `cd tests/web && npm ci && npm test`. `web/index.html` e `index.html` no se editan a mano: el script los pisa.

Para correrla en una computadora: `pip install -r requirements.txt` y `STORE=memory uvicorn app.main:app`, que guarda en memoria en lugar de Firestore.
