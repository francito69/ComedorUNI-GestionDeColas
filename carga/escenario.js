import ws from "k6/ws";
import { check, sleep } from "k6";

export const options = {
  // Escenario 4 (docs/escenarios.md): 500 conexiones WebSocket concurrentes
  vus: 500,
  duration: "1m",
  thresholds: {
    // Umbral del escenario: latencia < 500 ms y tasa de éxito ~100%
    ws_connecting: ["p(95)<500"],
    checks: ["rate>0.99"],
  },
};

export default function () {
  const base = __ENV.BASE || "ws://localhost:8000";
  const url = `${base}/ws/active-service`;

  const res = ws.connect(
    url,
    { headers: { Origin: "http://localhost:8000" } },
    function (socket) {
    let recibido = false;

    socket.on("message", function () {
      recibido = true;
      socket.close();
    });

    socket.setTimeout(function () {
      socket.close();
    }, 3000);

    socket.on("close", function () {
      check(recibido, {
        "recibió snapshot inicial": (v) => v === true,
      });
    });
  });

  check(res, {
    "handshake WebSocket 101": (r) => r && r.status === 101,
  });

  sleep(1);
}
