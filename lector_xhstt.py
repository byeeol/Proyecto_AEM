"""
lector_xhstt.py
Lectura de instancias XHSTT (formato ITC-2011) y escritura de soluciones XML.
"""

from lxml import etree


# ──────────────────────────────────────────────
# Estructuras de datos
# ──────────────────────────────────────────────

class Instancia:
    def __init__(self):
        self.nombre        = ""
        self.timeslots     = []          # lista de {"id": str, "index": int}
        self.timegroups    = {}          # id_tg -> lista de timeslot_ids
        self.recursos      = {}          # id -> {"id", "tipo", "unavailable": set}
        self.eventos       = {}          # id -> Evento
        self.restricciones = []          # lista de Restriccion


class Evento:
    def __init__(self):
        self.id            = ""
        self.duracion      = 1
        self.curso         = None
        self.recursos_req  = []          # [{"role", "resource_id", "type"}]
        self.timeslot_fijo = None
        self.workload      = 0


class Restriccion:
    def __init__(self):
        self.id      = ""
        self.tipo    = ""
        self.weight  = 1
        self.hard    = False
        self.params  = {}


# ──────────────────────────────────────────────
# Parser principal
# ──────────────────────────────────────────────

def leer_instancia(ruta_xml: str) -> Instancia:
    inst = Instancia()
    tree = etree.parse(ruta_xml)
    root = tree.getroot()

    instance_node = root.find(".//Instance")
    if instance_node is None:
        instance_node = root

    inst.nombre = instance_node.get("Id", "sin_nombre")

    _leer_tiempos(instance_node, inst)
    _leer_recursos(instance_node, inst)
    _leer_eventos(instance_node, inst)
    _leer_restricciones(instance_node, inst)

    print(f"[Instancia cargada] {inst.nombre}")
    print(f"  Timeslots: {len(inst.timeslots)}, Recursos: {len(inst.recursos)}, Eventos: {len(inst.eventos)}")
    return inst


def _leer_tiempos(node, inst):
    times_node = node.find(".//Times")
    if times_node is None:
        return

    tg_node = times_node.find("TimeGroups")
    if tg_node is not None:
        for tg in tg_node:
            inst.timegroups[tg.get("Id")] = []

    idx = 0
    for t in times_node.findall(".//Time"):
        ts_id = t.get("Id")
        inst.timeslots.append({"id": ts_id, "index": idx})
        for tgref in t.findall(".//TimeGroups/TimeGroup"):
            tg_ref_id = tgref.get("Reference")
            if tg_ref_id in inst.timegroups:
                inst.timegroups[tg_ref_id].append(ts_id)
        idx += 1


def _leer_recursos(node, inst):
    resources_node = node.find(".//Resources")
    if resources_node is None:
        return

    for r in resources_node.findall(".//Resource"):
        r_id   = r.get("Id")
        tipo   = ""
        rt     = r.find("ResourceType")
        if rt is not None:
            tipo = rt.get("Reference", "")

        unavailable = set()
        for ua in r.findall(".//AvailabilityTimes/TimeGroup"):
            unavailable.add(ua.get("Reference", ""))

        inst.recursos[r_id] = {"id": r_id, "tipo": tipo, "unavailable": unavailable}


def _leer_eventos(node, inst):
    events_node = node.find(".//Events")
    if events_node is None:
        return

    for e in events_node.findall(".//Event"):
        ev         = Evento()
        ev.id      = e.get("Id")
        dur_node   = e.find("Duration")
        ev.duracion = int(dur_node.text) if dur_node is not None else 1
        curso_node = e.find("Course")
        if curso_node is not None:
            ev.curso = curso_node.get("Reference")
        wl_node    = e.find("Workload")
        ev.workload = int(wl_node.text) if wl_node is not None else 0

        for rr in e.findall(".//Resources/Resource"):
            ev.recursos_req.append({
                "role":        rr.get("Role", ""),
                "resource_id": rr.get("Reference"),
                "type":        rr.get("ResourceType")
            })

        ts_node = e.find(".//Time")
        if ts_node is not None:
            ev.timeslot_fijo = ts_node.get("Reference")

        inst.eventos[ev.id] = ev


def _leer_restricciones(node, inst):
    constraints_node = node.find(".//Constraints")
    if constraints_node is None:
        return

    for c in constraints_node:
        # ──────────────────────────────────────────────────────────────
        # ¡FILTRO CRÍTICO!: Si el nodo es un comentario, lo saltamos
        # ──────────────────────────────────────────────────────────────
        if not isinstance(c.tag, str):
            continue

        r        = Restriccion()
        r.id     = c.get("Id", "")
        r.tipo   = c.tag
        r.weight = int(c.get("Weight", 1))
        r.hard   = c.get("Required", "false").lower() == "true"
        r.params = {}
        for child in c:
            r.params[child.tag] = child.text or child.get("Reference", "") or {}
        inst.restricciones.append(r)


# ──────────────────────────────────────────────
# Escritura de solución XML
# ──────────────────────────────────────────────

def escribir_solucion(instancia, solucion: dict, ruta_salida: str):
    """
    solucion: dict  evento_id -> timeslot_id
    """
    root    = etree.Element("HighSchoolTimetableArchive")
    sg_wrap = etree.SubElement(root, "SolutionGroups")
    sg      = etree.SubElement(sg_wrap, "SolutionGroup")
    sg.set("Id", "solution_group")
    sol     = etree.SubElement(sg, "Solution")
    sol.set("Reference", instancia.nombre)
    ev_root = etree.SubElement(sol, "Events")

    for ev_id, ts_id in solucion.items():
        if ts_id is None:
            continue
        ev_node   = etree.SubElement(ev_root, "Event")
        ev_node.set("Reference", ev_id)
        time_node = etree.SubElement(ev_node, "Time")
        time_node.set("Reference", ts_id)

        ev = instancia.eventos.get(ev_id)
        if ev:
            for rr in ev.recursos_req:
                if rr["resource_id"]:
                    rn = etree.SubElement(ev_node, "Resource")
                    rn.set("Reference", rr["resource_id"])
                    if rr["role"]:
                        rn.set("Role", rr["role"])

    etree.ElementTree(root).write(
        ruta_salida, pretty_print=True,
        xml_declaration=True, encoding="UTF-8"
    )
    print(f"[Solución escrita] -> {ruta_salida}")
