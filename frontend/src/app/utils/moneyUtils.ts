/**
 * Amounts (premiums, claims, pool balances) come from the API in integer
 * cents. Returns the dollar value with two decimals, without the "$" sign:
 * formatCents(1999) === "19.99".
 */
export function formatCents(cents: number): string {
    return (cents / 100).toFixed(2);
}
