/** Digits with country code for tel:/wa.me links. Bare 10-digit numbers are treated as Indian. */
export function phoneWithCountryCode(phone: string): string {
  const digits = phone.replace(/\D/g, "").replace(/^0+/, "");
  return digits.length === 10 ? `91${digits}` : digits;
}
