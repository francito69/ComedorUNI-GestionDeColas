BEGIN;

CREATE TABLE menu_publicacion (
    fecha DATE PRIMARY KEY,
    sin_servicio BOOLEAN NOT NULL DEFAULT FALSE,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE platos_catalogo (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(255) NOT NULL UNIQUE
);
INSERT INTO platos_catalogo (nombre) SELECT DISTINCT nombre FROM menu_platos ORDER BY nombre;
ALTER TABLE menu_platos ADD COLUMN plato_id INTEGER REFERENCES platos_catalogo(id);
ALTER TABLE menu_platos ADD COLUMN orden INTEGER NOT NULL DEFAULT 0;
ALTER TABLE menu_platos ADD COLUMN es_refresco BOOLEAN NOT NULL DEFAULT FALSE;
UPDATE menu_platos p SET plato_id = c.id, orden = p.id,
    es_refresco = p.nombre ~* '(refresco|infusi[oó]n)'
FROM platos_catalogo c WHERE c.nombre = p.nombre;
ALTER TABLE menu_platos ALTER COLUMN plato_id SET NOT NULL;

INSERT INTO menu_publicacion (fecha, actualizado_en)
SELECT fecha, MAX(created_at::TIMESTAMPTZ) FROM menu_dia GROUP BY fecha;

CREATE FUNCTION registrar_version_menu() RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE dia DATE;
BEGIN
    IF TG_TABLE_NAME = 'menu_dia' THEN
        IF TG_OP = 'DELETE' THEN dia := OLD.fecha; ELSE dia := NEW.fecha; END IF;
    ELSE
        IF TG_OP = 'DELETE' THEN
            SELECT fecha INTO dia FROM menu_dia WHERE id = OLD.menu_dia_id;
        ELSE
            SELECT fecha INTO dia FROM menu_dia WHERE id = NEW.menu_dia_id;
        END IF;
    END IF;
    IF dia IS NOT NULL THEN
        INSERT INTO menu_publicacion (fecha) VALUES (dia)
        ON CONFLICT (fecha) DO UPDATE SET actualizado_en = clock_timestamp();
    END IF;
    RETURN NULL;
END $$;
CREATE TRIGGER version_menu AFTER INSERT OR UPDATE OR DELETE ON menu_dia
FOR EACH ROW EXECUTE FUNCTION registrar_version_menu();
CREATE TRIGGER version_platos AFTER INSERT OR UPDATE OR DELETE ON menu_platos
FOR EACH ROW EXECUTE FUNCTION registrar_version_menu();

CREATE FUNCTION vincular_plato_catalogo() RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.plato_id IS NULL THEN
        INSERT INTO platos_catalogo (nombre) VALUES (NEW.nombre) ON CONFLICT (nombre) DO NOTHING;
        SELECT id INTO NEW.plato_id FROM platos_catalogo WHERE nombre = NEW.nombre;
    ELSE
        UPDATE platos_catalogo SET nombre = NEW.nombre WHERE id = NEW.plato_id AND nombre <> NEW.nombre;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER catalogo_platos BEFORE INSERT OR UPDATE OF nombre ON menu_platos
FOR EACH ROW EXECUTE FUNCTION vincular_plato_catalogo();

CREATE FUNCTION version_nombre_catalogo() RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    UPDATE menu_publicacion SET actualizado_en = clock_timestamp()
    WHERE fecha IN (SELECT m.fecha FROM menu_dia m JOIN menu_platos p
                   ON p.menu_dia_id = m.id WHERE p.plato_id = NEW.id);
    RETURN NULL;
END $$;
CREATE TRIGGER version_catalogo AFTER UPDATE OF nombre ON platos_catalogo
FOR EACH ROW EXECUTE FUNCTION version_nombre_catalogo();
COMMIT;
