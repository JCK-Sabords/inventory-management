<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div class="card budget-card">
      <div class="budget-row">
        <label for="budget-slider" class="budget-label">{{ t('restocking.budget') }}</label>
        <span class="budget-value">{{ currencySymbol }}{{ formatNumber(budget) }}</span>
      </div>
      <input
        id="budget-slider"
        v-model.number="budget"
        type="range"
        min="0"
        max="50000"
        step="500"
        class="budget-slider"
      />
      <div class="budget-scale">
        <span>{{ currencySymbol }}0</span>
        <span>{{ currencySymbol }}50,000</span>
      </div>
    </div>

    <div class="stats-grid">
      <div class="stat-card info">
        <div class="stat-label">{{ t('restocking.totalCost') }}</div>
        <div class="stat-value">{{ currencySymbol }}{{ formatMoney(totalCost) }}</div>
      </div>
      <div class="stat-card success">
        <div class="stat-label">{{ t('restocking.remaining') }}</div>
        <div class="stat-value">{{ currencySymbol }}{{ formatMoney(remainingBudget) }}</div>
      </div>
    </div>

    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="message" class="message">{{ message }}</div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">{{ t('restocking.recommendations') }} ({{ items.length }})</h3>
        <button
          class="place-order-button"
          :disabled="items.length === 0 || submitting || loading"
          @click="requestConfirmation"
        >
          {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
        </button>
      </div>

      <div v-if="confirming" class="confirm-panel" role="alertdialog" aria-labelledby="restock-confirm-text">
        <p id="restock-confirm-text">
          {{ t('restocking.confirmMessage', { count: items.length, total: currencySymbol + formatMoney(totalCost) }) }}
        </p>
        <div class="confirm-actions">
          <button class="confirm-cancel" :disabled="submitting" @click="confirming = false">
            {{ t('restocking.cancel') }}
          </button>
          <button class="place-order-button" :disabled="submitting" @click="placeOrder">
            {{ submitting ? t('restocking.placing') : t('restocking.confirm') }}
          </button>
        </div>
      </div>

      <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
      <div v-else-if="items.length === 0" class="empty">{{ t('restocking.empty') }}</div>
      <div v-else class="table-container">
        <table class="restock-table">
          <thead>
            <tr>
              <th>{{ t('restocking.table.sku') }}</th>
              <th>{{ t('restocking.table.itemName') }}</th>
              <th>{{ t('restocking.table.category') }}</th>
              <th class="num">{{ t('restocking.table.currentStock') }}</th>
              <th class="num">{{ t('restocking.table.incoming') }}</th>
              <th class="num">{{ t('restocking.table.forecast') }}</th>
              <th class="num">{{ t('restocking.table.quantity') }}</th>
              <th class="num">{{ t('restocking.table.unitCost') }}</th>
              <th class="num">{{ t('restocking.table.lineTotal') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in items" :key="item.sku">
              <td class="mono">{{ item.sku }}</td>
              <td>{{ translateProductName(item.name) }}</td>
              <td>{{ item.category }}</td>
              <td class="num">{{ item.current_stock }}</td>
              <td class="num">{{ item.incoming_quantity }}</td>
              <td class="num">{{ item.forecasted_demand }}</td>
              <td class="num"><strong>{{ item.quantity }}</strong></td>
              <td class="num">{{ currencySymbol }}{{ formatMoney(item.unit_cost) }}</td>
              <td class="num">{{ currencySymbol }}{{ formatMoney(item.line_total) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'

const MAX_BUDGET = 50000
const DEBOUNCE_MS = 300

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, translateProductName } = useI18n()

    const currencySymbol = computed(() => (currentCurrency.value === 'JPY' ? '¥' : '$'))

    const budget = ref(10000)
    const items = ref([])
    const totalCost = ref(0)
    const remainingBudget = ref(budget.value)
    const loading = ref(false)
    const submitting = ref(false)
    const error = ref('')
    const message = ref('')
    const confirming = ref(false)

    let debounceTimer = null

    const formatNumber = (value) => {
      return Number(value || 0).toLocaleString('en-US', { maximumFractionDigits: 0 })
    }

    const formatMoney = (value) => {
      return Number(value || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
    }

    const loadRecommendations = async () => {
      loading.value = true
      error.value = ''
      try {
        const data = await api.getRestockRecommendations(Math.min(budget.value, MAX_BUDGET))
        items.value = data.items
        totalCost.value = data.total_cost
        remainingBudget.value = data.remaining_budget
      } catch (err) {
        error.value = t('restocking.loadFailed')
        // Clear the list so a failed reload never leaves stale recommendations
        // (and totals) on screen that the user could still order from
        items.value = []
        totalCost.value = 0
        remainingBudget.value = budget.value
        confirming.value = false
        console.error('Failed to load restock recommendations:', err)
      } finally {
        loading.value = false
      }
    }

    // Reload recommendations when the slider moves, debounced to avoid one request per pixel
    watch(budget, () => {
      // The items the user was asked to confirm are about to change
      confirming.value = false
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(loadRecommendations, DEBOUNCE_MS)
    })

    // Step 1: the order button only opens the confirmation panel
    const requestConfirmation = () => {
      if (items.value.length === 0 || submitting.value || loading.value) return
      confirming.value = true
    }

    // Step 2: the actual submission, triggered from the confirmation panel
    const placeOrder = async () => {
      if (items.value.length === 0 || submitting.value) return
      confirming.value = false
      submitting.value = true
      error.value = ''
      message.value = ''
      try {
        const order = await api.createRestockOrder({
          items: items.value.map(item => ({
            sku: item.sku,
            quantity: item.quantity,
            unit_cost: item.unit_cost
          }))
        })
        const expected = new Date(order.expected_delivery).toLocaleDateString('en-US', {
          year: 'numeric', month: 'short', day: 'numeric'
        })
        message.value = t('restocking.orderPlaced', {
          id: order.id,
          date: expected,
          days: order.lead_time_days
        })
        await loadRecommendations()
      } catch (err) {
        error.value = t('restocking.orderFailed')
        console.error('Failed to submit restock order:', err)
      } finally {
        submitting.value = false
      }
    }

    onMounted(loadRecommendations)
    onBeforeUnmount(() => clearTimeout(debounceTimer))

    return {
      t,
      currencySymbol,
      translateProductName,
      budget,
      items,
      totalCost,
      remainingBudget,
      loading,
      submitting,
      error,
      message,
      confirming,
      requestConfirmation,
      formatNumber,
      formatMoney,
      placeOrder
    }
  }
}
</script>

<style scoped>
.restocking .page-header {
  margin-bottom: 1.5rem;
}

.budget-card {
  margin-bottom: 1.5rem;
}

.budget-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 0.75rem;
}

.budget-label {
  font-weight: 600;
  color: #334155;
}

.budget-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  accent-color: #0f172a;
}

.budget-scale {
  display: flex;
  justify-content: space-between;
  font-size: 0.8rem;
  color: #64748b;
  margin-top: 0.25rem;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
}

.place-order-button {
  padding: 0.6rem 1.25rem;
  background: #0f172a;
  color: #fff;
  border: 1px solid #0f172a;
  border-radius: 8px;
  font-weight: 600;
  font-size: 0.875rem;
  cursor: pointer;
}

.place-order-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.confirm-panel {
  background: #fffbeb;
  border: 1px solid #fde68a;
  border-radius: 8px;
  padding: 0.75rem 1rem;
  margin: 1rem 0;
  font-size: 0.9rem;
  color: #92400e;
}

.confirm-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
  margin-top: 0.75rem;
}

.confirm-cancel {
  padding: 0.6rem 1.25rem;
  background: #f1f5f9;
  color: #334155;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  cursor: pointer;
}

.message {
  background: #ecfdf5;
  color: #166534;
  border: 1px solid #bbf7d0;
  border-radius: 8px;
  padding: 0.75rem 1rem;
  margin-bottom: 1rem;
  font-size: 0.9rem;
}

.empty {
  padding: 2rem;
  text-align: center;
  color: #64748b;
}

.restock-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.875rem;
}

.restock-table th,
.restock-table td {
  padding: 0.7rem 0.75rem;
  border-bottom: 1px solid #e2e8f0;
  text-align: left;
}

.restock-table th {
  color: #64748b;
  font-weight: 600;
  text-transform: uppercase;
  font-size: 0.75rem;
  letter-spacing: 0.04em;
}

.restock-table .num {
  text-align: right;
}

.mono {
  font-family: 'Monaco', 'Courier New', monospace;
  color: #2563eb;
}
</style>
