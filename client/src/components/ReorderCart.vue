<template>
  <div v-if="cartLines.length > 0" class="card reorder-cart">
    <div class="card-header cart-header">
      <h3 class="card-title">{{ t('inventory.cart.title') }} ({{ cartLines.length }})</h3>
      <span v-if="loading" class="cart-status">{{ t('inventory.cart.loading') }}</span>
    </div>

    <div v-if="quoteError" class="cart-error" role="alert">{{ quoteError }}</div>

    <div :class="['cart-grid', { stale: loading }]">
      <div class="cart-row cart-head">
        <span>{{ t('inventory.cart.sku') }}</span>
        <span>{{ t('inventory.cart.name') }}</span>
        <span>{{ t('inventory.cart.qty') }}</span>
        <span class="num">{{ t('inventory.cart.unitCost') }}</span>
        <span class="num">{{ t('inventory.cart.lineTotal') }}</span>
        <span>{{ t('inventory.cart.actions') }}</span>
      </div>

      <div v-for="line in cartLines" :key="line.sku" class="cart-row">
        <strong>{{ line.sku }}</strong>
        <span>{{ translateProductName(line.name) }}</span>
        <span class="qty-cell">
          <input
            v-model.number="line.qty"
            type="number"
            min="1"
            :max="MAX_QTY"
            step="1"
            :class="['qty-input', { invalid: !isValidQty(line.qty) }]"
            :aria-label="t('inventory.cart.qty')"
            :aria-invalid="!isValidQty(line.qty)"
          />
          <span v-if="!isValidQty(line.qty)" class="field-error">{{ t('inventory.cart.invalidQty') }}</span>
        </span>
        <span class="num">{{ quotedLine(line.sku) ? money(quotedLine(line.sku).unit_cost) : '-' }}</span>
        <span class="num">{{ quotedLine(line.sku) ? money(quotedLine(line.sku).line_total) : '-' }}</span>
        <span>
          <button type="button" class="remove-btn" @click="removeFromCart(line.sku)">
            {{ t('inventory.cart.remove') }}
          </button>
        </span>
      </div>
    </div>

    <div :class="['cart-totals', { stale: loading }]">
      <span class="label">{{ t('inventory.cart.subtotal') }}</span>
      <span class="num">{{ quote ? money(quote.subtotal) : '-' }}</span>
      <span class="label">{{ t('inventory.cart.discount') }}</span>
      <span class="num">{{ quote ? discountText : '-' }}</span>
      <span class="label total">{{ t('inventory.cart.total') }}</span>
      <span class="num total">{{ quote ? money(quote.total) : '-' }}</span>
    </div>
    <p class="cart-note">{{ t('inventory.cart.bulkDiscountNote', { threshold: money(10000) }) }}</p>
  </div>
</template>

<script setup>
import { ref, computed, watch, onUnmounted } from 'vue'
import { api } from '../api'
import { useCart } from '../composables/useCart'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

const { t, currentCurrency, translateProductName } = useI18n()
const { cartLines, removeFromCart } = useCart()

const quote = ref(null)
const loading = ref(false)
const quoteError = ref(null)

let requestId = 0
let debounceTimer = null

// Must match MAX_CART_LINE_QTY in server/main.py
const MAX_QTY = 1000000
const isValidQty = (qty) => Number.isInteger(qty) && qty >= 1 && qty <= MAX_QTY

const money = (amount) => formatCurrencyWithDecimals(amount, currentCurrency.value, 2)

const quotedLine = (sku) => quote.value?.lines.find(l => l.sku === sku) || null

const discountText = computed(() => {
  const discount = quote.value ? quote.value.discount : 0
  return discount > 0 ? `-${money(discount)}` : money(0)
})

const fetchQuote = async () => {
  const id = ++requestId
  loading.value = true
  quoteError.value = null
  try {
    const result = await api.getCartQuote(cartLines.value.map(({ sku, qty }) => ({ sku, qty })))
    if (id !== requestId) return
    quote.value = result
  } catch (err) {
    if (id !== requestId) return
    quote.value = null
    const detail = err.response?.data?.detail
    quoteError.value = err.response?.status === 404 && typeof detail === 'string'
      ? detail
      : t('inventory.cart.quoteError')
    console.error('Cart quote error:', err)
  } finally {
    if (id === requestId) loading.value = false
  }
}

watch(
  () => cartLines.value.map(({ sku, qty }) => `${sku}:${qty}`).join('|'),
  () => {
    clearTimeout(debounceTimer)
    // Invalidate any in-flight request
    requestId++
    quoteError.value = null
    if (cartLines.value.length === 0 || !cartLines.value.every(line => isValidQty(line.qty))) {
      quote.value = null
      loading.value = false
      return
    }
    loading.value = true
    debounceTimer = setTimeout(fetchQuote, 300)
  },
  { immediate: true }
)

onUnmounted(() => {
  clearTimeout(debounceTimer)
  requestId++
})
</script>

<style scoped>
.reorder-cart {
  margin-top: 1.5rem;
}

.cart-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1.25rem 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.card-title {
  font-size: 1rem;
  font-weight: 600;
  color: #0f172a;
  margin: 0;
}

.cart-status {
  font-size: 0.875rem;
  color: #64748b;
}

.cart-error {
  margin: 1rem 1.5rem 0;
  padding: 0.75rem 1rem;
  border: 1px solid #fecaca;
  background: #fef2f2;
  color: #b91c1c;
  border-radius: 8px;
  font-size: 0.875rem;
}

.cart-grid {
  display: grid;
  padding: 0.5rem 1.5rem;
}

.cart-row {
  display: grid;
  grid-template-columns: 6rem 1fr 11rem 7rem 8rem 6rem;
  gap: 1rem;
  align-items: start;
  padding: 0.75rem 0;
  border-bottom: 1px solid #e2e8f0;
  font-size: 0.875rem;
  color: #0f172a;
}

.cart-head {
  align-items: center;
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  color: #64748b;
}

.num {
  text-align: right;
}

.qty-cell {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.qty-input {
  width: 100%;
  padding: 0.375rem 0.5rem;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  font-size: 0.875rem;
  color: #0f172a;
}

.qty-input:focus {
  outline: none;
  border-color: #3b82f6;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

.qty-input.invalid {
  border-color: #ef4444;
  background: #fef2f2;
}

.field-error {
  font-size: 0.75rem;
  color: #ef4444;
}

.remove-btn {
  padding: 0.375rem 0.75rem;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  background: white;
  color: #64748b;
  font-size: 0.8125rem;
  cursor: pointer;
}

.remove-btn:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.cart-totals {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 0.5rem 2rem;
  justify-content: end;
  padding: 1rem 1.5rem 0;
  font-size: 0.875rem;
  color: #0f172a;
}

.cart-totals .label {
  text-align: right;
  color: #64748b;
}

.cart-totals .total {
  font-size: 1rem;
  font-weight: 600;
  color: #0f172a;
}

.stale {
  opacity: 0.6;
}

.cart-note {
  margin: 0;
  padding: 0.75rem 1.5rem 1.25rem;
  font-size: 0.75rem;
  color: #64748b;
  text-align: right;
}
</style>
