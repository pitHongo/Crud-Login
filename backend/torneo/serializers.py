# Convierte el modelo a JSON y al revés.
from django.db.models import Sum
from rest_framework import serializers
from . import servicios
from .permisos import puede_gestionar_evento
from .models import Evento, Gimnasio, Inversion, Peleador, Recinto, Venta


class GimnasioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Gimnasio
        fields = ["id", "nombre", "ciudad"]


class PeleadorSerializer(serializers.ModelSerializer):
    gimnasio_nombre = serializers.CharField(source="gimnasio.nombre", read_only=True)

    class Meta:
        model = Peleador
        fields = ["id", "nombre", "gimnasio", "gimnasio_nombre", "apto_medico"]


# ---------- CORE: rendimiento de eventos ----------
class RecintoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Recinto
        fields = ["id", "nombre", "ciudad", "aforo"]


class EventoSerializer(serializers.ModelSerializer):
    recinto_nombre = serializers.CharField(source="recinto.nombre", read_only=True)
    categoria_nombre = serializers.CharField(source="get_categoria_display", read_only=True)
    costo_total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    inversores = serializers.SerializerMethodField()
    porcentaje_invertido = serializers.SerializerMethodField()
    creador_nombre = serializers.CharField(source="creador.username", read_only=True, default=None)
    es_mio = serializers.SerializerMethodField()
    puede_gestionar = serializers.SerializerMethodField()

    class Meta:
        model = Evento
        fields = ["id", "nombre", "fecha", "recinto", "recinto_nombre", "estado", "asistencia",
                  "categoria", "categoria_nombre", "costo_peleadores", "costo_recinto", "costo_publicidad",
                  "costo_total", "porcentaje_minimo_inversion", "inversores", "porcentaje_invertido",
                  "creador_nombre", "es_mio", "puede_gestionar"]

    def _usuario(self):
        peticion = self.context.get("request")
        return peticion.user if peticion else None

    def get_es_mio(self, evento):
        usuario = self._usuario()
        return bool(usuario and evento.creador_id == usuario.id)

    def get_puede_gestionar(self, evento):
        usuario = self._usuario()
        return bool(usuario and puede_gestionar_evento(usuario, evento))

    def get_inversores(self, evento):
        return len(evento.inversiones.all())

    def get_porcentaje_invertido(self, evento):
        return float(sum((i.porcentaje for i in evento.inversiones.all()), 0))

    # Regla: la asistencia no puede superar el aforo del recinto.
    def validate(self, datos):
        recinto = datos.get("recinto", getattr(self.instance, "recinto", None))
        asistencia = datos.get("asistencia", getattr(self.instance, "asistencia", 0))
        if recinto and asistencia > recinto.aforo:
            raise serializers.ValidationError(
                {"asistencia": f"No puede superar el aforo del recinto ({recinto.aforo})."})
        return datos


# Venta: la API recibe el precio por unidad y calcula el monto total (cantidad × precio).
class VentaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Venta
        fields = ["id", "evento", "tipo", "descripcion", "cantidad", "precio_unitario", "monto"]
        read_only_fields = ["monto"]
        extra_kwargs = {"precio_unitario": {"required": True, "allow_null": False}}

    def validate(self, datos):
        actual = self.instance
        evento = datos.get("evento", getattr(actual, "evento", None))
        tipo = datos.get("tipo", getattr(actual, "tipo", None))
        cantidad = datos.get("cantidad", getattr(actual, "cantidad", 0))
        precio = datos.get("precio_unitario", getattr(actual, "precio_unitario", None))

        # El total debe caber en el campo monto (hasta 99,999,999.99).
        if precio is not None and cantidad * precio > 99999999.99:
            raise serializers.ValidationError({"precio_unitario": "El total de la venta es demasiado grande."})

        # Regla: las entradas vendidas de un evento no pueden superar el aforo del recinto.
        if tipo == Venta.ENTRADA and evento:
            otras = evento.ventas.filter(tipo=Venta.ENTRADA).exclude(pk=getattr(actual, "pk", None))
            disponibles = evento.recinto.aforo - (otras.aggregate(total=Sum("cantidad"))["total"] or 0)
            if cantidad > disponibles:
                raise serializers.ValidationError({"cantidad": (
                    f"Con esta venta superas el aforo del recinto ({evento.recinto.aforo}): "
                    f"quedan {max(disponibles, 0)} entradas disponibles.")})
        return datos


# Inversión: el inversor es quien tiene la sesión (no se elige a mano); la API calcula montos y ROI.
class InversionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Inversion
        fields = ["id", "evento", "porcentaje"]

    def validate(self, datos):
        evento, porcentaje = datos["evento"], datos["porcentaje"]
        inversor = self.context["request"].user
        if evento.estado != Evento.PROGRAMADO:
            raise serializers.ValidationError({"evento": "Solo puedes invertir en eventos Programados."})
        if evento.costo_total <= 0:
            raise serializers.ValidationError({"evento": "Este evento aún no tiene costos definidos."})
        if evento.inversiones.filter(inversor=inversor).exists():
            raise serializers.ValidationError({"evento": "Ya invertiste en este evento. Cancela tu inversión para cambiarla."})
        if porcentaje < evento.porcentaje_minimo_inversion:
            raise serializers.ValidationError(
                {"porcentaje": f"Este evento exige invertir al menos {float(evento.porcentaje_minimo_inversion):g} %."})
        disponible = 100 - sum((i.porcentaje for i in evento.inversiones.all()), 0)
        if porcentaje > disponible:
            raise serializers.ValidationError({"porcentaje": f"Solo queda {float(disponible):g} % disponible en este evento."})
        return datos

    def to_representation(self, inversion):
        return {**super().to_representation(inversion), **servicios.datos_inversion(inversion)}
