// Pinta /api/state en las habitaciones. T13 llamara a pintar() desde un sondeo.
function detalle(a) {
  const d = a.tokens_detalle || {};
  return [
    "entrada: " + d.entrada, "salida: " + d.salida, "cache: " + d.cache,
    "herramienta: " + (a.herramienta || "-"),
    "ultima_actividad: " + (a.ultima_actividad || "-"),
    "ESTADO: " + (a.ultimo_estado || "-"),
  ].join(" | ");
}

function pintar(estado) {
  document.title = titulo(estado.agentes);
  for (const [nombre, a] of Object.entries(estado.agentes || {})) {
    const hab = document.querySelector('[data-agente="' + nombre + '"]');
    if (!hab) continue;
    hab.dataset.estado = a.estado;
    hab.querySelector('[data-campo="estado"]').textContent = a.estado;
    hab.querySelector('[data-campo="tokens"]').textContent = a.tokens;
    const txt = detalle(a);
    hab.title = txt;
    hab.setAttribute("aria-label", hab.querySelector('[data-campo="nombre"]').textContent + ". " + txt);
  }
}

function registro(estado) {
  document.getElementById("total-tokens").textContent = estado.tokens_total;
  document.getElementById("sesion").textContent = estado.session_id || "-";
  const ul = document.getElementById("registro");
  ul.replaceChildren(...(estado.eventos || []).map((e) => {
    const li = document.createElement("li");
    li.textContent = [e.hora, e.agente, e.tipo, e.herramienta].filter(Boolean).join(" ");
    return li;
  }));
}

function sondear() {
  fetch("/api/state").then((r) => r.json()).then((estado) => {
    const aviso = document.getElementById("aviso");
    aviso.textContent = "";
    pintar(estado);
    registro(estado);
  }).catch(() => {
    document.getElementById("aviso").textContent = "sin conexión";
  });
}
sondear();
// shortcut: sin AbortController; si /api/state tarda >2 s, encadenar con setTimeout tras cada respuesta
setInterval(sondear, 2000);

// Titulo de la pestana: "(!)" si algun agente espera permiso.
function titulo(agentes) {
  const espera = Object.values(agentes || {}).some((a) => a.estado === "esperando_permiso");
  return (espera ? "(!) " : "") + "AgencIA - Oficina";
}
