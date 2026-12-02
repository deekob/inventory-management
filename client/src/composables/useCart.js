import { ref } from 'vue'

// Module-level state: survives filter changes and view re-mounts (memory only)
const cartLines = ref([])

export function useCart() {
  const isInCart = (sku) => cartLines.value.some(line => line.sku === sku)

  const addToCart = (item) => {
    if (isInCart(item.sku)) return
    const qty = Math.max(1, item.reorder_point * 2 - item.quantity_on_hand)
    cartLines.value.push({ sku: item.sku, name: item.name, qty })
  }

  const removeFromCart = (sku) => {
    cartLines.value = cartLines.value.filter(line => line.sku !== sku)
  }

  return { cartLines, isInCart, addToCart, removeFromCart }
}
