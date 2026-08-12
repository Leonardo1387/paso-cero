-- =============================================================================
-- TABLA: consultas_log
-- Registro auditable de cada consulta al sistema RAG (Paso Cero)
-- Corre esto en Supabase > SQL Editor > New query
-- =============================================================================

CREATE TABLE IF NOT EXISTS consultas_log (
    id              TEXT PRIMARY KEY,           -- hash corto estable (12 chars)
    ts              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ciudad          TEXT,                       -- CDMX | CARRETERAS-FEDERAL
    reglamento      TEXT,                       -- nombre oficial del reglamento
    via             TEXT,                       -- "texto" | "voz"
    query           TEXT,                       -- pregunta del usuario
    respuesta       TEXT,                       -- respuesta completa generada
    fuentes_citadas JSONB,                      -- ["Art. 30", "Art. 40 Frac. II"]
    articulos_recuperados JSONB,               -- ["30", "40"]
    chunks_ids      JSONB,                      -- lista de UUIDs de chunks usados
    cache_hit       BOOLEAN DEFAULT FALSE,
    guardrail       BOOLEAN DEFAULT FALSE,
    bloqueado       BOOLEAN DEFAULT FALSE,
    iteraciones     INTEGER,
    costo_usd       NUMERIC(10, 6),
    latencia_seg    NUMERIC(8, 2),
    latencia_recuperacion NUMERIC(8, 2),
    latencia_generacion   NUMERIC(8, 2),
    modelo          TEXT,
    veredicto       TEXT,                       -- NULL | "correcta" | "incorrecta" | "dudosa"
    veredicto_nota  TEXT,
    verificado_ts   TIMESTAMPTZ
);

-- Indices utiles para filtrar y paginar rapidamente
CREATE INDEX IF NOT EXISTS idx_consultas_log_ts      ON consultas_log (ts DESC);
CREATE INDEX IF NOT EXISTS idx_consultas_log_ciudad  ON consultas_log (ciudad);
CREATE INDEX IF NOT EXISTS idx_consultas_log_veredicto ON consultas_log (veredicto);

-- RLS: deshabilitado — el backend usa service_role key que lo saltea de todos modos
-- (igual que el resto de las tablas del proyecto)
ALTER TABLE consultas_log DISABLE ROW LEVEL SECURITY;

-- Confirmar
SELECT 'Tabla consultas_log creada OK' AS resultado;
