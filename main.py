"""Ramger - app tipo GPS para ver a tu gente (Kivy). Ejecuta: python main.py"""
# pyright: reportMissingImports=false
import math
import os
import random
import re
import time
import uuid

from kivy.app import App
from kivy.cache import Cache
from kivy.clock import Clock, mainthread
from kivy.core.window import Window
from kivy.factory import Factory
from kivy.graphics import Color, Ellipse, Line
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.properties import ListProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.filechooser import FileChooserIconView
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.widget import Widget
from kivy.utils import platform

from core import (Datos, Lugares, Red, cardinal, clave_correcta, formato_distancia,
                  hash_clave, haversine, miniatura, rumbo)

KV = """
#:import dp kivy.metrics.dp
#:import sp kivy.metrics.sp

<Boton@Button>:
    background_normal: ''
    background_color: 0, 0, 0, 0
    color: 1, 1, 1, 1
    bold: True
    size_hint_y: None
    height: dp(48)
    canvas.before:
        Color:
            rgba: (.42, .36, .9, 1) if self.state == 'normal' else (.3, .25, .7, 1)
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(14)]

<Campo@TextInput>:
    multiline: False
    size_hint_y: None
    height: dp(46)
    padding: dp(14), dp(13)
    background_normal: ''
    background_active: ''
    background_color: .10, .12, .21, 1
    foreground_color: 1, 1, 1, 1
    hint_text_color: .5, .52, .65, 1
    cursor_color: 0, .82, .7, 1

<FotoRedonda>:
    canvas:
        Color:
            rgba: .42, .36, .9, 1
        Ellipse:
            pos: self.x - dp(2), self.y - dp(2)
            size: self.width + dp(4), self.height + dp(4)
        Color:
            rgba: (1, 1, 1, 1) if self.source else (.25, .27, .4, 1)
        Ellipse:
            pos: self.pos
            size: self.size
            source: self.source

<Tarjeta>:
    size_hint_y: None
    height: dp(78)
    padding: dp(10)
    spacing: dp(12)
    canvas.before:
        Color:
            rgba: .10, .12, .21, 1
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(18)]
    FotoRedonda:
        size_hint: None, None
        size: dp(56), dp(56)
        pos_hint: {'center_y': .5}
        source: root.foto
    BoxLayout:
        orientation: 'vertical'
        Label:
            text: root.nombre
            bold: True
            font_size: sp(17)
            halign: 'left'
            valign: 'bottom'
            text_size: self.size
        Label:
            text: root.lugar
            font_size: sp(13)
            color: .6, .62, .75, 1
            halign: 'left'
            valign: 'top'
            shorten: True
            text_size: self.size
    Label:
        text: root.dist
        size_hint_x: .42
        bold: True
        font_size: sp(18)
        color: 0, .82, .7, 1
        halign: 'right'
        valign: 'middle'
        text_size: self.size

ScreenManager:
    Screen:
        name: 'login'
        BoxLayout:
            orientation: 'vertical'
            padding: dp(26)
            spacing: dp(12)
            Widget:
            Label:
                text: 'Ramger'
                font_size: sp(44)
                bold: True
                color: .42, .36, .9, 1
                size_hint_y: None
                height: dp(70)
            Label:
                text: 'Inicia sesión'
                color: .6, .62, .75, 1
                size_hint_y: None
                height: dp(24)
            Campo:
                id: usuario
                hint_text: 'Tu usuario'
            Campo:
                id: clave
                hint_text: 'Contraseña'
                password: True
            Label:
                id: error
                color: 1, .4, .4, 1
                size_hint_y: None
                height: dp(24)
            Boton:
                text: 'Iniciar sesión'
                on_release: app.iniciar_sesion()
            Boton:
                text: 'Crear cuenta nueva'
                on_release: app.sm.current = 'registro'
            Widget:
    Screen:
        name: 'registro'
        ScrollView:
            BoxLayout:
                orientation: 'vertical'
                padding: dp(26)
                spacing: dp(10)
                size_hint_y: None
                height: self.minimum_height
                Label:
                    text: 'Ramger'
                    font_size: sp(40)
                    bold: True
                    color: .42, .36, .9, 1
                    size_hint_y: None
                    height: dp(60)
                Label:
                    text: 'Crea tu cuenta'
                    color: .6, .62, .75, 1
                    size_hint_y: None
                    height: dp(24)
                FotoRedonda:
                    id: prev
                    size_hint: None, None
                    size: dp(100), dp(100)
                    pos_hint: {'center_x': .5}
                Boton:
                    text: 'Elegir mi foto (obligatoria)'
                    on_release: app.elegir_foto()
                Campo:
                    id: email
                    hint_text: 'tucorreo@gmail.com'
                Campo:
                    id: usuario
                    hint_text: 'Usuario (otros lo usan para conectarse contigo)'
                Campo:
                    id: nombre
                    hint_text: 'Tu nombre'
                Campo:
                    id: clave
                    hint_text: 'Contraseña'
                    password: True
                Label:
                    id: error
                    color: 1, .4, .4, 1
                    size_hint_y: None
                    height: dp(24)
                Boton:
                    text: 'Crear cuenta'
                    on_release: app.registrar()
                Boton:
                    text: 'Ya tengo cuenta'
                    on_release: app.sm.current = 'login'
    Screen:
        name: 'inicio'
        BoxLayout:
            orientation: 'vertical'
            padding: dp(14)
            spacing: dp(10)
            BoxLayout:
                size_hint_y: None
                height: dp(44)
                Label:
                    text: 'Ramger'
                    font_size: sp(26)
                    bold: True
                    color: .42, .36, .9, 1
                    halign: 'left'
                    text_size: self.size
                Label:
                    id: estado
                    font_size: sp(12)
                    color: .6, .62, .75, 1
                    halign: 'right'
                    text_size: self.size
                Boton:
                    text: 'Salir'
                    size_hint_x: None
                    width: dp(70)
                    height: dp(36)
                    pos_hint: {'center_y': .5}
                    on_release: app.cerrar_sesion()
            Radar:
                id: radar
                size_hint_y: .42
            Label:
                text: radar.escala
                size_hint_y: None
                height: dp(20)
                font_size: sp(12)
                color: .6, .62, .75, 1
            ScrollView:
                GridLayout:
                    id: lista
                    cols: 1
                    spacing: dp(8)
                    size_hint_y: None
                    height: self.minimum_height
            Boton:
                text: '+ Conectar con alguien'
                on_release: app.dialogo_agregar()
"""


class FotoRedonda(Widget):
    source = StringProperty('')


class Tarjeta(BoxLayout):
    nombre = StringProperty('')
    lugar = StringProperty('')
    dist = StringProperty('')
    foto = StringProperty('')


class Radar(Widget):
    """Tú al centro; cada persona aparece con su foto según distancia y dirección (norte arriba)."""
    puntos = ListProperty([])   # [[metros, grados, ruta_foto], ...]
    escala = StringProperty('')

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(puntos=self.dibujar, size=self.dibujar, pos=self.dibujar)

    def dibujar(self, *_):
        self.canvas.clear()
        cx, cy = self.center
        r = min(self.size) / 2 - dp(26)
        if r <= 0:
            return
        maxd = max([p[0] for p in self.puntos] + [20]) * 1.15
        self.escala = f"Círculo exterior = {formato_distancia(maxd)}"
        with self.canvas:
            Color(.13, .15, .26, 1)
            Ellipse(pos=(cx - r, cy - r), size=(2 * r, 2 * r))
            Color(.42, .36, .9, .35)
            for k in (1, .66, .33):
                Line(circle=(cx, cy, r * k), width=1)
            Color(0, .82, .7, 1)
            Ellipse(pos=(cx - dp(5), cy - dp(5)), size=(dp(10), dp(10)))
            for d, ang, foto in self.puntos:
                rr = r * d / maxd
                x = cx + rr * math.sin(math.radians(ang))
                y = cy + rr * math.cos(math.radians(ang))
                s = dp(34)
                Color(.42, .36, .9, 1)
                Ellipse(pos=(x - s / 2 - dp(2), y - s / 2 - dp(2)), size=(s + dp(4), s + dp(4)))
                Color(1, 1, 1, 1)
                Ellipse(pos=(x - s / 2, y - s / 2), size=(s, s), source=foto)


class RamgerApp(App):
    def build(self):
        Window.clearcolor = (.06, .07, .13, 1)
        Window.softinput_mode = "below_target"
        self.error_gps = False
        self.datos = Datos(self.user_data_dir)
        self.lugares = Lugares(self.user_data_dir)
        self.mi, self.simulado, self.foto_elegida, self._pop = None, False, False, None
        self.red = None
        self.sm = Builder.load_string(KV)
        self.sm.current = "login" if self.datos.perfil else "registro"
        return self.sm

    def on_pause(self):
        return True  # en Android: seguir con el GPS en segundo plano

    # ----- registro -----
    def elegir_foto(self):
        if platform == "android":  # selector de fotos del propio celular
            from plyer import filechooser
            filechooser.open_file(on_selection=self.foto_android)
            return
        fc = FileChooserIconView(path=os.path.expanduser("~"), filters=["*.png", "*.jpg", "*.jpeg"])
        boton = Factory.Boton(text="Usar esta foto")
        caja = BoxLayout(orientation="vertical", spacing=dp(8))
        caja.add_widget(fc)
        caja.add_widget(boton)
        pop = Popup(title="Elige tu foto", content=caja, size_hint=(.95, .9))
        boton.bind(on_release=lambda *_: fc.selection and self.usar_foto(fc.selection[0]) and pop.dismiss())
        pop.open()

    @mainthread
    def foto_android(self, seleccion):
        if seleccion:
            self.usar_foto(seleccion[0])

    def usar_foto(self, ruta):
        ids = self.sm.get_screen("registro").ids
        try:
            miniatura(ruta, self.datos.foto("yo"))
        except Exception:
            ids.error.text = "No pude leer esa imagen"
            return False
        Cache.remove("kv.texture")
        Cache.remove("kv.image")
        ids.prev.source = ""
        ids.prev.source = self.datos.foto("yo")
        ids.error.text = ""
        self.foto_elegida = True
        return True

    def registrar(self):
        ids = self.sm.get_screen("registro").ids
        email = ids.email.text.strip().lower()
        usuario = ids.usuario.text.strip().lower().lstrip("@")
        nombre, clave = ids.nombre.text.strip(), ids.clave.text
        if not re.fullmatch(r"[\w.+-]+@gmail\.com", email):
            ids.error.text = "Escribe un Gmail válido"
        elif not re.fullmatch(r"[a-z0-9_.]{3,20}", usuario):
            ids.error.text = "Usuario: 3 a 20 letras, números, _ o ."
        elif not nombre:
            ids.error.text = "Escribe tu nombre"
        elif len(clave) < 4:
            ids.error.text = "La contraseña necesita 4 o más caracteres"
        elif not self.foto_elegida:
            ids.error.text = "Debes subir una foto tuya para entrar"
        else:
            sal, h = hash_clave(clave)
            self.datos.perfil = {"id": uuid.uuid4().hex[:12], "email": email, "usuario": usuario,
                                 "nombre": nombre, "sal": sal, "clave": h}
            self.datos.contactos = {}
            self.datos.guardar()
            ids.clave.text, ids.error.text = "", ""
            self.entrar()

    def iniciar_sesion(self):
        ids = self.sm.get_screen("login").ids
        p = self.datos.perfil
        if p and ids.usuario.text.strip().lower().lstrip("@") == p["usuario"] \
                and clave_correcta(p, ids.clave.text):
            ids.clave.text, ids.error.text = "", ""
            self.entrar()
        else:
            ids.error.text = "Usuario o contraseña incorrectos"

    def entrar(self):
        self.red = Red(self.datos, self.al_red)
        self.sm.current = "inicio"
        self.iniciar_gps()
        Clock.schedule_interval(self.tick, 2)

    def cerrar_sesion(self):
        Clock.unschedule(self.tick)
        Clock.unschedule(self.simular_gps)
        try:
            from plyer import gps
            gps.stop()
        except Exception:
            pass
        self.red.cerrar()
        self.red, self.mi, self.simulado = None, None, False
        self.sm.current = "login"

    # ----- GPS -----
    def iniciar_gps(self):
        if platform == "android":
            from android.permissions import Permission, request_permissions
            request_permissions([Permission.ACCESS_FINE_LOCATION, Permission.ACCESS_COARSE_LOCATION],
                                lambda *_: Clock.schedule_once(lambda *_: self._arrancar_gps()))
        else:
            self._arrancar_gps()

    def _arrancar_gps(self):
        try:
            from plyer import gps
            gps.configure(on_location=self.on_gps)
            gps.start(minTime=1000, minDistance=0)
            self.error_gps = False
        except Exception:
            if platform == "android":  # sin permiso o GPS apagado
                self.error_gps = True
            else:  # PC: ubicación simulada para probar la app
                self.simulado = True
                Clock.schedule_interval(self.simular_gps, 2)

    @mainthread
    def on_gps(self, **kw):
        self.mi = (kw["lat"], kw["lon"])

    def simular_gps(self, *_):
        lat, lon = self.mi or (40.7580, -73.9855)
        self.mi = (lat + random.uniform(-2e-5, 2e-5), lon + random.uniform(-2e-5, 2e-5))

    # ----- pantalla principal -----
    @mainthread
    def al_red(self):
        if self.red:
            self.refrescar()
            self.revisar_solicitudes()

    def tick(self, *_):
        self.red.latido(self.mi)
        self.refrescar()
        self.revisar_solicitudes()

    def refrescar(self):
        ids = self.sm.get_screen("inicio").ids
        pos = f"{self.mi[0]:.5f}, {self.mi[1]:.5f}" if self.mi else ("Activa el GPS y su permiso" if self.error_gps else "Buscando GPS...")
        ids.estado.text = pos + ("  (simulado)" if self.simulado else "")
        ids.lista.clear_widgets()
        puntos = []
        for c in self.datos.contactos.values():
            foto = self.datos.foto(c["id"])
            if self.mi and c.get("lat") is not None:
                d = haversine(*self.mi, c["lat"], c["lon"])
                ang = rumbo(*self.mi, c["lat"], c["lon"])
                lugar = self.lugares.nombre(c["lat"], c["lon"])
                hace = int(time.time() - c["ts"])
                if hace > 20:
                    lugar += f"  ·  sin señal hace {hace} s"
                dist = f"{formato_distancia(d)}  {cardinal(ang)}"
                puntos.append([d, ang, foto])
            else:
                dist, lugar = "...", "Esperando ubicación"
            ids.lista.add_widget(Tarjeta(nombre=c["nombre"], lugar=lugar, dist=dist, foto=foto))
        ids.radar.puntos = puntos

    # ----- conexiones -----
    def dialogo_agregar(self):
        campo = Factory.Campo(hint_text="Usuario de la persona (ej. ana_23)")
        boton = Factory.Boton(text="Enviar solicitud")
        caja = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(12))
        caja.add_widget(campo)
        caja.add_widget(boton)
        pop = Popup(title="Conectar con alguien", content=caja, size_hint=(.9, .35))

        def enviar(*_):
            if campo.text.strip():
                self.red.solicitar(campo.text)
            pop.dismiss()

        boton.bind(on_release=enviar)
        pop.open()

    def revisar_solicitudes(self):
        if self._pop or not self.red.pendientes:
            return
        id_, s = next(iter(self.red.pendientes.items()))
        foto = FotoRedonda(source=self.datos.foto(id_), size_hint=(None, None),
                           size=(dp(90), dp(90)), pos_hint={"center_x": .5})
        txt = Label(text=f"{s['nombre']}  (@{s['usuario']})\nquiere ver tu ubicación")
        si, no = Factory.Boton(text="Aceptar"), Factory.Boton(text="Rechazar")
        fila = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(10))
        fila.add_widget(si)
        fila.add_widget(no)
        caja = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(12))
        for w in (foto, txt, fila):
            caja.add_widget(w)
        self._pop = Popup(title="Solicitud de conexión", content=caja, size_hint=(.9, .6))
        self._pop.bind(on_dismiss=lambda *_: setattr(self, "_pop", None))
        si.bind(on_release=lambda *_: (self.red.aceptar(id_), self._pop.dismiss()))
        no.bind(on_release=lambda *_: (self.red.rechazar(id_), self._pop.dismiss()))
        self._pop.open()


if __name__ == "__main__":
    RamgerApp().run()