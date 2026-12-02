<template>
  <div class="card reorder-cart">
    <div class="cart-header">
      <h3 class="cart-title">{{ t('cart.title') }} ({{ lines.length }})</h3>
      <button v-if="lines.length" class="link-btn" @click="clear">{{ t('cart.clear') }}</button>
    </div>

    <div v-if="!lines.length" class="cart-empty">{{ t('cart.empty') }}</div>

    <div v-else class="cart-body">
      <div v-if="error" class="cart-error" role="alert">{{ error }}</div>
      <div v-else-if="hasInvalid" class="cart-notice">{{ t('cart.invalidQtyNotice') }}</div>

      <div :class="['cart-content', { dimmed: loading || hasInvalid }]" :aria-busy="loading">
        <table class="cart-table">
          <thead>
            <tr>
              <th>{{ t('cart.sku') }}</th>
              <th>{{ t('cart.item') }}</th>
              <th>{{ t('cart.quantity') }}</th>
              <th class="num">{{ t('cart.unitCost') }}</th>
              <th class="num">{{ t('cart.lineTotal') }}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="line in lines" :key="line.sku">
              <td><strong>{{ line.sku }}</strong></td>
              <td>{{ translateProductName(line.name) }}</td>
              <td>
                <input
                  class="qty-input"
                  :class="{ invalid: isInvalid(line.sku) }"
                  type="text"
                  inputmode="numeric"
                  :value="drafts[line.sku] !== undefined ? drafts[line.sku] : line.qty"
                  :aria-label="`${t('cart.quantity')} ${line.sku}`"
                  :aria-invalid="isInvalid(line.sku)"
                  @input="onQtyInput(line.sku, $event.target.value)"
                />
                <div v-if="isInvalid(line.sku)" class="field-error">{{ t('cart.invalidQty') }}</div>
              </td>
              <td class="num">{{ money(quotedLine(line.sku)?.unit_cost) }}</td>
              <td class="num">{{ money(quotedLine(line.sku)?.line_total) }}</td>
              <td class="num">
                <button class="link-btn danger-text" @click="removeLine(line.sku)">{{ t('cart.remove') }}</button>
              </td>
            </tr>
          </tbody>
        </table>

        <dl class="totals">
          <div class="totals-row">
            <dt>{{ t('cart.subtotal') }}</dt>
            <dd>{{ money(quote?.subtotal) }}</dd>
          </div>
          <div class="totals-row">
            <dt>{{ t('cart.discount') }}</dt>
            <dd>{{ quote && quote.discount > 0 ? '-' : '' }}{{ money(quote?.discount) }}</dd>
          </div>
          <div class="totals-row grand">
            <dt>{{ t('cart.total') }}</dt>
            <dd>{{ money(quote?.total) }}</dd>
          </div>
        </dl>
      </div>
      <div v-if="loading" class="cart-status">{{ t('cart.updating') }}</div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onBeforeUnmount } from 'vue'
import { api } from '../api'
import { useCart } from '../composables/useCart'
import { useI18n } from '../composables/useI18n'

const { t, currentCurrency, translateProductName } = useI18n()
const { lines, updateQty, removeLine, clear } = useCart()

const currencySymbol = computed(() => (currentCurrency.value === 'JPY' ? '¥' : '$'))

const quote = ref(null)
const loading = ref(false)
const error = ref(null)
const drafts = reactive({}) // sku -> raw text while the user is typing

let requestId = 0
let timer = null

// Must match MAX_LINE_QTY in server/main.py so the client never sends a qty the API rejects.
const MAX_QTY = 1000000

const parseQty = (raw) => {
  // NFKC turns full-width digits typed with a Japanese IME into ASCII digits.
  const text = String(raw).normalize('NFKC').trim()
  if (!/^\d+$/.test(text)) return null
  const n = Number(text)
  return Number.isSafeInteger(n) && n >= 1 && n <= MAX_QTY ? n : null
}

const isInvalid = (sku) => drafts[sku] !== undefined && parseQty(drafts[sku]) === null
const hasInvalid = computed(() => lines.value.some(l => isInvalid(l.sku)))

const onQtyInput = (sku, raw) => {
  const n = parseQty(raw)
  if (n === null) {
    drafts[sku] = raw
  } else {
    delete drafts[sku]
    updateQty(sku, n)
  }
}

const quotedLine = (sku) => quote.value?.lines.find(l => l.sku === sku)

const money = (value) => {
  if (typeof value !== 'number') return '-'
  return `${currencySymbol.value}${value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

const errorMessage = (err) => {
  const detail = err?.response?.data?.detail
  if (err?.response?.status === 404 && typeof detail === 'string') {
    const match = detail.match(/^Unknown SKU: (.+)$/)
    return match ? t('cart.unknownSku', { sku: match[1] }) : detail
  }
  return t('cart.quoteError')
}

const fetchQuote = async () => {
  const id = ++requestId
  loading.value = true
  error.value = null
  try {
    const result = await api.getCartQuote(lines.value.map(l => ({ sku: l.sku, qty: l.qty })))
    if (id !== requestId) return // stale response
    quote.value = result
  } catch (err) {
    if (id !== requestId) return
    quote.value = null
    error.value = errorMessage(err)
    console.error('Cart quote error:', err)
  } finally {
    if (id === requestId) loading.value = false
  }
}

const cancelPending = () => {
  clearTimeout(timer)
  timer = null
  requestId++ // invalidate any in-flight request
}

watch(
  () => [lines.value.map(l => `${l.sku}:${l.qty}`).join('|'), hasInvalid.value],
  () => {
    // Drop drafts for lines that no longer exist
    for (const sku of Object.keys(drafts)) {
      if (!lines.value.some(l => l.sku === sku)) delete drafts[sku]
    }
    cancelPending()
    if (!lines.value.length) {
      quote.value = null
      error.value = null
      loading.value = false
      return
    }
    if (hasInvalid.value) {
      loading.value = false
      return
    }
    loading.value = true
    timer = setTimeout(fetchQuote, 300)
  },
  { immediate: true }
)

onBeforeUnmount(cancelPending)
</script>

<style scoped>
.cart-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1.25rem 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.cart-title {
  font-size: 1rem;
  font-weight: 600;
  color: #0f172a;
  margin: 0;
}

.cart-empty {
  padding: 2rem;
  text-align: center;
  color: #64748b;
  font-size: 0.875rem;
}

.cart-body {
  padding: 1rem 1.5rem 1.5rem;
}

.cart-content {
  transition: opacity 0.15s;
}

.cart-content.dimmed {
  opacity: 0.5;
}

.cart-table {
  width: 100%;
}

.num {
  text-align: right;
}

.qty-input {
  width: 6rem;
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
}

.field-error {
  margin-top: 0.25rem;
  font-size: 0.75rem;
  color: #ef4444;
}

.link-btn {
  background: transparent;
  border: none;
  padding: 0.25rem 0.5rem;
  font-size: 0.875rem;
  color: #64748b;
  cursor: pointer;
  border-radius: 4px;
}

.link-btn:hover {
  background: #e2e8f0;
}

.danger-text {
  color: #ef4444;
}

.cart-error {
  margin-bottom: 0.75rem;
  padding: 0.5rem 0.75rem;
  border: 1px solid #fecaca;
  background: #fef2f2;
  border-radius: 6px;
  color: #b91c1c;
  font-size: 0.875rem;
}

.cart-notice {
  margin-bottom: 0.75rem;
  padding: 0.5rem 0.75rem;
  border: 1px solid #fde68a;
  background: #fffbeb;
  border-radius: 6px;
  color: #92400e;
  font-size: 0.875rem;
}

.cart-status {
  margin-top: 0.5rem;
  font-size: 0.75rem;
  color: #64748b;
  text-align: right;
}

.totals {
  margin: 1rem 0 0 auto;
  max-width: 320px;
}

.totals-row {
  display: flex;
  justify-content: space-between;
  padding: 0.25rem 0;
  font-size: 0.875rem;
  color: #64748b;
}

.totals-row dd {
  margin: 0;
  color: #0f172a;
}

.totals-row.grand {
  margin-top: 0.25rem;
  padding-top: 0.5rem;
  border-top: 1px solid #e2e8f0;
  font-weight: 600;
  color: #0f172a;
}
</style>
