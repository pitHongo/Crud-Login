# Cálculos del core (rendimiento de eventos). Son funciones simples, sin HTTP:
# la vista recibe la petición, llama a estas funciones y responde.
from collections import defaultdict
from decimal import Decimal

from .models import Evento, Inversion, Venta

# Niveles de ocupación (%): Alta >= 80, Media 50 a 79.9, Baja < 50
OCUPACION_ALTA = 80
OCUPACION_MEDIA = 50

# Aviso del recomendador: si la publicidad es menos de este % del costo total, hay poca promoción.
UMBRAL_PUBLICIDAD = 10


def nivel_ocupacion(ocupacion):
    if ocupacion >= OCUPACION_ALTA:
        return "Alta"
    if ocupacion >= OCUPACION_MEDIA:
        return "Media"
    return "Baja"


def _eventos_realizados(desde=None, hasta=None, ciudad=None, recinto_id=None, evento_id=None):
    """Solo los eventos 'Realizado' entran al análisis, con los filtros opcionales."""
    eventos = (Evento.objects.filter(estado=Evento.REALIZADO)
               .select_related("recinto").prefetch_related("ventas", "inversiones"))
    if desde:
        eventos = eventos.filter(fecha__gte=desde)
    if hasta:
        eventos = eventos.filter(fecha__lte=hasta)
    if ciudad:
        eventos = eventos.filter(recinto__ciudad__iexact=ciudad)
    if recinto_id:
        eventos = eventos.filter(recinto_id=recinto_id)
    if evento_id:
        eventos = eventos.filter(id=evento_id)
    return eventos


def _metricas_evento(evento):
    """Números sin redondear de un evento: ocupación e ingresos."""
    ventas = evento.ventas.all()
    entradas = sum((v.monto for v in ventas if v.tipo == Venta.ENTRADA), Decimal(0))
    merch = sum((v.monto for v in ventas if v.tipo == Venta.MERCHANDISING), Decimal(0))
    ingresos = entradas + merch
    costo = evento.costo_total
    utilidad = ingresos - costo
    return {
        "id": evento.id, "nombre": evento.nombre, "fecha": evento.fecha,
        "recinto_id": evento.recinto_id, "recinto": evento.recinto.nombre,
        "ciudad": evento.recinto.ciudad,
        "asistencia": evento.asistencia, "aforo": evento.recinto.aforo,
        "ocupacion": evento.asistencia / evento.recinto.aforo * 100,
        "ingresos_entradas": entradas, "ingresos_merch": merch, "ingresos_totales": ingresos,
        "categoria": evento.get_categoria_display(),
        "costo_total": costo, "utilidad": utilidad,
        # ROI (%) = utilidad / costo total × 100. Sin costos cargados no se puede calcular.
        "roi": float(utilidad / costo * 100) if costo > 0 else None,
        "inversores": len(evento.inversiones.all()),
        "porcentaje_invertido": sum((i.porcentaje for i in evento.inversiones.all()), Decimal(0)),
    }


def _presentar(m):
    """Redondea un evento para mostrarlo y le agrega su nivel."""
    asistencia = m["asistencia"]
    return {
        "id": m["id"], "nombre": m["nombre"], "fecha": m["fecha"],
        "recinto": m["recinto"], "ciudad": m["ciudad"],
        "asistencia": asistencia, "aforo": m["aforo"],
        "ocupacion": round(m["ocupacion"], 1),
        "nivel": nivel_ocupacion(m["ocupacion"]),
        "ingresos_entradas": float(m["ingresos_entradas"]),
        "ingresos_merch": float(m["ingresos_merch"]),
        "ingresos_totales": float(m["ingresos_totales"]),
        "ingreso_por_asistente": round(float(m["ingresos_totales"]) / asistencia, 2) if asistencia else 0,
        "categoria": m["categoria"],
        "costo_total": float(m["costo_total"]),
        "utilidad": float(m["utilidad"]),
        "roi": round(m["roi"], 1) if m["roi"] is not None else None,
        "inversores": m["inversores"],
        "porcentaje_invertido": float(m["porcentaje_invertido"]),
    }


def rendimiento(desde=None, hasta=None, ciudad=None, recinto_id=None, evento_id=None):
    """Resumen, detalle por evento (con diferencia vs promedio) y ranking de recintos."""
    metricas = [_metricas_evento(e) for e in _eventos_realizados(desde, hasta, ciudad, recinto_id, evento_id)]
    if not metricas:
        return {"resumen": {"eventos_analizados": 0, "ocupacion_promedio": 0,
                            "ingresos_totales": 0, "ingreso_por_asistente": 0,
                            "costos_totales": 0, "utilidad_total": 0, "roi_global": None},
                "eventos": [], "ranking_recintos": []}

    promedio = sum(m["ocupacion"] for m in metricas) / len(metricas)
    ingresos = sum(m["ingresos_totales"] for m in metricas)
    asistentes = sum(m["asistencia"] for m in metricas)
    costos = sum(m["costo_total"] for m in metricas)

    eventos = []
    for m in sorted(metricas, key=lambda m: m["ocupacion"], reverse=True):
        evento = _presentar(m)
        evento["diferencia_vs_promedio"] = round(m["ocupacion"] - promedio, 1)  # puntos porcentuales
        eventos.append(evento)

    por_recinto = defaultdict(list)
    for m in metricas:
        por_recinto[m["recinto_id"]].append(m)
    ranking = [{
        "recinto": lista[0]["recinto"], "ciudad": lista[0]["ciudad"], "eventos": len(lista),
        "ocupacion_promedio": round(sum(m["ocupacion"] for m in lista) / len(lista), 1),
        "ingresos_totales": float(sum(m["ingresos_totales"] for m in lista)),
    } for lista in por_recinto.values()]
    ranking.sort(key=lambda r: r["ocupacion_promedio"], reverse=True)

    return {
        "resumen": {
            "eventos_analizados": len(metricas),
            "ocupacion_promedio": round(promedio, 1),
            "ingresos_totales": float(ingresos),
            "ingreso_por_asistente": round(float(ingresos) / asistentes, 2) if asistentes else 0,
            "costos_totales": float(costos),
            "utilidad_total": float(ingresos - costos),
            # ROI global = utilidad total / costos totales (solo si hay costos cargados).
            "roi_global": round(float((ingresos - costos) / costos * 100), 1) if costos > 0 else None,
        },
        "eventos": eventos,
        "ranking_recintos": ranking,
    }


def comparar(ids):
    """Métricas de los eventos 'Realizado' pedidos, en el mismo orden de los ids."""
    por_id = {e.id: e for e in _eventos_realizados().filter(id__in=ids)}
    return [_presentar(_metricas_evento(por_id[i])) for i in ids if i in por_id]


# =====================================================
# INVERSORES: historial, ROI de cada inversión y recomendador
# =====================================================

def _ingresos(evento):
    return sum((v.monto for v in evento.ventas.all()), Decimal(0))


def _porcentaje_invertido(evento):
    return sum((i.porcentaje for i in evento.inversiones.all()), Decimal(0))


def datos_inversion(inversion):
    """Montos de una inversión. La ganancia solo existe cuando el evento ya fue Realizado."""
    evento = inversion.evento
    costo = evento.costo_total
    parte = inversion.porcentaje / 100
    datos = {
        "evento_nombre": evento.nombre, "evento_fecha": evento.fecha,
        "evento_estado": evento.estado, "categoria": evento.get_categoria_display(),
        "inversor": inversion.inversor.username,
        "monto_invertido": float(round(parte * costo, 2)),
        "ganancia": None, "roi": None,
    }
    if evento.estado == Evento.REALIZADO and costo > 0:
        utilidad = _ingresos(evento) - costo
        datos["ganancia"] = float(round(parte * utilidad, 2))
        datos["roi"] = round(float(utilidad / costo * 100), 1)
    return datos


def historial_inversor(usuario):
    """Resumen del historial de un inversor y la lista de sus inversiones."""
    inversiones = (Inversion.objects.filter(inversor=usuario)
                   .select_related("evento", "inversor").prefetch_related("evento__ventas")
                   .order_by("-evento__fecha"))
    lista, porcentajes = [], []
    invertido = ganancia = invertido_cerrado = Decimal(0)
    por_categoria = defaultdict(list)
    for inv in inversiones:
        d = datos_inversion(inv)
        porcentajes.append(inv.porcentaje)
        invertido += Decimal(str(d["monto_invertido"]))
        if d["ganancia"] is not None:
            ganancia += Decimal(str(d["ganancia"]))
            invertido_cerrado += Decimal(str(d["monto_invertido"]))
            por_categoria[inv.evento.categoria].append(d["roi"])
        lista.append({"id": inv.id, "evento": inv.evento_id, "porcentaje": float(inv.porcentaje), **d})
    return {
        "resumen": {
            "inversiones": len(lista),
            "total_invertido": float(invertido),
            "ganancia_total": float(ganancia),
            "roi_total": round(float(ganancia / invertido_cerrado * 100), 1) if invertido_cerrado else None,
            "porcentaje_maximo": float(max(porcentajes)) if porcentajes else None,
            "porcentaje_promedio": round(float(sum(porcentajes) / len(porcentajes)), 1) if porcentajes else None,
            # ROI promedio por categoría, solo con eventos ya realizados.
            "por_categoria": {c: round(sum(r) / len(r), 1) for c, r in por_categoria.items()},
        },
        "inversiones": lista,
    }


def _roi_por_categoria():
    """ROI promedio de todos los eventos Realizados (con costos) de cada categoría."""
    rois = defaultdict(list)
    for e in _eventos_realizados():
        m = _metricas_evento(e)
        if m["roi"] is not None:
            rois[e.categoria].append(m["roi"])
    return {c: round(sum(r) / len(r), 1) for c, r in rois.items()}


def recomendaciones(usuario):
    """Eventos Programados que encajan con el historial del inversor, y los que se descartan (con motivo)."""
    resumen = historial_inversor(usuario)["resumen"]
    por_categoria = resumen["por_categoria"]
    nombres = dict(Evento.CATEGORIAS)
    buenas = {c for c, roi in por_categoria.items() if roi >= 0}
    maximo, promedio = resumen["porcentaje_maximo"], resumen["porcentaje_promedio"]
    roi_categoria = _roi_por_categoria()
    ya_invertidos = set(Inversion.objects.filter(inversor=usuario).values_list("evento_id", flat=True))

    recomendados, descartados = [], []
    programados = (Evento.objects.filter(estado=Evento.PROGRAMADO)
                   .select_related("recinto").prefetch_related("inversiones").order_by("fecha"))
    for e in programados:
        if e.id in ya_invertidos:
            continue
        costo = e.costo_total
        minimo = float(e.porcentaje_minimo_inversion)
        disponible = float(100 - _porcentaje_invertido(e))
        base = {"id": e.id, "nombre": e.nombre, "fecha": e.fecha, "recinto": e.recinto.nombre,
                "ciudad": e.recinto.ciudad, "categoria": e.get_categoria_display(),
                "costo_total": float(costo), "porcentaje_minimo": minimo,
                "porcentaje_disponible": disponible, "roi_categoria": roi_categoria.get(e.categoria)}

        if costo <= 0:
            descartados.append({**base, "motivo": "Aún no tiene costos cargados."})
            continue
        if disponible < minimo:
            descartados.append({**base, "motivo": f"Ya no tiene cupo: queda {disponible:g} % y exige mínimo {minimo:g} %."})
            continue
        if por_categoria:  # con historial cerrado se filtra por categoría y por monto habitual
            if e.categoria not in por_categoria:
                motivo = f"Nunca has invertido en eventos {nombres[e.categoria]}."
            elif e.categoria not in buenas:
                motivo = f"En {nombres[e.categoria]} tu ROI promedio fue negativo ({por_categoria[e.categoria]:g} %)."
            elif minimo > maximo:
                motivo = f"Exige mínimo {minimo:g} % y tu máximo invertido ha sido {maximo:g} %."
            else:
                motivo = None
            if motivo:
                descartados.append({**base, "motivo": motivo})
                continue

        razones, avisos = [], []
        if por_categoria:
            razones.append(f"Coincide con tu categoría {nombres[e.categoria]}, donde tu ROI promedio fue {por_categoria[e.categoria]:g} %.")
            razones.append(f"Su mínimo ({minimo:g} %) está dentro de lo que sueles invertir (máximo {maximo:g} %).")
            sugerido = min(max(round(promedio), minimo), maximo, disponible)
        else:
            razones.append("Aún no tienes historial con resultados: te mostramos los eventos abiertos.")
            sugerido = minimo
        if e.costo_publicidad / costo * 100 < UMBRAL_PUBLICIDAD:
            avisos.append(f"Poca publicidad: solo {float(e.costo_publicidad / costo * 100):.1f} % del costo del evento.")
        recomendados.append({**base, "razones": razones, "avisos": avisos,
                             "porcentaje_sugerido": float(sugerido),
                             "monto_sugerido": float(round(Decimal(str(sugerido)) / 100 * costo, 2))})

    recomendados.sort(key=lambda r: (r["roi_categoria"] is None, -(r["roi_categoria"] or 0)))
    return {"historial": resumen, "recomendaciones": recomendados, "descartados": descartados}
