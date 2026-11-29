/**
 * NEEMA SHOP MOBILE - OVER-THE-AIR (OTA) LIVE LOGIC UPDATER
 * Allows instant single-button code/logic updates from PythonAnywhere
 * without needing to rebuild or reinstall the Android APK!
 */

const OTA_APP_VERSION = "v_1.1.0_native";

async function checkForLogicUpdate(forceUpdate = false) {
  const statusEl = document.getElementById('otaStatusMessage');
  const btnUpdate = document.getElementById('btnCheckOtaUpdate');
  const versionEl = document.getElementById('otaInstalledVersion');

  if (statusEl) {
    statusEl.innerHTML = '<span class="loading-spinner"></span> Checking PythonAnywhere server for latest logic...';
    statusEl.className = 'status-msg info';
  }
  if (btnUpdate) {
    btnUpdate.disabled = true;
  }

  try {
    const serverUrl = (await getOfflineSetting('server_url', '')) || window.location.origin;
    const cleanUrl = serverUrl.replace(/\/+$/, '');

    // 1. Fetch server version information
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 8000);

    const res = await fetch(`${cleanUrl}/api/app/version`, {
      signal: controller.signal,
      headers: { 'Cache-Control': 'no-cache' }
    });
    clearTimeout(timeoutId);

    if (!res.ok) {
      throw new Error(`Server returned HTTP ${res.status}`);
    }

    const data = await res.json();
    const serverVer = data.version || `v_${data.updated_at || Date.now()}`;
    const installedVer = localStorage.getItem('ota_installed_version') || OTA_APP_VERSION;

    if (!forceUpdate && installedVer === serverVer) {
      if (statusEl) {
        statusEl.innerHTML = `✅ <b>You're on the latest logic!</b><br>Installed Version: <code>${installedVer}</code>. No updates needed.`;
        statusEl.className = 'status-msg success';
      }
      if (versionEl) versionEl.textContent = installedVer;
      if (btnUpdate) btnUpdate.disabled = false;
      return;
    }

    // 2. Newer version found or forced: Download fresh app.js and style.css
    if (statusEl) {
      statusEl.innerHTML = `<span class="loading-spinner"></span> Downloading newest logic bundle (<code>${serverVer}</code>)...`;
      statusEl.className = 'status-msg info';
    }

    const [jsRes, cssRes] = await Promise.all([
      fetch(`${cleanUrl}/app.js?v=${Date.now()}`),
      fetch(`${cleanUrl}/style.css?v=${Date.now()}`)
    ]);

    if (!jsRes.ok || !cssRes.ok) {
      throw new Error('Failed to download logic files from server.');
    }

    const newJsCode = await jsRes.text();
    const newCssCode = await cssRes.text();

    if (newJsCode.length < 500) {
      throw new Error('Downloaded file was too short or invalid.');
    }

    // 3. Save into persistent phone storage
    localStorage.setItem('ota_cached_app_js', newJsCode);
    localStorage.setItem('ota_cached_style_css', newCssCode);
    localStorage.setItem('ota_installed_version', serverVer);
    localStorage.setItem('ota_last_updated', new Date().toISOString());

    await addAuditLog('OTA_UPDATE', `Updated app logic to ${serverVer}`, 0, 'Success ✅');

    if (statusEl) {
      statusEl.innerHTML = `🎉 <b>Logic Updated Successfully!</b><br>Reloading application with new logic in 2 seconds...`;
      statusEl.className = 'status-msg success';
    }

    setTimeout(() => {
      window.location.reload();
    }, 1800);

  } catch (err) {
    console.error('[OTA] Update failed:', err);
    if (statusEl) {
      statusEl.innerHTML = `❌ <b>Update Check Failed:</b> ${err.message || 'Could not connect to PythonAnywhere'}. Make sure your phone is online and Server URL is correct.`;
      statusEl.className = 'status-msg error';
    }
    if (btnUpdate) btnUpdate.disabled = false;
  }
}

// Check and inject any downloaded OTA code at app launch
function applyCachedOtaBundle() {
  const cachedCss = localStorage.getItem('ota_cached_style_css');
  if (cachedCss) {
    const styleEl = document.createElement('style');
    styleEl.id = 'ota-dynamic-styles';
    styleEl.textContent = cachedCss;
    document.head.appendChild(styleEl);
  }
}

