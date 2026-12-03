// Service worker de Padel Balance: muestra los avisos que manda el servidor y abre la app al tocarlos.
self.addEventListener("push", e => {
  let d = {};
  try { d = e.data.json(); } catch (_) {}
  e.waitUntil(self.registration.showNotification(d.t || "Padel Balance", { body: d.b || "", icon: "icon-192.png", badge: "icon-192.png", lang: "es" }));
});
self.addEventListener("notificationclick", e => {
  e.notification.close();
  e.waitUntil(clients.matchAll({ type: "window", includeUncontrolled: true }).then(ws => ws.length ? ws[0].focus() : clients.openWindow(self.registration.scope)));
});
