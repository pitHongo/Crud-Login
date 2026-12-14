# Comando: python manage.py cargar_demo
# Carga los gimnasios, recintos, eventos de ejemplo (A-D realizados y E-H programados),
# un organizador de prueba (dueño de los eventos E y F), dos inversores de prueba y su historial de inversiones.
# Se puede ejecutar varias veces: no duplica datos.
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from torneo.models import Evento, Gimnasio, Inversion, Perfil, Recinto, Venta

GIMNASIOS = [("Alpha MMA", "Quito"), ("Costa Fight Club", "Guayaquil"), ("Andes Combat", "Cuenca")]
RECINTOS = [("Recinto 1", "Quito", 20000), ("Recinto 2", "Guayaquil", 8000), ("Recinto 3", "Cuenca", 5000)]

# Datos propios de cada evento: (categoría, costo peleadores, costo recinto, costo publicidad, % mínimo de inversión)
COSTOS = {
    "Evento A": (Evento.TITULO, "150000", "60000", "40000", "5"),
    "Evento B": (Evento.AMATEUR, "30000", "15000", "8000", "10"),
    "Evento C": (Evento.PROFESIONAL, "50000", "20000", "3000", "10"),
    "Evento D": (Evento.PROFESIONAL, "120000", "60000", "30000", "10"),
}

# Eventos aún no realizados, abiertos a inversión: (nombre, fecha, recinto, categoría, costos y mínimo)
PROGRAMADOS = [
    ("Evento E", date(2027, 1, 16), "Recinto 1", Evento.TITULO, "160000", "60000", "35000", "5"),
    ("Evento F", date(2027, 1, 30), "Recinto 2", Evento.PROFESIONAL, "40000", "15000", "2000", "15"),
    ("Evento G", date(2027, 2, 13), "Recinto 3", Evento.AMATEUR, "25000", "12000", "6000", "5"),
    ("Evento H", date(2027, 2, 27), "Recinto 1", Evento.PROFESIONAL, "100000", "60000", "25000", "10"),
]

# Inversores de prueba (rol inversor, contraseña de demostración) y su historial: (evento, % invertido)
INVERSORES = {
    "inversor_demo": [("Evento A", "5"), ("Evento C", "10"), ("Evento D", "10")],
    "inversor_demo2": [("Evento A", "10"), ("Evento B", "20"), ("Evento C", "15")],
}
CLAVE_DEMO = "Demo12345"
ORGANIZADOR_DEMO = "organizador_demo"
EVENTOS_DEL_ORGANIZADOR = ("Evento E", "Evento F")   # los demás eventos solo los gestiona el administrador

# (nombre, fecha, recinto, asistencia, ventas); cada venta es (tipo, descripción, cantidad, monto)
EVENTOS = [
    ("Evento A", date(2026, 9, 5), "Recinto 1", 18000, [
        (Venta.ENTRADA, "General", 15000, "225000"),
        (Venta.ENTRADA, "VIP", 3000, "135000"),
        (Venta.MERCHANDISING, "Camisetas", 800, "16000")]),
    ("Evento B", date(2026, 9, 12), "Recinto 2", 3400, [
        (Venta.ENTRADA, "General", 3400, "55200"),
        (Venta.MERCHANDISING, "Camisetas", 300, "6000")]),
    ("Evento C", date(2026, 9, 19), "Recinto 3", 3900, [
        (Venta.ENTRADA, "General", 3900, "85000"),
        (Venta.MERCHANDISING, "Camisetas", 400, "8600")]),
    ("Evento D", date(2026, 9, 26), "Recinto 1", 14000, [
        (Venta.ENTRADA, "General", 14000, "235000"),
        (Venta.MERCHANDISING, "Camisetas", 600, "15000")]),
]


class Command(BaseCommand):
    help = "Carga gimnasios, recintos, eventos, ventas e inversiones de ejemplo (Evento A a H)."

    def handle(self, *args, **opciones):
        for nombre, ciudad in GIMNASIOS:
            Gimnasio.objects.update_or_create(nombre=nombre, defaults={"ciudad": ciudad})

        recintos = {}
        for nombre, ciudad, aforo in RECINTOS:
            recintos[nombre], _ = Recinto.objects.update_or_create(
                nombre=nombre, defaults={"ciudad": ciudad, "aforo": aforo})

        for nombre, fecha, recinto, asistencia, ventas in EVENTOS:
            categoria, peleadores, sede, publicidad, minimo = COSTOS[nombre]
            evento, _ = Evento.objects.update_or_create(
                nombre=nombre, fecha=fecha,
                defaults={"recinto": recintos[recinto], "estado": Evento.REALIZADO, "asistencia": asistencia,
                          "categoria": categoria, "costo_peleadores": Decimal(peleadores),
                          "costo_recinto": Decimal(sede), "costo_publicidad": Decimal(publicidad),
                          "porcentaje_minimo_inversion": Decimal(minimo)})
            evento.ventas.all().delete()  # así volver a correr el comando no duplica ventas
            for tipo, descripcion, cantidad, monto in ventas:
                Venta.objects.create(evento=evento, tipo=tipo, descripcion=descripcion,
                                     cantidad=cantidad, monto=Decimal(monto))

        organizador, creado = User.objects.get_or_create(
            username=ORGANIZADOR_DEMO, defaults={"email": f"{ORGANIZADOR_DEMO}@fightmetrics.com"})
        if creado:
            organizador.set_password(CLAVE_DEMO)
            organizador.save()
        Perfil.objects.get_or_create(user=organizador, defaults={"celular": "0999999999", "rol": Perfil.ORGANIZADOR})

        for nombre, fecha, recinto, categoria, peleadores, sede, publicidad, minimo in PROGRAMADOS:
            Evento.objects.update_or_create(
                nombre=nombre, fecha=fecha,
                defaults={"recinto": recintos[recinto], "estado": Evento.PROGRAMADO, "asistencia": 0,
                          "categoria": categoria, "costo_peleadores": Decimal(peleadores),
                          "costo_recinto": Decimal(sede), "costo_publicidad": Decimal(publicidad),
                          "porcentaje_minimo_inversion": Decimal(minimo),
                          "creador": organizador if nombre in EVENTOS_DEL_ORGANIZADOR else None})

        for usuario, historial in INVERSORES.items():
            user, creado = User.objects.get_or_create(username=usuario, defaults={"email": f"{usuario}@fightmetrics.com"})
            if creado:
                user.set_password(CLAVE_DEMO)
                user.save()
            Perfil.objects.get_or_create(user=user, defaults={"celular": "0999999999", "rol": Perfil.INVERSOR})
            for nombre_evento, porcentaje in historial:
                Inversion.objects.update_or_create(
                    inversor=user, evento=Evento.objects.get(nombre=nombre_evento),
                    defaults={"porcentaje": Decimal(porcentaje)})

        self.stdout.write(self.style.SUCCESS(
            "Datos de ejemplo cargados: 3 gimnasios, 3 recintos, 4 eventos Realizados, "
            "4 Programados, 1 organizador de prueba (organizador_demo, dueño de los eventos E y F) "
            "y 2 inversores de prueba (inversor_demo, inversor_demo2)."))
