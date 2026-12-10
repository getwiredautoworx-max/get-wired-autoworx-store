// Shared shipping/checkout normalization. Never pass duplicate lines or browser prices to the order RPC.
export function canonicalCheckoutItems(items) {
  if (!Array.isArray(items) || items.length < 1 || items.length > 100) throw new Error('Cart must contain between 1 and 100 items.');
  const quantities = new Map();
  for (const item of items) {
    if (!item || typeof item !== 'object' || Array.isArray(item)) throw new Error('Invalid cart item.');
    const sku = String(item.public_sku ?? item.sku ?? '').trim().toUpperCase();
    const raw = item.quantity ?? item.qty;
    const qty = typeof raw === 'number' ? raw : typeof raw === 'string' && /^[0-9]+$/.test(raw) ? Number(raw) : NaN;
    if (!/^GW-[A-Z0-9]{8}$/.test(sku) || !Number.isSafeInteger(qty) || qty < 1 || qty > 99) throw new Error('Cart items need a valid SKU and quantity.');
    const total = (quantities.get(sku) || 0) + qty;
    if (total > 99) throw new Error('Combined quantity must be between 1 and 99 per SKU.');
    quantities.set(sku, total);
  }
  return [...quantities.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([public_sku, quantity]) => ({public_sku, quantity}));
}

export function joinDestination(fields) {
  if (!Array.isArray(fields) || fields.length !== 4 || fields.some(v => typeof v !== 'string' || v.includes('|'))) throw new Error('Invalid delivery address fields.');
  return fields.join('|');
}
