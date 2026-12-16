import { describe, expect, it } from 'vitest'
import { availabilityFor, date, money } from './format'

describe('money', () => {
  // Intl separa la cifra y el símbolo con un espacio duro.
  it.each([
    [0, '0,00 €'],
    [495, '4,95 €'],
    [18900, '189,00 €'],
    [3576075, '35.760,75 €'],
  ])('%i céntimos -> %s', (cents, expected) => {
    expect(money(cents).replace(/\s/g, ' ')).toBe(expected)
  })
})

describe('availabilityFor', () => {
  // Los mismos umbrales que backend/app/schemas/catalog.py.
  it.each([
    [0, 'out_of_stock'],
    [1, 'low_stock'],
    [4, 'low_stock'],
    [5, 'in_stock'],
  ])('%i unidades -> %s', (stock, expected) => {
    expect(availabilityFor(stock)).toBe(expected)
  })
})

describe('date', () => {
  it('corta el día en hora de Madrid, no en UTC', () => {
    expect(date('2025-08-31T22:30:00Z')).toMatch(/^1 sept? 2025$/)
  })
})
