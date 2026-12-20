import base64
from pathlib import Path

from PIL import Image


def convertir_axo_a_modulo_qgis(
    ruta_entrada="axo_original.jpg",
    ruta_png="axo_exacto.png",
    ruta_py="axo_sprite.py",
    tamaño=96,
    umbral_negro=25,
):
    """
    1. Quita el fondo negro de la imagen del ajolote.
    2. Recorta el espacio vacío sobrante.
    3. Redimensiona con NEAREST (píxeles nítidos).
    4. Guarda tanto el PNG transparente como un archivo .py con Base64 listo para PyQGIS.
    """
    entrada = Path(ruta_entrada)
    if not entrada.exists():
        raise FileNotFoundError(
            f"No se encontró '{ruta_entrada}'. Descarga la imagen del ajolote "
            "y guárdala en la misma carpeta que este script."
        )

    img = Image.open(entrada).convert("RGBA")
    if hasattr(img, "get_flattened_data"):
        datos = img.get_flattened_data()
    else:
        datos = img.getdata()

    # 1. Convierte el fondo negro en transparente
    nuevos_pixeles = []
    for r, g, b, a in datos:
        if r < umbral_negro and g < umbral_negro and b < umbral_negro:
            nuevos_pixeles.append((0, 0, 0, 0))
        else:
            nuevos_pixeles.append((r, g, b, 255))
    img.putdata(nuevos_pixeles)

    # 2. Recorta automáticamente los bordes transparentes vacíos
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)

    # 3. Redimensiona manteniendo píxeles duros sin difuminar
    img = img.resize((tamaño, tamaño), Image.Resampling.NEAREST)
    img.save(ruta_png)
    print(f"[OK] PNG transparente guardado en: {ruta_png} ({tamaño}x{tamaño}px)")

    # 4. Convierte el PNG a Base64 y genera el módulo axo_sprite.py
    with open(ruta_png, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")

    codigo_modulo = f'''"""
Módulo autogenerado con el sprite de AXO para PyQGIS.
No requiere archivos de imagen externos.
"""

import base64
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QPixmap

AXO_BASE64 = "{b64}"

def obtener_pixmap_axo(size=72):
    """Devuelve un QPixmap nítido del ajolote listo para usar en un QLabel."""
    pixmap = QPixmap()
    pixmap.loadFromData(base64.b64decode(AXO_BASE64))
    return pixmap.scaled(
        size, size, Qt.KeepAspectRatio, Qt.FastTransformation
    )
'''

    Path(ruta_py).write_text(codigo_modulo, encoding="utf-8")
    print(f"[OK] Módulo listo para QGIS guardado en: {ruta_py}")


if __name__ == "__main__":
    carpeta = Path(__file__).parent
    convertir_axo_a_modulo_qgis(
        ruta_entrada=carpeta / "Gemini_Generated_Image_be01add93c4ba6ea.jpeg",
        ruta_png=carpeta / "axo_exacto.png",
        ruta_py=carpeta / "axo_sprite.py",
        tamaño=96,
        umbral_negro=25,
    )
