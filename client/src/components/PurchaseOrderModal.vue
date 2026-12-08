<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen && backlogItem" class="modal-overlay" @click="close">
        <div class="modal-container" @click.stop>
          <div class="modal-header">
            <h3 class="modal-title">{{ mode === 'view' ? 'Purchase Order' : 'Create Purchase Order' }}</h3>
            <button class="close-button" @click="close" aria-label="Close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <div class="modal-body">
            <div class="item-summary">
              <div class="item-name">{{ backlogItem.item_name }}</div>
              <div class="item-sku">SKU: {{ backlogItem.item_sku }} | Order: {{ backlogItem.order_id }}</div>
              <div class="item-need">
                Needed: {{ backlogItem.quantity_needed }} units | Available: {{ backlogItem.quantity_available }} units
              </div>
            </div>

            <!-- View mode -->
            <div v-if="mode === 'view'">
              <div v-if="loading" class="state-text">Loading purchase order...</div>
              <div v-else-if="error" class="state-text error">{{ error }}</div>
              <div v-else-if="purchaseOrder" class="info-grid">
                <div class="info-item">
                  <div class="info-label">PO Number</div>
                  <div class="info-value mono">{{ purchaseOrder.id }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Supplier</div>
                  <div class="info-value">{{ purchaseOrder.supplier_name }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Quantity</div>
                  <div class="info-value">{{ purchaseOrder.quantity }} units</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Unit Cost</div>
                  <div class="info-value">{{ formatMoney(purchaseOrder.unit_cost) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Expected Delivery</div>
                  <div class="info-value">{{ formatDate(purchaseOrder.expected_delivery_date) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Status</div>
                  <div class="info-value">{{ purchaseOrder.status }}</div>
                </div>
                <div class="info-item full" v-if="purchaseOrder.notes">
                  <div class="info-label">Notes</div>
                  <div class="info-value">{{ purchaseOrder.notes }}</div>
                </div>
              </div>
            </div>

            <!-- Create mode -->
            <form v-else class="po-form" @submit.prevent="submit">
              <div class="form-row">
                <label for="po-supplier">Supplier</label>
                <input id="po-supplier" v-model.trim="form.supplier_name" type="text" required maxlength="120" />
              </div>

              <div class="form-grid">
                <div class="form-row">
                  <label for="po-quantity">Quantity</label>
                  <input
                    id="po-quantity"
                    v-model.number="form.quantity"
                    type="number"
                    min="1"
                    step="1"
                    required
                    :aria-invalid="!!fieldErrors.quantity"
                    :aria-describedby="fieldErrors.quantity ? 'po-quantity-error' : undefined"
                  />
                  <div v-if="fieldErrors.quantity" id="po-quantity-error" class="field-error" role="alert">{{ fieldErrors.quantity }}</div>
                </div>
                <div class="form-row">
                  <label for="po-cost">Unit cost (USD)</label>
                  <input
                    id="po-cost"
                    v-model.number="form.unit_cost"
                    type="number"
                    min="0"
                    step="0.01"
                    required
                    :aria-invalid="!!fieldErrors.unit_cost"
                    :aria-describedby="fieldErrors.unit_cost ? 'po-cost-error' : undefined"
                  />
                  <div v-if="fieldErrors.unit_cost" id="po-cost-error" class="field-error" role="alert">{{ fieldErrors.unit_cost }}</div>
                </div>
              </div>

              <div class="form-row">
                <label for="po-date">Expected delivery date</label>
                <input id="po-date" v-model="form.expected_delivery_date" type="date" required />
              </div>

              <div class="form-row">
                <label for="po-notes">Notes (optional)</label>
                <textarea id="po-notes" v-model="form.notes" rows="3" maxlength="500"></textarea>
              </div>

              <div v-if="error" class="state-text error">{{ error }}</div>
            </form>
          </div>

          <div class="modal-footer">
            <button class="btn-secondary" @click="close">{{ mode === 'view' ? 'Close' : 'Cancel' }}</button>
            <button
              v-if="mode !== 'view'"
              class="btn-primary"
              :disabled="submitting"
              @click="submit"
            >
              {{ submitting ? 'Creating...' : 'Create PO' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, watch } from 'vue'
import { api } from '../api'

const props = defineProps({
  isOpen: {
    type: Boolean,
    default: false
  },
  backlogItem: {
    type: Object,
    default: null
  },
  mode: {
    type: String,
    default: 'create',
    validator: (value) => ['create', 'view'].includes(value)
  }
})

const emit = defineEmits(['close', 'po-created'])

const defaultDeliveryDate = () => {
  const d = new Date()
  d.setDate(d.getDate() + 14)
  return d.toISOString().slice(0, 10)
}

const emptyForm = () => ({
  supplier_name: '',
  quantity: props.backlogItem ? Math.max(1, props.backlogItem.quantity_needed - props.backlogItem.quantity_available) : 1,
  unit_cost: 0,
  expected_delivery_date: defaultDeliveryDate(),
  notes: ''
})

const form = ref(emptyForm())
const purchaseOrder = ref(null)
const loading = ref(false)
const submitting = ref(false)
const error = ref('')
const fieldErrors = ref({ quantity: '', unit_cost: '' })

const loadPurchaseOrder = async () => {
  if (!props.backlogItem) return
  loading.value = true
  error.value = ''
  purchaseOrder.value = null
  try {
    purchaseOrder.value = await api.getPurchaseOrderByBacklogItem(props.backlogItem.id)
  } catch (err) {
    error.value = err.response?.status === 404
      ? 'No purchase order exists for this backlog item.'
      : 'Failed to load the purchase order.'
  } finally {
    loading.value = false
  }
}

// Reset state each time the modal opens or the selected item changes
watch(
  () => [props.isOpen, props.backlogItem, props.mode],
  () => {
    if (!props.isOpen || !props.backlogItem) return
    error.value = ''
    fieldErrors.value = { quantity: '', unit_cost: '' }
    if (props.mode === 'view') {
      loadPurchaseOrder()
    } else {
      form.value = emptyForm()
    }
  },
  { immediate: true }
)

const submit = async () => {
  if (submitting.value) return
  // The footer button sits outside the <form>, so native HTML validation never
  // runs: validate here. v-model.number yields '' for an empty input, and
  // ('' < 0) is false, so emptiness must be checked explicitly.
  const quantity = form.value.quantity
  const unitCost = form.value.unit_cost
  fieldErrors.value = {
    quantity: typeof quantity === 'number' && Number.isFinite(quantity) && quantity >= 1
      ? '' : 'Quantity must be at least 1.',
    unit_cost: typeof unitCost === 'number' && Number.isFinite(unitCost) && unitCost >= 0
      ? '' : 'Unit cost is required and cannot be negative.'
  }
  if (fieldErrors.value.quantity || fieldErrors.value.unit_cost) {
    error.value = ''
    return
  }
  if (!form.value.supplier_name) {
    error.value = 'Please fill in the supplier, a quantity of at least 1 and a valid unit cost.'
    return
  }
  submitting.value = true
  error.value = ''
  try {
    const created = await api.createPurchaseOrder({
      backlog_item_id: props.backlogItem.id,
      supplier_name: form.value.supplier_name,
      quantity: form.value.quantity,
      unit_cost: form.value.unit_cost,
      expected_delivery_date: form.value.expected_delivery_date,
      notes: form.value.notes || null
    })
    emit('po-created', created)
  } catch (err) {
    error.value = err.response?.data?.detail || 'Failed to create the purchase order.'
  } finally {
    submitting.value = false
  }
}

const close = () => {
  emit('close')
}

const formatDate = (dateString) => {
  if (!dateString) return 'N/A'
  const date = new Date(dateString)
  if (isNaN(date.getTime())) return 'N/A'
  return date.toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' })
}

const formatMoney = (value) => {
  if (value === null || value === undefined) return 'N/A'
  return value.toLocaleString('en-US', { style: 'currency', currency: 'USD' })
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  padding: 1rem;
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.15);
  max-width: 560px;
  width: 100%;
  max-height: 90vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.25rem 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.modal-title {
  font-size: 1.125rem;
  font-weight: 700;
  color: #0f172a;
  margin: 0;
}

.close-button {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0.5rem;
  border-radius: 6px;
  display: flex;
}

.close-button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 1.5rem;
}

.item-summary {
  padding-bottom: 1.25rem;
  margin-bottom: 1.25rem;
  border-bottom: 1px solid #e2e8f0;
}

.item-name {
  font-size: 1.125rem;
  font-weight: 700;
  color: #0f172a;
}

.item-sku,
.item-need {
  font-size: 0.875rem;
  color: #64748b;
  margin-top: 0.25rem;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1.25rem;
}

.info-item.full {
  grid-column: 1 / -1;
}

.info-label {
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
  margin-bottom: 0.35rem;
}

.info-value {
  font-size: 0.938rem;
  color: #0f172a;
  font-weight: 500;
}

.info-value.mono {
  font-family: 'Monaco', 'Courier New', monospace;
  color: #2563eb;
}

.po-form {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1rem;
}

.form-row {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.form-row label {
  font-size: 0.813rem;
  font-weight: 600;
  color: #334155;
}

.form-row input,
.form-row textarea {
  padding: 0.55rem 0.7rem;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  font-size: 0.938rem;
  font-family: inherit;
  color: #0f172a;
}

.form-row input:focus,
.form-row textarea:focus {
  outline: 2px solid #94a3b8;
  outline-offset: 1px;
}

.field-error {
  font-size: 0.813rem;
  color: #dc2626;
}

.form-row input[aria-invalid='true'] {
  border-color: #dc2626;
}

.state-text {
  font-size: 0.875rem;
  color: #64748b;
}

.state-text.error {
  color: #dc2626;
}

.modal-footer {
  padding: 1rem 1.5rem;
  border-top: 1px solid #e2e8f0;
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

.btn-secondary,
.btn-primary {
  padding: 0.6rem 1.2rem;
  border-radius: 8px;
  font-size: 0.875rem;
  font-weight: 500;
  font-family: inherit;
  cursor: pointer;
}

.btn-secondary {
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  color: #334155;
}

.btn-primary {
  background: #0f172a;
  border: 1px solid #0f172a;
  color: white;
}

.btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}
</style>
