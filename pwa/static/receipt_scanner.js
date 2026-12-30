/**
 * Modular AI Receipt Scanner & Purchase Extractor for Neema Shop PWA.
 */
(function () {
  const modal = document.getElementById('scanReceiptModal');
  if (!modal) return;

  const openBtn = document.getElementById('openScanReceiptBtn');
  const closeBtn = document.getElementById('closeScanReceiptBtn');
  const fileInput = document.getElementById('scanReceiptFileInput');
  const previewWrap = document.getElementById('scanPreviewWrap');
  const previewImg = document.getElementById('scanPreviewImg');
  const rotateBtn = document.getElementById('btnRotateReceipt');
  const retakeBtn = document.getElementById('btnRetakeReceipt');
  const processBtn = document.getElementById('btnProcessReceipt');
  const loadingMsg = document.getElementById('scanLoadingMsg');
  const errorMsg = document.getElementById('scanErrorMsg');
  const stepUpload = document.getElementById('scanStepUpload');
  const stepReview = document.getElementById('scanStepReview');
  const reviewBody = document.getElementById('scanReviewBody');
  const reviewDate = document.getElementById('scanReviewDate');
  const reviewSupplier = document.getElementById('scanReviewSupplier');
  const detectedTotalEl = document.getElementById('scanDetectedTotal');
  const grandTotalEl = document.getElementById('scanGrandTotal');
  const discrepancyEl = document.getElementById('scanDiscrepancyBadge');
  const paidCashChk = document.getElementById('scanPaidFromCash');
  const backBtn = document.getElementById('btnScanBack');
  const confirmBtn = document.getElementById('btnConfirmScanPurchases');

  let currentDataUrl = '';
  let detectedTotal = 0;
  let scannedItems = [];
  let submissionId = '';

  function showError(msg) {
    errorMsg.textContent = msg;
    errorMsg.classList.remove('hidden');
  }

  function clearError() {
    errorMsg.textContent = '';
    errorMsg.classList.add('hidden');
  }

  function resetModal() {
    clearError();
    currentDataUrl = '';
    scannedItems = [];
    detectedTotal = 0;
    submissionId = '';
    fileInput.value = '';
    previewWrap.classList.add('hidden');
    loadingMsg.classList.add('hidden');
    stepReview.classList.add('hidden');
    stepUpload.classList.remove('hidden');
  }

  if (openBtn) openBtn.addEventListener('click', () => { resetModal(); modal.classList.remove('hidden'); });
  if (closeBtn) closeBtn.addEventListener('click', () => modal.classList.add('hidden'));

  fileInput.addEventListener('change', (e) => {
    const file = e.target.files && e.target.files[0];
    if (!file) return;
    clearError();
    const reader = new FileReader();
    reader.onload = (ev) => {
      currentDataUrl = ev.target.result;
      previewImg.src = currentDataUrl;
      previewWrap.classList.remove('hidden');
    };
    reader.readAsDataURL(file);
  });

  retakeBtn.addEventListener('click', () => fileInput.click());

  rotateBtn.addEventListener('click', () => {
    if (!currentDataUrl) return;
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = img.height;
      canvas.height = img.width;
      const ctx = canvas.getContext('2d');
      ctx.translate(canvas.width / 2, canvas.height / 2);
      ctx.rotate(Math.PI / 2);
      ctx.drawImage(img, -img.width / 2, -img.height / 2);
      currentDataUrl = canvas.toDataURL('image/jpeg', 0.88);
      previewImg.src = currentDataUrl;
    };
    img.src = currentDataUrl;
  });

  processBtn.addEventListener('click', async () => {
    if (!currentDataUrl) return;
    clearError();
    loadingMsg.classList.remove('hidden');
    processBtn.disabled = true;

    try {
      const token = (window.STATE && window.STATE.authToken) || sessionStorage.getItem('pwa_auth_token') || 'pwa_session_auth_ok';
      const resp = await fetch('/api/receipts/scan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
        body: JSON.stringify({ image_base64: currentDataUrl, filename: 'receipt.jpg', auth_token: token })
      });
      const rawText = await resp.text();
      let data = {};
      try { data = JSON.parse(rawText); } catch (_) {}
      if (!resp.ok || !data.success) {
        showError(data.error || `Failed to scan receipt (HTTP ${resp.status}).`);
        return;
      }

      reviewDate.value = data.purchase_date || new Date().toISOString().slice(0, 10);
      reviewSupplier.value = data.supplier || '';
      detectedTotal = Number(data.receipt_total || 0);
      detectedTotalEl.textContent = `KSh ${detectedTotal.toLocaleString(undefined, { minimumFractionDigits: 2 })}`;
      scannedItems = data.items || [];
      submissionId = `scan_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;

      renderReviewTable();
      stepUpload.classList.add('hidden');
      stepReview.classList.remove('hidden');
    } catch (err) {
      showError(`Network error: ${err.message}`);
    } finally {
      loadingMsg.classList.add('hidden');
      processBtn.disabled = false;
    }
  });

  function updateTotals() {
    const grand = scannedItems.reduce((sum, it) => sum + Number(it.total || 0), 0);
    grandTotalEl.textContent = `KSh ${grand.toLocaleString(undefined, { minimumFractionDigits: 2 })}`;
    if (detectedTotal > 0 && Math.abs(grand - detectedTotal) > 1) {
      const diff = grand - detectedTotal;
      discrepancyEl.textContent = `⚠️ Discrepancy of KSh ${diff.toFixed(2)} vs receipt total`;
      discrepancyEl.classList.remove('hidden');
    } else {
      discrepancyEl.classList.add('hidden');
    }
  }

  function renderReviewTable() {
    reviewBody.innerHTML = '';
    const existingNames = (window.STATE && Array.isArray(window.STATE.products))
      ? window.STATE.products.map(p => p.name)
      : [];

    scannedItems.forEach((item, idx) => {
      const tr = document.createElement('tr');
      const displayName = item.is_matched ? item.matched_product_name : item.extracted_name;
      const badge = item.is_matched
        ? '<span style="color:#059669;font-size:10px;font-weight:700;">✓ Matched</span>'
        : '<span style="color:#d97706;font-size:10px;font-weight:700;">⚠ Unmatched (will create or pick)</span>';

      tr.innerHTML = `
        <td>
          <input type="text" list="productListDatalist" class="form-input scan-name" data-idx="${idx}" value="${displayName.replace(/"/g, '&quot;')}" style="padding:4px 6px;font-size:12px;" />
          <div>${badge}</div>
        </td>
        <td><input type="number" step="0.5" min="0" class="form-input scan-qty" data-idx="${idx}" value="${item.qty}" style="padding:4px 6px;font-size:12px;" /></td>
        <td><input type="number" step="0.01" min="0" class="form-input scan-bp" data-idx="${idx}" value="${item.unit_price}" style="padding:4px 6px;font-size:12px;" /></td>
        <td><input type="number" step="0.01" min="0" class="form-input scan-tot" data-idx="${idx}" value="${item.total}" style="padding:4px 6px;font-size:12px;" /></td>
        <td><button type="button" class="btn-del-photo scan-del" data-idx="${idx}" style="padding:2px 6px;">✕</button></td>
      `;
      reviewBody.appendChild(tr);
    });

    reviewBody.querySelectorAll('.scan-name').forEach(el => el.addEventListener('input', (e) => {
      const i = Number(e.target.dataset.idx);
      scannedItems[i].matched_product_name = e.target.value;
      scannedItems[i].extracted_name = e.target.value;
      scannedItems[i].is_matched = existingNames.some(n => n.toLowerCase() === e.target.value.trim().toLowerCase());
    }));

    reviewBody.querySelectorAll('.scan-qty, .scan-bp').forEach(el => el.addEventListener('input', (e) => {
      const i = Number(e.target.dataset.idx);
      const q = Number(reviewBody.querySelector(`.scan-qty[data-idx="${i}"]`).value || 0);
      const bp = Number(reviewBody.querySelector(`.scan-bp[data-idx="${i}"]`).value || 0);
      scannedItems[i].qty = q;
      scannedItems[i].unit_price = bp;
      scannedItems[i].total = Math.round(q * bp * 100) / 100;
      reviewBody.querySelector(`.scan-tot[data-idx="${i}"]`).value = scannedItems[i].total;
      updateTotals();
    }));

    reviewBody.querySelectorAll('.scan-tot').forEach(el => el.addEventListener('input', (e) => {
      const i = Number(e.target.dataset.idx);
      scannedItems[i].total = Number(e.target.value || 0);
      updateTotals();
    }));

    reviewBody.querySelectorAll('.scan-del').forEach(el => el.addEventListener('click', (e) => {
      const i = Number(e.target.dataset.idx);
      scannedItems.splice(i, 1);
      renderReviewTable();
    }));

    updateTotals();
  }

  backBtn.addEventListener('click', () => {
    stepReview.classList.add('hidden');
    stepUpload.classList.remove('hidden');
  });

  confirmBtn.addEventListener('click', async () => {
    if (!scannedItems.length) {
      showError('No items to save.');
      return;
    }
    clearError();
    confirmBtn.disabled = true;
    try {
      const token = (window.STATE && window.STATE.authToken) || sessionStorage.getItem('pwa_auth_token') || 'pwa_session_auth_ok';
      const payload = {
        submission_id: submissionId,
        date: reviewDate.value,
        supplier: reviewSupplier.value.trim(),
        paid_from_cash: paidCashChk.checked ? 1 : 0,
        auth_token: token,
        items: scannedItems.map(it => ({
          product_name: (it.is_matched ? it.matched_product_name : it.extracted_name).trim(),
          qty: Number(it.qty || 0),
          bp: Number(it.unit_price || 0),
          total: Number(it.total || 0),
          notes: 'Scanned Receipt'
        }))
      };
      const resp = await fetch('/api/purchases/batch', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
        body: JSON.stringify(payload)
      });
      const data = await resp.json();
      if (!resp.ok || !data.success) {
        showError(data.error || 'Failed to save purchases.');
        return;
      }
      modal.classList.add('hidden');
      if (typeof window.loadAllData === 'function') window.loadAllData();
      alert(`Saved ${data.saved_count} purchase item(s) from receipt!`);
    } catch (err) {
      showError(`Save error: ${err.message}`);
    } finally {
      confirmBtn.disabled = false;
    }
  });
})();
