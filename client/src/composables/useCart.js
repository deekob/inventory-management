import { ref } from 'vue'

// Module-scope state so the cart survives filter changes and remounts
const lines = ref([])

const hasSku = (sku) => lines.value.some(l => l.sku === sku)

const addItem = (item) => {
  if (hasSku(item.sku)) return
  const suggested = Math.max(1, item.reorder_point * 2 - item.quantity_on_hand)
  lines.value.push({ sku: item.sku, name: item.name, qty: suggested })
}

const updateQty = (sku, qty) => {
  const line = lines.value.find(l => l.sku === sku)
  if (line) line.qty = qty
}

const removeLine = (sku) => {
  lines.value = lines.value.filter(l => l.sku !== sku)
}

const clear = () => {
  lines.value = []
}

export function useCart() {
  return { lines, addItem, updateQty, removeLine, clear, hasSku }
}
