#!/usr/bin/env python3
"""
probe_mvp_handoff25.py — PROBE $0 obligatorio (AGENTS.md #1) para los cambios
A (gate MVP_RAMAS_ABIERTAS en api.py /ciudades) y B (cuota MVP_QUOTA en auth.py).

Codigo COMPARTIDO con vial: la matriz debe demostrar que SIN envs el
comportamiento es byte-identico al de produccion. Sin llamadas a Supabase ni
LLM (monkeypatch de auth._cliente / auth.obtener_usuario). Exit 0 = verde.

Matriz /ciudades:
  (a) sin env + anonimo      -> lista identica a prod: 7 ramas viales
  (b) sin env + token valido -> igual que hoy: solo admin ve las 5 escudo
  (c) con env + token valido -> las 5 ramas aparecen (12 total)
  (d) con env + anonimo      -> NO aparecen (7 ramas)
Matriz cuota (auth.obtener_usuario):
  (e) sin env                -> queries_limite se queda en 2 (trigger Supabase)
  (f) MVP_QUOTA=120, limite 2 -> sube a 120
  (g) MVP_QUOTA=120, limite 200 -> NO baja (se queda 200)
"""
import os, sys
from pathlib import Path

ROOT = Path("/home/leoncio13_/code/paso-cero")
sys.path.insert(0, str(ROOT))

# Limpiar envs MVP ANTES de importar (queremos default de produccion)
os.environ.pop("MVP_RAMAS_ABIERTAS", None)
os.environ.pop("MVP_QUOTA", None)
os.environ.setdefault("SUPABASE_URL", "https://fake.supabase.co")
os.environ.setdefault("SUPABASE_SERVICE_KEY", "fake-key-para-probe")

import auth                      # noqa: E402
import api                       # noqa: E402  (importa search.py: ~1 min, $0)

fails = []
def ok(cond, msg):
    print(("  OK  " if cond else "  XX  ") + msg)
    if not cond:
        fails.append(msg)

# ---------- Fakes de Supabase (sin red) ----------
class _FakeUser:
    def __init__(self, uid, email):
        self.id = uid
        self.email = email

class _FakeResp:
    def __init__(self, user):
        self.user = user

class _FakeAuth:
    def __init__(self, user):
        self._user = user
    def get_user(self, token):
        if token == "TOKEN-VALIDO":
            return _FakeResp(self._user)
        if token == "TOKEN-ROTO":
            raise RuntimeError("token invalido")
        return _FakeResp(None)

class _FakeCliente:
    def __init__(self, user):
        self.auth = _FakeAuth(user)

# ---------------------------------------------------------------------------
print("=" * 72)
print("PROBE $0 MVP handoff_25 — gate ramas + cuota testers")
print("=" * 72)

from router.ciudades import ciudades_disponibles as _cd

# La lista anonima "de produccion" es lo que devuelve el router con flags en
# False sobre el disco ACTUAL (incluye carpetas git-ignored locales como
# FISCAL-SAT-POC que no existen en Railway; eso es irrelevante: lo que se
# verifica es que el GATE no altere la lista anonima, no el contenido del disco).
PROD_ANON = _cd(es_b2b=False, es_admin=False)
PROD_ADMIN = _cd(es_b2b=False, es_admin=True)
print(f"baseline anonimo local: {PROD_ANON}")
RAMAS_ESCUDO = {"CONSUMIDOR", "LABORAL", "FISCAL-SAT", "COMEX", "CORPORATIVO"}

def llamar_ciudades(header):
    r = api.ciudades(authorization=header)
    return [c["value"] for c in r]

# (a) sin env + anonimo == produccion exacta
api._MVP_RAMAS_ABIERTAS = False
auth._cliente = lambda: None
lista_a = llamar_ciudades(None)
ok(lista_a == PROD_ANON, f"(a) sin env + anonimo == prod 7 viales: {lista_a}")

# (b) sin env + token valido tester (no admin) -> sin escudo
api._MVP_RAMAS_ABIERTAS = False
_auth_real = auth._cliente
_obtener_real = auth.obtener_usuario
auth._cliente = lambda: _FakeCliente(_FakeUser("uid-tester", "tester@example.com"))
auth.obtener_usuario = lambda uid: auth.Usuario(id=uid, email="tester@example.com",
                                                plan="gratis", queries_usadas=0,
                                                queries_limite=2)
lista_b = llamar_ciudades("Bearer TOKEN-VALIDO")
ok(lista_b == PROD_ANON, f"(b) sin env + tester -> solo 7 viales: {lista_b}")

# admin sin env -> ve las 5 (comportamiento actual)
auth._cliente = lambda: _FakeCliente(_FakeUser("uid-admin", "leonardo@convrsations.ai"))
lista_b2 = llamar_ciudades("Bearer TOKEN-VALIDO")
ok(RAMAS_ESCUDO <= set(lista_b2), f"(b2) sin env + admin -> ve las 5 escudo: {sorted(set(lista_b2) - set(PROD_ANON))}")

# (c) con env + token valido tester -> aparecen las 5
api._MVP_RAMAS_ABIERTAS = True
auth._cliente = lambda: _FakeCliente(_FakeUser("uid-tester", "tester@example.com"))
lista_c = llamar_ciudades("Bearer TOKEN-VALIDO")
ok(RAMAS_ESCUDO <= set(lista_c), f"(c) con env + tester -> 5 escudo visibles: {sorted(set(lista_c) - set(PROD_ANON))}")
ok(set(lista_c) == set(PROD_ANON) | RAMAS_ESCUDO, f"(c) anonimo + escudo ({len(lista_c)} ramas)")

# (d) con env + anonimo -> NO aparecen
lista_d = llamar_ciudades(None)
ok(lista_d == PROD_ANON, f"(d) con env + anonimo -> solo 7 viales: {lista_d}")

# token roto con env -> no explota, cae a anonimo
auth._cliente = lambda: _FakeCliente(_FakeUser(None, None))
lista_e = llamar_ciudades("Bearer TOKEN-ROTO")
ok(lista_e == PROD_ANON, f"(e) token roto con env -> anonimo degradado: {lista_e}")

# ---------------------------------------------------------------------------
print("\n--- Cuota MVP_QUOTA (auth.obtener_usuario) ---")
# IMPORTANTE: restaurar obtener_usuario real (arriba se monkeypateo para /ciudades)
auth.obtener_usuario = _obtener_real
class _FakeRow:
    def __init__(self, data):
        self.data = data
class _FakeTable:
    def __init__(self, data): self._d = data
    def select(self, cols): return self
    def eq(self, k, v): return self
    def single(self): return self
    def execute(self): return _FakeRow(self._d)
class _FakeSB:
    def __init__(self, data): self._d = data
    def table(self, name): return _FakeTable(self._d)

def fila(limite):
    return {"id": "uid-x", "email": "tester@example.com", "plan": "gratis",
            "queries_usadas": 3, "queries_limite": limite, "plan_expira": None,
            "es_b2b": False}

os.environ.pop("MVP_QUOTA", None)
auth._cliente = lambda: _FakeSB(fila(2))
u = auth.obtener_usuario("uid-x")
ok(u.queries_limite == 2, f"(f0) sin env -> limite sigue en 2: {u.queries_limite}")

os.environ["MVP_QUOTA"] = "120"
auth._cliente = lambda: _FakeSB(fila(2))
u = auth.obtener_usuario("uid-x")
ok(u.queries_limite == 120, f"(f) MVP_QUOTA=120 + limite 2 -> sube a 120: {u.queries_limite}")
ok(u.tiene_queries, "(f) tiene_queries True con 3/120")

auth._cliente = lambda: _FakeSB(fila(200))
u = auth.obtener_usuario("uid-x")
ok(u.queries_limite == 200, f"(g) limite 200 NO baja a 120: {u.queries_limite}")

os.environ["MVP_QUOTA"] = "garbage"
auth._cliente = lambda: _FakeSB(fila(2))
u = auth.obtener_usuario("uid-x")
ok(u.queries_limite == 2, f"(h) MVP_QUOTA=garbage no rompe: {u.queries_limite}")
os.environ.pop("MVP_QUOTA", None)

print("\n" + "=" * 72)
if fails:
    print(f"RESULTADO: XX {len(fails)} fallo(s) — NO commitear.")
    for f in fails:
        print("   - " + f)
    sys.exit(1)
print("RESULTADO: OK TODO VERDE ($0). Cambios A y B listos para commit.")
sys.exit(0)
