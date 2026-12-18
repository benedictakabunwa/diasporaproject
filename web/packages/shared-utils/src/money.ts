/**
 * Fixed-point monetary utilities using BigInt (scale = 4 decimal places, matching PostgreSQL NUMERIC(19, 4)).
 * Floating-point arithmetic (`number` addition/multiplication) is strictly prohibited for money.
 */

export type SupportedCurrencyCode = "NGN" | "USD" | "GBP" | "EUR" | "GHS" | "KES" | "ZAR";

const SCALE_DIGITS = 4;
const SCALE_FACTOR = 10_000n;

const CURRENCY_SYMBOLS: Record<SupportedCurrencyCode, string> = {
  NGN: "₦",
  USD: "$",
  GBP: "£",
  EUR: "€",
  GHS: "GH₵",
  KES: "KSh ",
  ZAR: "R ",
};

export interface DecimalMoney {
  readonly currency: SupportedCurrencyCode;
  /** Exact scaled integer value in units of 10^-4 (e.g., "1500.5000" -> 15005000n) */
  readonly scaledUnits: bigint;
}

export function parseDecimalMoney(
  decimalString: string,
  currency: SupportedCurrencyCode
): DecimalMoney {
  const trimmed = decimalString.trim();
  if (!/^-?\d+(\.\d{1,4})?$/.test(trimmed)) {
    throw new Error(`Invalid monetary decimal string "${decimalString}" for ${currency}.`);
  }
  const isNegative = trimmed.startsWith("-");
  const unsigned = isNegative ? trimmed.slice(1) : trimmed;
  const [wholePart = "0", fracPart = ""] = unsigned.split(".");
  const paddedFrac = fracPart.padEnd(SCALE_DIGITS, "0");
  const raw = BigInt(wholePart) * SCALE_FACTOR + BigInt(paddedFrac);
  return {
    currency,
    scaledUnits: isNegative ? -raw : raw,
  };
}

export function addDecimalMoney(a: DecimalMoney, b: DecimalMoney): DecimalMoney {
  if (a.currency !== b.currency) {
    throw new Error(
      `Cross-currency balance mixing prohibited: cannot add ${a.currency} and ${b.currency}.`
    );
  }
  return {
    currency: a.currency,
    scaledUnits: a.scaledUnits + b.scaledUnits,
  };
}

export function formatDecimalMoney(
  money: DecimalMoney,
  displayDecimals: 2 | 4 = 2
): string {
  const isNegative = money.scaledUnits < 0n;
  const abs = isNegative ? -money.scaledUnits : money.scaledUnits;
  const whole = abs / SCALE_FACTOR;
  const remainder = (abs % SCALE_FACTOR).toString().padStart(SCALE_DIGITS, "0");
  const fracSlice = remainder.slice(0, displayDecimals);

  const groupedWhole = whole.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const symbol = CURRENCY_SYMBOLS[money.currency];
  return `${isNegative ? "-" : ""}${symbol}${groupedWhole}.${fracSlice}`;
}
