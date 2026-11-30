import io

from django.core.files.base import ContentFile
from PIL import Image


def comprimir_imagen(archivo, max_ancho=1280, calidad=70):
    """
    Recibe un archivo de imagen recién subido (FieldFile/UploadedFile) y
    devuelve un ContentFile en JPEG, redimensionado y recomprimido, listo
    para asignarse de vuelta a un ImageField antes de guardar el modelo.

    Pensado para fotos tomadas con la cámara del celular, que suelen pesar
    varios MB: las deja en un tamaño razonable para subir por Wi-Fi/datos
    sin perder legibilidad del recibo/comprobante.
    """
    imagen = Image.open(archivo)
    imagen = imagen.convert("RGB")
    if imagen.width > max_ancho:
        ratio = max_ancho / float(imagen.width)
        nuevo_alto = int(imagen.height * ratio)
        imagen = imagen.resize((max_ancho, nuevo_alto), Image.LANCZOS)

    buffer = io.BytesIO()
    imagen.save(buffer, format="JPEG", quality=calidad, optimize=True)
    nombre_base = archivo.name.rsplit(".", 1)[0]
    return ContentFile(buffer.getvalue(), name=f"{nombre_base}.jpg")


def comprimir_si_es_nuevo(instancia, campo: str, **kwargs):
    """
    Comprime el archivo de `campo` en `instancia` SOLO si es una subida
    nueva todavía no confirmada en el storage (archivo._committed es
    False). Así evita recomprimir la imagen cada vez que el registro se
    vuelve a guardar por otro motivo.

    Uso típico dentro de save():
        comprimir_si_es_nuevo(self, "recibo")
    """
    archivo = getattr(instancia, campo)
    if archivo and not archivo._committed:
        setattr(instancia, campo, comprimir_imagen(archivo, **kwargs))
