import assert from 'node:assert/strict'
import test from 'node:test'
import { rutCheckDigit, rutError } from '../src/services/rut.ts'

test('acepta RUT válidos con o sin puntos y la K en mayúscula o minúscula', () => {
  for (const ok of ['12.345.678-5', '12345678-5', '11.111.111-1', '6.000.000-K', '6000000-k', '76.123.456-0']) {
    assert.equal(rutError(ok), null, ok)
  }
})
test('calcula el 0 cuando da 11 y la K cuando da 10', () => {
  assert.equal(rutCheckDigit('1000013'), '0')
  assert.equal(rutCheckDigit('1000005'), 'K')
})
test('rechaza un dígito verificador incorrecto', () => {
  for (const bad of ['12.345.678-9', '76.123.456-7', '1000013-1']) {
    assert.equal(rutError(bad), 'El RUT no es válido: revisa el dígito verificador', bad)
  }
})
test('mantiene el mensaje de formato', () => {
  assert.equal(rutError('12345678'), 'Formato de RUT inválido. Usa 12.345.678-5 o 12345678-5')
})
