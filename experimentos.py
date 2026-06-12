"""
experimentos.py
Ejecuta el solucionador múltiples veces sobre distintas instancias y genera tablas/gráficos.

Uso:
    python experimentos.py --instancias datos/ --replicas 5 --tiempo 300 --algoritmo svns
"""

import argparse
import os
import json
import glob
import statistics
import time
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from lector_xhstt  import leer_instancia
from evaluador      import evaluar
from vns_algorithm  import bvns, rvns, svnd, svns


ALGORITMOS = {"bvns": bvns, "rvns": rvns, "svnd": svnd, "svns": svns}


def parse_args():
    p = argparse.ArgumentParser(description="Experimentos masivos HSTP")
    p.add_argument("--instancias", required=True, help="Carpeta con archivos XML")
    p.add_argument("--tiempo",     type=float, default=300.0)
    p.add_argument("--replicas",   type=int,   default=5)
    p.add_argument("--algoritmo",  default="svns", choices=list(ALGORITMOS.keys()))
    p.add_argument("--alpha",      type=float, default=1.0)
    p.add_argument("--salida",     default="resultados.json")
    return p.parse_args()


def ejecutar_replica(instancia, algoritmo, semilla, tiempo, alpha):
    func = ALGORITMOS[algoritmo]
    if algoritmo == "svns":
        mejor, hist = func(instancia, tiempo_max=tiempo, semilla=semilla,
                           alpha=alpha, verbose=False)
    else:
        mejor, hist = func(instancia, tiempo_max=tiempo, semilla=semilla, verbose=False)
    inf, qual = evaluar(instancia, mejor)
    return inf, qual, hist


def main():
    args = parse_args()

    xmls = sorted(glob.glob(os.path.join(args.instancias, "*.xml")))
    if not xmls:
        print(f"[ERROR] No se encontraron archivos .xml en {args.instancias}")
        return

    resultados = {}

    for xml_path in xmls:
        nombre = os.path.splitext(os.path.basename(xml_path))[0]
        print(f"\n{'─'*50}")
        print(f"  Instancia: {nombre}  ({args.replicas} réplicas × {args.tiempo}s)")
        print(f"{'─'*50}")

        try:
            instancia = leer_instancia(xml_path)
        except Exception as e:
            print(f"  [ERROR al cargar] {e}")
            continue

        infs  = []
        quals = []
        historiales = []

        for rep in range(1, args.replicas + 1):
            semilla = rep
            print(f"  Réplica {rep}/{args.replicas} ...", end=" ", flush=True)
            t0 = time.time()
            inf, qual, hist = ejecutar_replica(instancia, args.algoritmo,
                                                semilla, args.tiempo, args.alpha)
            elapsed = time.time() - t0
            print(f"inf={inf:.0f}  qual={qual:.0f}  ({elapsed:.0f}s)")
            infs.append(inf)
            quals.append(qual)
            historiales.append(hist)

        resultados[nombre] = {
            "algoritmo": args.algoritmo,
            "replicas":  args.replicas,
            "tiempo":    args.tiempo,
            "inf":  {"media": statistics.mean(infs),
                     "mejor": min(infs),
                     "peor":  max(infs),
                     "std":   statistics.stdev(infs) if len(infs) > 1 else 0},
            "qual": {"media": statistics.mean(quals),
                     "mejor": min(quals),
                     "peor":  max(quals),
                     "std":   statistics.stdev(quals) if len(quals) > 1 else 0}
        }

        # Gráfico de convergencia promedio
        _grafico_convergencia(historiales, nombre, args.algoritmo)

    # ── Guardar JSON ──────────────────────────────────────
    os.makedirs("logs", exist_ok=True)
    ruta_res = os.path.join("logs", args.salida)
    with open(ruta_res, "w") as f:
        json.dump(resultados, f, indent=2)
    print(f"\n[Resultados guardados] -> {ruta_res}")

    # ── Tabla Markdown ────────────────────────────────────
    _imprimir_tabla(resultados, args.algoritmo)
    _guardar_tabla_latex(resultados, args.algoritmo)


def _grafico_convergencia(historiales, nombre, algoritmo):
    os.makedirs("graficos", exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 4))

    for i, hist in enumerate(historiales):
        if not hist:
            continue
        ts   = [h[0] for h in hist]
        cost = [h[1] * 1_000_000 + h[2] for h in hist]
        ax.plot(ts, cost, alpha=0.6, linewidth=1, label=f"Rep {i+1}")

    ax.set_xlabel("Tiempo (s)")
    ax.set_ylabel("Costo total")
    ax.set_title(f"{nombre} — {algoritmo.upper()}")
    ax.legend(fontsize=7)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    ruta = os.path.join("graficos", f"{nombre}_{algoritmo}_convergencia.png")
    plt.savefig(ruta, dpi=110)
    plt.close()
    print(f"  [Gráfico] -> {ruta}")


def _imprimir_tabla(resultados, algoritmo):
    print(f"\n{'='*75}")
    print(f"  TABLA DE RESULTADOS — {algoritmo.upper()}")
    print(f"{'='*75}")
    header = f"{'Instancia':<30} {'Inf(med)':>9} {'Qual(med)':>10} {'Qual(mejor)':>12} {'Qual(std)':>10}"
    print(header)
    print("─" * 75)
    for nombre, r in resultados.items():
        print(f"{nombre:<30} {r['inf']['media']:>9.1f} {r['qual']['media']:>10.1f} "
              f"{r['qual']['mejor']:>12.1f} {r['qual']['std']:>10.1f}")
    print("─" * 75)


def _guardar_tabla_latex(resultados, algoritmo):
    os.makedirs("logs", exist_ok=True)
    ruta = os.path.join("logs", f"tabla_{algoritmo}.tex")
    lineas = [
        r"\begin{table}[ht]",
        r"\centering",
        r"\caption{Resultados " + algoritmo.upper() + r"}",
        r"\begin{tabular}{lrrrr}",
        r"\hline",
        r"Instancia & Inf(med) & Qual(med) & Qual(mejor) & Qual(std) \\ \hline",
    ]
    for nombre, r in resultados.items():
        lineas.append(
            f"{nombre} & {r['inf']['media']:.1f} & {r['qual']['media']:.1f} "
            f"& {r['qual']['mejor']:.1f} & {r['qual']['std']:.1f} \\\\"
        )
    lineas += [r"\hline", r"\end{tabular}", r"\end{table}"]
    with open(ruta, "w") as f:
        f.write("\n".join(lineas))
    print(f"[Tabla LaTeX] -> {ruta}")


if __name__ == "__main__":
    main()
