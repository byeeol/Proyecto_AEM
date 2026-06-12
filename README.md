# Solucionador HSTP — VNS/SVNS

Implementación del High School Timetabling Problem (HSTP) basada en el estándar **XHSTT (ITC-2011)** usando Variable Neighborhood Search y sus variantes.

**Referencia:** Fonseca & Santos (2014). *Variable Neighborhood Search based algorithms for high school timetabling.* Computers & Operations Research, 52, 203–208.

---

## Estructura del proyecto

```
hstp/
├── lector_xhstt.py   # Lector/escritor de instancias XML
├── evaluador.py      # Función de costo interna + wrapper hseval
├── movimientos.py    # Operadores de vecindad (EM, ES, RS, EBM, KM)
├── vns_algorithm.py  # BVNS, RVNS, SVND, SVNS + solución inicial
├── main.py           # Punto de entrada por línea de comandos
├── experimentos.py   # Ejecución masiva + tablas + gráficos
├── datos/            # Instancias XML (XHSTT-ITC2011)
├── soluciones/       # Soluciones XML generadas
├── logs/             # JSON con historial de costos + tablas LaTeX
└── graficos/         # Gráficos de convergencia PNG
```

---

## Instalación de dependencias

```bash
pip install lxml numpy matplotlib
```

---

## Uso rápido

### Resolver una instancia
```bash
python main.py --instancia datos/BrazilInstance2.xml --tiempo 300 --semilla 42 --algoritmo svns
```

### Parámetros de `main.py`
| Parámetro     | Tipo    | Default | Descripción                          |
|---------------|---------|---------|--------------------------------------|
| `--instancia` | str     | *requerido* | Ruta al archivo XML              |
| `--tiempo`    | float   | 300     | Tiempo límite en segundos            |
| `--semilla`   | int     | 42      | Semilla aleatoria                    |
| `--algoritmo` | str     | svns    | bvns / rvns / svnd / svns            |
| `--alpha`     | float   | 1.0     | Parámetro α de SVNS                  |
| `--salida`    | str     | auto    | Ruta XML de salida                   |
| `--log`       | str     | auto    | Ruta JSON del log                    |
| `--grafico`   | str     | auto    | Ruta PNG del gráfico                 |

### Experimentos masivos (5 réplicas × todas las instancias)
```bash
python experimentos.py --instancias datos/ --replicas 5 --tiempo 300 --algoritmo svns
```

---

## Validación con hseval (Linux/WSL)

```bash
hseval datos/BrazilInstance2.xml soluciones/BrazilInstance2_svns_s42.xml
```

O desde Python:
```python
from evaluador import evaluar_con_hseval
inf, qual = evaluar_con_hseval("datos/BrazilInstance2.xml", "soluciones/sol.xml")
print(f"Cost: {inf}/{qual}")
```

---

## Algoritmos implementados

| Algoritmo | Descripción |
|-----------|-------------|
| **BVNS**  | Basic VNS con descenso RNA completo |
| **RVNS**  | VNS reducido (sin fase de descenso) |
| **SVND**  | Descenso secuencial por vecindad k  |
| **SVNS**  | Skewed VNS — mejor variante según el paper |

### Operadores de vecindad
1. **Event Move (EM):** mueve un evento a otro timeslot
2. **Event Swap (ES):** intercambia timeslots de dos eventos
3. **Resource Swap (RS):** intercambia recursos entre eventos compatibles
4. **Block Move (EBM):** desplaza dos eventos como bloque
5. **Kempe Move (KM):** reasignación por componente conexa del grafo de conflictos

---

## Criterio de aceptación SVNS

```
Aceptar s'' si:  f(s'') - α · hamming(s'', mejor) ≤ f(mejor)
```
Con α = 1.0 (valor del paper). Permite explorar regiones alejadas del incumbente sin depender solo de aleatoriedad.

---

## Instancias de prueba

Descargar de: https://www.utwente.nl/ctit/hstt/archives/XHSTT-2011.zip

Instancias recomendadas para empezar: `BrazilInstance2`, `BrazilInstance3`, `FinlandElementarySchool`.
