#!/usr/bin/env python3
"""Compara detalle (listas [rama, caso, HIT/MISS, pos]) entre snapshots."""
import json

pre = json.load(open('/home/leoncio13_/code/paso-cero/tests/_recall_preB_16casos.json'))
post = json.load(open('/home/leoncio13_/code/paso-cero/tests/_recall_postB_FISCAL-SAT.json'))

pi = {(d[0], d[1]): (d[2], d[3]) for d in pre['detalle']}
qi = {(d[0], d[1]): (d[2], d[3]) for d in post['detalle']}

print(f"{'RAMA':<12}{'CASO':<45}{'PRE':<12}{'POST':<12}")
for k in qi:
    a = pi.get(k, ('?', None))
    b = qi[k]
    mark = ''
    if a[0] != b[0]:
        mark = '  <== CAMBIO'
    print(f"{k[0]:<12}{k[1][:44]:<45}{str(a):<12}{str(b):<12}{mark}")
