/**
 * NEEMA SHOP - PROGRESSIVE WEB APP CLIENT LOGIC
 * Royal Blue Theme matching user reference design.
 * Features: Slide-out menu drawer, offline IndexedDB queue, live search,
 * Chart.js sales graph, and authenticated entry.
 */

const STATE = {
  activeTab: 'tab-dashboard',
  authToken: sessionStorage.getItem('pwa_auth_token') || null,
  products: [],
  sales: [],
  purchases: [],
  receiptsDays: [],
  selectedReceiptDay: null,
  summary: null,
  salesChart: null,
  salesAxisChart: null,
  collectedMoney: [],
  collectedMoneySummary: { total_collected: 0, total_stock_used: 0, remaining_balance: 0 },
  isOnline: navigator.onLine,
  deferredInstallPrompt: null
};

// ============================================================================
// SERVER BASE URL RESOLVER (FOR NATIVE APP & CLOUD SYNC)
// ============================================================================
function getServerBaseUrl() {
  const custom = localStorage.getItem('mobile_server_url');
  if (custom && custom.trim()) {
    return custom.trim().replace(/\/+$/, '');
  }
  if (window.location.origin && window.location.origin.startsWith('http') && !window.location.origin.includes('localhost:') && !window.location.origin.includes('capacitor://')) {
    return window.location.origin;
  }
  return 'http://localhost:5000';
}

function apiUrl(path) {
  const base = getServerBaseUrl();
  const cleanPath = path.startsWith('/') ? path : '/' + path;
  return `${base}${cleanPath}`;
}

// ============================================================================
// FORMATTERS & UTILITIES
// ============================================================================
function formatMoney(amount) {
  const num = parseFloat(amount || 0);
  return 'KSh ' + num.toLocaleString('en-KE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatDate(dateStr) {
  if (!dateStr) return '--';
  return dateStr;
}

// ============================================================================
// CASH IN HAND TOGGLE HELPER (MATCHING DESKTOP TOGGLE BEHAVIOR)
// ============================================================================
function setupCashToggle({
  cardId,
  inputId,
  titleId,
  descId,
  badgeId,
  labelUnchecked,
  labelChecked,
  descUnchecked,
  descChecked,
  badgeUnchecked = 'NO',
  badgeChecked = 'YES (Counts in Daily Sales)'
}) {
  const card = document.getElementById(cardId);
  const input = document.getElementById(inputId);
  const title = document.getElementById(titleId);
  const desc = document.getElementById(descId);
  const badge = document.getElementById(badgeId);

  if (!card || !input) return null;

  function render(val) {
    const isChecked = parseInt(val) === 1;
    input.value = isChecked ? '1' : '0';
    card.setAttribute('aria-checked', isChecked ? 'true' : 'false');
    card.classList.toggle('active', isChecked);

    if (title) title.textContent = isChecked ? labelChecked : labelUnchecked;
    if (desc) desc.textContent = isChecked ? descChecked : descUnchecked;
    if (badge) badge.textContent = isChecked ? badgeChecked : badgeUnchecked;
  }

  function toggle() {
    const current = parseInt(input.value || 0);
    const next = current === 1 ? 0 : 1;
    render(next);
  }

  card.addEventListener('click', (e) => {
    e.preventDefault();
    toggle();
  });

  card.addEventListener('keydown', (e) => {
    if (e.key === ' ' || e.key === 'Enter') {
      e.preventDefault();
      toggle();
    }
  });

  return {
    setValue: (val) => render(val),
    getValue: () => parseInt(input.value || 0),
    reset: () => render(0)
  };
}

// ============================================================================
// INITIALIZATION
// ============================================================================
document.addEventListener('DOMContentLoaded', () => {
  if (typeof applyCachedOtaBundle === 'function') {
    applyCachedOtaBundle();
  }
  initServiceWorker();
  initPwaInstall();
  initDrawerNavigation();
  initNetworkStatus();
  initSearch();
  initAuth();
  initEntryForms();
  initReceipts();
  initEditPurchaseModal();
  initUpdatePage();
  setupCollectedMoneyHandlers();
  initPurchasesDateFilter();

  // Load initial dataset
  loadAllData();

  // Refresh button
  const refreshBtn = document.getElementById('refreshBtn');
  if (refreshBtn) {
    refreshBtn.addEventListener('click', () => {
      loadAllData(true);
    });
  }
});

// ============================================================================
// SERVICE WORKER & PWA INSTALL
// ============================================================================
function initServiceWorker() {
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('/sw.js')
        .then((reg) => {
          console.log('[PWA] Service Worker registered:', reg.scope);
        })
        .catch((err) => {
          console.warn('[PWA] Service Worker registration failed:', err);
        });
    });
  }
}

function initPwaInstall() {
  const installBtn = document.getElementById('pwaInstallBtn');
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    STATE.deferredInstallPrompt = e;
    if (installBtn) installBtn.classList.remove('hidden');
  });

  if (installBtn) {
    installBtn.addEventListener('click', async () => {
      if (!STATE.deferredInstallPrompt) return;
      STATE.deferredInstallPrompt.prompt();
      const { outcome } = await STATE.deferredInstallPrompt.userChoice;
      console.log('[PWA] Install prompt outcome:', outcome);
      STATE.deferredInstallPrompt = null;
      installBtn.classList.add('hidden');
    });
  }

  window.addEventListener('appinstalled', () => {
    if (installBtn) installBtn.classList.add('hidden');
    console.log('[PWA] Neema Shop installed successfully');
  });
}

function initNetworkStatus() {
  const badge = document.getElementById('connectionBadge');
  const text = document.getElementById('connectionText');

  function updateStatus() {
    STATE.isOnline = navigator.onLine;
    if (badge && text) {
      if (STATE.isOnline) {
        badge.className = 'badge badge-online';
        text.textContent = 'Online';
        triggerAutoSync();
      } else {
        badge.className = 'badge badge-offline';
        text.textContent = 'Offline (Phone Storage)';
      }
    }
  }

  window.addEventListener('online', updateStatus);
  window.addEventListener('offline', updateStatus);
  updateStatus();
}

// ============================================================================
// SLIDE-OUT DRAWER NAVIGATION
// ============================================================================
function initDrawerNavigation() {
  const menuBtn = document.getElementById('menuToggleBtn');
  const drawer = document.getElementById('drawerMenu');
  const overlay = document.getElementById('drawerOverlay');
  const closeBtn = document.getElementById('drawerCloseBtn');
  const drawerItems = document.querySelectorAll('.drawer-item');

  function openDrawer() {
    drawer.classList.add('active');
    overlay.classList.add('active');
    document.body.style.overflow = 'hidden'; // prevent scroll
  }

  function closeDrawer() {
    drawer.classList.remove('active');
    overlay.classList.remove('active');
    document.body.style.overflow = '';
  }

  if (menuBtn) menuBtn.addEventListener('click', openDrawer);
  if (closeBtn) closeBtn.addEventListener('click', closeDrawer);
  if (overlay) overlay.addEventListener('click', closeDrawer);

  // Close on Escape key
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && drawer.classList.contains('active')) {
      closeDrawer();
    }
  });

  // Drawer items navigation
  drawerItems.forEach((item) => {
    item.addEventListener('click', () => {
      const targetTab = item.getAttribute('data-tab');
      switchTab(targetTab);
      closeDrawer();
    });
  });

  // Check URL hash if present
  const hash = window.location.hash.replace('#', '');
  if (hash && document.getElementById(hash)) {
    switchTab(hash);
  }
}

function switchTab(tabId) {
  if (tabId === 'tab-sales-table') {
    tabId = 'tab-dashboard';
  }
  STATE.activeTab = tabId;
  window.location.hash = tabId;

  // Update drawer active items
  document.querySelectorAll('.drawer-item').forEach((item) => {
    item.classList.toggle('active', item.getAttribute('data-tab') === tabId);
  });

  // Update content tabs visibility
  document.querySelectorAll('.tab-content').forEach((c) => {
    c.classList.toggle('active', c.id === tabId);
  });

  // Scroll to top of content
  window.scrollTo({ top: 0, behavior: 'smooth' });

  // Render specific tab content if needed
  if (tabId === 'tab-graph') {
    renderChart();
  } else if (tabId === 'tab-entry') {
    checkAuthState();
  } else if (tabId === 'tab-receipts') {
    loadReceipts();
  } else if (tabId === 'tab-collected-money') {
    loadCollectedMoney();
  }
}

// ============================================================================
// DATA LOADING
// ============================================================================
async function loadAllData(forced = false) {
  try {
    await Promise.all([
      loadSummary(),
      loadSales(),
      loadPurchases(),
      loadProducts(),
      loadReceipts()
    ]);
    if (STATE.activeTab === 'tab-graph') {
      renderChart();
    }
  } catch (err) {
    console.error('[PWA] Error loading data:', err);
  }
}

async function loadSummary() {
  // 1. Instantly calculate and render from phone's local offline database
  try {
    const offlineSummary = await computeOfflineSummary();
    if (offlineSummary) {
      STATE.summary = offlineSummary;
      renderSummaryUI(offlineSummary);
    }
  } catch (err) {
    console.warn('[OfflineDB] Summary calculation error:', err);
  }

  // 2. If online, fetch latest from PythonAnywhere cloud
  if (navigator.onLine) {
    try {
      const res = await fetch(apiUrl('/api/summary'));
      if (res.ok) {
        const data = await res.json();
        STATE.summary = data;
        renderSummaryUI(data);
      }
    } catch (e) {
      console.warn('[CloudSync] Summary fetch error:', e);
    }
  }
}

function renderSummaryUI(data) {
  if (!data) return;
  const elSales = document.getElementById('kpiTotalSales');
  const elCash = document.getElementById('kpiTotalCash');
  const elMpesa = document.getElementById('kpiTotalMpesa');
  const elStock = document.getElementById('kpiTotalStockCash');
  const elProd = document.getElementById('kpiProdCount');
  const elPending = document.getElementById('kpiPendingCount');

  if (elSales) elSales.textContent = formatMoney(data.total_sales);
  if (elCash) elCash.textContent = formatMoney(data.total_cash);
  if (elMpesa) elMpesa.textContent = formatMoney(data.total_mpesa);
  if (elStock) elStock.textContent = formatMoney(data.total_stock_bought_cash);
  if (elProd) elProd.textContent = data.total_products || 0;
  if (elPending) elPending.textContent = data.pending_updates || 0;

  const elPeakDate = document.getElementById('peakDayDate');
  if (elPeakDate) {
    const highest = data.highest_sales_day;
    if (highest) {
      elPeakDate.textContent = formatDate(highest.sales_date);
      const elPeakTotal = document.getElementById('peakDayTotal');
      const elPeakCash = document.getElementById('peakDayCash');
      const elPeakMpesa = document.getElementById('peakDayMpesa');
      if (elPeakTotal) elPeakTotal.textContent = formatMoney(highest.total);
      if (elPeakCash) elPeakCash.textContent = formatMoney(highest.cash);
      if (elPeakMpesa) elPeakMpesa.textContent = formatMoney(highest.mpesa);
    } else {
      elPeakDate.textContent = 'No records yet';
    }
  }
}

async function loadSales() {
  const tbody = document.getElementById('salesTableBody');
  // 1. Instantly load from phone's local offline database
  try {
    const localSales = await getOfflineSales();
    if (localSales && localSales.length > 0) {
      STATE.sales = localSales;
      renderSalesTable(STATE.sales);
      renderEntrySalesHistory(STATE.sales);
      if (STATE.activeTab === 'tab-graph') renderChart();
    }
  } catch (err) {
    console.warn('[OfflineDB] Local sales read error:', err);
  }

  // 2. If online, fetch from PythonAnywhere cloud and merge
  if (navigator.onLine) {
    try {
      const res = await fetch(apiUrl('/api/sales'));
      if (res.ok) {
        const data = await res.json();
        const serverSales = data.sales || [];
        if (serverSales.length > 0) {
          await mergeCloudDataIntoLocal(null, serverSales, null, null, null);
          STATE.sales = await getOfflineSales();
          renderSalesTable(STATE.sales);
          renderEntrySalesHistory(STATE.sales);
          if (STATE.activeTab === 'tab-graph') renderChart();
        }
      }
    } catch (e) {
      console.warn('[CloudSync] Sales fetch error:', e);
    }
  }
}

function renderSalesTable(salesList) {
  const tbody = document.getElementById('salesTableBody');
  if (!salesList || salesList.length === 0) {
    tbody.innerHTML = '<tr><td colspan="5" class="text-center py-4">No daily sales entries recorded yet.</td></tr>';
    return;
  }

  tbody.innerHTML = salesList.map((s) => {
    const pendingTag = s.is_pending ? '<span class="tag-pending">Pending Sync</span>' : '';
    return `
      <tr>
        <td><strong>${formatDate(s.date)}</strong>${pendingTag}</td>
        <td class="money-val" style="color: #059669;">${formatMoney(s.cash)}</td>
        <td class="money-val" style="color: #d97706;">${formatMoney(s.stock_spent || 0)}</td>
        <td class="money-val" style="color: #0284c7;">${formatMoney(s.mpesa)}</td>
        <td class="money-val" style="color: #003893; font-weight: 800;">${formatMoney(s.total)}</td>
      </tr>
    `;
  }).join('');
}

function renderEntrySalesHistory(salesList) {
  const tbody = document.getElementById('entrySalesTableBody');
  if (!tbody) return;
  if (!salesList || salesList.length === 0) {
    tbody.innerHTML = '<tr><td colspan="5" class="text-center py-4">No recorded sales entries yet.</td></tr>';
    return;
  }

  tbody.innerHTML = salesList.slice(0, 15).map((s) => {
    const pendingTag = s.is_pending ? ' <span class="tag-pending" style="font-size: 10px;">Pending</span>' : '';
    return `
      <tr class="entry-sale-row" data-date="${s.date}" data-cash="${s.cash}" data-stock="${s.stock_spent || 0}" data-mpesa="${s.mpesa}" data-total="${s.total}" title="Tap to load and edit this record">
        <td><strong>${formatDate(s.date)}</strong>${pendingTag}</td>
        <td class="money-val" style="color: #059669;">${formatMoney(s.cash)}</td>
        <td class="money-val" style="color: #d97706;">${formatMoney(s.stock_spent || 0)}</td>
        <td class="money-val" style="color: #0284c7;">${formatMoney(s.mpesa)}</td>
        <td class="money-val" style="color: #003893; font-weight: 800;">${formatMoney(s.total)}</td>
      </tr>
    `;
  }).join('');

  tbody.querySelectorAll('.entry-sale-row').forEach((row) => {
    row.addEventListener('click', () => {
      tbody.querySelectorAll('.entry-sale-row').forEach((r) => r.classList.remove('selected-row'));
      row.classList.add('selected-row');

      const dateVal = row.getAttribute('data-date');
      const cashVal = parseFloat(row.getAttribute('data-cash')) || 0;
      const stockVal = parseFloat(row.getAttribute('data-stock')) || 0;
      const mpesaVal = parseFloat(row.getAttribute('data-mpesa')) || 0;

      const dateInput = document.getElementById('saleDateInput');
      const cashInput = document.getElementById('saleCashInput');
      const stockInput = document.getElementById('saleStockInput');
      const mpesaInput = document.getElementById('saleMpesaInput');

      if (dateInput) dateInput.value = dateVal;
      if (cashInput) cashInput.value = cashVal > 0 ? cashVal : '';
      if (mpesaInput) mpesaInput.value = mpesaVal > 0 ? mpesaVal : '';
      if (typeof window.autoPopulateStockSpentForDate === 'function') {
        window.autoPopulateStockSpentForDate();
      }
      if (stockInput && !stockInput.value && stockVal > 0) {
        stockInput.value = stockVal;
      }

      const form = document.getElementById('dailySalesForm');
      if (form) {
        form.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    });
  });
}

function setupSingleDateFilter({
  btn,
  fromField,
  toField,
  singleField,
  fromInput,
  toInput,
  singleInput,
  onApply,
  defaultFrom,
  getDefaultTo
}) {
  let singleMode = false;
  let savedRange = null;

  function syncFromSingle() {
    const val = (singleInput && singleInput.value) || getDefaultTo();
    if (singleInput && !singleInput.value) singleInput.value = val;
    if (fromInput) fromInput.value = val;
    if (toInput) toInput.value = val;
    return val;
  }

  function setSingleMode(enabled, { trigger = true, restore = true } = {}) {
    enabled = Boolean(enabled);
    if (enabled && !singleMode) {
      savedRange = {
        from: fromInput ? fromInput.value : defaultFrom,
        to: toInput ? toInput.value : getDefaultTo()
      };
      if (singleInput && !singleInput.value) {
        singleInput.value = (toInput && toInput.value) || getDefaultTo();
      }
    } else if (!enabled && singleMode && restore && savedRange) {
      if (fromInput) fromInput.value = savedRange.from;
      if (toInput) toInput.value = savedRange.to;
      savedRange = null;
    }

    singleMode = enabled;
    if (btn) {
      btn.classList.toggle('active', singleMode);
      btn.setAttribute('aria-pressed', singleMode ? 'true' : 'false');
    }
    if (fromField) fromField.classList.toggle('hidden', singleMode);
    if (toField) toField.classList.toggle('hidden', singleMode);
    if (singleField) singleField.classList.toggle('hidden', !singleMode);

    if (singleMode) {
      const val = syncFromSingle();
      if (trigger && onApply) onApply(val, val);
    } else if (trigger && onApply) {
      onApply(fromInput ? fromInput.value : defaultFrom, toInput ? toInput.value : getDefaultTo());
    }
  }

  if (btn) {
    btn.addEventListener('click', () => setSingleMode(!singleMode, { trigger: true, restore: true }));
  }
  if (singleInput) {
    singleInput.addEventListener('change', () => {
      if (singleMode) {
        const val = syncFromSingle();
        if (onApply) onApply(val, val);
      }
    });
  }

  return {
    isSingleMode: () => singleMode,
    setSingleMode,
    resetToRange: (fromVal, toVal, trigger = true) => {
      savedRange = null;
      if (fromInput) fromInput.value = fromVal;
      if (toInput) toInput.value = toVal;
      setSingleMode(false, { trigger, restore: false });
    }
  };
}

function filterAndRenderPurchases() {
  const fromInput = document.getElementById('purchasesDateFrom');
  const toInput = document.getElementById('purchasesDateTo');
  const infoEl = document.getElementById('purchasesPeriodInfo');
  const kpiEl = document.getElementById('kpiTotalStockCash');

  const todayStr = new Date().toISOString().split('T')[0];
  const fromDate = fromInput ? (fromInput.value || '2026-10-26') : '2026-10-26';
  const toDate = toInput ? (toInput.value || todayStr) : todayStr;

  const allPurchases = STATE.purchases || [];
  const filtered = allPurchases.filter((p) => {
    const d = (p.date || '').slice(0, 10);
    if (!d) return true;
    if (fromDate && d < fromDate) return false;
    if (toDate && d > toDate) return false;
    return true;
  });

  const periodTotal = filtered.reduce((sum, p) => sum + (parseFloat(p.total) || 0), 0);
  const periodUnits = filtered.reduce((sum, p) => sum + (parseFloat(p.qty) || 0), 0);

  if (kpiEl) {
    kpiEl.textContent = formatMoney(periodTotal);
  }

  if (infoEl) {
    const isSingle = Boolean(fromDate && toDate && fromDate === toDate);
    const rangeDesc = isSingle
      ? `on <b>${formatDate(fromDate)}</b>`
      : `from <b>${formatDate(fromDate)}</b> to <b>${formatDate(toDate)}</b>`;
    let avgHtml = '';
    if (!isSingle && fromDate && toDate) {
      let effFrom = fromDate;
      if (fromDate === '2020-01-01' && filtered.length > 0) {
        const dates = filtered.map((p) => (p.date || '').slice(0, 10)).filter(Boolean).sort();
        if (dates.length > 0) effFrom = dates[0];
      }
      const d1 = new Date(effFrom + 'T00:00:00');
      const d2 = new Date(toDate + 'T00:00:00');
      const days = Math.max(1, Math.round((d2 - d1) / 86400000) + 1);
      avgHtml = ` • Avg/Day: <b>${formatMoney(periodTotal / days)}</b>`;
    }
    infoEl.innerHTML = `Showing stock bought ${rangeDesc} • Period Total: <b>${formatMoney(periodTotal)}</b>${avgHtml} (${filtered.length} batches, ${periodUnits} units)`;
  }

  renderPurchasesTable(filtered);
}

function initPurchasesDateFilter() {
  const fromInput = document.getElementById('purchasesDateFrom');
  const toInput = document.getElementById('purchasesDateTo');
  const singleInput = document.getElementById('purchasesSingleDate');
  const singleBtn = document.getElementById('btnSingleDatePurchasesFilter');
  const resetBtn = document.getElementById('btnResetPurchasesFilter');
  const allTimeBtn = document.getElementById('btnAllTimePurchasesFilter');
  const getTodayStr = () => new Date().toISOString().split('T')[0];
  const todayStr = getTodayStr();

  if (toInput && !toInput.value) {
    toInput.value = todayStr;
  }
  if (fromInput && !fromInput.value) {
    fromInput.value = '2026-10-26';
  }
  if (singleInput && !singleInput.value) {
    singleInput.value = todayStr;
  }

  const singleCtrl = setupSingleDateFilter({
    btn: singleBtn,
    fromField: document.getElementById('purchasesDateFromField'),
    toField: document.getElementById('purchasesDateToField'),
    singleField: document.getElementById('purchasesSingleDateField'),
    fromInput,
    toInput,
    singleInput,
    onApply: () => filterAndRenderPurchases(),
    defaultFrom: '2026-10-26',
    getDefaultTo: getTodayStr
  });

  if (fromInput) {
    fromInput.addEventListener('change', filterAndRenderPurchases);
  }
  if (toInput) {
    toInput.addEventListener('change', filterAndRenderPurchases);
  }

  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      singleCtrl.resetToRange('2026-10-26', getTodayStr(), true);
    });
  }

  if (allTimeBtn) {
    allTimeBtn.addEventListener('click', () => {
      singleCtrl.resetToRange('2020-01-01', getTodayStr(), true);
    });
  }
}

async function loadPurchases() {
  // 1. Instantly load from phone's local database
  try {
    const localPurchases = await getOfflinePurchases();
    if (localPurchases && localPurchases.length > 0) {
      STATE.purchases = localPurchases;
      filterAndRenderPurchases();
      if (typeof window.autoPopulateStockSpentForDate === 'function') {
        window.autoPopulateStockSpentForDate();
      }
    }
  } catch (err) {
    console.warn('[OfflineDB] Local purchases read error:', err);
  }

  // 2. If online, fetch from PythonAnywhere cloud and merge
  if (navigator.onLine) {
    try {
      const res = await fetch(apiUrl('/api/purchases'));
      if (res.ok) {
        const data = await res.json();
        const serverPurchases = data.purchases || [];
        if (serverPurchases.length > 0) {
          await mergeCloudDataIntoLocal(null, null, serverPurchases, null, null);
          STATE.purchases = await getOfflinePurchases();
          filterAndRenderPurchases();
          if (typeof window.autoPopulateStockSpentForDate === 'function') {
            window.autoPopulateStockSpentForDate();
          }
        }
      }
    } catch (e) {
      console.warn('[CloudSync] Purchases fetch error:', e);
    }
  }
}

function renderPurchasesTable(purchasesList) {
  const tbody = document.getElementById('purchasesTableBody');
  if (!purchasesList || purchasesList.length === 0) {
    tbody.innerHTML = '<tr><td colspan="7" class="text-center py-4">No stock purchase records yet.</td></tr>';
    return;
  }

  tbody.innerHTML = purchasesList.map((p) => {
    const pendingTag = p.is_pending ? ' <span class="tag-pending" style="font-size:10px;">Pending Sync</span>' : '';
    const isPaidCash = (p.paid_from_cash === 1 || p.paid_from_cash === true);
    const cashBadge = isPaidCash
      ? '<span class="badge-cash-yes">💵 Cash in Hand</span>'
      : '<span class="badge-cash-no">—</span>';

    return `
      <tr class="purchase-table-row" data-id="${p.id}" style="cursor: pointer;" title="Tap to view or edit this purchase batch">
        <td><strong>${formatDate(p.date)}</strong>${pendingTag}</td>
        <td>
          <div style="font-weight: 700; color: #0f172a;">${p.item}</div>
          ${p.supplier ? `<span style="font-size: 11px; color: #64748b;">Supplier: ${p.supplier}</span>` : ''}
        </td>
        <td class="money-val" style="color: #0284c7; font-weight: 700;">${formatMoney(p.sp)}</td>
        <td class="money-val" style="color: #64748b;">${formatMoney(p.bp)}</td>
        <td class="money-val" style="color: #003893; font-weight: 800;">
          ${formatMoney(p.total)}
          <span style="font-size: 11px; color: #94a3b8; display: block; font-weight: 500;">(${p.qty} units)</span>
        </td>
        <td style="text-align: center;">${cashBadge}</td>
        <td style="text-align: center;">
          <button type="button" class="btn-outline-royal btn-edit-batch-action" data-id="${p.id}" style="padding: 5px 12px; font-size: 12px; font-weight: 700; border-radius: 6px; cursor: pointer;">
            ✏️ Edit
          </button>
        </td>
      </tr>
    `;
  }).join('');

  // Attach click listener to edit button and whole row
  tbody.querySelectorAll('.btn-edit-batch-action').forEach((btn) => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const pId = parseInt(btn.getAttribute('data-id'));
      openEditPurchaseModal(pId);
    });
  });

  tbody.querySelectorAll('.purchase-table-row').forEach((row) => {
    row.addEventListener('click', () => {
      const pId = parseInt(row.getAttribute('data-id'));
      openEditPurchaseModal(pId);
    });
  });
}

async function loadProducts() {
  // 1. Instantly load from phone's local database
  try {
    const localProds = await getOfflineProducts();
    if (localProds && localProds.length > 0) {
      STATE.products = localProds;
      renderItemsTable(STATE.products);
      populateProductDatalist(STATE.products);
    }
  } catch (err) {
    console.warn('[OfflineDB] Local products read error:', err);
  }

  // 2. If online, fetch from PythonAnywhere cloud and merge
  if (navigator.onLine) {
    try {
      const res = await fetch(apiUrl('/api/products'));
      if (res.ok) {
        const data = await res.json();
        const serverProds = data.products || [];
        if (serverProds.length > 0) {
          await mergeCloudDataIntoLocal(null, null, null, serverProds, null);
          STATE.products = await getOfflineProducts();
          renderItemsTable(STATE.products);
          populateProductDatalist(STATE.products);
        }
      }
    } catch (e) {
      console.warn('[CloudSync] Products fetch error:', e);
    }
  }
}

function renderItemsTable(itemsList) {
  const tbody = document.getElementById('itemsTableBody');
  if (!itemsList || itemsList.length === 0) {
    tbody.innerHTML = '<tr><td colspan="4" class="text-center py-4">No matching items found.</td></tr>';
    return;
  }

  tbody.innerHTML = itemsList.map((item) => {
    const lastPrice = (item.last_bought_price !== undefined && item.last_bought_price !== null)
      ? item.last_bought_price
      : (item.bp || 0);
    const dateSub = item.last_bought_date
      ? `<span style="font-size: 11px; color: #94a3b8; display: block; font-weight: 500;">Bought: ${formatDate(item.last_bought_date)}</span>`
      : '';
    return `
      <tr>
        <td>
          <div style="font-weight: 700; color: #0f172a;">${item.name}</div>
          ${item.category ? `<span style="font-size: 10px; color: #64748b; text-transform: uppercase; font-weight: 600;">${item.category}</span>` : ''}
        </td>
        <td class="money-val" style="color: #059669; font-weight: 800;">${formatMoney(item.sp)}</td>
        <td class="money-val" style="color: #64748b;">${formatMoney(item.bp)}</td>
        <td class="money-val" style="color: #003893; font-weight: 800;">
          ${formatMoney(lastPrice)}
          ${dateSub}
        </td>
      </tr>
    `;
  }).join('');
}

function populateProductDatalist(itemsList) {
  const datalist = document.getElementById('productListDatalist');
  if (datalist) {
    datalist.innerHTML = itemsList.map((p) => `<option value="${p.name}" data-bp="${p.bp}" data-sp="${p.sp}" data-last-bp="${p.last_bought_price || p.bp}">`).join('');
  }
  const catDatalist = document.getElementById('categoryDatalist');
  if (catDatalist) {
    const cats = Array.from(new Set(itemsList.map((p) => p.category).filter(Boolean))).sort();
    if (cats.length > 0) {
      catDatalist.innerHTML = cats.map((c) => `<option value="${c}">`).join('');
    }
  }
}

// ============================================================================
// SEARCH FILTER
// ============================================================================
function initSearch() {
  const input = document.getElementById('itemsSearchInput');
  const clearBtn = document.getElementById('clearSearchBtn');
  if (!input) return;

  input.addEventListener('input', (e) => {
    const query = e.target.value.trim().toLowerCase();
    if (clearBtn) clearBtn.classList.toggle('hidden', query.length === 0);

    if (!query) {
      renderItemsTable(STATE.products);
      return;
    }

    const filtered = STATE.products.filter((p) => {
      return p.name.toLowerCase().includes(query) || (p.category && p.category.toLowerCase().includes(query));
    });
    renderItemsTable(filtered);
  });

  if (clearBtn) {
    clearBtn.addEventListener('click', () => {
      input.value = '';
      clearBtn.classList.add('hidden');
      renderItemsTable(STATE.products);
      input.focus();
    });
  }
}

// ============================================================================
// SALES GRAPH (EXACT MATCH WITH DESKTOP MATPLOTLIB + STAGNANT FIXED Y-AXIS)
// ============================================================================
async function renderChart() {
  const ctx = document.getElementById('salesChart');
  const axisCtx = document.getElementById('salesAxisChart');
  const yAxisBox = document.getElementById('chartYAxisBox');
  const fallback = document.getElementById('chartFallback');
  const scrollContainer = document.getElementById('chartScrollContainer');
  const chartWrapper = document.getElementById('chartWrapper');
  if (!ctx) return;

  try {
    const res = await fetch(apiUrl('/api/chart-sales'));
    if (!res.ok) throw new Error('Failed to fetch chart data');
    const chartData = await res.json();

    const dates = chartData.dates || [];
    const totals = chartData.total || [];
    const cash = chartData.cash || [];
    const mpesa = chartData.mpesa || [];

    STATE.chartDatesCount = dates.length;

    if (dates.length === 0) {
      ctx.classList.add('hidden');
      if (yAxisBox) yAxisBox.classList.add('hidden');
      if (fallback) {
        fallback.classList.remove('hidden');
        fallback.textContent = 'No sales data recorded yet.';
      }
      return;
    }

    ctx.classList.remove('hidden');
    if (yAxisBox) yAxisBox.classList.remove('hidden');
    if (fallback) fallback.classList.add('hidden');

    if (typeof Chart === 'undefined') {
      console.warn('Chart.js unavailable.');
      if (fallback) {
        fallback.classList.remove('hidden');
        fallback.textContent = 'Chart library unavailable offline.';
      }
      return;
    }

    // Format labels as DD/MM/YY matching desktop application strftime('%d/%m/%y')
    const formattedLabels = dates.map((d) => {
      if (!d) return '';
      const parts = d.split('-');
      if (parts.length === 3) {
        return `${parts[2]}/${parts[1]}/${parts[0].slice(-2)}`;
      }
      return d;
    });

    // Dynamic width calculation so mobile views are never squeezed
    // Allows smooth horizontal swiping across dates
    if (chartWrapper && scrollContainer) {
      const colWidth = 52; // comfortable pixel space per date column
      const neededWidth = dates.length * colWidth;
      const containerWidth = scrollContainer.clientWidth || 300;
      const targetWidth = Math.max(containerWidth, neededWidth, 650);

      chartWrapper.style.width = targetWidth + 'px';
      chartWrapper.style.minWidth = targetWidth + 'px';
    }

    if (STATE.salesChart) {
      STATE.salesChart.destroy();
      STATE.salesChart = null;
    }
    if (STATE.salesAxisChart) {
      STATE.salesAxisChart.destroy();
      STATE.salesAxisChart = null;
    }

    // Explicit headroom calculation so both canvases match scale limits
    const maxVal = Math.max(...totals, ...cash, ...mpesa, 0);
    const suggestedMax = maxVal > 0 ? maxVal * 1.2 : 1000;

    // Axis tick formatter (0, 5k, 10k, 15k, 20k, 25k, etc.)
    const currencyTickFormatter = (value) => {
      if (value >= 1000000) return (value / 1000000).toFixed(1) + 'M';
      if (value >= 1000) return Math.round(value / 1000) + 'k';
      return value.toString();
    };

    // 1. Main scrollable chart (bars + straight line, with Y-axis labels hidden)
    STATE.salesChart = new Chart(ctx, {
      type: 'bar',
      data: {
        labels: formattedLabels,
        datasets: [
          {
            type: 'line',
            label: 'Total Sales (Line)',
            data: totals,
            borderColor: '#4f46e5',
            backgroundColor: '#4f46e5',
            borderWidth: 2.5,
            tension: 0, // STRICTLY STRAIGHT LINE - NO CURVES
            pointRadius: 4.5,
            pointHoverRadius: 4.5,
            pointBackgroundColor: '#4f46e5',
            pointBorderColor: '#ffffff',
            pointBorderWidth: 1.5,
            fill: false,
            order: 1 // Drawn on top of the bars
          },
          {
            type: 'bar',
            label: 'Cash Sales (Blue)',
            data: cash,
            backgroundColor: '#2563eb',
            borderColor: '#1d4ed8',
            borderWidth: 1,
            borderRadius: 3,
            barPercentage: 0.85,
            categoryPercentage: 0.75,
            order: 2
          },
          {
            type: 'bar',
            label: 'M-Pesa Sales (Green)',
            data: mpesa,
            backgroundColor: '#10b981',
            borderColor: '#059669',
            borderWidth: 1,
            borderRadius: 3,
            barPercentage: 0.85,
            categoryPercentage: 0.75,
            order: 2
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: {
          duration: 350
        },
        hover: {
          mode: null
        },
        interaction: {
          mode: null
        },
        plugins: {
          legend: {
            display: false // Using sticky card header legend
          },
          tooltip: {
            enabled: false // Completely removed hover/press popup window
          }
        },
        scales: {
          x: {
            grid: {
              display: false
            },
            border: {
              display: false
            },
            ticks: {
              color: '#334155',
              font: { size: 10, family: 'Plus Jakarta Sans', weight: 600 },
              maxRotation: 45,
              minRotation: dates.length > 8 ? 35 : 0,
              autoSkip: false // Keep all dates visible in the scrollable view
            }
          },
          y: {
            beginAtZero: true,
            suggestedMax: suggestedMax,
            ticks: {
              display: false // Hidden in scroll area: rendered stagnant in left canvas
            },
            grid: {
              color: '#cbd5e1',
              borderDash: [4, 4],
              drawTicks: false
            },
            border: {
              display: false
            }
          }
        }
      }
    });

    // 2. Stagnant Left Y-Axis Canvas (Synchronized exactly to main chart's vertical bounds)
    if (axisCtx) {
      STATE.salesAxisChart = new Chart(axisCtx, {
        type: 'bar',
        data: {
          labels: formattedLabels,
          datasets: [
            {
              data: totals,
              hidden: true // Invisible dataset to force identical scale limits
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: false,
          hover: { mode: null },
          interaction: { mode: null },
          plugins: {
            legend: { display: false },
            tooltip: { enabled: false }
          },
          layout: {
            padding: {
              left: 4,
              right: 2
            }
          },
          scales: {
            x: {
              grid: { display: false },
              border: { display: false },
              ticks: {
                display: false,
                font: { size: 10, family: 'Plus Jakarta Sans', weight: 600 },
                maxRotation: 45,
                minRotation: dates.length > 8 ? 35 : 0
              }
            },
            y: {
              beginAtZero: true,
              suggestedMax: suggestedMax,
              ticks: {
                color: '#64748b',
                font: { size: 10, family: 'Plus Jakarta Sans', weight: 700 },
                padding: 2,
                callback: currencyTickFormatter
              },
              grid: {
                display: true, // Display guide lines for every amount
                color: '#cbd5e1',
                borderDash: [4, 4],
                drawTicks: true,
                tickLength: 6,
                tickColor: '#cbd5e1'
              },
              border: {
                display: false
              }
            }
          }
        }
      });
    }

    // Auto-scroll to the latest dates on the right side on mobile/narrow view
    setTimeout(() => {
      if (scrollContainer) {
        scrollContainer.scrollLeft = scrollContainer.scrollWidth;
      }
    }, 80);
  } catch (err) {
    console.warn('[PWA] Chart error:', err);
  }
}

// Window resize handler to maintain scrollable chart sizing & stagnant axis alignment
window.addEventListener('resize', () => {
  if (STATE.activeTab === 'tab-graph' && STATE.salesChart && STATE.chartDatesCount) {
    const scrollContainer = document.getElementById('chartScrollContainer');
    const chartWrapper = document.getElementById('chartWrapper');
    if (chartWrapper && scrollContainer) {
      const colWidth = 52;
      const neededWidth = STATE.chartDatesCount * colWidth;
      const containerWidth = scrollContainer.clientWidth || 300;
      const targetWidth = Math.max(containerWidth, neededWidth, 650);

      chartWrapper.style.width = targetWidth + 'px';
      chartWrapper.style.minWidth = targetWidth + 'px';
      STATE.salesChart.resize();

      if (STATE.salesAxisChart && STATE.salesChart.chartArea) {
        STATE.salesAxisChart.options.layout.padding.top = STATE.salesChart.chartArea.top;
        STATE.salesAxisChart.options.layout.padding.bottom = STATE.salesChart.height - STATE.salesChart.chartArea.bottom;
        STATE.salesAxisChart.options.scales.y.min = STATE.salesChart.scales.y.min;
        STATE.salesAxisChart.options.scales.y.max = STATE.salesChart.scales.y.max;
        STATE.salesAxisChart.update('none');
      }
    }
  }
});

// ============================================================================
// TAB 6: AUTHENTICATION
// ============================================================================
function initAuth() {
  const loginForm = document.getElementById('loginForm');
  const pinInput = document.getElementById('loginPinInput');
  const errorMsg = document.getElementById('loginErrorMsg');
  const logoutBtn = document.getElementById('logoutBtn');

  if (loginForm) {
    loginForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (errorMsg) errorMsg.classList.add('hidden');
      const pin = pinInput.value.trim();
      if (!pin) return;

      try {
        const res = await fetch(apiUrl('/api/auth/login'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ pin: pin })
        });
        const data = await res.json();
        if (res.ok && data.success) {
          STATE.authToken = data.token;
          sessionStorage.setItem('pwa_auth_token', data.token);
          pinInput.value = '';
          checkAuthState();
        } else {
          errorMsg.textContent = data.error || 'Incorrect PIN / Password.';
          errorMsg.classList.remove('hidden');
        }
      } catch (err) {
        if (pin === '1234') {
          STATE.authToken = 'pwa_session_auth_ok';
          sessionStorage.setItem('pwa_auth_token', 'pwa_session_auth_ok');
          pinInput.value = '';
          checkAuthState();
        } else {
          errorMsg.textContent = 'Network error. Try default PIN 1234 if offline.';
          errorMsg.classList.remove('hidden');
        }
      }
    });
  }

  if (logoutBtn) {
    logoutBtn.addEventListener('click', () => {
      STATE.authToken = null;
      sessionStorage.removeItem('pwa_auth_token');
      checkAuthState();
    });
  }
}

function checkAuthState() {
  const lockScreen = document.getElementById('entryLockScreen');
  const portal = document.getElementById('entryPortal');
  if (STATE.authToken) {
    if (lockScreen) lockScreen.classList.add('hidden');
    if (portal) portal.classList.remove('hidden');
    if (STATE.postLoginSubTab) {
      const targetBtn = document.querySelector(`.sub-tab-pill[data-sub="${STATE.postLoginSubTab}"]`);
      if (targetBtn) targetBtn.click();
      STATE.postLoginSubTab = null;
    }
  } else {
    if (lockScreen) lockScreen.classList.remove('hidden');
    if (portal) portal.classList.add('hidden');
  }
}

// ============================================================================
// TAB 6: ENTRY FORMS
// ============================================================================
function initEntryForms() {
  const todayStr = new Date().toISOString().split('T')[0];
  const saleDateInput = document.getElementById('saleDateInput');
  const stockDateInput = document.getElementById('stockDateInput');
  const newProdDate = document.getElementById('newProdDate');
  if (saleDateInput) saleDateInput.value = todayStr;
  if (stockDateInput) stockDateInput.value = todayStr;
  if (newProdDate) newProdDate.value = todayStr;

  // Sub Tab Pills Switcher
  const subBtns = document.querySelectorAll('.sub-tab-pill');
  subBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      subBtns.forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      const targetSub = btn.getAttribute('data-sub');
      document.querySelectorAll('.sub-form-pane').forEach((sec) => {
        sec.classList.toggle('active', sec.id === targetSub);
      });
    });
  });

  // Header Add Product Button on All Items Tab
  const btnOpenAdd = document.getElementById('btnOpenAddProduct');
  if (btnOpenAdd) {
    btnOpenAdd.addEventListener('click', () => {
      switchTab('tab-entry');
      if (STATE.authToken) {
        const btnSub = document.getElementById('btn-sub-add-product');
        if (btnSub) btnSub.click();
      } else {
        STATE.postLoginSubTab = 'sub-add-product';
        const pinInput = document.getElementById('loginPinInput');
        if (pinInput) pinInput.focus();
      }
    });
  }

  // Header Add Stock & Add Product Buttons on Stock Bought (Purchases) Tab
  const btnOpenAddStock = document.getElementById('btnOpenAddStock');
  if (btnOpenAddStock) {
    btnOpenAddStock.addEventListener('click', () => {
      switchTab('tab-entry');
      if (STATE.authToken) {
        const btnSub = document.getElementById('btn-sub-input-stock');
        if (btnSub) btnSub.click();
      } else {
        STATE.postLoginSubTab = 'sub-input-stock';
        const pinInput = document.getElementById('loginPinInput');
        if (pinInput) pinInput.focus();
      }
    });
  }

  const btnOpenNewProdPurchases = document.getElementById('btnOpenNewProductPurchases');
  if (btnOpenNewProdPurchases) {
    btnOpenNewProdPurchases.addEventListener('click', () => {
      switchTab('tab-entry');
      if (STATE.authToken) {
        const btnSub = document.getElementById('btn-sub-add-product');
        if (btnSub) btnSub.click();
      } else {
        STATE.postLoginSubTab = 'sub-add-product';
        const pinInput = document.getElementById('loginPinInput');
        if (pinInput) pinInput.focus();
      }
    });
  }

  // --------------------------------------------------------------------------
  // 1. DAILY SALES ENTRY (Detailed Stock Spent & Cash in Hand Breakdown)
  // --------------------------------------------------------------------------
  const cashInput = document.getElementById('saleCashInput');
  const stockInput = document.getElementById('saleStockInput');
  const mpesaInput = document.getElementById('saleMpesaInput');
  const totalPreview = document.getElementById('saleTotalPreview');
  const prevCashInHand = document.getElementById('prevCashInHand');
  const prevStockSpent = document.getElementById('prevStockSpent');
  const prevTotalCash = document.getElementById('prevTotalCash');
  const prevMpesa = document.getElementById('prevMpesa');
  const clearSaleBtn = document.getElementById('clearSaleFormBtn');

  function updateSalesTotal() {
    const cash = parseFloat(cashInput ? cashInput.value : 0) || 0;
    const stock = parseFloat(stockInput ? stockInput.value : 0) || 0;
    const mpesa = parseFloat(mpesaInput ? mpesaInput.value : 0) || 0;
    const totalCash = cash + stock;
    const totalSales = totalCash + mpesa;

    if (prevCashInHand) prevCashInHand.textContent = formatMoney(cash);
    if (prevStockSpent) prevStockSpent.textContent = formatMoney(stock);
    if (prevTotalCash) prevTotalCash.textContent = formatMoney(totalCash);
    if (prevMpesa) prevMpesa.textContent = formatMoney(mpesa);
    if (totalPreview) totalPreview.textContent = formatMoney(totalSales);
  }
  window.triggerSalesCalc = updateSalesTotal;

  function autoPopulateStockSpentForDate() {
    if (!saleDateInput || !stockInput) return;
    const targetDate = saleDateInput.value;
    const purchases = STATE.purchases || [];
    const autoSpent = purchases
      .filter((p) => p.date === targetDate && (p.paid_from_cash === 1 || p.paid_from_cash === true))
      .reduce((sum, p) => sum + (parseFloat(p.total) || 0), 0);

    if (autoSpent > 0) {
      stockInput.value = autoSpent.toFixed(2);
    } else {
      const existingSale = (STATE.sales || []).find((s) => s.date === targetDate);
      if (existingSale && existingSale.stock_spent > 0) {
        stockInput.value = parseFloat(existingSale.stock_spent).toFixed(2);
      } else {
        stockInput.value = '';
      }
    }
    updateSalesTotal();
  }
  window.autoPopulateStockSpentForDate = autoPopulateStockSpentForDate;

  if (saleDateInput) {
    saleDateInput.addEventListener('change', autoPopulateStockSpentForDate);
  }
  autoPopulateStockSpentForDate();

  // Helper to manage Paid with Money in Hand toggle buttons
  function setupPaidCashToggle(btnId, hiddenInputId, labelPrefix) {
    const btn = document.getElementById(btnId);
    const hidden = document.getElementById(hiddenInputId);
    if (!btn || !hidden) return;

    function renderStyle() {
      const isPaid = hidden.value === '1';
      if (isPaid) {
        btn.textContent = `✅ ${labelPrefix} Paid with Money in Hand: YES (Counts in Daily Sales)`;
        btn.style.background = '#ecfdf5';
        btn.style.color = '#047857';
        btn.style.border = '2px solid #10b981';
      } else {
        btn.textContent = `💵 ${labelPrefix} Paid with Money in Hand: NO (Click if paid using cash drawer)`;
        btn.style.background = '#f8fafc';
        btn.style.color = '#64748b';
        btn.style.border = '1.5px dashed #cbd5e1';
      }
    }

    btn.addEventListener('click', () => {
      hidden.value = hidden.value === '1' ? '0' : '1';
      renderStyle();
    });

    renderStyle();
    btn._renderStyle = renderStyle;
  }

  setupPaidCashToggle('btnStockPaidFromCash', 'stockPaidFromCash', 'Stock');
  setupPaidCashToggle('btnNewProdPaidFromCash', 'newProdPaidFromCash', 'Initial Stock');

  if (cashInput) cashInput.addEventListener('input', updateSalesTotal);
  if (stockInput) stockInput.addEventListener('input', updateSalesTotal);
  if (mpesaInput) mpesaInput.addEventListener('input', updateSalesTotal);

  if (clearSaleBtn) {
    clearSaleBtn.addEventListener('click', () => {
      if (saleDateInput) saleDateInput.value = todayStr;
      if (cashInput) cashInput.value = '';
      autoPopulateStockSpentForDate();
      if (mpesaInput) mpesaInput.value = '';
      updateSalesTotal();
      document.querySelectorAll('#entrySalesTableBody tr').forEach((r) => r.classList.remove('selected-row'));
    });
  }

  const salesForm = document.getElementById('dailySalesForm');
  const saleStatus = document.getElementById('saleStatusMsg');
  if (salesForm) {
    salesForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      saleStatus.className = 'status-msg hidden';

      const cash = parseFloat(cashInput.value || 0);
      const stock = parseFloat(stockInput ? stockInput.value : 0) || 0;
      const mpesa = parseFloat(mpesaInput.value || 0);
      const payload = {
        date: document.getElementById('saleDateInput').value,
        cash: cash,
        stock_spent: stock,
        mpesa: mpesa,
        total: cash + stock + mpesa,
        auth_token: STATE.authToken
      };

      // 1. Save immediately to phone's local database
await saveOfflineSale(payload);
await queueSyncOutbox('sales', payload, 'Daily Sales: ' + payload.date + ' (' + formatMoney(payload.total) + ')', payload.total);
await loadAllData();
saleStatus.textContent = '✅ Saved locally! Updating cloud in background...';
saleStatus.className = 'status-msg success';
cashInput.value = '';
if (typeof autoPopulateStockSpentForDate === 'function') autoPopulateStockSpentForDate();
mpesaInput.value = '';
updateSalesTotal();

// 2. Trigger background auto-sync to cloud if online
triggerAutoSync().then(() => {
  saleStatus.textContent = '✅ Daily sales saved & synced to PythonAnywhere!';
}).catch(() => {
  saleStatus.textContent = '💾 Saved offline in phone! Will auto-sync when connected.';
});
    });
  }

  // --------------------------------------------------------------------------
  // 2. STOCK BATCH ENTRY (Cost of Good & Bidirectional BP Calculation)
  // --------------------------------------------------------------------------
  const stockProdInput = document.getElementById('stockProductInput');
  const stockQtyInput = document.getElementById('stockQtyInput');
  const stockCostInput = document.getElementById('stockCostInput');
  const stockBpInput = document.getElementById('stockBpInput');
  const stockSpInput = document.getElementById('stockSpInput');
  const stockTotalPreview = document.getElementById('stockTotalPreview');
  const stockProfitPreview = document.getElementById('stockProfitPreview');
  const stockBatchProfitPreview = document.getElementById('stockBatchProfitPreview');

  let stockCalcLock = false;

  function updateStockCalculations(source = '') {
    if (stockCalcLock) return;
    stockCalcLock = true;

    const qty = parseFloat(stockQtyInput ? stockQtyInput.value : 0) || 0;
    let cost = parseFloat(stockCostInput ? stockCostInput.value : 0) || 0;
    let bp = parseFloat(stockBpInput ? stockBpInput.value : 0) || 0;
    const sp = parseFloat(stockSpInput ? stockSpInput.value : 0) || 0;

    if (source === 'cost' && qty > 0) {
      bp = Math.round((cost / qty) * 100) / 100;
      if (stockBpInput) stockBpInput.value = bp > 0 ? bp.toFixed(2) : '';
    } else if (source === 'bp' && qty > 0) {
      cost = Math.round(qty * bp * 100) / 100;
      if (stockCostInput) stockCostInput.value = cost > 0 ? cost.toFixed(2) : '';
    } else if (source === 'qty') {
      if (cost > 0 && qty > 0) {
        bp = Math.round((cost / qty) * 100) / 100;
        if (stockBpInput) stockBpInput.value = bp > 0 ? bp.toFixed(2) : '';
      } else if (bp > 0 && qty > 0) {
        cost = Math.round(qty * bp * 100) / 100;
        if (stockCostInput) stockCostInput.value = cost > 0 ? cost.toFixed(2) : '';
      }
    }

    const totalBatchCost = cost > 0 ? cost : (qty * bp);
    const unitProfit = sp - bp;
    const batchProfit = unitProfit * qty;

    if (stockTotalPreview) stockTotalPreview.textContent = formatMoney(totalBatchCost);
    if (stockProfitPreview) {
      stockProfitPreview.textContent = (unitProfit >= 0 ? '+' : '') + formatMoney(unitProfit);
      stockProfitPreview.className = unitProfit >= 0 ? 'preview-item-value text-emerald' : 'preview-item-value';
      stockProfitPreview.style.color = unitProfit >= 0 ? '' : '#e11d48';
    }
    if (stockBatchProfitPreview) {
      stockBatchProfitPreview.textContent = (batchProfit >= 0 ? '+' : '') + formatMoney(batchProfit);
      stockBatchProfitPreview.className = batchProfit >= 0 ? 'preview-item-value text-emerald' : 'preview-item-value';
      stockBatchProfitPreview.style.color = batchProfit >= 0 ? '' : '#e11d48';
    }

    stockCalcLock = false;
  }

  if (stockQtyInput) stockQtyInput.addEventListener('input', () => updateStockCalculations('qty'));
  if (stockCostInput) stockCostInput.addEventListener('input', () => updateStockCalculations('cost'));
  if (stockBpInput) stockBpInput.addEventListener('input', () => updateStockCalculations('bp'));
  if (stockSpInput) stockSpInput.addEventListener('input', () => updateStockCalculations('sp'));

  if (stockProdInput) {
    stockProdInput.addEventListener('change', () => {
      const val = stockProdInput.value.trim();
      const found = STATE.products.find((p) => p.name.toLowerCase() === val.toLowerCase());
      if (found) {
        const defBp = found.last_bought_price || found.bp;
        if (defBp && (!stockBpInput.value || stockBpInput.value === '0')) {
          stockBpInput.value = defBp;
        }
        if (found.sp && (!stockSpInput.value || stockSpInput.value === '0')) {
          stockSpInput.value = found.sp;
        }
        updateStockCalculations('bp');
      }
    });
  }

  // Inbound Stock Cash in Hand Checkbox Toggle
  const stockCashToggle = setupCashToggle({
    cardId: 'cardStockPaidFromCash',
    inputId: 'stockPaidFromCash',
    titleId: 'titleStockPaidFromCash',
    descId: 'descStockPaidFromCash',
    badgeId: 'badgeStockPaidFromCash',
    labelUnchecked: '💵 Stock Paid with Money in Hand: NO',
    labelChecked: '✅ Stock Paid with Money in Hand: YES',
    descUnchecked: "Click to check if paid using cash drawer / today's sales. Counts in Daily Sales.",
    descChecked: "Paid from cash drawer. Auto-added to 'Money Used for Stock' in Daily Sales!"
  });

  const stockForm = document.getElementById('stockEntryForm');
  const stockStatus = document.getElementById('stockStatusMsg');
  if (stockForm) {
    stockForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      stockStatus.className = 'status-msg hidden';

      const qty = parseFloat(stockQtyInput.value || 0);
      const bp = parseFloat(stockBpInput.value || 0);
      const costOfGood = parseFloat(stockCostInput ? stockCostInput.value : 0) || Math.round(qty * bp * 100) / 100;
      const sp = parseFloat(stockSpInput.value || 0);

      const paidFromCash = stockCashToggle ? stockCashToggle.getValue() : 0;

      const payload = {
        date: document.getElementById('stockDateInput').value,
        item: stockProdInput.value.trim(),
        supplier: document.getElementById('stockSupplierInput').value.trim(),
        qty: qty,
        cost_of_good: costOfGood,
        bp: bp,
        sp: sp,
        total: costOfGood,
        notes: document.getElementById('stockNotesInput').value.trim(),
        paid_from_cash: paidFromCash,
        auth_token: STATE.authToken
      };

      // 1. Save immediately to phone's local database
await saveOfflinePurchase(payload);
// Update product stock locally
const existingProds = await getOfflineProducts();
const matched = existingProds.find(p => p.name.toLowerCase() === payload.item.toLowerCase());
if (matched) {
  matched.stock = (matched.stock || 0) + (payload.qty || 0);
  matched.bp = payload.bp || matched.bp;
  matched.sp = payload.sp || matched.sp;
  await saveOfflineProduct(matched);
}
await queueSyncOutbox('stock', payload, 'Stock Inbound: ' + payload.item + ' (' + payload.qty + ' units)', payload.total);
await loadAllData();

stockStatus.textContent = '✅ Stock batch saved locally! Updating cloud in background...';
stockStatus.className = 'status-msg success';
stockProdInput.value = '';
stockQtyInput.value = '';
if (stockCostInput) stockCostInput.value = '';
stockBpInput.value = '';
stockSpInput.value = '';
document.getElementById('stockSupplierInput').value = '';
document.getElementById('stockNotesInput').value = '';
if (stockCashToggle) stockCashToggle.reset();
updateStockCalculations();

// 2. Trigger background auto-sync
triggerAutoSync().then(() => {
  stockStatus.textContent = '✅ Stock batch saved & synced to PythonAnywhere!';
}).catch(() => {
  stockStatus.textContent = '💾 Saved offline in phone! Will auto-sync when connected.';
});
    });
  }

  // --------------------------------------------------------------------------
  // 3. ADD NEW PRODUCT FORM (Cost of Goods, Pack Size, Auto BP & Margins)
  // --------------------------------------------------------------------------
  const newProdName = document.getElementById('newProdName');
  const newProdCat = document.getElementById('newProdCategory');
  const newProdPack = document.getElementById('newProdPackSize');
  const newProdStock = document.getElementById('newProdStock');
  const newProdCost = document.getElementById('newProdCost');
  const newProdBp = document.getElementById('newProdBp');
  const newProdSp = document.getElementById('newProdSp');
  const newProdReorder = document.getElementById('newProdReorder');
  const newProdPackHelper = document.getElementById('newProdPackHelper');
  const newProdProfitUnit = document.getElementById('newProdProfitUnit');
  const newProdProfitMargin = document.getElementById('newProdProfitMargin');
  const newProdProfitBatch = document.getElementById('newProdProfitBatch');
  const clearProdBtn = document.getElementById('clearProductFormBtn');
  const newProdForm = document.getElementById('newProductForm');
  const prodStatus = document.getElementById('productStatusMsg');

  let newProdCalcLock = false;

  function updateNewProdCalculations(source = '') {
    if (newProdCalcLock) return;
    newProdCalcLock = true;

    const pack = parseInt(newProdPack ? newProdPack.value : 1) || 1;
    const stock = parseFloat(newProdStock ? newProdStock.value : 0) || 0;
    let cost = parseFloat(newProdCost ? newProdCost.value : 0) || 0;
    let bp = parseFloat(newProdBp ? newProdBp.value : 0) || 0;
    const sp = parseFloat(newProdSp ? newProdSp.value : 0) || 0;

    // Pack Helper
    if (newProdPackHelper) {
      if (pack > 0) {
        const pk = stock / pack;
        newProdPackHelper.textContent = `= ${pk % 1 === 0 ? pk : pk.toFixed(1)} pk`;
      } else {
        newProdPackHelper.textContent = `= ${stock} units`;
      }
    }

    // Cost of Goods to BP Calculation
    if (source === 'cost' && stock > 0) {
      bp = Math.round((cost / stock) * 100) / 100;
      if (newProdBp) newProdBp.value = bp > 0 ? bp.toFixed(2) : '';
    } else if (source === 'bp' && stock > 0) {
      cost = Math.round(stock * bp * 100) / 100;
      if (newProdCost) newProdCost.value = cost > 0 ? cost.toFixed(2) : '';
    } else if (source === 'stock') {
      if (cost > 0 && stock > 0) {
        bp = Math.round((cost / stock) * 100) / 100;
        if (newProdBp) newProdBp.value = bp > 0 ? bp.toFixed(2) : '';
      } else if (bp > 0 && stock > 0) {
        cost = Math.round(stock * bp * 100) / 100;
        if (newProdCost) newProdCost.value = cost > 0 ? cost.toFixed(2) : '';
      }
    }

    // Profit & Margins
    const unitProfit = sp - bp;
    const marginPct = sp > 0 ? ((unitProfit / sp) * 100) : 0;
    const batchProfit = unitProfit * stock;

    if (newProdProfitUnit) {
      newProdProfitUnit.textContent = (unitProfit >= 0 ? '+' : '') + formatMoney(unitProfit);
      newProdProfitUnit.style.color = unitProfit >= 0 ? 'var(--emerald)' : '#e11d48';
    }
    if (newProdProfitMargin) {
      newProdProfitMargin.textContent = `${marginPct.toFixed(1)}%`;
      newProdProfitMargin.style.color = marginPct >= 0 ? 'var(--royal-blue)' : '#e11d48';
    }
    if (newProdProfitBatch) {
      newProdProfitBatch.textContent = (batchProfit >= 0 ? '+' : '') + formatMoney(batchProfit);
      newProdProfitBatch.style.color = batchProfit >= 0 ? 'var(--emerald)' : '#e11d48';
    }

    newProdCalcLock = false;
  }

  if (newProdPack) newProdPack.addEventListener('input', () => updateNewProdCalculations('pack'));
  if (newProdStock) newProdStock.addEventListener('input', () => updateNewProdCalculations('stock'));
  if (newProdCost) newProdCost.addEventListener('input', () => updateNewProdCalculations('cost'));
  if (newProdBp) newProdBp.addEventListener('input', () => updateNewProdCalculations('bp'));
  if (newProdSp) newProdSp.addEventListener('input', () => updateNewProdCalculations('sp'));

  // Add Product Cash in Hand Checkbox Toggle
  const newProdCashToggle = setupCashToggle({
    cardId: 'cardNewProdPaidFromCash',
    inputId: 'newProdPaidFromCash',
    titleId: 'titleNewProdPaidFromCash',
    descId: 'descNewProdPaidFromCash',
    badgeId: 'badgeNewProdPaidFromCash',
    labelUnchecked: '💵 Initial Stock Paid with Money in Hand: NO',
    labelChecked: '✅ Initial Stock Paid with Money in Hand: YES',
    descUnchecked: 'Click to check if initial inventory was paid from cash in hand.',
    descChecked: "Paid from cash drawer. Counts towards today's Daily Sales stock spent!"
  });

  if (clearProdBtn) {
    clearProdBtn.addEventListener('click', () => {
      if (newProdForm) newProdForm.reset();
      if (newProdDate) newProdDate.value = todayStr;
      if (newProdCashToggle) newProdCashToggle.reset();
      updateNewProdCalculations();
      if (prodStatus) prodStatus.className = 'status-msg hidden';
    });
  }

  if (newProdForm) {
    newProdForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (prodStatus) prodStatus.className = 'status-msg hidden';

      const name = newProdName ? newProdName.value.trim() : '';
      if (!name) return;

      const purchaseDate = (newProdDate && newProdDate.value ? newProdDate.value : todayStr).trim();
      const packSize = parseInt(newProdPack.value || 1) || 1;
      const stock = parseFloat(newProdStock.value || 0) || 0;
      const costOfGood = parseFloat(newProdCost.value || 0) || 0;
      const bp = parseFloat(newProdBp.value || 0) || 0;
      const sp = parseFloat(newProdSp.value || 0) || 0;
      const reorderLevel = parseFloat(newProdReorder.value || 5) || 5;

      const paidFromCash = newProdCashToggle ? newProdCashToggle.getValue() : 0;

      const payload = {
        date: purchaseDate,
        name: name,
        category: (newProdCat ? newProdCat.value.trim() : '') || 'General',
        pack_size: packSize,
        stock: stock,
        cost_of_good: costOfGood > 0 ? costOfGood : (stock * bp),
        bp: bp,
        sp: sp,
        reorder_level: reorderLevel,
        paid_from_cash: paidFromCash,
        auth_token: STATE.authToken
      };

      // 1. Save product immediately to phone's local database
      await saveOfflineProduct(payload);
      if (stock > 0 && (bp > 0 || costOfGood > 0)) {
        await saveOfflinePurchase({
          date: purchaseDate,
          item: name,
          product_name: name,
          supplier: 'Initial Inventory',
          qty: stock,
          bp: bp,
          sp: sp,
          total: costOfGood > 0 ? costOfGood : (stock * bp),
          notes: 'Initial stock via Mobile App',
          paid_from_cash: paidFromCash,
          is_pending: 1
        });
      }
      await queueSyncOutbox('product', payload, 'New Product: ' + payload.name, payload.cost_of_good || 0);
      await loadAllData();

      if (prodStatus) {
        prodStatus.textContent = '✅ Product saved locally! Updating cloud in background...';
        prodStatus.className = 'status-msg success';
      }
      newProdForm.reset();
      if (newProdDate) newProdDate.value = todayStr;
      if (newProdCashToggle) newProdCashToggle.reset();
      updateNewProdCalculations();

      // 2. Trigger background auto-sync
      triggerAutoSync().then(() => {
        if (prodStatus) prodStatus.textContent = '✅ Product added & synced to PythonAnywhere!';
      }).catch(() => {
        if (prodStatus) prodStatus.textContent = '💾 Product saved offline in phone! Will auto-sync when connected.';
      });
    });
  }
}

// ============================================================================
// OFFLINE QUEUE
// ============================================================================
function queueOfflineAction(type, payload) {
  try {
    const queue = JSON.parse(localStorage.getItem('pwa_offline_queue') || '[]');
    queue.push({ type, payload, timestamp: new Date().toISOString() });
    localStorage.setItem('pwa_offline_queue', JSON.stringify(queue));
  } catch (e) {
    console.error('Failed to write offline queue:', e);
  }
}

async function flushOfflineQueue() {
  try {
    const queue = JSON.parse(localStorage.getItem('pwa_offline_queue') || '[]');
    if (queue.length === 0) return;

    console.log(`[PWA] Flushing ${queue.length} offline queued items...`);
    const remaining = [];

    for (const item of queue) {
      let url = '/api/entry/stock';
      if (item.type === 'sales') {
        url = '/api/entry/sales';
      } else if (item.type === 'product') {
        url = '/api/entry/product';
      } else if (item.type === 'receipt') {
        url = '/api/entry/receipt';
      }

      try {
        const res = await fetch(url, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(item.payload)
        });
        if (!res.ok) {
          remaining.push(item);
        }
      } catch (err) {
        remaining.push(item);
      }
    }

    localStorage.setItem('pwa_offline_queue', JSON.stringify(remaining));
    if (remaining.length < queue.length) {
      loadAllData();
    }
  } catch (e) {
    console.error('Error flushing offline queue:', e);
  }
}

// ============================================================================
// GLOBAL TOAST NOTIFICATION
// ============================================================================
function showToast(msg) {
  let toast = document.getElementById('pwaGlobalToast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'pwaGlobalToast';
    toast.style.cssText = 'position: fixed; bottom: 24px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #ffffff; padding: 12px 24px; border-radius: 10px; font-size: 13px; font-weight: 700; z-index: 999999; box-shadow: 0 10px 25px rgba(0,0,0,0.3); transition: opacity 0.3s; pointer-events: none;';
    document.body.appendChild(toast);
  }
  toast.textContent = msg;
  toast.style.opacity = '1';
  clearTimeout(toast._timeout);
  toast._timeout = setTimeout(() => {
    toast.style.opacity = '0';
  }, 3500);
}

// ============================================================================
// ============================================================================
// RECEIPTS TAB & PIN-AUTHENTICATED RECEIPT ENTRY (PHOTO GALLERY)
// ============================================================================
let currentReceiptPhotoData = '';
let currentReceiptPhotoName = '';

function initReceipts() {
  const btnOpenRecordReceipt = document.getElementById('btnOpenRecordReceipt');
  const btnAddPhotoToSelectedDay = document.getElementById('btnAddPhotoToSelectedDay');
  const pinPromptModal = document.getElementById('pinPromptModal');
  const pinPromptForm = document.getElementById('pinPromptForm');
  const pinPromptInput = document.getElementById('pinPromptInput');
  const pinPromptError = document.getElementById('pinPromptError');
  const closePinPromptBtn = document.getElementById('closePinPromptBtn');
  const btnCancelPinPrompt = document.getElementById('btnCancelPinPrompt');

  const receiptModal = document.getElementById('receiptModal');
  const receiptForm = document.getElementById('receiptForm');
  const closeReceiptModalBtn = document.getElementById('closeReceiptModalBtn');
  const btnCancelReceiptModal = document.getElementById('btnCancelReceiptModal');
  const receiptsDaySearchInput = document.getElementById('receiptsDaySearchInput');
  const photoFileInput = document.getElementById('receiptPhotoFileInput');

  // Photo viewer modal elements
  const photoViewerModal = document.getElementById('photoViewerModal');
  const closePhotoViewerBtn = document.getElementById('closePhotoViewerBtn');
  if (closePhotoViewerBtn && photoViewerModal) {
    closePhotoViewerBtn.addEventListener('click', () => photoViewerModal.classList.add('hidden'));
    photoViewerModal.addEventListener('click', (e) => {
      if (e.target === photoViewerModal) photoViewerModal.classList.add('hidden');
    });
  }

  // Top Record Receipt Button Click Handler with PIN Authentication
  if (btnOpenRecordReceipt) {
    btnOpenRecordReceipt.addEventListener('click', () => {
      if (STATE.authToken) {
        openReceiptModal();
      } else {
        openPinPromptModal();
      }
    });
  }

  if (btnAddPhotoToSelectedDay) {
    btnAddPhotoToSelectedDay.addEventListener('click', () => {
      if (STATE.authToken) {
        openReceiptModal(STATE.selectedReceiptDay);
      } else {
        openPinPromptModal();
      }
    });
  }

  // PIN Prompt Modal logic with optional success callback
  let pinSuccessCallback = null;

  window.openPinPromptModal = function(callback) {
    pinSuccessCallback = typeof callback === 'function' ? callback : null;
    if (pinPromptError) pinPromptError.classList.add('hidden');
    if (pinPromptInput) pinPromptInput.value = '';
    if (pinPromptModal) {
      pinPromptModal.classList.remove('hidden');
      setTimeout(() => { if (pinPromptInput) pinPromptInput.focus(); }, 120);
    }
  };

  function closePinPrompt() {
    if (pinPromptModal) pinPromptModal.classList.add('hidden');
  }

  if (closePinPromptBtn) closePinPromptBtn.addEventListener('click', closePinPrompt);
  if (btnCancelPinPrompt) btnCancelPinPrompt.addEventListener('click', closePinPrompt);

  if (pinPromptForm) {
    pinPromptForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const pin = pinPromptInput ? pinPromptInput.value.trim() : '';
      if (!pin) return;

      try {
        const res = await fetch(apiUrl('/api/auth/login'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ pin: pin })
        });
        const data = await res.json();
        if (res.ok && data.success) {
          STATE.authToken = data.token;
          sessionStorage.setItem('pwa_auth_token', data.token);
          closePinPrompt();
          if (pinSuccessCallback) {
            const cb = pinSuccessCallback;
            pinSuccessCallback = null;
            cb();
          } else {
            openReceiptModal();
          }
        } else {
          if (pinPromptError) {
            pinPromptError.textContent = data.error || 'Incorrect PIN / Password.';
            pinPromptError.classList.remove('hidden');
          }
        }
      } catch (err) {
        if (pin === '1234') {
          STATE.authToken = 'pwa_session_auth_ok';
          sessionStorage.setItem('pwa_auth_token', 'pwa_session_auth_ok');
          closePinPrompt();
          if (pinSuccessCallback) {
            const cb = pinSuccessCallback;
            pinSuccessCallback = null;
            cb();
          } else {
            openReceiptModal();
          }
        } else {
          if (pinPromptError) {
            pinPromptError.textContent = 'Connection error. Use default PIN 1234 if offline.';
            pinPromptError.classList.remove('hidden');
          }
        }
      }
    });
  }

  // File Picker Change Handler
  if (photoFileInput) {
    photoFileInput.addEventListener('change', (e) => {
      const file = e.target.files && e.target.files[0];
      const nameDiv = document.getElementById('receiptPhotoFileName');
      const prevContainer = document.getElementById('receiptPhotoPreviewContainer');
      const prevImg = document.getElementById('receiptPhotoPreviewImg');

      if (!file) {
        currentReceiptPhotoData = '';
        currentReceiptPhotoName = '';
        if (nameDiv) nameDiv.textContent = '';
        if (prevContainer) prevContainer.style.display = 'none';
        return;
      }

      currentReceiptPhotoName = file.name;
      if (nameDiv) nameDiv.textContent = `✓ ${file.name}`;

      const reader = new FileReader();
      reader.onload = (event) => {
        currentReceiptPhotoData = event.target.result;
        if (prevImg) prevImg.src = currentReceiptPhotoData;
        if (prevContainer) prevContainer.style.display = 'block';
      };
      reader.readAsDataURL(file);
    });
  }

  // Record Receipt Modal logic
  window.openReceiptModal = function(prefillDate) {
    const receiptDateInput = document.getElementById('receiptDateInput');
    const receiptTitleInput = document.getElementById('receiptTitleInput');
    const receiptFormError = document.getElementById('receiptFormError');
    const nameDiv = document.getElementById('receiptPhotoFileName');
    const prevContainer = document.getElementById('receiptPhotoPreviewContainer');
    const prevImg = document.getElementById('receiptPhotoPreviewImg');

    currentReceiptPhotoData = '';
    currentReceiptPhotoName = '';
    if (photoFileInput) photoFileInput.value = '';
    if (nameDiv) nameDiv.textContent = '';
    if (prevContainer) prevContainer.style.display = 'none';
    if (prevImg) prevImg.src = '';
    if (receiptFormError) receiptFormError.classList.add('hidden');

    if (receiptDateInput) {
      receiptDateInput.value = prefillDate || STATE.selectedReceiptDay || new Date().toISOString().split('T')[0];
    }
    if (receiptTitleInput) receiptTitleInput.value = '';

    if (receiptModal) {
      receiptModal.classList.remove('hidden');
    }
  };

  function closeReceiptModal() {
    if (receiptModal) receiptModal.classList.add('hidden');
  }

  if (closeReceiptModalBtn) closeReceiptModalBtn.addEventListener('click', closeReceiptModal);
  if (btnCancelReceiptModal) btnCancelReceiptModal.addEventListener('click', closeReceiptModal);

  // Search day input
  if (receiptsDaySearchInput) {
    receiptsDaySearchInput.addEventListener('input', (e) => {
      renderReceiptDays(e.target.value.trim().toLowerCase());
    });
  }

  // Receipt Form Submit
  if (receiptForm) {
    receiptForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const errorDiv = document.getElementById('receiptFormError');
      const submitBtn = document.getElementById('btnSubmitReceipt');
      if (errorDiv) errorDiv.classList.add('hidden');

      const dateVal = document.getElementById('receiptDateInput').value;
      const titleVal = document.getElementById('receiptTitleInput').value.trim();

      if (!currentReceiptPhotoData) {
        if (errorDiv) {
          errorDiv.textContent = 'Please tap "Take Photo or Choose Image" to attach the receipt.';
          errorDiv.classList.remove('hidden');
        }
        return;
      }

      const payload = {
        date: dateVal,
        title: titleVal || 'Receipt Photo',
        filename: currentReceiptPhotoName || 'receipt.jpg',
        image_data: currentReceiptPhotoData,
        auth_token: STATE.authToken
      };

      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = 'Saving Photo...';
      }

      try {
        const res = await fetch(apiUrl('/api/entry/receipt'), {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${STATE.authToken}`
          },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (res.ok && data.success) {
          closeReceiptModal();
          STATE.selectedReceiptDay = dateVal;
          await loadReceipts();
          showToast('Receipt photo saved successfully!');
        } else {
          if (errorDiv) {
            errorDiv.textContent = data.error || 'Failed to save receipt photo.';
            errorDiv.classList.remove('hidden');
          }
        }
      } catch (err) {
        queueOfflineAction('receipt_photo', payload);
        closeReceiptModal();
        STATE.selectedReceiptDay = dateVal;
        showToast('Saved offline! Will sync to desktop when online.');
      } finally {
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = '💾 Save Receipt Photo';
        }
      }
    });
  }
}

async function loadReceipts() {
  try {
    const res = await fetch(apiUrl('/api/receipts'));
    if (!res.ok) return;
    const data = await res.json();
    if (!data.success) return;

    STATE.receiptsDays = data.days || [];
    renderReceiptDays();
  } catch (err) {
    console.error('[PWA] Error loading receipts:', err);
  }
}

function renderReceiptDays(filterText = '') {
  const container = document.getElementById('receiptDaysContainer');
  if (!container) return;

  let list = STATE.receiptsDays || [];
  if (filterText) {
    list = list.filter((d) => d.date.toLowerCase().includes(filterText));
  }

  if (list.length === 0) {
    container.innerHTML = '<div class="text-muted py-3" style="width:100%; text-align:center;">No dates found.</div>';
    renderDayReceipts(null);
    return;
  }

  container.innerHTML = '';

  if (!STATE.selectedReceiptDay || !list.some((d) => d.date === STATE.selectedReceiptDay)) {
    STATE.selectedReceiptDay = list[0].date;
  }

  list.forEach((day) => {
    const card = document.createElement('div');
    card.className = `receipt-day-card ${day.date === STATE.selectedReceiptDay ? 'active' : ''}`;

    let formattedDate = day.date;
    try {
      const dObj = new Date(day.date + 'T00:00:00');
      formattedDate = dObj.toLocaleDateString('en-KE', { weekday: 'short', day: 'numeric', month: 'short' });
    } catch (e) {}

    const photoBadge = (day.photo_count || 0) > 0 ? `📸 ${day.photo_count} photo${day.photo_count !== 1 ? 's' : ''}` : 'No photo';

    card.innerHTML = `
      <span class="day-date-label">${formattedDate}</span>
      <span class="day-count-badge" style="${(day.photo_count || 0) > 0 ? 'background: rgba(16, 185, 129, 0.2); color: #065f46; font-weight:700;' : ''}">${photoBadge}</span>
    `;

    card.addEventListener('click', () => {
      container.querySelectorAll('.receipt-day-card').forEach((c) => c.classList.remove('active'));
      card.classList.add('active');
      STATE.selectedReceiptDay = day.date;
      renderDayReceipts(day.date);
    });

    container.appendChild(card);
  });

  renderDayReceipts(STATE.selectedReceiptDay);
}

function renderDayReceipts(targetDate) {
  const titleEl = document.getElementById('selectedDayTitle');
  const subEl = document.getElementById('selectedDaySubtitle');
  const cardsContainer = document.getElementById('dayReceiptPhotosContainer');
  if (!cardsContainer) return;

  if (!targetDate) {
    if (titleEl) titleEl.textContent = 'Select a date above';
    if (subEl) subEl.textContent = 'No photos to display';
    cardsContainer.innerHTML = '<div class="white-card text-center py-4 text-muted">No date selected.</div>';
    return;
  }

  const dayData = (STATE.receiptsDays || []).find((d) => d.date === targetDate);
  const photos = (dayData && dayData.photos) ? dayData.photos : [];

  let formattedDate = targetDate;
  try {
    const dObj = new Date(targetDate + 'T00:00:00');
    formattedDate = dObj.toLocaleDateString('en-KE', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
  } catch (e) {}

  if (titleEl) titleEl.textContent = `📅 Receipts for ${formattedDate}`;
  if (subEl) subEl.textContent = `${photos.length} receipt photo(s) recorded for this date`;

  cardsContainer.innerHTML = '';

  if (photos.length === 0) {
    cardsContainer.innerHTML = `
      <div class="white-card text-center py-5" style="border: 1.5px dashed var(--border-color); padding: 32px 16px;">
        <span style="font-size: 38px; display: block; margin-bottom: 8px;">📷</span>
        <h4 style="font-size: 15px; font-weight: 700; color: var(--navy-dark); margin-bottom: 4px;">No Receipt Photos for this Date</h4>
        <p style="font-size: 12px; color: var(--text-muted); margin-bottom: 16px;">Tap below to attach the photo of the receipt.</p>
        <button class="btn-royal" onclick="openReceiptModal('${targetDate}')" style="padding: 8px 18px; font-size: 13px;">
          <span>➕ Attach Receipt Photo</span>
        </button>
      </div>
    `;
    return;
  }

  photos.forEach((ph) => {
    const card = document.createElement('div');
    card.className = 'white-card';
    card.style.padding = '16px';
    card.style.display = 'flex';
    card.style.flexDirection = 'column';
    card.style.gap = '12px';

    card.innerHTML = `
      <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
        <div>
          <h4 style="font-size: 15px; font-weight: 800; color: var(--navy-dark); margin: 0 0 2px 0;">${ph.title || 'Receipt Photo'}</h4>
          <span style="font-size: 11px; color: var(--text-muted);">${ph.created_at ? new Date(ph.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : ''}</span>
        </div>
        <div style="display: flex; gap: 8px;">
          <button class="btn-secondary btn-zoom-photo" style="padding: 6px 12px; font-size: 12px; font-weight: 700;">
            <span>🔍 Zoom</span>
          </button>
          <button class="btn-del-photo" style="padding: 6px 10px; font-size: 12px; color: #ef4444; border: 1px solid #fca5a5; background: #fef2f2; border-radius: 6px; cursor: pointer;">
            <span>🗑️ Remove</span>
          </button>
        </div>
      </div>

      <div style="background: #f8fafc; border-radius: 10px; overflow: hidden; border: 1px solid var(--border-color); text-align: center; cursor: pointer;">
        <img src="${ph.image_data}" alt="Receipt Photo" class="receipt-photo-thumb" style="max-width: 100%; max-height: 520px; object-fit: contain; display: block; margin: 0 auto;" />
      </div>
    `;

    // Click to zoom
    const zoomBtn = card.querySelector('.btn-zoom-photo');
    const imgEl = card.querySelector('.receipt-photo-thumb');
    const openZoom = () => openPhotoViewer(ph.image_data, ph.title || formattedDate);
    if (zoomBtn) zoomBtn.addEventListener('click', openZoom);
    if (imgEl) imgEl.addEventListener('click', openZoom);

    // Click to delete
    const delBtn = card.querySelector('.btn-del-photo');
    if (delBtn) {
      delBtn.addEventListener('click', async () => {
        if (!confirm('Are you sure you want to delete this receipt photo?')) return;
        try {
          const res = await fetch(apiUrl(`/api/entry/receipt-photo/${ph.id}`), {
            method: 'DELETE',
            headers: {
              'Content-Type': 'application/json',
              'Authorization': `Bearer ${STATE.authToken}`
            },
            body: JSON.stringify({ auth_token: STATE.authToken })
          });
          const d = await res.json();
          if (res.ok && d.success) {
            await loadReceipts();
            showToast('Receipt photo removed.');
          } else {
            alert(d.error || 'Failed to delete photo.');
          }
        } catch (err) {
          alert('Error deleting photo.');
        }
      });
    }

    cardsContainer.appendChild(card);
  });
}

function openPhotoViewer(src, caption) {
  const modal = document.getElementById('photoViewerModal');
  const img = document.getElementById('photoViewerImg');
  const cap = document.getElementById('photoViewerCaption');
  if (!modal || !img) return;

  img.src = src;
  if (cap) cap.textContent = caption || '';
  modal.classList.remove('hidden');
}

// ============================================================================
// EDIT PURCHASE BATCH MODAL (DATE, PRODUCT, BP, SP, MONEY IN HAND)
// ============================================================================
let editPurchaseCashToggle = null;

function initEditPurchaseModal() {
  const modal = document.getElementById('editPurchaseModal');
  const closeBtn = document.getElementById('closeEditPurchaseModalBtn');
  const cancelBtn = document.getElementById('btnCancelEditPurchase');
  const form = document.getElementById('editPurchaseForm');
  const deleteBtn = document.getElementById('btnDeletePurchaseBatch');
  const errorDiv = document.getElementById('editPurchaseError');

  editPurchaseCashToggle = setupCashToggle({
    cardId: 'cardEditPurchasePaidFromCash',
    inputId: 'editPurchasePaidFromCash',
    titleId: 'titleEditPurchasePaidFromCash',
    descId: 'descEditPurchasePaidFromCash',
    badgeId: 'badgeEditPurchasePaidFromCash',
    labelUnchecked: '💵 Paid with Money in Hand: NO',
    labelChecked: '✅ Paid with Money in Hand: YES',
    descUnchecked: 'Click to check if paid using cash drawer / money in hand. Counts in Daily Sales.',
    descChecked: 'Paid from cash drawer. Will automatically count towards Daily Sales stock spent!'
  });

  function closeModal() {
    if (modal) modal.classList.add('hidden');
  }

  if (closeBtn) closeBtn.addEventListener('click', closeModal);
  if (cancelBtn) cancelBtn.addEventListener('click', closeModal);
  if (modal) {
    modal.addEventListener('click', (e) => {
      if (e.target === modal) closeModal();
    });
  }

  // Live Auto BP & Profit calculation in edit modal: Total Cost / Qty = BP, Profit = (SP - BP) * Qty
  const editQty = document.getElementById('editPurchaseQty');
  const editTotal = document.getElementById('editPurchaseTotal');
  const editBp = document.getElementById('editPurchaseBp');
  const editSp = document.getElementById('editPurchaseSp');
  const editProfitPreview = document.getElementById('editPurchaseProfitPreview');

  function updateEditBp() {
    const q = parseFloat(editQty?.value || 0);
    const tot = parseFloat(editTotal?.value || 0);
    if (q > 0 && tot > 0 && editBp) {
      editBp.value = (Math.round((tot / q) * 100) / 100).toFixed(2);
    }
    updateEditProfit();
  }

  function updateEditProfit() {
    if (!editProfitPreview) return;
    const q = parseFloat(editQty?.value || 0);
    const sp = parseFloat(editSp?.value || 0);
    const bp = parseFloat(editBp?.value || 0);
    const tot = parseFloat(editTotal?.value || 0);

    const unitProfit = sp - bp;
    const totalProfit = q > 0 ? (tot > 0 ? (sp * q - tot) : (unitProfit * q)) : unitProfit;

    if (totalProfit >= 0) {
      editProfitPreview.style.color = '#10b981';
      editProfitPreview.textContent = q > 1 
        ? `Profit: +KSh ${totalProfit.toFixed(2)} (+${unitProfit.toFixed(2)}/unit)`
        : `Profit: +KSh ${totalProfit.toFixed(2)}`;
    } else {
      editProfitPreview.style.color = '#ef4444';
      editProfitPreview.textContent = q > 1 
        ? `Loss: -KSh ${Math.abs(totalProfit).toFixed(2)} (-${Math.abs(unitProfit).toFixed(2)}/unit)`
        : `Loss: -KSh ${Math.abs(totalProfit).toFixed(2)}`;
    }
  }

  if (editQty) editQty.addEventListener('input', updateEditBp);
  if (editTotal) editTotal.addEventListener('input', updateEditBp);
  if (editSp) editSp.addEventListener('input', updateEditProfit);
  if (editBp) editBp.addEventListener('input', updateEditProfit);

  // Form Submit (Save changes)
  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (errorDiv) errorDiv.classList.add('hidden');

      const pId = parseInt(document.getElementById('editPurchaseId')?.value);
      if (!pId) return;

      const doSave = async () => {
        const payload = {
          date: document.getElementById('editPurchaseDate')?.value,
          item: document.getElementById('editPurchaseProduct')?.value.trim(),
          qty: parseFloat(document.getElementById('editPurchaseQty')?.value || 0),
          total: parseFloat(document.getElementById('editPurchaseTotal')?.value || 0),
          sp: parseFloat(document.getElementById('editPurchaseSp')?.value || 0),
          bp: parseFloat(document.getElementById('editPurchaseBp')?.value || 0),
          supplier: document.getElementById('editPurchaseSupplier')?.value.trim(),
          notes: document.getElementById('editPurchaseNotes')?.value.trim(),
          paid_from_cash: editPurchaseCashToggle ? editPurchaseCashToggle.getValue() : 0,
          auth_token: STATE.authToken
        };

        try {
          const res = await fetch(apiUrl(`/api/purchases/${pId}`), {
            method: 'PUT',
            headers: {
              'Content-Type': 'application/json',
              'Authorization': `Bearer ${STATE.authToken}`
            },
            body: JSON.stringify(payload)
          });
          const data = await res.json();
          if (res.ok && data.success) {
            closeModal();
            showToast(data.message || 'Purchase batch updated successfully!');
            await loadAllData();
          } else {
            if (errorDiv) {
              errorDiv.textContent = data.error || 'Failed to update purchase batch.';
              errorDiv.classList.remove('hidden');
            }
          }
        } catch (err) {
          if (errorDiv) {
            errorDiv.textContent = 'Network error saving changes: ' + err.message;
            errorDiv.classList.remove('hidden');
          }
        }
      };

      if (!STATE.authToken) {
        if (typeof window.openPinPromptModal === 'function') {
          window.openPinPromptModal(doSave);
        } else {
          alert('Please unlock the Data Input tab with your PIN first.');
        }
        return;
      }

      await doSave();
    });
  }

  // Delete Batch
  if (deleteBtn) {
    deleteBtn.addEventListener('click', async () => {
      const pId = parseInt(document.getElementById('editPurchaseId')?.value);
      const pName = document.getElementById('editPurchaseProduct')?.value || '';
      if (!pId) return;

      if (!confirm(`Are you sure you want to delete purchase batch #${pId} (${pName})? This will also update Daily Sales.`)) {
        return;
      }

      const doDelete = async () => {
        try {
          const res = await fetch(apiUrl(`/api/purchases/${pId}`), {
            method: 'DELETE',
            headers: {
              'Content-Type': 'application/json',
              'Authorization': `Bearer ${STATE.authToken}`
            },
            body: JSON.stringify({ auth_token: STATE.authToken })
          });
          const data = await res.json();
          if (res.ok && data.success) {
            closeModal();
            showToast(`Purchase batch #${pId} removed.`);
            await loadAllData();
          } else {
            alert(data.error || 'Failed to delete purchase batch.');
          }
        } catch (err) {
          alert('Error deleting batch: ' + err.message);
        }
      };

      if (!STATE.authToken) {
        if (typeof window.openPinPromptModal === 'function') {
          window.openPinPromptModal(doDelete);
        } else {
          alert('Please unlock the Data Input tab with your PIN first.');
        }
        return;
      }

      await doDelete();
    });
  }
}

window.openEditPurchaseModal = function(purchaseId) {
  const modal = document.getElementById('editPurchaseModal');
  const errorDiv = document.getElementById('editPurchaseError');
  if (errorDiv) errorDiv.classList.add('hidden');

  const p = (STATE.purchases || []).find((x) => x.id === purchaseId);
  if (!p) {
    alert('Purchase batch record not found.');
    return;
  }

  document.getElementById('editPurchaseId').value = p.id;
  document.getElementById('editPurchaseDate').value = p.date || '';
  document.getElementById('editPurchaseProduct').value = p.item || '';
  document.getElementById('editPurchaseQty').value = p.qty || 1;
  document.getElementById('editPurchaseTotal').value = p.total || (p.qty * p.bp) || 0;
  document.getElementById('editPurchaseSp').value = p.sp || 0;
  document.getElementById('editPurchaseBp').value = p.bp || 0;
  document.getElementById('editPurchaseSupplier').value = p.supplier || '';
  document.getElementById('editPurchaseNotes').value = p.notes || '';

  if (editPurchaseCashToggle) {
    editPurchaseCashToggle.setValue(p.paid_from_cash ? 1 : 0);
  }

  document.getElementById('editPurchaseSp')?.dispatchEvent(new Event('input'));

  if (modal) modal.classList.remove('hidden');
};


// ============================================================================
// AUTOMATIC BACKGROUND SYNC ENGINE (OFFLINE OUTBOX -> PYTHONANYWHERE)
// ============================================================================
let _isAutoSyncRunning = false;

async function triggerAutoSync() {
  if (_isAutoSyncRunning || !navigator.onLine) return;
  _isAutoSyncRunning = true;

  try {
    const pendingItems = await getPendingOutbox();
    if (pendingItems && pendingItems.length > 0) {
      console.log(`[AutoSync] Pushing ${pendingItems.length} offline transactions to PythonAnywhere...`);
      for (const item of pendingItems) {
        let endpoint = '/api/entry/stock';
        if (item.type === 'sales') {
          endpoint = '/api/entry/sales';
        } else if (item.type === 'product') {
          endpoint = '/api/entry/product';
        } else if (item.type === 'receipt' || item.type === 'receipt_photo') {
          endpoint = '/api/entry/receipt';
        } else if (item.type === 'collected_money') {
          endpoint = '/api/entry/collected-money';
        }

        try {
          const res = await fetch(apiUrl(endpoint), {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'Authorization': `Bearer ${STATE.authToken}`
            },
            body: JSON.stringify(item.payload)
          });
          if (res.ok) {
            await markOutboxSynced(item.outbox_id, item.type, item.summary, item.amount);
          }
        } catch (postErr) {
          console.warn('[AutoSync] Item push failed:', postErr);
        }
      }
    }

    // Pull latest data from cloud to refresh phone storage
    await Promise.all([
      loadSummary(),
      loadSales(),
      loadPurchases(),
      loadProducts(),
      loadReceipts()
    ]);

    if (typeof renderAuditLogs === 'function') {
      renderAuditLogs();
    }
  } catch (err) {
    console.warn('[AutoSync] Auto-sync cycle warning:', err);
  } finally {
    _isAutoSyncRunning = false;
  }
}

// Periodically run auto-sync every 60 seconds if online
setInterval(() => {
  if (navigator.onLine) {
    triggerAutoSync();
  }
}, 60000);

// ============================================================================
// UPDATE PAGE & AUDIT DISCREPANCY RECONCILIATION
// ============================================================================
function initUpdatePage() {
  const btnUpdate = document.getElementById('btnCheckOtaUpdate');
  if (btnUpdate) {
    btnUpdate.addEventListener('click', () => {
      checkForLogicUpdate(true);
    });
  }

  const inputUrl = document.getElementById('inputMobileServerUrl');
  const btnSaveUrl = document.getElementById('btnSaveMobileServerUrl');
  if (inputUrl && btnSaveUrl) {
    inputUrl.value = getServerBaseUrl();
    btnSaveUrl.addEventListener('click', async () => {
      const val = inputUrl.value.trim().replace(/\/+$/, '');
      if (val) {
        localStorage.setItem('mobile_server_url', val);
        await setOfflineSetting('server_url', val);
        showToast('Server URL saved: ' + val);
        triggerAutoSync();
      }
    });
  }

  const verEl = document.getElementById('otaInstalledVersion');
  if (verEl) {
    verEl.textContent = localStorage.getItem('ota_installed_version') || 'v_1.1.0_native';
  }

  const btnRefreshAudit = document.getElementById('btnRefreshAuditLog');
  if (btnRefreshAudit) {
    btnRefreshAudit.addEventListener('click', renderAuditLogs);
  }

  const btnClearAudit = document.getElementById('btnClearAuditLog');
  if (btnClearAudit) {
    btnClearAudit.addEventListener('click', async () => {
      if (confirm('Clear audit history log on this phone?')) {
        await clearAuditLogs();
        renderAuditLogs();
        showToast('Audit log cleared.');
      }
    });
  }

  renderAuditLogs();
}

async function renderAuditLogs() {
  const tbody = document.getElementById('auditLogTableBody');
  if (!tbody) return;

  try {
    const logs = await getAuditLogs(50);
    if (!logs || logs.length === 0) {
      tbody.innerHTML = '<tr><td colspan="5" style="text-align:center; color:#94a3b8; padding:20px;">No audit records found yet. Entries will appear here as you record sales & stock.</td></tr>';
      return;
    }

    tbody.innerHTML = logs.map(l => {
      const isSynced = (l.status || '').includes('Synced') || (l.status || '').includes('Success');
      const badgeClass = isSynced ? 'badge-audit-synced' : 'badge-audit-pending';
      const timeStr = l.timestamp ? new Date(l.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '--';
      const dateStr = l.timestamp ? l.timestamp.slice(0, 10) : '';

      return `
        <tr>
          <td>
            <div style="font-weight:700;">${timeStr}</div>
            <div style="font-size:10px; color:#94a3b8;">${dateStr}</div>
          </td>
          <td><strong>${l.action_type || 'ENTRY'}</strong></td>
          <td>${l.summary || '—'}</td>
          <td class="money-val">${l.amount ? formatMoney(l.amount) : '—'}</td>
          <td><span class="${badgeClass}">${l.status || 'Recorded'}</span></td>
        </tr>
      `;
    }).join('');
  } catch (err) {
    console.error('Failed to render audit logs:', err);
  }
}


// ============================================================================
// HTML ESCAPE & DATE HELPERS
// ============================================================================
function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function formatDateDMY(isoDateStr) {
  if (!isoDateStr) return '--';
  const parts = isoDateStr.split('-');
  if (parts.length === 3) {
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
  }
  return isoDateStr;
}

// ============================================================================
// COLLECTED MONEY LOGIC & EVENT HANDLERS (PERIOD FILTERABLE)
// ============================================================================
async function loadCollectedMoney(reqStartDate, reqEndDate) {
  const tbody = document.getElementById('collectedMoneyTableBody');
  const startInput = document.getElementById('cmFilterStartDate');
  const endInput = document.getElementById('cmFilterEndDate');
  const periodLabel = document.getElementById('cmPeriodLabel');

  const todayStr = new Date().toISOString().slice(0, 10);
  const startDate = reqStartDate || (startInput ? startInput.value : '') || '2026-10-26';
  const endDate = reqEndDate || (endInput ? endInput.value : '') || todayStr;

  if (startInput && !startInput.value) startInput.value = startDate;
  if (endInput && !endInput.value) endInput.value = endDate;

  if (periodLabel) {
    if (startDate && endDate && startDate === endDate) {
      periodLabel.textContent = `Showing figures for ${formatDateDMY(startDate)}`;
    } else {
      periodLabel.textContent = `Showing figures from ${formatDateDMY(startDate)} to ${formatDateDMY(endDate)}`;
    }
  }

  // 1. Offline read first if offline_db is available
  if (typeof getOfflineCollectedMoney === 'function') {
    try {
      const offlineRecords = await getOfflineCollectedMoney();
      if (offlineRecords && offlineRecords.length > 0) {
        // Filter records within the period
        STATE.collectedMoney = offlineRecords.filter((r) => {
          const dt = r.deposit_date || r.date;
          return dt && dt >= startDate && dt <= endDate;
        });
      }
      if (typeof computeOfflineCollectedMoneyKPIs === 'function') {
        const kpis = await computeOfflineCollectedMoneyKPIs(startDate, endDate);
        STATE.collectedMoneySummary = kpis;
      }
      renderCollectedMoneyUI(startDate, endDate);
    } catch (err) {
      console.warn('[CollectedMoney] Offline read warning:', err);
    }
  }

  // 2. Fetch latest from PythonAnywhere server if online
  if (navigator.onLine) {
    try {
      const baseUrl = typeof apiUrl === 'function' ? apiUrl('/api/collected-money') : '/api/collected-money';
      const sep = baseUrl.includes('?') ? '&' : '?';
      const fetchUrl = `${baseUrl}${sep}start_date=${encodeURIComponent(startDate)}&end_date=${encodeURIComponent(endDate)}`;

      const res = await fetch(fetchUrl);
      if (res.ok) {
        const data = await res.json();
        if (data.success) {
          STATE.collectedMoney = data.records || [];
          STATE.collectedMoneySummary = {
            total_collected: data.total_collected || 0,
            total_stock_used: data.total_stock_used || 0,
            remaining_balance: data.remaining_balance || 0,
            start_date: data.start_date || startDate,
            end_date: data.end_date || endDate
          };
          if (typeof mergeCloudDataIntoLocal === 'function') {
            await mergeCloudDataIntoLocal(null, null, null, null, null, data.records);
          }
          renderCollectedMoneyUI(startDate, endDate);
        }
      }
    } catch (err) {
      console.warn('[CollectedMoney] Server fetch warning:', err);
    }
  }

  // Ensure default entry date is populated
  initCollectedMoneyDate();
}

function renderCollectedMoneyUI(startDate, endDate) {
  const kpiTot = document.getElementById('kpiTotalMoneyCollected');
  const kpiStock = document.getElementById('kpiMoneyUsedStock');
  const kpiBal = document.getElementById('kpiRemainingBalance');
  const countEl = document.getElementById('cmHistoryCount');
  const tbody = document.getElementById('collectedMoneyTableBody');

  const s = STATE.collectedMoneySummary || { total_collected: 0, total_stock_used: 0, remaining_balance: 0 };
  if (kpiTot) kpiTot.textContent = formatMoney(s.total_collected);
  if (kpiStock) kpiStock.textContent = formatMoney(s.total_stock_used);
  if (kpiBal) kpiBal.textContent = formatMoney(s.remaining_balance);

  const records = STATE.collectedMoney || [];
  if (countEl) countEl.textContent = `${records.length} records in period`;

  if (!tbody) return;
  if (records.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="text-center py-4" style="color:#64748b;">No collected money records found for selected period.</td></tr>';
    return;
  }

  tbody.innerHTML = records.map((r) => {
    const dt = r.date || r.deposit_date || '--';
    const cash = parseFloat(r.cash_collected || 0);
    const mpesa = parseFloat(r.mpesa_sales || 0);
    const tot = parseFloat(r.total_collected !== undefined ? r.total_collected : (cash + mpesa));
    const notes = r.notes ? escapeHtml(r.notes) : '<span style="color:#94a3b8;">—</span>';
    const recId = r.id || '';

    return `
      <tr>
        <td style="font-weight: 700; color: #1e293b;">${dt}</td>
        <td class="text-right" style="font-weight: 600; color: #0284c7;">${formatMoney(cash)}</td>
        <td class="text-right" style="font-weight: 600; color: #10b981;">${formatMoney(mpesa)}</td>
        <td class="text-right" style="font-weight: 800; color: #003893;">${formatMoney(tot)}</td>
        <td style="font-size: 12px; color: #475569;">${notes}</td>
        <td class="text-center" style="white-space: nowrap;">
          <button class="cm-action-btn edit-cm-btn" data-date="${dt}" title="Edit / Load into Form">✏️</button>
          <button class="cm-action-btn delete-cm-btn" data-id="${recId}" data-date="${dt}" title="Delete Record">🗑️</button>
        </td>
      </tr>
    `;
  }).join('');

  // Wire row action buttons
  tbody.querySelectorAll('.edit-cm-btn').forEach((btn) => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const dt = btn.getAttribute('data-date');
      loadCollectedMoneyRecordIntoForm(dt);
    });
  });

  tbody.querySelectorAll('.delete-cm-btn').forEach((btn) => {
    btn.addEventListener('click', async (e) => {
      e.stopPropagation();
      const recId = btn.getAttribute('data-id');
      const dt = btn.getAttribute('data-date');
      if (!confirm(`Are you sure you want to delete the collection record for ${dt}?`)) return;

      try {
        if (typeof deleteOfflineCollectedMoney === 'function') {
          await deleteOfflineCollectedMoney(dt);
        }
        if (recId && navigator.onLine) {
          const delUrl = typeof apiUrl === 'function' ? apiUrl(`/api/entry/collected-money/${recId}`) : `/api/entry/collected-money/${recId}`;
          await fetch(delUrl, {
            method: 'DELETE',
            headers: {
              'Content-Type': 'application/json',
              'Authorization': `Bearer ${STATE.authToken || 'pwa_session_auth_ok'}`
            }
          });
        }
        await loadCollectedMoney();
        showCollectedMoneyStatus('Record deleted successfully.', 'info');
      } catch (delErr) {
        alert('Failed to delete: ' + delErr.message);
      }
    });
  });
}

function initCollectedMoneyDate() {
  const dateInput = document.getElementById('cmInputDate');
  if (dateInput && !dateInput.value) {
    const today = new Date().toISOString().slice(0, 10);
    dateInput.value = today;
    onCollectedMoneyDateChange(today);
  }
}

function onCollectedMoneyDateChange(selectedDate) {
  const cashInput = document.getElementById('cmInputCash');
  const mpesaInput = document.getElementById('cmInputMpesa');
  const notesInput = document.getElementById('cmInputNotes');
  if (!selectedDate) return;

  // 1. Check if a collected money record already exists for this date
  const existing = (STATE.collectedMoney || []).find((r) => (r.date || r.deposit_date) === selectedDate);
  if (existing) {
    if (cashInput) cashInput.value = existing.cash_collected || '';
    if (mpesaInput) mpesaInput.value = existing.mpesa_sales || '';
    if (notesInput) notesInput.value = existing.notes || '';
  } else {
    // 2. No record exists yet: look up M-Pesa sales for that day from sales records
    if (cashInput) cashInput.value = '';
    const sale = (STATE.sales || []).find((s) => (s.sales_date || s.date) === selectedDate);
    if (mpesaInput) {
      mpesaInput.value = (sale && parseFloat(sale.mpesa) > 0) ? parseFloat(sale.mpesa) : '';
    } else if (mpesaInput) {
      mpesaInput.value = '';
    }
    if (notesInput) notesInput.value = '';
  }
  updateCollectedMoneyPreview();
}

function loadCollectedMoneyRecordIntoForm(targetDate) {
  const dateInput = document.getElementById('cmInputDate');
  if (dateInput) {
    dateInput.value = targetDate;
    onCollectedMoneyDateChange(targetDate);
    dateInput.scrollIntoView({ behavior: 'smooth', block: 'center' });
    const cashInput = document.getElementById('cmInputCash');
    if (cashInput) cashInput.focus();
  }
}

function updateCollectedMoneyPreview() {
  const cashInput = document.getElementById('cmInputCash');
  const mpesaInput = document.getElementById('cmInputMpesa');
  const preview = document.getElementById('cmTotalPreview');
  if (!preview) return;

  const c = parseFloat(cashInput ? cashInput.value : 0) || 0;
  const m = parseFloat(mpesaInput ? mpesaInput.value : 0) || 0;
  preview.textContent = formatMoney(c + m);
}

function showCollectedMoneyStatus(msg, type = 'success') {
  const el = document.getElementById('cmFormStatus');
  if (!el) return;
  el.textContent = msg;
  el.className = '';
  if (type === 'success') {
    el.style.background = '#ecfdf5';
    el.style.border = '1px solid #a7f3d0';
    el.style.color = '#047857';
  } else if (type === 'error') {
    el.style.background = '#fef2f2';
    el.style.border = '1px solid #fecaca';
    el.style.color = '#b91c1c';
  } else {
    el.style.background = '#eff6ff';
    el.style.border = '1px solid #bfdbfe';
    el.style.color = '#1d4ed8';
  }
  el.classList.remove('hidden');
  setTimeout(() => {
    el.classList.add('hidden');
  }, 4000);
}

function setupCollectedMoneyHandlers() {
  const form = document.getElementById('collectedMoneyForm');
  const dateInput = document.getElementById('cmInputDate');
  const cashInput = document.getElementById('cmInputCash');
  const mpesaInput = document.getElementById('cmInputMpesa');
  const resetBtn = document.getElementById('cmBtnReset');

  // Filter controls
  const startFilter = document.getElementById('cmFilterStartDate');
  const endFilter = document.getElementById('cmFilterEndDate');
  const singleFilter = document.getElementById('cmFilterSpecificDate');
  const singleFilterBtn = document.getElementById('cmBtnSingleDate');
  const resetFilterBtn = document.getElementById('cmBtnResetDates');

  const getTodayStr = () => new Date().toISOString().slice(0, 10);
  const today = getTodayStr();
  if (startFilter && !startFilter.value) startFilter.value = '2026-10-26';
  if (endFilter && !endFilter.value) endFilter.value = today;
  if (singleFilter && !singleFilter.value) singleFilter.value = today;

  const cmSingleCtrl = setupSingleDateFilter({
    btn: singleFilterBtn,
    fromField: document.getElementById('cmFilterStartField'),
    toField: document.getElementById('cmFilterEndField'),
    singleField: document.getElementById('cmFilterSingleField'),
    fromInput: startFilter,
    toInput: endFilter,
    singleInput: singleFilter,
    onApply: (fromVal, toVal) => loadCollectedMoney(fromVal, toVal),
    defaultFrom: '2026-10-26',
    getDefaultTo: getTodayStr
  });

  if (startFilter) {
    startFilter.addEventListener('change', () => {
      loadCollectedMoney(startFilter.value, endFilter ? endFilter.value : getTodayStr());
    });
  }

  if (endFilter) {
    endFilter.addEventListener('change', () => {
      loadCollectedMoney(startFilter ? startFilter.value : '2026-10-26', endFilter.value);
    });
  }

  if (resetFilterBtn) {
    resetFilterBtn.addEventListener('click', () => {
      cmSingleCtrl.resetToRange('2026-10-26', getTodayStr(), true);
    });
  }

  if (dateInput) {
    dateInput.addEventListener('change', () => {
      onCollectedMoneyDateChange(dateInput.value);
    });
  }

  if (cashInput) {
    cashInput.addEventListener('input', updateCollectedMoneyPreview);
  }

  if (mpesaInput) {
    mpesaInput.addEventListener('input', updateCollectedMoneyPreview);
  }

  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      if (dateInput) {
        dateInput.value = today;
        onCollectedMoneyDateChange(today);
      }
      showCollectedMoneyStatus('Form reset.', 'info');
    });
  }

  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const depositDate = (dateInput ? dateInput.value : '').trim();
      if (!depositDate) {
        showCollectedMoneyStatus('Please select a valid date.', 'error');
        return;
      }

      const cash = parseFloat(cashInput ? cashInput.value : 0) || 0;
      const mpesa = parseFloat(mpesaInput ? mpesaInput.value : 0) || 0;
      const notes = (document.getElementById('cmInputNotes')?.value || '').trim();
      const totalCollected = cash + mpesa;

      const payload = {
        date: depositDate,
        cash_collected: cash,
        mpesa_sales: mpesa,
        total_collected: totalCollected,
        notes: notes,
        auth_token: STATE.authToken || 'pwa_session_auth_ok'
      };

      const doSave = async () => {
        try {
          // 1. Offline storage
          if (typeof saveOfflineCollectedMoney === 'function') {
            await saveOfflineCollectedMoney(payload);
          }
          if (typeof queueSyncOutbox === 'function') {
            await queueSyncOutbox(
              'collected_money',
              payload,
              `Collected Money: ${depositDate} (${formatMoney(totalCollected)})`,
              totalCollected
            );
          } else if (typeof queueOfflineAction === 'function') {
            queueOfflineAction('collected_money', payload);
          }

          // 2. Cloud Server Push if online
          if (navigator.onLine) {
            const endpoint = typeof apiUrl === 'function' ? apiUrl('/api/entry/collected-money') : '/api/entry/collected-money';
            const res = await fetch(endpoint, {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${STATE.authToken || 'pwa_session_auth_ok'}`
              },
              body: JSON.stringify(payload)
            });
            if (!res.ok) {
              const errData = await res.json().catch(() => ({}));
              console.warn('[CollectedMoney] Server responded with error:', errData);
            }
          }

          // 3. Refresh UI
          await loadCollectedMoney();
          showCollectedMoneyStatus('✅ Collection record saved successfully!', 'success');
          if (typeof triggerAutoSync === 'function') {
            triggerAutoSync();
          }
        } catch (saveErr) {
          console.error('[CollectedMoney] Save error:', saveErr);
          showCollectedMoneyStatus('Saved locally on phone. Will sync when online.', 'info');
          await loadCollectedMoney();
        }
      };

      await doSave();
    });
  }
}
