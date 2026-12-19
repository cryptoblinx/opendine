/**
 * Client-side copy of the API's tax-id check. A restaurant's tax id is
 * optional and free-form: 2 to 20 letters or digits once spaces, dots, dashes
 * and slashes are removed. The API decides; this copy only lets a form say,
 * in the owner's language, that what they typed will be refused.
 */

// Stops the clean-up below running over whatever size of value is pasted in.
const MAX_INPUT_LENGTH = 64
const SEPARATORS = /[\s./-]/g
const TAX_ID = /^[A-Z0-9]{2,20}$/

/** True when nothing but separators was typed: the field is optional. */
export function isBlankTaxId(raw: string): boolean {
  return raw.replace(SEPARATORS, '') === ''
}

/** The id without separators and in upper case, or null when it is not valid. */
export function normalizeTaxId(raw: string): string | null {
  if (raw.length > MAX_INPUT_LENGTH) return null
  const value = raw.replace(SEPARATORS, '').toUpperCase()
  return TAX_ID.test(value) ? value : null
}
