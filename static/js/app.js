// App instalable: registra el service worker y muestra el boton "Instalar app" cuando el navegador lo permite.
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {});
}
let pedidoInstalar = null;
window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  pedidoInstalar = e;
  const boton = document.getElementById("instalar");
  if (boton) boton.hidden = false;
});
document.addEventListener("click", async (e) => {
  const boton = e.target.closest("#instalar");
  if (!boton || !pedidoInstalar) return;
  pedidoInstalar.prompt();
  await pedidoInstalar.userChoice;
  pedidoInstalar = null;
  boton.hidden = true;
});
window.addEventListener("appinstalled", () => {
  const boton = document.getElementById("instalar");
  if (boton) boton.hidden = true;
});

// Panel de detecciones: filtra la tabla y las zonas dibujadas sobre el comparador por gravedad.
document.querySelectorAll("[data-filtros-gravedad]").forEach((grupo) => {
  const tabla = document.getElementById(grupo.dataset.filtrosGravedad);
  grupo.addEventListener("click", (e) => {
    const boton = e.target.closest("[data-filtro]");
    if (!boton || boton.disabled) return;
    const filtro = boton.dataset.filtro;
    const visible = (g) => filtro === "todas" || g === filtro;
    grupo.querySelectorAll("[data-filtro]").forEach((b) => b.setAttribute("aria-pressed", String(b === boton)));
    tabla.querySelectorAll("tr[data-gravedad]").forEach((tr) => { tr.hidden = !visible(tr.dataset.gravedad); });
    document.querySelectorAll(".comparador .zonas polygon").forEach((p) => {
      p.classList.toggle("oculta", filtro !== "todas" && !p.classList.contains(`z-${filtro}`));
    });
  });
});
