import re

# Formato de RUT chileno: con puntos (12.345.678-5) o sin ellos (12345678-5); el dígito final es 0-9 o K
RUT_REGEX = re.compile(r"^(\d{1,2}(?:\.\d{3}){2}|\d{7,8})-[\dkK]$")

FORMAT_ERROR = "Formato de RUT inválido. Usa 12.345.678-5 o 12345678-5"
CHECK_DIGIT_ERROR = "El RUT no es válido: revisa el dígito verificador"

# EXCEPCIÓN TEMPORAL: RUT de las cuentas de prueba de app/db/seed.py, que se inventaron antes de validar el
# dígito verificador y no lo cumplen. Se aceptan solo estos tres, tal cual, para que el seed siga funcionando
# y las cuentas no cambien. Para quitarla: cambiar en seed.py (y en la tabla de cuentas del README) estos RUT
# por RUT válidos, actualizar las cuentas que ya existan en la BD compartida y borrar este conjunto y su uso
# en normalize_rut. No agregar RUT nuevos aquí: las cuentas nuevas deben usar RUT válidos.
LEGACY_TEST_RUTS = frozenset({"18765432-1", "19876543-2", "20123456-3"})


def rut_check_digit(body: str) -> str:
    """
    Dígito verificador (módulo 11) del cuerpo del RUT, sin puntos: se recorre de derecha a izquierda
    multiplicando por 2, 3, 4, 5, 6, 7 (y vuelta a 2), se suman los productos y se calcula 11 - (suma % 11).
    11 da 0 y 10 da K.
    """
    total = 0
    factor = 2
    for digit in reversed(body):
        total += int(digit) * factor
        factor = 2 if factor == 7 else factor + 1
    result = 11 - total % 11
    if result == 11:
        return "0"
    if result == 10:
        return "K"
    return str(result)


def normalize_rut(value: str) -> str:
    """
    Revisa el formato y el dígito verificador del RUT y lo devuelve en una forma única: sin puntos y con
    K mayúscula. Así 12.345.678-5 y 12345678-5 se guardan igual y no pueden repetirse entre usuarios.
    Lanza ValueError con un mensaje distinto si falla el formato o el dígito verificador.
    """
    clean = value.strip()
    if not RUT_REGEX.match(clean):
        raise ValueError(FORMAT_ERROR)
    normalized = clean.replace(".", "").upper()
    body, check_digit = normalized.split("-")
    if rut_check_digit(body) != check_digit and normalized not in LEGACY_TEST_RUTS:
        raise ValueError(CHECK_DIGIT_ERROR)
    return normalized
