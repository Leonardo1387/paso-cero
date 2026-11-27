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
from dataclasses import dataclass, field
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

SUPABASE_URL  = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY  = os.environ.get("SUPABASE_SERVICE_KEY", "")
MODO_BYPASS   = not (SUPABASE_URL and SUPABASE_KEY)

# MODO DIRECTO (piloto): con MODO_DIRECTO=1 en el entorno, un token piloto
# se acepta como identidad SIN pasar por JWT de Supabase.
# FIX SEGURIDAD 27-nov-2026: el token YA NO es un literal en el código
# (quedó documentado en un repo público). Ahora se lee de la variable de
# entorno DIRECTO_TOKEN y solo se activa si tiene >=32 caracteres.
# Sin MODO_DIRECTO=1 o sin DIRECTO_TOKEN válida, comportamiento
# byte-idéntico al anterior (no-regresión por construcción).
# Desactivar al abrir registro real.
MODO_DIRECTO = os.environ.get("MODO_DIRECTO", "") == "1"
DIRECTO_TOKEN = os.environ.get("DIRECTO_TOKEN", "")
if MODO_DIRECTO and len(DIRECTO_TOKEN) < 32:
    print("[AUTH] MODO_DIRECTO=1 pero DIRECTO_TOKEN ausente/corta — modo directo DESACTIVADO")
    MODO_DIRECTO = False
DIRECTO_USER_ID = "jorge-directo"

# MVP (handoff _25): piso de cuota para testers, env-gateado. Default 0 = vial
# byte-identico (el trigger de Supabase da queries_limite=2). SOLO eleva el techo,
# nunca lo baja. La Supabase es COMPARTIDA con vial: no tocar trigger ni tabla.
def _mvp_quota() -> int:
    try:
        return int(os.environ.get("MVP_QUOTA", "0") or 0)
    except (TypeError, ValueError):
        return 0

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
    plan:           str                    # 'gratis' | 'basico' | 'pro'
    queries_usadas: int
    queries_limite: int
    plan_expira:    Optional[datetime] = field(default=None)
    es_b2b:         bool = field(default=False)   # entitlement B2B transportistas
                                                  # (opcion B: flag manual, activado
                                                  # a mano al cerrar trato; NO toca
                                                  # el flujo de pagos MercadoPago)

    @property
    def plan_vencido(self) -> bool:
        """True si el plan tiene fecha de expiracion y ya vencio."""
        if self.plan == "gratis" or self.plan_expira is None:
            return False
        ahora = datetime.now(timezone.utc)
        # Normalizar: Supabase puede devolver tz-aware o naive
        expira = self.plan_expira
        if expira.tzinfo is None:
            expira = expira.replace(tzinfo=timezone.utc)
        return ahora > expira

    @property
    def tiene_queries(self) -> bool:
        if self.plan_vencido:
            return False
        return self.queries_usadas < self.queries_limite

    @property
    def queries_restantes(self) -> int:
        if self.plan_vencido:
            return 0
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

    # MODO DIRECTO (piloto): token literal del frontend sin pasar por Supabase
    if MODO_DIRECTO and token == DIRECTO_TOKEN:
        return (DIRECTO_USER_ID, None)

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
            es_b2b         = True,   # dev: permitir probar el overlay federal-B2B
        )

    # MODO DIRECTO (piloto): identidad sintética — no tiene fila en Supabase
    if MODO_DIRECTO and user_id == DIRECTO_USER_ID:
        return Usuario(
            id             = user_id,
            email          = "jorge@puente-latam.mx",
            plan           = "pro",
            queries_usadas = 0,
            queries_limite = 999999,
            es_b2b         = False,
        )

    try:
        sb = _cliente()
        # Intento con es_b2b (columna B2B). Si Supabase no tiene la columna todavia,
        # el fallback corre el select sin ella (es_b2b queda False por defecto).
        try:
            resp = (
                sb.table("usuarios")
                .select("id, email, plan, queries_usadas, queries_limite, plan_expira, es_b2b")
                .eq("id", user_id)
                .single()
                .execute()
            )
        except Exception:
            # Columna es_b2b aun no existe en Supabase — fallback sin ella
            resp = (
                sb.table("usuarios")
                .select("id, email, plan, queries_usadas, queries_limite, plan_expira")
                .eq("id", user_id)
                .single()
                .execute()
            )
        if resp.data:
            d: dict = resp.data  # type: ignore[assignment]
            # Parsear plan_expira si Supabase lo devuelve como string ISO
            expira_raw = d.get("plan_expira")
            plan_expira = None
            if expira_raw and isinstance(expira_raw, str):
                try:
                    plan_expira = datetime.fromisoformat(expira_raw.replace("Z", "+00:00"))
                except Exception:
                    plan_expira = None
            _limite = d["queries_limite"]
            _piso = _mvp_quota()
            if _piso and _limite < _piso:
                _limite = _piso  # MVP testers: eleva el techo, nunca lo baja
            return Usuario(
                id             = d["id"],
                email          = d["email"],
                plan           = d["plan"],
                queries_usadas = d["queries_usadas"],
                queries_limite = _limite,
                plan_expira    = plan_expira,
                es_b2b         = bool(d.get("es_b2b", False)),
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

    # MODO DIRECTO (piloto): identidad sintética sin fila en Supabase — no-op
    if MODO_DIRECTO and user_id == DIRECTO_USER_ID:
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


def activar_plan(user_id: str, plan: str, consultas: int, duracion_meses: int) -> bool:
    """
    Activa un plan de pago. Llamado desde el webhook de pago.
    plan           — familia: 'basico' | 'pro'
    consultas      — queries exactas del tier comprado
    duracion_meses — duracion del plan en meses (para calcular plan_expira)
    Usa la funcion SQL activar_plan_custom() en supabase_schema.sql.
    """
    if MODO_BYPASS:
        return True

    try:
        sb = _cliente()
        sb.rpc("activar_plan_custom", {
            "p_user_id":        user_id,
            "p_plan":           plan,
            "p_consultas":      consultas,
            "p_duracion_meses": duracion_meses,
        }).execute()
        return True
    except Exception as e:
        print(f"[AUTH] Error activando plan {plan}/{consultas}q para {user_id}: {e}")
        return False
