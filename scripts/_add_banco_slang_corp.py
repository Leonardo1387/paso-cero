"""$0: agrega entradas CORPORATIVO al banco_slang.json (15 huellas ya validadas
verbatim contra 07-index/CORPORATIVO/metadata.json). No toca otras ramas."""
import json, shutil
from datetime import datetime

BANCO = "tests/banco_slang.json"
shutil.copy(BANCO, BANCO + f".bak_corp_{datetime.now().strftime('%Y%m%d_%H%M%S')}")

with open(BANCO) as f:
    banco = json.load(f)

banco["CORPORATIVO"] = [
    {"slang": "quiero abrir una empresa sa de cv", "gold_doc": "Ley_General_de_Sociedades_Mercantiles",
     "concepto": "SA constitución 87", "huellas": ["Sociedad anónima es la que existe bajo una denominación"]},
    {"slang": "que papeles necesito para constituir la empresa", "gold_doc": "Ley_General_de_Sociedades_Mercantiles",
     "concepto": "escritura constitutiva 91", "huellas": ["La escritura constitutiva o póliza de la sociedad anónima deberá contener"]},
    {"slang": "que facultades tiene el administrador unico", "gold_doc": "Ley_General_de_Sociedades_Mercantiles",
     "concepto": "administradores 10", "huellas": ["corresponderá a su administrador o administradores"]},
    {"slang": "donde registro mi empresa para que sea legal", "gold_doc": "Codigo_de_Comercio",
     "concepto": "RPPC 18", "huellas": ["En el Registro Público de Comercio se inscriben los actos mercantiles"]},
    {"slang": "mi empresa no puede pagar sus deudas que hago", "gold_doc": "Ley_de_Concursos_Mercantiles",
     "concepto": "concurso mercantil 2o", "huellas": ["El concurso mercantil consta de dos etapas sucesivas"]},
    {"slang": "como protejo el nombre de mi negocio", "gold_doc": "Ley_Federal_de_Proteccion_a_la_Propiedad_Industrial",
     "concepto": "marca 170", "huellas": ["el derecho a su uso exclusivo se obtiene mediante su registro"]},
    {"slang": "quiero patentar mi invento", "gold_doc": "Ley_Federal_de_Proteccion_a_la_Propiedad_Industrial",
     "concepto": "patente 2", "huellas": ["otorgamiento de patentes de invención"]},
    {"slang": "es legal que una empresa domine todo el mercado", "gold_doc": "Ley_Federal_de_Competencia_Economica",
     "concepto": "monopolios 2", "huellas": ["eliminar los monopolios, las prácticas monopólicas"]},
    {"slang": "que es un pagare o letra de cambio", "gold_doc": "Ley_General_de_Titulos_y_Operaciones_de_Credito",
     "concepto": "títulos de crédito 1o", "huellas": ["Son cosas mercantiles los títulos de crédito"]},
    {"slang": "un extranjero puede ser socio de mi empresa", "gold_doc": "Ley_de_Inversion_Extranjera",
     "concepto": "inversión extranjera 4o", "huellas": ["La inversión extranjera podrá participar en cualquier proporción en el capital social"]},
]

with open(BANCO, "w", encoding="utf-8") as f:
    json.dump(banco, f, ensure_ascii=False, indent=2)

print(f"Entradas CORPORATIVO agregadas: {len(banco['CORPORATIVO'])}")
print(f"Ramas en banco: {[k for k in banco if k != '_meta']}")
