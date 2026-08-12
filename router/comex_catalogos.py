#!/usr/bin/env python3
"""B2.2 — Loader determinista de catalogos Carta Porte 3.1.

Objetivo: lookup EXACTO contra los catalogos oficiales del SAT (JSON extraidos en
data/comex/catalogos/). JAMAS FAISS: una clave mal = Art.184-A CFF, multa. Mismo
patron que router/autoridad_multa.py del dominio vial (JSON lookup determinista).

TRAMPA RESUELTA (extraccion P3 con headers desfasados):
  - registros[0] = metadata de version del catalogo (ignorar)
  - registros[1] = headers REALES (ej. "c_ClaveProdServ", "Descripcion", ...)
  - registros[2:] = datos; la CLAVE esta en la PRIMERA columna posicional
  - artefactos float de Excel: "10101500.0" -> "10101500" (se normaliza)

API publica principal:
  cat = Catalogos()                      # lazy, cachea en memoria
  cat.existe("c_ConfigAutotransporte", "T3S3S2")     -> bool
  cat.resolver("c_TipoPermiso", "TPAF14")            -> dict {clave, descripcion, ...} | None
  cat.descripcion("c_FiguraTransporte", "01")        -> "Operador" | None
  cat.validar_cp_colonia("45010", "4259")            -> (bool, motivo)   # validacion cruzada

Todo $0 (solo lee JSON local). AISLADO del sistema vial.
"""
from __future__ import annotations
import os, re, json, glob, threading
from functools import lru_cache
from typing import Optional

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CATDIR = os.path.join(ROOT, "data", "comex", "catalogos")

# alias clave -> patron de archivo (los JSON se llaman catalogoscartaporte31__c_xxx.json)
# NOTA: incluir '_' para capturar catalogos particionados como c_colonia_1/2/3 y c_codigopostal_1
_FILE_RE = re.compile(r"__(c_[a-z0-9_]+)\.json$", re.I)

_HEADER_HINT = re.compile(r"^(c_|clave|fecha|descrip|nombre|n[uú]mero)", re.I)


def _norm_clave(v) -> str:
    """Normaliza una clave para lookup exacto y estable."""
    if v is None:
        return ""
    s = str(v).strip()
    # artefacto float de Excel: "10101500.0" -> "10101500" SOLO si el entero es la clave
    if re.fullmatch(r"\d+\.0+", s):
        s = s.split(".")[0]
    return s


def _norm_desc(v) -> str:
    """Normaliza texto de descripcion para matching case/acentos/espacios-insensible."""
    if v is None:
        return ""
    s = str(v).strip().lower()
    # quitar acentos comunes del espanol
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"),
                 ("ü", "u"), ("ñ", "n")):
        s = s.replace(a, b)
    s = re.sub(r"\s+", " ", s)
    return s


class _Catalogo:
    """Un catalogo cargado: indice {clave_norm -> registro con columnas nombradas}."""

    def __init__(self, path: str, clave_alias: str):
        self.path = path
        self.clave_alias = clave_alias
        self.columnas: list[str] = []
        self.clave_col: Optional[str] = None
        self.index: dict[str, dict] = {}
        self.n = 0
        self._build()

    def _build(self):
        with open(self.path, encoding="utf-8") as f:
            data = json.load(f)
        regs = data.get("registros", data if isinstance(data, list) else [])
        if not regs:
            return
        keys = list(regs[0].keys())
        clave_key = keys[0]  # la clave esta SIEMPRE en la primera columna posicional
        self.clave_col = clave_key
        # localizar fila de headers reales: primera fila cuyo valor de clave_key parezca header
        header_idx = None
        for i, r in enumerate(regs[: min(5, len(regs))]):
            val = str(r.get(clave_key, "")).strip()
            if _HEADER_HINT.match(val):
                header_idx = i
                break
        if header_idx is None:
            header_idx = 1 if len(regs) > 1 else 0
        header_row = regs[header_idx]
        # nombres de columna reales (mapeo posicional key_json -> nombre real)
        self.col_names = {k: (str(header_row.get(k, k)).strip() or k) for k in keys}
        self.columnas = [self.col_names[k] for k in keys]

        for r in regs[header_idx + 1:]:
            clave_raw = r.get(clave_key, "")
            clave = _norm_clave(clave_raw)
            if not clave:
                continue
            # registro con columnas renombradas a los headers reales
            named = {}
            for k in keys:
                named[self.col_names[k]] = str(r.get(k, "")).strip()
            named["_clave"] = clave
            # primer gana (no sobreescribir si clave duplicada)
            self.index.setdefault(clave, named)
        self.n = len(self.index)

    def existe(self, clave) -> bool:
        return _norm_clave(clave) in self.index

    def resolver(self, clave) -> Optional[dict]:
        return self.index.get(_norm_clave(clave))

    def _desc_index(self) -> dict[str, list[str]]:
        """Indice inverso descripcion_normalizada -> [claves]. Lazy, cacheado."""
        cached = getattr(self, "_desc_idx", None)
        if cached is not None:
            return cached
        idx: dict[str, list[str]] = {}
        # columnas candidatas a descripcion (tras la clave posicional)
        cols = [c for c in self.columnas if not c.startswith("_")]
        desc_cols = [c for c in cols
                     if c.lower().startswith(("descrip", "nombre"))] or cols[1:2]
        for clave, named in self.index.items():
            for dc in desc_cols:
                txt = _norm_desc(named.get(dc, ""))
                if txt:
                    idx.setdefault(txt, [])
                    if clave not in idx[txt]:
                        idx[txt].append(clave)
        self._desc_idx = idx
        return idx


class Catalogos:
    """Fachada determinista. Lazy-load + cache por catalogo (thread-safe)."""

    def __init__(self, catdir: str = CATDIR):
        self.catdir = catdir
        self._cache: dict[str, _Catalogo] = {}
        self._lock = threading.Lock()
        self._file_by_alias = self._descubrir()

    def _descubrir(self) -> dict[str, str]:
        idx = {}
        for p in glob.glob(os.path.join(self.catdir, "*.json")):
            m = _FILE_RE.search(os.path.basename(p))
            if m:
                idx[m.group(1).lower()] = p
        return idx

    def _alias(self, catalogo: str) -> str:
        a = catalogo.lower()
        if not a.startswith("c_"):
            a = "c_" + a
        return a

    def disponibles(self) -> list[str]:
        return sorted(self._file_by_alias.keys())

    def _load(self, catalogo: str) -> Optional[_Catalogo]:
        alias = self._alias(catalogo)
        if alias in self._cache:
            return self._cache[alias]
        path = self._file_by_alias.get(alias)
        if not path:
            return None
        with self._lock:
            if alias not in self._cache:
                self._cache[alias] = _Catalogo(path, alias)
        return self._cache[alias]

    # ---- API publica ----
    def existe(self, catalogo: str, clave) -> bool:
        c = self._load(catalogo)
        return bool(c and c.existe(clave))

    def resolver(self, catalogo: str, clave) -> Optional[dict]:
        c = self._load(catalogo)
        return c.resolver(clave) if c else None

    def descripcion(self, catalogo: str, clave) -> Optional[str]:
        r = self.resolver(catalogo, clave)
        if not r:
            return None
        for k, v in r.items():
            if k.lower().startswith("descrip") and v:
                return v
            if k.lower().startswith("nombre") and v:
                return v
        # fallback: segunda columna (tras la clave) suele ser la descripcion
        cols = [k for k in r.keys() if not k.startswith("_")]
        if len(cols) > 1 and r.get(cols[1]):
            return r[cols[1]]
        return None

    def buscar_por_descripcion(self, catalogo: str, texto: str
                               ) -> tuple[Optional[str], str, list[str]]:
        """Reverse-lookup: descripcion/nombre -> clave de catalogo.

        Devuelve (clave|None, motivo, candidatas). Match EXACTO normalizado
        (case/acentos/espacios-insensible). Si el texto ya ES una clave valida,
        la devuelve tal cual. Si hay >1 clave para la misma descripcion, no
        adivina: devuelve None y la lista de candidatas (el caller decide).
        JAMAS fuzzy/semantico: una clave mal = Art.184-A CFF.
        """
        c = self._load(catalogo)
        if c is None:
            return None, f"catalogo '{catalogo}' no disponible", []
        t = str(texto or "").strip()
        if not t:
            return None, "texto vacio", []
        # 1) si ya es una clave valida, passthrough
        if c.existe(t):
            return _norm_clave(t), "ya-es-clave", []
        # 2) match exacto por descripcion normalizada
        idx = c._desc_index()
        claves = idx.get(_norm_desc(t))
        if not claves:
            return None, f"descripcion '{t}' no encontrada en {self._alias(catalogo)}", []
        if len(claves) > 1:
            return None, f"ambiguo: '{t}' mapea a {len(claves)} claves", sorted(claves)
        return claves[0], "ok", []

    def validar(self, catalogo: str, clave) -> tuple[bool, str]:
        """(ok, motivo). motivo util para el reporte de trazabilidad del motor."""
        c = self._load(catalogo)
        if c is None:
            return False, f"catalogo '{catalogo}' no disponible (JSON no extraido)"
        if not str(clave).strip():
            return False, "clave vacia"
        if c.existe(clave):
            return True, "ok"
        return False, f"clave '{clave}' no existe en {self._alias(catalogo)} (n={c.n})"

    # ---- validacion cruzada CP <-> Colonia (c_Colonia: clave=Colonia, col1=CP) ----
    def validar_cp_colonia(self, codigo_postal: str, colonia: str) -> tuple[bool, str]:
        """La colonia debe existir Y pertenecer al CP indicado.
        En c_Colonia: col0=c_Colonia (clave), col1=c_CodigoPostal, col2=nombre.
        La clave de colonia NO es unica (se repite por CP), asi que validamos el
        PAR (cp, colonia) contra un indice de pares construido una sola vez.
        """
        cp = _norm_clave(codigo_postal)
        col = _norm_clave(colonia)
        pares = self._pares_cp_colonia()
        if not pares:
            return False, "catalogo c_Colonia no disponible"
        if (cp, col) in pares:
            return True, "ok"
        if any(c == col for _, c in pares):
            return False, f"colonia '{col}' existe pero no pertenece al CP '{cp}'"
        return False, f"colonia '{col}' no existe en c_Colonia"

    @property
    def _pares_lock(self):
        return self._lock

    def _pares_cp_colonia(self) -> set:
        cached = getattr(self, "_pares_cache", None)
        if cached is not None:
            return cached
        with self._lock:
            if getattr(self, "_pares_cache", None) is None:
                pares = set()
                import json as _json
                for part in ("c_colonia_1", "c_colonia_2", "c_colonia_3", "c_colonia"):
                    path = self._file_by_alias.get(part)
                    if not path:
                        continue
                    with open(path, encoding="utf-8") as f:
                        regs = _json.load(f).get("registros", [])
                    for r in regs:
                        keys = list(r.keys())
                        if len(keys) < 2:
                            continue
                        colv = _norm_clave(r.get(keys[0], ""))
                        cpv = _norm_clave(r.get(keys[1], ""))
                        if colv and cpv and not _HEADER_HINT.match(colv):
                            pares.add((cpv, colv))
                self._pares_cache = pares
        return self._pares_cache


# instancia modulo-level reutilizable
CATALOGOS = Catalogos()


if __name__ == "__main__":
    c = Catalogos()
    print("Catalogos disponibles:", len(c.disponibles()))
    # smoke test con los valores del XML ejemplo del usuario
    casos = [
        ("c_ConfigAutotransporte", "T3S3S2"),
        ("c_TipoPermiso", "TPAF14"),
        ("c_FiguraTransporte", "01"),
        ("c_SubTipoRem", "CTR007"),
        ("c_ClaveProdServCP", "53111502"),  # bienesTransp maquinaria
        ("c_RegistroISTMO", "No"),
    ]
    for cat, cl in casos:
        ok, motivo = c.validar(cat, cl)
        desc = c.descripcion(cat, cl)
        print(f"  {cat:26s} {cl:10s} -> {ok}  {motivo}  | {desc or ''}"[:110])
