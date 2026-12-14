# Permisos por rol (parte del CONTROLADOR): quién puede hacer qué.
from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import Perfil


def rol_de(user):
    """Devuelve el rol del usuario. Un superusuario de Django cuenta como Administrador."""
    if user.is_superuser:
        return Perfil.ADMINISTRADOR
    perfil = getattr(user, "perfil", None)
    return perfil.rol if perfil else None


# Eventos y ventas: los gestionan el Administrador y el Organizador.
class AdministradorOOrganizador(BasePermission):
    def has_permission(self, request, view):
        return rol_de(request.user) in (Perfil.ADMINISTRADOR, Perfil.ORGANIZADOR)


def puede_gestionar_evento(user, evento):
    """El administrador gestiona cualquier evento; el organizador solo los que él creó."""
    rol = rol_de(user)
    if rol == Perfil.ADMINISTRADOR:
        return True
    return rol == Perfil.ORGANIZADOR and evento.creador_id == user.id


# Eventos: administrador y organizador entran; todos pueden ver, pero solo el dueño (o el administrador) modifica.
class GestionaSusEventos(AdministradorOOrganizador):
    def has_object_permission(self, request, view, evento):
        return request.method in SAFE_METHODS or puede_gestionar_evento(request.user, evento)


# Recintos: todos los usuarios con sesión los pueden consultar,
# pero solo el Administrador los crea, edita o elimina.
class LeenTodosEscribeAdministrador(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return request.user.is_authenticated
        return rol_de(request.user) == Perfil.ADMINISTRADOR


# Inversiones: todos con sesión las consultan, pero solo el Inversor invierte o cancela.
class InversorEscribe(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return request.user.is_authenticated
        return rol_de(request.user) == Perfil.INVERSOR


# Pantallas propias del inversor (mis inversiones, recomendaciones).
class SoloInversor(BasePermission):
    message = "Esta sección es solo para inversores."

    def has_permission(self, request, view):
        return rol_de(request.user) == Perfil.INVERSOR
