"""Ramger - lógica sin interfaz: distancia, lugares offline, datos y red local (UDP)."""
import base64
import hashlib
import hmac
import json
import math
import os
import socket
import threading
import time

PUERTO = 47474


# ---------- Contraseña (se guarda solo el hash, nunca la contraseña) ----------
def hash_clave(clave, sal=None):
    sal = sal or os.urandom(16).hex()
    h = hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), 100000).hex()
    return sal, h


def clave_correcta(perfil, clave):
    return hmac.compare_digest(hash_clave(clave, perfil["sal"])[1], perfil["clave"])


# ---------- Geografía ----------
def haversine(lat1, lon1, lat2, lon2):
    """Distancia en metros entre dos coordenadas."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def rumbo(lat1, lon1, lat2, lon2):
    """Ángulo hacia el punto 2 (0 = norte, 90 = este)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def cardinal(ang):
    return ["N", "NE", "E", "SE", "S", "SO", "O", "NO"][int((ang + 22.5) // 45) % 8]


def formato_distancia(m):
    return f"{m:.0f} m" if m < 1000 else f"{m / 1000:.2f} km"


# ---------- Nombres de lugares sin internet ----------
class Lugares:
    """1) tus lugares guardados (lugares.json)  2) base de ciudades offline (reverse_geocoder)."""

    def __init__(self, carpeta):
        ruta = os.path.join(carpeta, "lugares.json")
        self.propios = []
        if os.path.exists(ruta):
            try:
                with open(ruta, encoding="utf-8") as f:
                    datos = json.load(f)
                if isinstance(datos, list):
                    self.propios = [
                        p for p in datos
                        if isinstance(p, dict) and isinstance(p.get("nombre"), str)
                        and isinstance(p.get("lat"), (int, float))
                        and isinstance(p.get("lon"), (int, float))
                    ]
            except (OSError, json.JSONDecodeError):
                self.propios = []
        self.cache = {}

    def nombre(self, lat, lon):
        k = (round(lat, 3), round(lon, 3))
        if k not in self.cache:
            self.cache[k] = self._buscar(lat, lon)
        return self.cache[k]

    def _buscar(self, lat, lon):
        if self.propios:
            p = min(self.propios, key=lambda q: haversine(lat, lon, q["lat"], q["lon"]))
            if haversine(lat, lon, p["lat"], p["lon"]) < 150:
                return p["nombre"]
        try:
            import reverse_geocoder as rg  # pyright: ignore[reportMissingImports]
            r = rg.search((lat, lon), mode=1)[0]
            return f"Cerca de {r['name']}, {r['admin1']}"
        except Exception:
            return "Lugar sin nombre"


# ---------- Datos guardados en el teléfono ----------
class Datos:
    def __init__(self, carpeta):
        self.carpeta = carpeta
        os.makedirs(carpeta, exist_ok=True)
        self.ruta = os.path.join(carpeta, "datos.json")
        self.perfil, self.contactos = None, {}
        if os.path.exists(self.ruta):
            try:
                with open(self.ruta, encoding="utf-8") as f:
                    j = json.load(f)
                if isinstance(j, dict):
                    perfil = j.get("perfil")
                    contactos = j.get("contactos", {})
                    self.perfil = perfil if isinstance(perfil, dict) else None
                    self.contactos = contactos if isinstance(contactos, dict) else {}
            except (OSError, json.JSONDecodeError):
                self.perfil, self.contactos = None, {}

    def guardar(self):
        ruta_tmp = self.ruta + ".tmp"
        with open(ruta_tmp, "w", encoding="utf-8") as f:
            json.dump({"perfil": self.perfil, "contactos": self.contactos}, f)
        os.replace(ruta_tmp, self.ruta)

    def foto(self, id_):
        return os.path.join(self.carpeta, f"foto_{id_}.jpg")


def miniatura(origen, destino, lado=96):
    """Recorta la foto a un cuadrado pequeño (cabe en un paquete de red)."""
    from PIL import Image, ImageOps  # pyright: ignore[reportMissingImports]
    if lado < 1:
        raise ValueError("El lado de la miniatura debe ser positivo")
    img = ImageOps.exif_transpose(Image.open(origen)).convert("RGB")
    ImageOps.fit(img, (lado, lado)).save(destino, "JPEG", quality=70)


# ---------- Red local sin internet ----------
class Red:
    """Habla por UDP en la misma red Wi-Fi o punto de acceso (no necesita internet).
    - 'sol': solicitud de conexión (broadcast)   - 'acc': aceptación (directo)
    - 'ubi': ubicación, solo a personas ya conectadas (directo)"""

    def __init__(self, datos, al_cambiar):
        self.d, self.cb = datos, al_cambiar
        self.pendientes, self.enviadas, self.activo = {}, set(), True
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.s.bind(("", PUERTO))
        threading.Thread(target=self._escuchar, daemon=True).start()

    def _perfil_publico(self):
        p = self.d.perfil
        foto = ""
        try:
            with open(self.d.foto("yo"), "rb") as f:
                foto = base64.b64encode(f.read()).decode()
        except OSError:
            pass
        return {"id": p["id"], "nombre": p["nombre"], "usuario": p["usuario"], "foto": foto}

    def _enviar(self, msg, ip="255.255.255.255"):
        try:
            self.s.sendto(json.dumps(msg).encode(), (ip, PUERTO))
        except OSError:
            pass

    def solicitar(self, usuario):
        self.enviadas.add(usuario.strip().lower().lstrip("@"))

    def cerrar(self):
        self.activo = False
        try:
            self.s.close()
        except OSError:
            pass

    def aceptar(self, id_):
        de = self.pendientes.pop(id_, None)
        if not de:
            return
        self._conectar(de, de["ip"])
        self._enviar({"t": "acc", "de": self._perfil_publico()}, de["ip"])

    def rechazar(self, id_):
        self.pendientes.pop(id_, None)

    def latido(self, mi):
        """Se llama cada pocos segundos: reintenta solicitudes y manda tu ubicación."""
        for usuario in list(self.enviadas):
            self._enviar({"t": "sol", "para": usuario, "de": self._perfil_publico()})
        if mi:
            msg = {"t": "ubi", "id": self.d.perfil["id"], "lat": mi[0], "lon": mi[1]}
            for c in self.d.contactos.values():
                if c.get("ip"):
                    self._enviar(msg, c["ip"])

    def _conectar(self, de, ip):
        self._guardar_foto(de)
        self.d.contactos[de["id"]] = {"id": de["id"], "nombre": de["nombre"], "usuario": de["usuario"],
                                      "ip": ip, "lat": None, "lon": None, "ts": 0}
        self.d.guardar()

    def _guardar_foto(self, de):
        foto = de.get("foto")
        if not isinstance(foto, str) or not foto:
            return
        try:
            contenido = base64.b64decode(foto, validate=True)
        except (ValueError, base64.binascii.Error):
            return
        with open(self.d.foto(de["id"]), "wb") as f:
            f.write(contenido)

    def _escuchar(self):
        while self.activo:
            try:
                crudo, (ip, _) = self.s.recvfrom(65000)
                m = json.loads(crudo.decode())
                self._procesar(m, ip)
            except (OSError, UnicodeDecodeError, json.JSONDecodeError,
                    KeyError, TypeError, ValueError):
                continue

    def _procesar(self, m, ip):
        yo, t, de = self.d.perfil["id"], m.get("t"), m.get("de") or {}
        if de.get("id") == yo or m.get("id") == yo:
            return  # mis propios paquetes de broadcast
        if t == "sol" and m.get("para") == self.d.perfil["usuario"] and de["id"] not in self.d.contactos:
            self._guardar_foto(de)
            de["ip"] = ip
            self.pendientes[de["id"]] = de
        elif t == "acc" and de["usuario"] in self.enviadas:
            self.enviadas.discard(de["usuario"])
            self._conectar(de, ip)
        elif t == "ubi" and m["id"] in self.d.contactos:
            self.d.contactos[m["id"]].update(lat=m["lat"], lon=m["lon"], ts=time.time(), ip=ip)
        self.cb()
