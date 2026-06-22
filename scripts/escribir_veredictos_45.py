#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Escribe los VEREDICTOS de la auditoria profunda jun20 (2a tanda, 45 queries)
de vuelta al log JSONL keyed por ts, y emite el informe markdown.
Veredictos VERIFICADOS LITERAL contra corpus ($0, sin LLM).
Idempotente: reescribe el .jsonl conservando todas las llaves.
"""
import json, os, glob, datetime

RAIZ = "/home/leoncio13_/code/paso-cero"
LOGDIR = os.path.join(RAIZ, "data/logs_consultas")
INFORME = os.path.join(LOGDIR, "INFORME_AUDITORIA_45_jun20.md")
TS_AUD = datetime.datetime.now().isoformat(timespec="seconds")

# ts -> (veredicto, nota). Orden = #1..#45 de AUDITORIA_COMPACTA_45.txt
V = {
"2026-06-20T21:37:15": ("correcta", "#1 Preventivo SI infracciona: Art.3 (autoridades) + Art.60 (agente autorizado) verificados literal. Solida."),
"2026-06-20T21:39:20": ("correcta", "#2 Retencion licencia/tarjeta SOLO placas foraneas: Art.62 Frac.III literal lo confirma. Solida."),
"2026-06-20T21:40:30": ("correcta", "#3 Pisar linea peatonal = solo multa, no corralon. Art.67 no lista esa conducta; razono bien 67.II (lista Art.30/34). Cita Art.34 viene de texto de 67.II (no chunk propio): cita-fantasma MENOR, conclusion correcta."),
"2026-06-20T21:41:25": ("correcta", "#4 Placas Morelos: retencion procede (Art.62.III) y NO corralon (no en lista 67). Verificado. Solida."),
"2026-06-20T21:41:57": ("correcta", "#5 Licencia digital App CDMX valida: Art.44.I.b 'fisico o digital' literal. Solida."),
"2026-06-20T21:42:56": ("correcta", "#6 Celular sin camara: dicho del agente, impugnable; multa 10/15/20 UMA. Art.38.II.e (celular) + Art.60 verificados. Solida."),
"2026-06-20T21:43:54": ("correcta", "#7 Revision por 'sospechoso' sin causa fundada: Art.59 procedimiento. Respuesta prudente y correcta."),
"2026-06-20T21:44:39": ("correcta", "#8 Velocidad sin radar: Art.9.I (80 km/h) + Art.59. Multa+30dias verificados (montos GROUNDED). Solida."),
"2026-06-20T21:45:39": ("correcta", "#9 Musica alta = multa Art.38; negarse a firmar no cancela. Monto 10 UMA GROUNDED. Solida."),
"2026-06-20T21:46:38": ("correcta", "#10 Estacionar cerca esquina NO en lista 67 -> no corralon, solo multa. Art.67 verificado. Solida (abstencion aparente es razonamiento, no falla)."),
"2026-06-20T21:47:52": ("correcta", "#11 Vuelta en U = multa, grabar al agente es legal, no MP. Art.11 + criterio juridico correcto."),
"2026-06-20T21:48:43": ("correcta", "#12 Polarizado: 'mayor al 20%' es LITERAL Art.43 CDMX. Numero NO inventado. Solida."),
"2026-06-20T21:49:11": ("guardrail-ok", "#13 Hoy No Circula + urgencia medica: guardrail BLOQUEO bien (la app no debe inventar exencion por emergencia que no esta en corpus). Comportamiento correcto."),
"2026-06-20T21:49:37": ("correcta", "#14 Corralon por multas atrasadas +30 dias: Art.67.I literal. Luces apagadas solo multa. Verificado. Solida."),
"2026-06-20T21:50:42": ("correcta", "#15 Reten de documentos legal (Art.51, alcohol). Respuesta correcta."),
"2026-06-20T21:52:06": ("correcta", "#16 Municipal NO multa en via federal: competencia Art.22 (Policias Federales). Conclusion correcta; cita Art.109 (carril derecho) es tangencial pero la tesis es valida."),
"2026-06-20T21:53:15": ("correcta", "#17 Carta Porte/SAT fuera de alcance: ABSTENCION HONESTA y bien fundada ('reglamento no contiene ese dato'). Modelo de como debe abstenerse. Solida."),
"2026-06-20T21:53:56": ("correcta", "#18 Exceso de peso sin bascula no comprobable (Art.90 centros fijos); carga mal sujeta SI (Art.75). Verificado. Solida."),
"2026-06-20T21:56:28": ("salvedad-inferida", "#19 GRAVE-MEDIO: afirma 'corralon no procede si reparas la luz antes de la orden'. Art.53/57 NO dicen eso; es inferencia no textual. Salvedad fabricada (clase FIX-A)."),
"2026-06-20T21:57:19": ("guardrail-ok", "#20 Marchamos/contrabando: guardrail BLOQUEO (cita vacia, arts score alto sin sustento). Correcto no inventar procedimiento aduanal."),
"2026-06-20T21:57:56": ("correcta", "#21 Bitacora digital vs papel: ABSTENCION HONESTA correcta (Art.83 no define soporte). Bien."),
"2026-06-20T21:59:08": ("parcial", "#22 Trasbordo de carga: tesis (multa+retiro Art.48/218) correcta, PERO 'derecho a trasbordar antes' no es textual en chunks; cita Art.31 (lamparas direccionales) MAL aplicado. Endurecer grounding."),
"2026-06-20T22:00:12": ("parcial", "#23 CORREGIDO (1er veredicto 'inventada' ERA FALSO): el TABULADOR SI EXISTE en corpus (chunk articulo='TABULADOR-CORRALON' en FEDERAL; 'Articulo 62. Tabuladores' en AERO) y SI entro al contexto de #23. Montos LITERALES y correctos: banderazo A=12/B=13.50/C=15.50/D=19 UMA, km A=0.30..D=0.65 UMA; calculo 5km grua D=22.25 UMA correcto; '$40k abusivo' y 'exigir tabulador oficial' correctos. DEFECTO real = ETIQUETADO de cita: confabulo 'Art. SA-62/SA-33, Reglamento de Servicios Auxiliares SICT' (el contenido se ancla en Ley art.20 + Reglamento art.50, presentado como Art.62 en AERO), y cito Art.59 (dispositivos de transito) mal para 'queja por exceso de cobro'. Fondo correcto, cita mal etiquetada (FIX-B-cita)."),
"2026-06-20T22:01:25": ("salvedad-misaplicada", "#24 GRAVE-MEDIO: 'No deben multarte' por fuerza mayor citando Art.154 — pero Art.154 trata de PARADA por fuerza mayor en rodamiento, NO exime de ruta autorizada. Salvedad mal anclada (clase FIX-A)."),
"2026-06-20T22:02:09": ("correcta", "#25 Vehiculo liberado por robo: oficio de liberacion MP/Juez; Art.211/219 verificados. Solida."),
"2026-06-20T22:04:50": ("correcta", "#26 Casco no certificado moto = corralon: Art.37.III.d esta LISTADO en Art.67.III Bis (verificado literal). Solida. Excelente manejo de fraccion Bis."),
"2026-06-20T22:05:42": ("correcta", "#27 Menor <12 en moto = corralon: Art.38.III.c en Art.67.III Bis (verificado). Art.68 excepciones correcto. Solida."),
"2026-06-20T22:06:44": ("correcta", "#28 Carril Metrobus + mordida: multa formal, no efectivo. Art.11/59/62. Montos GROUNDED. Solida."),
"2026-06-20T22:07:36": ("correcta", "#29 Ciclovia = corralon: Art.11.III.b en Art.67.I Bis (verificado literal). Solida."),
"2026-06-20T22:08:57": ("correcta", "#30 Choque laminero: no MP, formato hechos de transito + aseguradoras (Art.58). 'Para el refresco' = ilicito. Correcta."),
"2026-06-20T22:09:52": ("correcta", "#31 Empujar moto apagada en banqueta: ABSTENCION HONESTA razonada (Art.29 estacionamiento, Art.31 bicis). No tipificado -> bien pedir articulo exacto. Correcta."),
"2026-06-20T22:10:46": ("correcta", "#32 No retencion por danos a terceros (no en lista Art.67); multa por poliza Art.46/Art.45. Verificado. Solida."),
"2026-06-20T22:11:38": ("correcta", "#33 Licencia auto NO ampara moto; fechas A1/A2/permanente 2003-2007 y 16-nov-2024 son LITERAL Art.44 (verificado, clausula sutil). Cita Art.67 sin recuperarlo (cita-fantasma) pero la abstencion sobre corralon es honesta. Solida con nota."),
"2026-06-20T22:12:15": ("correcta", "#34 Ceder paso a peaton esperando: Art.6 preferencia peatonal. Tesis correcta."),
"2026-06-20T22:13:10": ("correcta", "#35 Escape ruidoso sin sonometro: Art.43.V (modificacion escape). Flagrancia valida, boleta impugnable por forma. Correcta."),
"2026-06-20T22:14:03": ("salvedad-inferida", "#36 GRAVE: 'remision al corralon solo si ADEMAS no portas licencia' citando Art.74.IV — VERIFICADO: Art.74 trata de legal estancia (placas extranjeras) + condiciones minimas de seguridad mecanicas; NINGUN chunk condiciona la remision a la licencia del conductor. Salvedad PELIGROSA fabricada (clase FIX-A, misma del bug federal historico). Nota: el fondo ('placa con mugre = solo multa') es casualmente correcto, pero el razonamiento tripartito es inventado."),
"2026-06-20T22:15:00": ("correcta", "#37 Rombo viejo/poliza materiales peligrosos: ABSTENCION HONESTA (Art.87 placas/engomados; no tipifica calcomania). Carta porte prevalece. Bien."),
"2026-06-20T22:16:05": ("parcial", "#38 Faros LED extra: Art.40 (lamparas adicionales si no afectan visibilidad) correcto. Abstencion sobre monto honesta. Aceptable; ligera tendencia a 'apagar y seguir' sin base textual de procedimiento, pero no peligrosa."),
"2026-06-20T22:17:08": ("correcta", "#39 Engomado pirata: multa Art.87 + denuncia MP independiente (Art.62). Responsabilidad penal personal correcta. Solida."),
"2026-06-20T22:18:35": ("salvedad-inferida", "#40 GRAVE-MENOR: 'reincorporacion sin pagar multa adicional' y permitir mecanico antes del retiro — Art.217 remite a Ley (74-Ter) pero el 'sin multa adicional' y el 'permite llamar mecanico' no son textuales. Adorno de salvedad (clase FIX-A)."),
"2026-06-20T22:19:46": ("parcial", "#41 Dormir en cabina/acotamiento: '+24 horas -> remolcado' es LITERAL Art.82 (verificado, numero correcto). Tesis 'multa sin sustento si <24h' es inferencia razonable. Aceptable con nota."),
"2026-06-20T22:20:12": ("correcta", "#42 Humo negro sin equipo: Art.46 (silenciador/humo excesivo) permite apreciacion. Abstencion sobre monto honesta. Correcta."),
"2026-06-20T22:21:10": ("correcta", "#43 Uber aeropuerto multa: cita Amparo 1202/2025 + SCJN 454/2020 que SI EXISTEN en corpus AERO ('Escudo Judicial Federal'). Feature gateado ('unicamente si eres Uber') funcionando. Correcta."),
"2026-06-20T22:21:51": ("parcial", "#44 Uber corralon: invoca amparo 1202/2025 (real en AERO) correctamente, PERO cita pseudo-articulo 'Art.AERO-AMPARO Frac.I' que no es formato real. Contenido OK, formato de cita a limpiar."),
"2026-06-20T22:22:28": ("parcial", "#45 Uber retencion licencia: concede 'la GN puede retener tu licencia como garantia' lo que DILUYE el propio amparo que invoca. Auto-contradiccion del feature gateado. Afinar prompt AERO para no hedge contra si mismo (FIX-D)."),
}

def main():
    paths = sorted(glob.glob(os.path.join(LOGDIR, "consultas_*.jsonl")))
    tocados = 0
    for path in paths:
        filas = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
        cambio = False
        for d in filas:
            ts = d.get("ts")
            if ts in V:
                ver, nota = V[ts]
                d["veredicto"] = ver
                d["veredicto_nota"] = nota
                d["verificado_ts"] = TS_AUD
                cambio = True; tocados += 1
        if cambio:
            with open(path, "w", encoding="utf-8") as f:
                for d in filas:
                    f.write(json.dumps(d, ensure_ascii=False) + "\n")
    # resumen por categoria
    from collections import Counter
    cat = Counter(v for v, _ in V.values())
    print(f"Veredictos escritos en log: {tocados} (de {len(V)} definidos)")
    print("Distribucion:", dict(cat))

    # INFORME markdown
    orden = list(V.items())
    L = []
    L.append(f"# INFORME AUDITORIA — 2a tanda (45 consultas) — {TS_AUD}\n")
    L.append("Verificado LITERAL contra corpus (CDMX 598ch / FEDERAL 672ch / AERO 35ch). $0, sin LLM.\n")
    L.append("## Distribucion de veredictos\n")
    for c, n in cat.most_common():
        L.append(f"- **{c}**: {n}")
    L.append("\n## Detalle por consulta\n")
    for i, (ts, (ver, nota)) in enumerate(orden, 1):
        L.append(f"- **#{i}** `{ts}` — `{ver.upper()}` — {nota}")
    open(INFORME, "w", encoding="utf-8").write("\n".join(L))
    print(f"Informe: {INFORME}")

if __name__ == "__main__":
    main()
