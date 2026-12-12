// Escenario 4 con WebSockets: 500 clientes abren /queue/ws/active-service a la vez,
// esperan el snapshot del estado de turnos y se quedan conectados para recibir
// los broadcasts periódicos (cada 15 s, vía Redis Pub/Sub entre workers).
//   k6 run -e BASE=ws://localhost:8000 --out json=ws.json carga/escenario_ws.js
// Después: python carga/analizar_ws.py ws.json  (latencia de reparto del broadcast)
import ws from "k6/ws";
import { check } from "k6";
import { Counter, Trend } from "k6/metrics";

const snapshot = new Trend("ws_snapshot_ms", true);      // conectar -> primer mensaje
const broadcastRx = new Counter("ws_broadcast_rx");      // cada broadcast recibido (su timestamp va en el JSON)
const sinSnapshot = new Counter("ws_sin_snapshot");

const SESION_MS = Number(__ENV.SESION_MS || 40_000); // cubre al menos dos broadcasts de 15 s

export const options = {
  scenarios: {
    ws: { executor: "per-vu-iterations", vus: Number(__ENV.VUS || 500), iterations: 1, maxDuration: "90s" },
  },
  thresholds: {
    ws_snapshot_ms: ["p(95)<500"],
    checks: ["rate>0.99"],
  },
};

export default function () {
  const base = __ENV.BASE || "ws://localhost:8000";
  const inicio = Date.now();
  let recibido = false;

  const res = ws.connect(`${base}/queue/ws/active-service`, null, (socket) => {
    socket.on("message", () => {
      if (!recibido) {
        recibido = true;
        snapshot.add(Date.now() - inicio);
      } else {
        broadcastRx.add(1);
      }
    });
    socket.setTimeout(() => socket.close(), SESION_MS);
  });

  if (!recibido) sinSnapshot.add(1);
  check(res, { "handshake 101": (r) => r && r.status === 101 });
  check(recibido, { "recibe snapshot": (x) => x });
}
