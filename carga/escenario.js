import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  // Carga del escenario: 500 usuarios concurrentes, umbral p95 < 500 ms
  vus: 500,
  duration: "30s",
  thresholds: {
    http_req_duration: ["p(95)<500"],
    checks: ["rate>0.99"],
  },
};

export default function () {
  const base = __ENV.BASE || "http://localhost:8000";
  const r = http.get(`${base}/health`);
  check(r, { "responde 200": (x) => x.status === 200 });
  sleep(1);
}
