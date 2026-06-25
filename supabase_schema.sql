-- =============================================================
-- Paso Cero — Schema Supabase
-- Pegar en Supabase > SQL Editor > New Query > Run
-- =============================================================

-- Tabla de usuarios (extiende auth.users de Supabase)
-- Supabase maneja email/password en auth.users automaticamente.
-- Esta tabla guarda el plan y el conteo de queries.

CREATE TABLE IF NOT EXISTS public.usuarios (
    id              UUID        PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email           TEXT        NOT NULL,
    plan            TEXT        NOT NULL DEFAULT 'gratis',   -- 'gratis' | 'basico' | 'pro'
    queries_usadas  INTEGER     NOT NULL DEFAULT 0,
    queries_limite  INTEGER     NOT NULL DEFAULT 2,          -- gratis=2, basico=20+, pro=40+
    plan_expira     TIMESTAMPTZ DEFAULT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indice para busqueda rapida por email
CREATE INDEX IF NOT EXISTS idx_usuarios_email ON public.usuarios(email);

-- Row Level Security: cada usuario solo ve su propia fila
ALTER TABLE public.usuarios ENABLE ROW LEVEL SECURITY;

CREATE POLICY "usuario_lee_su_fila" ON public.usuarios
    FOR SELECT USING (auth.uid() = id);

CREATE POLICY "usuario_actualiza_su_fila" ON public.usuarios
    FOR UPDATE USING (auth.uid() = id);

-- El backend (service_role key) puede leer/escribir todo
-- Esto lo maneja Supabase automaticamente con la service_role key.

-- Trigger: crear fila en usuarios cuando alguien se registra
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.usuarios (id, email, plan, queries_usadas, queries_limite)
    VALUES (
        NEW.id,
        NEW.email,
        'gratis',
        0,
        2
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- Funcion para activar plan (llamada desde webhook de pago)
CREATE OR REPLACE FUNCTION public.activar_plan(
    p_user_id   UUID,
    p_plan      TEXT
)
RETURNS VOID AS $$
DECLARE
    v_limite INTEGER;
BEGIN
    v_limite := CASE p_plan
        WHEN 'basico' THEN 20
        WHEN 'pro'    THEN 80
        ELSE 5
    END;
    UPDATE public.usuarios
    SET plan           = p_plan,
        queries_limite = v_limite,
        queries_usadas = 0,        -- reset al activar plan
        updated_at     = NOW()
    WHERE id = p_user_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Funcion para activar plan con consultas exactas y fecha de expiracion
-- El webhook pasa la familia ('basico'/'pro'), las consultas del tier y la duracion
-- ej. basico_3m -> familia='basico', consultas=60, duracion_meses=3
-- Las queries NO utilizadas O el tiempo vencido: el plan expira de ambas formas.
CREATE OR REPLACE FUNCTION public.activar_plan_custom(
    p_user_id        UUID,
    p_plan           TEXT,     -- 'basico' | 'pro'
    p_consultas      INTEGER,  -- 20 | 60 | 120 | 60 | 200
    p_duracion_meses INTEGER   -- 1 | 3 | 6
)
RETURNS VOID AS $$
BEGIN
    UPDATE public.usuarios
    SET plan           = p_plan,
        queries_limite = p_consultas,
        queries_usadas = 0,
        plan_expira    = NOW() + (p_duracion_meses || ' months')::INTERVAL,
        updated_at     = NOW()
    WHERE id = p_user_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Funcion para incrementar queries_usadas de forma atomica
-- (evita race conditions si el mismo usuario hace 2 requests simultaneos)
CREATE OR REPLACE FUNCTION public.incrementar_query(p_user_id UUID)
RETURNS VOID AS $$
BEGIN
    UPDATE public.usuarios
    SET queries_usadas = queries_usadas + 1,
        updated_at     = NOW()
    WHERE id = p_user_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;
