# 🛍️ Neema Shop Desktop Application

Modern, offline-first Windows desktop retail, inventory, and point-of-sale management system built with Python, PySide6, and SQLite.

---

## 🚀 Quick Launch with NPM

To run the desktop application:

```bash
npm start
```

### First-Time Dependency Installation:
```bash
npm run setup
# or: pip install -r requirements.txt
```

---

## ✨ Features & Architecture

### 1. 🖼️ Hovering Transparent Splash Screen
- Frameless **360px × 360px** centered floating splash card with a clean white background.
- Emulates modern enterprise desktop software (PowerPoint, Android Studio, WPS Office).
- Displays live loading status indicators before smoothly handing over to the application.

### 2. 🔐 Local Security Authentication
- **100% Local Authentication**: No third-party lock-in; stored locally in SQLite (`data/neema_shop.db`).
- **First-Time Users**: Seamless administrator onboarding form requesting Username, Email, and Password.
- **Returning Users**: Opens clean login screen with Username and Password with auto-focus.

### 3. 🔄 Software Update Center (Ctrl + U)
- Dedicated sidebar tab titled **"Update"**.
- Displays current installed version vs latest remote version from PythonAnywhere.
- **"What's New" List**: Formatted release notes detailing updates and improvements.
- **Refresh Button**: On-demand check for new releases.
- **Smart Action Button**: Displays `Already up to date` when current, or `Update Now` when a new build is released.

### 4. ⚙️ Developer Configuration Files
- `version.json`: Stores the current version (`"version": "1.0.0"`) and `"whats_new"` release notes list.
- `config.json`: Developer configuration containing the PythonAnywhere cloud sync URL (`"server_url"`), secret tokens, and preferences.

### 5. 📊 Complete Retail Operations
- Aggregate Daily Sales (Cash + M-Pesa automatic combined calculations).
- "Collected Money" reconciliation drawer with date-range filters.
- Product & Stock Inventory with Pack/Unit conversions and Reorder alerts.
- Purchase batches, supplier tracking, and PDF/image receipt attachments.
- Interactive Analytics, Loans & Capital, and Cloud PWA Sync.

---

## 🛠️ Developer Scripts

| Command | Action |
|---|---|
| `npm start` | Launches the desktop app via `launcher.js` |
| `npm run desktop` | Directly launches `python main.py` |
| `npm run build` | Compiles standalone Windows package into `dist/` |
| `npm run pwa` | Launches the local PWA Flask server |
| `npm run setup` | Installs Python dependencies from `requirements.txt` |
