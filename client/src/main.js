import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import Dashboard from './views/Dashboard.vue'
import Inventory from './views/Inventory.vue'
import Orders from './views/Orders.vue'
import Demand from './views/Demand.vue'
import Spending from './views/Spending.vue'
import Reports from './views/Reports.vue'
import Restocking from './views/Restocking.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    // meta.filters lists the filters each page really applies (FilterBar hides the others)
    { path: '/', component: Dashboard },
    // Inventory has no time dimension and no order status
    { path: '/inventory', component: Inventory, meta: { filters: ['location', 'category'] } },
    { path: '/orders', component: Orders },
    { path: '/demand', component: Demand, meta: { filters: ['location', 'category'] } },
    // Restocking and Reports do not read the shared filters
    { path: '/restocking', component: Restocking, meta: { filters: [] } },
    { path: '/spending', component: Spending, meta: { filters: ['period'] } },
    { path: '/reports', component: Reports, meta: { filters: [] } }
  ]
})

const app = createApp(App)
app.use(router)
app.mount('#app')
