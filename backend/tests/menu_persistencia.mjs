import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';

const { PGlite } = await import(pathToFileURL(resolve(
  'build/verificacion/node_modules/@electric-sql/pglite/dist/index.js',
)));
const db = new PGlite();
try {
  await db.exec(readFileSync('backend/migrations/001_init.sql', 'utf8'));
  await db.exec(readFileSync('backend/migrations/002_menu_contrato.sql', 'utf8'));
  const menu = (await db.query("SELECT id,fecha FROM menu_dia WHERE tipo_comida='ALMUERZO'")).rows[0];
  const version = (await db.query(
    'SELECT actualizado_en::text AS v FROM menu_publicacion WHERE fecha=$1', [menu.fecha],
  )).rows[0].v;
  await db.query('UPDATE menu_dia SET energia_kcal=0 WHERE id=$1', [menu.id]);
  assert.equal((await db.query(
    'SELECT actualizado_en > $2::timestamptz AS cambio FROM menu_publicacion WHERE fecha=$1',
    [menu.fecha, version],
  )).rows[0].cambio, true);

  await db.exec(`INSERT INTO menu_dia(fecha,tipo_comida,energia_kcal,lipidos_g,proteinas_g,carbohidratos_g)
    VALUES ('2027-01-02','ALMUERZO',1,1,1,1)`);
  await db.exec(`INSERT INTO menu_platos(menu_dia_id,nombre)
    SELECT id,'SOPA DE FIDEOS' FROM menu_dia WHERE fecha='2027-01-02'`);
  const platos = (await db.query("SELECT plato_id FROM menu_platos WHERE nombre='SOPA DE FIDEOS'")).rows;
  assert.equal(platos.length, 2);
  assert.equal(platos[0].plato_id, platos[1].plato_id);
  await db.query(`INSERT INTO menu_dia(fecha,tipo_comida,energia_kcal) VALUES ($1,'ALMUERZO',42)
    ON CONFLICT(fecha,tipo_comida) DO UPDATE SET energia_kcal=EXCLUDED.energia_kcal`, [menu.fecha]);
  assert.equal((await db.query(
    "SELECT id FROM menu_dia WHERE fecha=$1 AND tipo_comida='ALMUERZO'", [menu.fecha],
  )).rows[0].id, menu.id);

  await db.query('UPDATE platos_catalogo SET nombre=$1 WHERE id=$2', ['Sopa corregida', platos[0].plato_id]);
  assert.equal((await db.query(
    'SELECT count(*)::int AS n FROM menu_platos WHERE plato_id=$1', [platos[0].plato_id],
  )).rows[0].n, 2);
  await db.exec("INSERT INTO menu_publicacion(fecha,sin_servicio) VALUES ('2026-12-25',TRUE)");
  assert.equal((await db.query(
    "SELECT sin_servicio FROM menu_publicacion WHERE fecha='2026-12-25'",
  )).rows[0].sin_servicio, true);

  const fuente = readFileSync('backend/src/modules/oferta/menu/adaptadores/postgres.py', 'utf8');
  const sql = fuente.match(/cur.execute\("""([\s\S]*?)"""/)[1].replace('%s', '$1');
  const rows = (await db.query(sql, [menu.fecha])).rows;
  assert(rows.length > 0);
  const almuerzo = rows.filter(row => row.tipo_comida === 'ALMUERZO');
  assert.equal(almuerzo.at(-1).nombre, 'REFRESCO DE CHICHA MORADA');
  const cena = rows.filter(row => row.tipo_comida === 'CENA');
  assert.equal(cena.at(-1).nombre, 'INFUSION DE CEBADA');
  assert.equal(rows.find(row => row.tipo_comida === 'ALMUERZO').energia_kcal, '42.00');
  console.log('Migraciones, versiones, catálogo, identificadores, días sin servicio y consulta: OK');
} finally {
  await db.close();
}
