"""
auth.py — Capa de autenticacion y conteo de queries para Paso Cero
===================================================================
Usa Supabase como backend de auth y base de datos de usuarios.

Responsabilidades:
  1. Verificar el JWT del usuario en cada request (autenticar)
  2. Revisar si el usuario tiene queries disponibles (autorizar)
  3. Descontar 1 query al completar una consulta (contabilizar)

Modo desarrollo (sin Supabase configurado):
  Si SUPABASE_URL o SUPABASE_SERVICE_KEY no estan en .env,
  el modulo opera en modo BYPASS: todas las requests pasan,
  se loguea un warning. Asi el servidor funciona sin cuenta
  de Supabase durante desarrollo local.

Variables de entorno requeridas para produccion:
  SUPABASE_URL         — https://<proyecto>.supabase.co
  SUPABASE_SERVICE_KEY — service_role key (NO la anon key)
                         La service_role saltea RLS para que
                         el backend pueda leer/escribir cualquier fila.
"""

import os
from typing import Optional, Tuple
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

SUPABASE_URL  = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY  = os.environ.get("SUPABASE_SERVICE_KEY", "")
MODO_BYPASS   = not (SUPABASE_URL and SUPABASE_KEY)

if MODO_BYPASS:
    print("[AUTH] SUPABASE no configurado — modo BYPASS activo (solo para desarrollo)")

# ---------------------------------------------------------------------------
# Cliente Supabase (se inicializa una sola vez)
# ---------------------------------------------------------------------------

_supabase = None

def _cliente():
    global _supabase
    if _supabase is None and not MODO_BYPASS:
        from supabase import create_client
        _supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _supabase


# ---------------------------------------------------------------------------
# Modelos de datos
# ---------------------------------------------------------------------------

@dataclass
class Usuario:
    id:             str
    email:          str
    plan:           str           # 'gratis' | 'basico' | 'pro'
    queries_usadas: int
    queries_limite: int

    @property
    def tiene_queries(self) -> bool:
        return self.queries_usadas < self.queries_limite

    @property
    def queries_restantes(self) -> int:
        return max(0, self.queries_limite - self.queries_usadas)


# ---------------------------------------------------------------------------
# Verificacion de JWT
# ---------------------------------------------------------------------------

def verificar_token(token: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Verifica el JWT de Supabase Auth.
    Retorna (user_id, error_msg).
    Si todo ok: (user_id, None).
    Si falla:   (None, mensaje_de_error).
    """
    if MODO_BYPASS:
        return ("dev-user-bypass", None)

    if not token:
        return (None, "Token de autorizacion ausente.")

    try:
        sb = _cliente()
        resp = sb.auth.get_user(token)
        if resp and resp.user:
            return (resp.user.id, None)
        return (None, "Token invalido o expirado.")
    except Exception as e:
        return (None, f"Error verificando token: {e}")


# ---------------------------------------------------------------------------
# Consultar y actualizar usuario
# ---------------------------------------------------------------------------

def obtener_usuario(user_id: str) -> Optional[Usuario]:
    """
    Obtiene el registro del usuario desde la tabla public.usuarios.
    Retorna None si el usuario no existe o hay error.
    """
    if MODO_BYPASS:
        return Usuario(
            id             = user_id,
            email          = "dev@bypass.local",
            plan           = "pro",
            queries_usadas = 0,
            queries_limite = 9999,
        )

    try:
        sb = _cliente()
        resp = (
            sb.table("usuarios")
            .select("id, email, plan, queries_usadas, queries_limite")
            .eq("id", user_id)
            .single()
            .execute()
        )
        if resp.data:
            d = resp.data
            return Usuario(
                id             = d["id"],
                email          = d["email"],
                plan           = d["plan"],
                queries_usadas = d["queries_usadas"],
                queries_limite = d["queries_limite"],
            )
        return None
    except Exception as e:
        print(f"[AUTH] Error obteniendo usuario {user_id}: {e}")
        return None


def descontar_query(user_id: str) -> bool:
    """
    Incrementa queries_usadas en 1.
    Retorna True si se actualizo correctamente, False si hubo error.
    En modo BYPASS siempre retorna True.
    """
    if MODO_BYPASS:
        return True

    try:
        sb = _cliente()
        # Incremento atomico con RPC para evitar race conditions
        sb.rpc(
            "incrementar_query",
            {"p_user_id": user_id}
        ).execute()
        return True
    except Exception as e:
        print(f"[AUTH] Error descontando query para {user_id}: {e}")
        return False


def activar_plan(user_id: str, plan: str) -> bool:
    """
    Activa un plan de pago. Llamado desde el webhook de pago (Stripe/IAP).
    Usa la funcion SQL activar_plan() que ya esta en supabase_schema.sql.
    """
    if MODO_BYPASS:
        return True

    try:
        sb = _cliente()
        sb.rpc("activar_plan", {"p_user_id": user_id, "p_plan": plan}).execute()
        return True
    except Exception as e:
        print(f"[AUTH] Error activando plan {plan} para {user_id}: {e}")
        return False
