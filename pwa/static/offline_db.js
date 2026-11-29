/**
 * NEEMA SHOP MOBILE - OFFLINE-FIRST DATABASE ENGINE
 * Persistent on-device storage using IndexedDB.
 * Stores all products, sales, purchases, receipt photos, outbox queue, and audit logs on the phone.
 * Allows 100% offline usage with instant local calculation and audit reconciliation.
 */

const DB_NAME = 'neema_shop_mobile_db';
const DB_VERSION = 2;

let _dbInstance = null;

function getOfflineDB() {
  return new Promise((resolve, reject) => {
    if (_dbInstance) {
      return resolve(_dbInstance);
    }

    const request = indexedDB.open(DB_NAME, DB_VERSION);

    request.onupgradeneeded = (event) => {
      const db = event.target.result;

      // 1. Products Store
      if (!db.objectStoreNames.contains('products')) {
        const prodStore = db.createObjectStore('products', { keyPath: 'name' });
        prodStore.createIndex('id', 'id', { unique: false });
        prodStore.createIndex('category', 'category', { unique: false });
      }

      // 2. Daily Sales Store (Keyed by sales_date for single-day reconciliation)
      if (!db.objectStoreNames.contains('sales')) {
        const salesStore = db.createObjectStore('sales', { keyPath: 'sales_date' });
        salesStore.createIndex('id', 'id', { unique: false });
      }

      // 3. Purchases / Inbound Stock Store
      if (!db.objectStoreNames.contains('purchases')) {
        const purStore = db.createObjectStore('purchases', { keyPath: 'id', autoIncrement: true });
        purStore.createIndex('purchase_date', 'purchase_date', { unique: false });
        purStore.createIndex('product_name', 'product_name', { unique: false });
      }

      // 4. Receipt Photos Store
      if (!db.objectStoreNames.contains('receipt_photos')) {
        const recStore = db.createObjectStore('receipt_photos', { keyPath: 'id', autoIncrement: true });
        recStore.createIndex('receipt_date', 'receipt_date', { unique: false });
      }

      // 5. Sync Outbox Queue (Transactions waiting to push to PythonAnywhere)
      if (!db.objectStoreNames.contains('sync_outbox')) {
        const outboxStore = db.createObjectStore('sync_outbox', { keyPath: 'outbox_id', autoIncrement: true });
        outboxStore.createIndex('status', 'status', { unique: false });
        outboxStore.createIndex('created_at', 'created_at', { unique: false });
      }

      // 6. Sync & Audit Reconciliation Log (Permanent history for troubleshooting desktop discrepancies)
      if (!db.objectStoreNames.contains('sync_audit_log')) {
        const logStore = db.createObjectStore('sync_audit_log', { keyPath: 'log_id', autoIncrement: true });
        logStore.createIndex('timestamp', 'timestamp', { unique: false });
        logStore.createIndex('action_type', 'action_type', { unique: false });
      }

      // 7. App Settings / Meta Store
      if (!db.objectStoreNames.contains('app_settings')) {
        db.createObjectStore('app_settings', { keyPath: 'key' });
      }

      // 8. Collected Money Store (Daily cash taken from sales drawer + M-Pesa pool for stock)
      if (!db.objectStoreNames.contains('collected_money')) {
        const cmStore = db.createObjectStore('collected_money', { keyPath: 'deposit_date' });
        cmStore.createIndex('id', 'id', { unique: false });
      }
    };

    request.onsuccess = (event) => {
      _dbInstance = event.target.result;
      resolve(_dbInstance);
    };

    request.onerror = (event) => {
      console.error('[OfflineDB] Error opening database:', event.target.error);
      reject(event.target.error);
    };
  });
}

// ============================================================================
// SETTINGS REPOSITORY
// ============================================================================
async function getOfflineSetting(key, defaultVal = null) {
  try {
    const db = await getOfflineDB();
    return new Promise((resolve) => {
      const tx = db.transaction('app_settings', 'readonly');
      const store = tx.objectStore('app_settings');
      const req = store.get(key);
      req.onsuccess = () => {
        resolve(req.result ? req.result.val : defaultVal);
      };
      req.onerror = () => resolve(defaultVal);
    });
  } catch (err) {
    return defaultVal;
  }
}

async function setOfflineSetting(key, val) {
  try {
    const db = await getOfflineDB();
    return new Promise((resolve, reject) => {
      const tx = db.transaction('app_settings', 'readwrite');
      const store = tx.objectStore('app_settings');
      const req = store.put({ key, val, updated_at: new Date().toISOString() });
      req.onsuccess = () => resolve(true);
      req.onerror = (e) => reject(e);
    });
  } catch (err) {
    console.error(`[OfflineDB] Failed to set setting ${key}:`, err);
    return false;
  }
}

// ============================================================================
// PRODUCTS REPOSITORY
// ============================================================================
async function getOfflineProducts() {
  const db = await getOfflineDB();
  return new Promise((resolve) => {
    const tx = db.transaction('products', 'readonly');
    const store = tx.objectStore('products');
    const req = store.getAll();
    req.onsuccess = () => {
      const prods = req.result || [];
      prods.sort((a, b) => (a.name || '').localeCompare(b.name || ''));
      resolve(prods);
    };
    req.onerror = () => resolve([]);
  });
}

async function saveOfflineProduct(prod) {
  const db = await getOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('products', 'readwrite');
    const store = tx.objectStore('products');
    const item = {
      id: prod.id || null,
      name: (prod.name || '').trim(),
      category: (prod.category || '').trim(),
      bp: parseFloat(prod.bp || 0),
      sp: parseFloat(prod.sp || 0),
      stock: parseFloat(prod.stock || 0),
      updated_at: new Date().toISOString()
    };
    const req = store.put(item);
    req.onsuccess = () => resolve(item);
    req.onerror = (e) => reject(e);
  });
}

// ============================================================================
// DAILY SALES REPOSITORY
// ============================================================================
async function getOfflineSales() {
  const db = await getOfflineDB();
  return new Promise((resolve) => {
    const tx = db.transaction('sales', 'readonly');
    const store = tx.objectStore('sales');
    const req = store.getAll();
    req.onsuccess = () => {
      const sales = req.result || [];
      sales.sort((a, b) => (b.sales_date || '').localeCompare(a.sales_date || ''));
      resolve(sales);
    };
    req.onerror = () => resolve([]);
  });
}

async function saveOfflineSale(sale) {
  const db = await getOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('sales', 'readwrite');
    const store = tx.objectStore('sales');
    const item = {
      id: sale.id || null,
      sales_date: sale.date || sale.sales_date,
      cash: parseFloat(sale.cash || 0),
      stock_spent: parseFloat(sale.stock_spent || 0),
      mpesa: parseFloat(sale.mpesa || 0),
      total: parseFloat(sale.total || 0),
      is_pending: sale.is_pending !== undefined ? sale.is_pending : 1,
      updated_at: new Date().toISOString()
    };
    const req = store.put(item);
    req.onsuccess = () => resolve(item);
    req.onerror = (e) => reject(e);
  });
}

// ============================================================================
// PURCHASES / INBOUND STOCK REPOSITORY
// ============================================================================
async function getOfflinePurchases() {
  const db = await getOfflineDB();
  return new Promise((resolve) => {
    const tx = db.transaction('purchases', 'readonly');
    const store = tx.objectStore('purchases');
    const req = store.getAll();
    req.onsuccess = () => {
      const purs = req.result || [];
      purs.sort((a, b) => (b.purchase_date || '').localeCompare(a.purchase_date || '') || (b.id - a.id));
      resolve(purs);
    };
    req.onerror = () => resolve([]);
  });
}

async function saveOfflinePurchase(pur) {
  const db = await getOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('purchases', 'readwrite');
    const store = tx.objectStore('purchases');
    const item = {
      id: pur.id || undefined,
      purchase_date: pur.date || pur.purchase_date,
      product_name: (pur.item || pur.product_name || '').trim(),
      supplier: (pur.supplier || '').trim(),
      qty: parseFloat(pur.qty || 0),
      bp: parseFloat(pur.bp || 0),
      sp: parseFloat(pur.sp || 0),
      total: parseFloat(pur.total || 0),
      receipt: pur.receipt || '',
      notes: pur.notes || '',
      paid_from_cash: parseInt(pur.paid_from_cash || 0) ? 1 : 0,
      is_pending: pur.is_pending !== undefined ? pur.is_pending : 1,
      created_at: pur.created_at || new Date().toISOString()
    };
    const req = store.put(item);
    req.onsuccess = () => {
      item.id = req.result;
      resolve(item);
    };
    req.onerror = (e) => reject(e);
  });
}

// ============================================================================
// RECEIPTS REPOSITORY
// ============================================================================
async function getOfflineReceiptPhotos() {
  const db = await getOfflineDB();
  return new Promise((resolve) => {
    const tx = db.transaction('receipt_photos', 'readonly');
    const store = tx.objectStore('receipt_photos');
    const req = store.getAll();
    req.onsuccess = () => {
      const photos = req.result || [];
      photos.sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''));
      resolve(photos);
    };
    req.onerror = () => resolve([]);
  });
}

async function saveOfflineReceiptPhoto(photo) {
  const db = await getOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('receipt_photos', 'readwrite');
    const store = tx.objectStore('receipt_photos');
    const item = {
      id: photo.id || undefined,
      receipt_date: photo.date || photo.receipt_date,
      filename: photo.filename || `receipt_${Date.now()}.jpg`,
      image_data: photo.image_data || '',
      title: photo.title || 'Receipt Photo',
      created_at: photo.created_at || new Date().toISOString(),
      is_pending: photo.is_pending !== undefined ? photo.is_pending : 1
    };
    const req = store.put(item);
    req.onsuccess = () => {
      item.id = req.result;
      resolve(item);
    };
    req.onerror = (e) => reject(e);
  });
}

// ============================================================================
// COLLECTED MONEY REPOSITORY
// ============================================================================
async function getOfflineCollectedMoney() {
  const db = await getOfflineDB();
  return new Promise((resolve) => {
    const tx = db.transaction('collected_money', 'readonly');
    const store = tx.objectStore('collected_money');
    const req = store.getAll();
    req.onsuccess = () => {
      const records = req.result || [];
      records.sort((a, b) => (b.deposit_date || '').localeCompare(a.deposit_date || ''));
      resolve(records);
    };
    req.onerror = () => resolve([]);
  });
}

async function saveOfflineCollectedMoney(entry) {
  const db = await getOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('collected_money', 'readwrite');
    const store = tx.objectStore('collected_money');
    const depositDate = (entry.date || entry.deposit_date || '').trim();
    const cash = parseFloat(entry.cash_collected || 0);
    const mpesa = parseFloat(entry.mpesa_sales || 0);
    const item = {
      id: entry.id || undefined,
      deposit_date: depositDate,
      cash_collected: cash,
      mpesa_sales: mpesa,
      total_collected: parseFloat(entry.total_collected !== undefined ? entry.total_collected : (cash + mpesa)),
      notes: (entry.notes || '').trim(),
      is_pending: entry.is_pending !== undefined ? entry.is_pending : 1,
      created_at: entry.created_at || new Date().toISOString()
    };
    const req = store.put(item);
    req.onsuccess = () => resolve(item);
    req.onerror = (e) => reject(e);
  });
}

async function deleteOfflineCollectedMoney(depositDate) {
  const db = await getOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('collected_money', 'readwrite');
    const store = tx.objectStore('collected_money');
    const req = store.delete(depositDate);
    req.onsuccess = () => resolve(true);
    req.onerror = (e) => reject(e);
  });
}

async function computeOfflineCollectedMoneyKPIs(startDate = '2026-10-26', endDate = null) {
  if (!endDate) {
    endDate = new Date().toISOString().slice(0, 10);
  }
  const [cmRecords, purchases] = await Promise.all([
    getOfflineCollectedMoney(),
    getOfflinePurchases()
  ]);

  let totalCollected = 0;
  for (const r of cmRecords) {
    const dt = r.deposit_date || r.date;
    if (dt && dt >= startDate && dt <= endDate) {
      totalCollected += parseFloat(r.total_collected || 0);
    }
  }

  let totalStockUsed = 0;
  for (const p of purchases) {
    const dt = p.purchase_date || p.date;
    // If not marked as paid from cash drawer (paid_from_cash == 0 or null), assume paid from collected money pool
    if ((!p.paid_from_cash || parseInt(p.paid_from_cash) === 0) && dt && dt >= startDate && dt <= endDate) {
      totalStockUsed += parseFloat(p.total || 0);
    }
  }

  return {
    total_collected: totalCollected,
    total_stock_used: totalStockUsed,
    remaining_balance: totalCollected - totalStockUsed,
    start_date: startDate,
    end_date: endDate
  };
}

// ============================================================================
// SYNC OUTBOX (OFFLINE QUEUE FOR AUTOMATIC PUSH)
// ============================================================================
async function queueSyncOutbox(type, payload, summary = '', amount = 0) {
  const db = await getOfflineDB();
  const timestamp = new Date().toISOString();

  const outboxItem = {
    type,
    payload,
    summary,
    amount: parseFloat(amount || 0),
    status: 'pending',
    attempts: 0,
    created_at: timestamp
  };

  await new Promise((resolve, reject) => {
    const tx = db.transaction('sync_outbox', 'readwrite');
    const store = tx.objectStore('sync_outbox');
    const req = store.add(outboxItem);
    req.onsuccess = () => resolve(req.result);
    req.onerror = (e) => reject(e);
  });

  await addAuditLog('QUEUE', `Queued for sync: ${summary}`, amount, 'Pending Cloud Push');
  return outboxItem;
}

async function getPendingOutbox() {
  const db = await getOfflineDB();
  return new Promise((resolve) => {
    const tx = db.transaction('sync_outbox', 'readonly');
    const store = tx.objectStore('sync_outbox');
    const req = store.getAll();
    req.onsuccess = () => {
      const items = (req.result || []).filter(x => x.status === 'pending');
      resolve(items);
    };
    req.onerror = () => resolve([]);
  });
}

async function markOutboxSynced(outboxId, type, summary, amount) {
  const db = await getOfflineDB();
  await new Promise((resolve) => {
    const tx = db.transaction('sync_outbox', 'readwrite');
    const store = tx.objectStore('sync_outbox');
    const req = store.delete(outboxId);
    req.onsuccess = () => resolve(true);
    req.onerror = () => resolve(false);
  });
  await addAuditLog('SYNCED', `Cloud synced: ${summary}`, amount, 'Synced to Cloud ✅');
}

// ============================================================================
// AUDIT & RECONCILIATION LOG REPOSITORY
// ============================================================================
async function addAuditLog(actionType, summary, amount = 0, status = 'Recorded') {
  try {
    const db = await getOfflineDB();
    return new Promise((resolve) => {
      const tx = db.transaction('sync_audit_log', 'readwrite');
      const store = tx.objectStore('sync_audit_log');
      const item = {
        action_type: actionType,
        summary,
        amount: parseFloat(amount || 0),
        status,
        timestamp: new Date().toISOString()
      };
      const req = store.add(item);
      req.onsuccess = () => resolve(true);
      req.onerror = () => resolve(false);
    });
  } catch (err) {
    return false;
  }
}

async function getAuditLogs(limit = 100) {
  try {
    const db = await getOfflineDB();
    return new Promise((resolve) => {
      const tx = db.transaction('sync_audit_log', 'readonly');
      const store = tx.objectStore('sync_audit_log');
      const req = store.getAll();
      req.onsuccess = () => {
        const logs = req.result || [];
        logs.sort((a, b) => (b.timestamp || '').localeCompare(a.timestamp || ''));
        resolve(logs.slice(0, limit));
      };
      req.onerror = () => resolve([]);
    });
  } catch (err) {
    return [];
  }
}

async function clearAuditLogs() {
  try {
    const db = await getOfflineDB();
    return new Promise((resolve) => {
      const tx = db.transaction('sync_audit_log', 'readwrite');
      const store = tx.objectStore('sync_audit_log');
      const req = store.clear();
      req.onsuccess = () => resolve(true);
      req.onerror = () => resolve(false);
    });
  } catch (err) {
    return false;
  }
}

// ============================================================================
// COMPUTE INSTANT OFFLINE SUMMARY (100% PHONE STORAGE)
// ============================================================================
async function computeOfflineSummary() {
  const [sales, purchases, prods, outbox] = await Promise.all([
    getOfflineSales(),
    getOfflinePurchases(),
    getOfflineProducts(),
    getPendingOutbox()
  ]);

  let totalSales = 0;
  let totalCash = 0;
  let totalMpesa = 0;
  let highestDay = null;

  for (const s of sales) {
    const tot = parseFloat(s.total || 0);
    totalSales += tot;
    totalCash += parseFloat(s.cash || 0) + parseFloat(s.stock_spent || 0);
    totalMpesa += parseFloat(s.mpesa || 0);

    if (!highestDay || tot > highestDay.total) {
      highestDay = {
        sales_date: s.sales_date,
        cash: parseFloat(s.cash || 0),
        stock_spent: parseFloat(s.stock_spent || 0),
        mpesa: parseFloat(s.mpesa || 0),
        total: tot
      };
    }
  }

  let totalStockBought = 0;
  for (const p of purchases) {
    totalStockBought += parseFloat(p.total || 0);
  }

  return {
    success: true,
    total_sales: totalSales,
    total_cash: totalCash,
    total_mpesa: totalMpesa,
    total_stock_bought_cash: totalStockBought,
    highest_sales_day: highestDay,
    total_products: prods.length,
    pending_updates: outbox.length,
    is_offline: true,
    calculated_at: new Date().toISOString()
  };
}

// ============================================================================
// MERGE CLOUD SERVER DATA INTO LOCAL PHONE STORAGE
// ============================================================================
async function mergeCloudDataIntoLocal(cloudSummary, cloudSales, cloudPurchases, cloudProds, cloudReceipts, cloudCollectedMoney) {
  const db = await getOfflineDB();

  // 1. Merge Products (preserve local pending changes if any)
  if (Array.isArray(cloudProds) && cloudProds.length > 0) {
    const tx = db.transaction('products', 'readwrite');
    const store = tx.objectStore('products');
    for (const p of cloudProds) {
      if (p.name) {
        store.put({
          id: p.id,
          name: p.name.trim(),
          category: p.category || '',
          bp: parseFloat(p.bp || 0),
          sp: parseFloat(p.sp || 0),
          stock: parseFloat(p.stock || 0)
        });
      }
    }
  }

  // 2. Merge Sales
  if (Array.isArray(cloudSales) && cloudSales.length > 0) {
    const tx = db.transaction('sales', 'readwrite');
    const store = tx.objectStore('sales');
    for (const s of cloudSales) {
      const dt = s.sales_date || s.date;
      if (dt) {
        store.put({
          id: s.id,
          sales_date: dt,
          cash: parseFloat(s.cash || 0),
          stock_spent: parseFloat(s.stock_spent || 0),
          mpesa: parseFloat(s.mpesa || 0),
          total: parseFloat(s.total || 0),
          is_pending: 0
        });
      }
    }
  }

  // 3. Merge Purchases
  if (Array.isArray(cloudPurchases) && cloudPurchases.length > 0) {
    const tx = db.transaction('purchases', 'readwrite');
    const store = tx.objectStore('purchases');
    for (const pu of cloudPurchases) {
      if (pu.id) {
        store.put({
          id: pu.id,
          purchase_date: pu.purchase_date || pu.date,
          product_name: pu.product_name || pu.item || '',
          supplier: pu.supplier || '',
          qty: parseFloat(pu.qty || 0),
          bp: parseFloat(pu.bp || 0),
          sp: parseFloat(pu.sp || 0),
          total: parseFloat(pu.total || 0),
          receipt: pu.receipt || '',
          notes: pu.notes || '',
          paid_from_cash: parseInt(pu.paid_from_cash || 0) ? 1 : 0,
          is_pending: 0
        });
      }
    }
  }

  // 4. Merge Receipt Photos
  if (Array.isArray(cloudReceipts) && cloudReceipts.length > 0) {
    const tx = db.transaction('receipt_photos', 'readwrite');
    const store = tx.objectStore('receipt_photos');
    for (const day of cloudReceipts) {
      const photos = day.photos || [];
      for (const ph of photos) {
        if (ph.id) {
          store.put({
            id: ph.id,
            receipt_date: ph.receipt_date || day.date,
            filename: ph.filename || '',
            image_data: ph.image_data || '',
            title: ph.title || '',
            created_at: ph.created_at || '',
            is_pending: 0
          });
        }
      }
    }
  }

  // 5. Merge Collected Money
  if (Array.isArray(cloudCollectedMoney) && cloudCollectedMoney.length > 0) {
    const tx = db.transaction('collected_money', 'readwrite');
    const store = tx.objectStore('collected_money');
    for (const cm of cloudCollectedMoney) {
      const dt = cm.deposit_date || cm.date;
      if (dt) {
        store.put({
          id: cm.id,
          deposit_date: dt,
          cash_collected: parseFloat(cm.cash_collected || 0),
          mpesa_sales: parseFloat(cm.mpesa_sales || 0),
          total_collected: parseFloat(cm.total_collected || 0),
          notes: cm.notes || '',
          is_pending: 0,
          created_at: cm.created_at || new Date().toISOString()
        });
      }
    }
  }

  // Record sync timestamp
  await setOfflineSetting('last_successful_sync', new Date().toISOString());
}
