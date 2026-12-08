// Mismas reglas que la API (backend/app/core/rut.py): formato 12.345.678-5 o 12345678-5 y dígito verificador
// (módulo 11). Se revisa antes de enviar; la API vuelve a validarlo.
const RUT_FORMAT = /^(\d{1,2}(?:\.\d{3}){2}|\d{7,8})-[\dkK]$/

// De derecha a izquierda por 2, 3, 4, 5, 6, 7 y vuelta a 2; 11 - (suma % 11), donde 11 da 0 y 10 da K.
export function rutCheckDigit(body: string): string {
  let total = 0
  let factor = 2
  for (const digit of [...body].reverse()) {
    total += Number(digit) * factor
    factor = factor === 7 ? 2 : factor + 1
  }
  const result = 11 - (total % 11)
  return result === 11 ? '0' : result === 10 ? 'K' : String(result)
}

export function rutError(value: string): string | null {
  const rut = value.trim()
  if (!RUT_FORMAT.test(rut)) return 'Formato de RUT inválido. Usa 12.345.678-5 o 12345678-5'
  const [body, digit] = rut.replaceAll('.', '').toUpperCase().split('-')
  return rutCheckDigit(body) === digit ? null : 'El RUT no es válido: revisa el dígito verificador'
}
