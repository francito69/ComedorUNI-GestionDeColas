import re

from bs4 import BeautifulSoup

BASE_URL = "https://alumnos.uni.edu.pe"


def parse_student_data(home_html: str, cursos_html: str, datos_html: str = "") -> dict:
    print(
        f"[*] /parse-data — home_html: {len(home_html)} chars, "
        f"cursos_html: {len(cursos_html)} chars, "
        f"datos_html: {len(datos_html)} chars"
    )

    # Nombre desde home
    soup_home = BeautifulSoup(home_html, "html.parser")
    apellidos_el = soup_home.select_one(".user-status")
    nombres_el = soup_home.select_one(".user-name.fw-bolder")
    apellidos_raw    = apellidos_el.get_text(strip=True).title() if apellidos_el else ""
    nombres          = nombres_el.get_text(strip=True).title()   if nombres_el   else ""
    partes           = apellidos_raw.split()
    apellido_paterno = partes[0]              if len(partes) >= 1 else "No encontrado"
    apellido_materno = " ".join(partes[1:])   if len(partes) >= 2 else ""
    nombre           = f"{nombres} {apellidos_raw}".strip() or "No encontrado"

    # Código, email y foto desde datos personales
    soup_datos = BeautifulSoup(datos_html, "html.parser")
    codigo_input = soup_datos.find("input", {"id": "txt-codigo"})
    email_input = soup_datos.find("input", {"id": "txt-mail-uni"})
    codigo = codigo_input.get("value", "No encontrado") if codigo_input else "No encontrado"
    email = email_input.get("value", "No encontrado") if email_input else "No encontrado"

    foto_base64 = _extract_profile_photo(soup_datos)

    print(f"[*] Nombre: {nombre} | Código: {codigo} | Email: {email} | Foto: {'sí' if foto_base64 else 'no'}")

    # Créditos desde cursos
    creditos = 0
    soup_cursos = BeautifulSoup(cursos_html, "html.parser")
    label = soup_cursos.find(
        "small",
        string=re.compile(r"Cr[eé]ditos\s+[Ll]levados", re.IGNORECASE),
    )
    if label:
        num_tag = label.parent.find("h5") if label.parent else None
        if num_tag:
            try:
                creditos = int(num_tag.get_text(strip=True))
                print(f"[*] Créditos: {creditos}")
            except Exception as e:
                print(f"[!] Error convirtiendo créditos: {e}")
        else:
            print("[!] No se encontró etiqueta h5")
    else:
        print("[!] No se encontró la etiqueta 'Créditos Llevados'")

    return {
        "nombre": nombre,
        "nombres": nombres,
        "apellido_paterno": apellido_paterno,
        "apellido_materno": apellido_materno,
        "codigo": codigo,
        "email": email,
        "creditos_llevados": creditos,
        "foto_base64": foto_base64,
    }


def _extract_profile_photo(soup: BeautifulSoup) -> str:
    """Extrae el base64 de la foto de perfil del HTML de datos-personales."""
    img = soup.select_one("img.img-fluid.rounded")
    if img:
        src = img.get("src", "")
        if src.startswith("data:image") and "," in src:
            return src.split(",", 1)[1]
    return ""
