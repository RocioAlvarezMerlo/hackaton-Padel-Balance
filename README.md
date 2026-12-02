# Padel Balance

Pádel en tus horarios libres, en canchas de baja demanda. Una app contra el sedentarismo laboral, el aislamiento y el burnout, que ataca la excusa más común para no jugar: "no tengo con quién".

- **Jugadores (celular):** https://rocioalvarezmerlo.github.io/hackaton-Padel-Balance/
- **Clubes (computadora):** https://rocioalvarezmerlo.github.io/hackaton-Padel-Balance/#club

## Qué hace

**Para quien juega**, la app cruza su calendario con las canchas libres de los clubes y le ofrece turnos en sus huecos. Puede sumarse a un turno armado, organizar uno propio e invitar a gente que use la app o no. También registra consejos para moverse durante el día, los minutos activos contra la meta de 150 de la OMS y cómo se sintió después de cada partido.

**Para el club**, el mostrador muestra:

- la grilla de canchas: toda cancha libre se publica sola, y el club marca las que reservan por otro medio;
- los turnos fijos de cada semana;
- los turnos armados desde la app, con cuánto cobrarle a cada jugador y el registro de asistencia;
- los cobros pendientes por cancelaciones tardías.

### Reglas

- **Niveles por club:** Nuevo, Habitual (10 partidos) y De la casa (24). Cada club define sus beneficios.
- **Primer partido gratis** si en el turno hay al menos 4 personas nuevas en el club.
- **Paleta prestada** hasta 3 veces en los primeros 30 días.
- **Habitual:** un turno gratis al subir de nivel y prioridad en sus horarios.
- **De la casa:** 15% de descuento en baja demanda y 5% en alta (18 a 22 h). Puede apadrinar turnos de principiantes.
- **Cancelar con menos de 24 h:** se le abona al club el 50% de la parte, en persona o por transferencia, o se consigue reemplazo. Si no se paga en 7 días, se pierde la prioridad en los siguientes 10 turnos, en todos los clubes.
- **Asistencia:** cuenta cuando el club registra el pago.
- **Sin cobros en la app:** no se paga nada desde ahí. Los beneficios se aplican solo a la parte de quien usa la app.

## Cómo probarla

Abrir el link en el celular, o `index.html` directo en el navegador. No hace falta instalar nada.

El avatar de arriba a la derecha, que aparece en todas las pantallas, abre el menú de la cuenta:

- **Cambiar de cuenta** entre Ro Fernández (Nuevo), Mica Sosa (Habitual), Juli Romero (De la casa) y Club Tacurú (mostrador). Es el inicio de sesión simulado.
- **Tema** claro, oscuro o el del sistema.
- **Cerrar sesión**, y volver a entrar con cualquiera de las cuentas.

Cuando el club cierra un turno ("Terminó el partido"), a los jugadores les llega el aviso del termómetro anímico.

Para instalarla en el celular: menú del navegador > "Agregar a pantalla de inicio".

## Qué está simulado

Es un prototipo de frontend, sin backend:

- **Datos:** turnos, clubes, precios y personas son de ejemplo. Viven en el navegador y se reinician al recargar la página.
- **Sincronización:** jugador y club no se sincronizan entre dispositivos. El cruce entre los dos se ve en una misma pantalla.
- **Calendario y avisos:** la conexión con el calendario, las notificaciones y el reemplazo de un lugar están simulados.

## Tecnología

HTML, CSS y JavaScript sin frameworks ni dependencias, en un solo archivo (`index.html`). Usa la tipografía Familjen Grotesk de Google Fonts. Se publica con GitHub Pages desde la rama `main`. El `manifest.webmanifest` permite instalarla como app.

```
index.html              la app completa: jugador, mostrador y panel de demo
manifest.webmanifest    nombre, colores e íconos para instalarla
icon.svg, icon-*.png    íconos
```
