/**
 * The first and last day of the month containing `dateIso` (YYYY-MM-DD), in
 * the shape the booking list takes as `date_from` / `date_to`. The dashboard
 * calendar shows one month, so it asks the API for exactly that month.
 */
export function monthRange(dateIso: string): { date_from: string; date_to: string } {
  const [year, month] = dateIso.split('-').map(Number)
  const daysInMonth = new Date(year, month, 0).getDate()
  const prefix = dateIso.slice(0, 7)
  return { date_from: `${prefix}-01`, date_to: `${prefix}-${String(daysInMonth).padStart(2, '0')}` }
}
