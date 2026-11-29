# Neema Shop Mobile Application — Installation & User Guide

The native Android mobile application has been built and packaged for **Neema Shop**. It includes full offline support, on-device database storage, automatic background data sync, and a single-button OTA logic updater.

---

## 📱 APK File Location

Your ready-to-install Android package is available at:
* **Direct File**: `NeemaShop-Mobile-v1.1.apk` *(in your project root: `c:\Users\alpha\my-projects\neema-shop\NeemaShop-Mobile-v1.1.apk`)*
* **Mobile Directory Copy**: `c:\Users\alpha\my-projects\neema-shop\mobile\NeemaShop-Mobile-v1.1.apk`
* **File Size**: ~4.77 MB

---

## 🚀 How to Install on Your Android Phone

### Method 1: Transfer File to Phone (Easiest & Fastest)
1. **Send the APK to your phone** using any of these methods:
   - **USB Cable**: Plug your phone into your PC, copy `NeemaShop-Mobile-v1.1.apk` into your phone's **Downloads** folder.
   - **WhatsApp**: Send the `NeemaShop-Mobile-v1.1.apk` file to yourself on WhatsApp Web and download it on your phone.
   - **Google Drive / Email**: Upload `NeemaShop-Mobile-v1.1.apk` to Google Drive or email it as an attachment, then open and download it on your phone.
2. On your phone, open your **Files** / **Downloads** app and tap on **`NeemaShop-Mobile-v1.1.apk`**.
3. If Android prompts: *"For your security, your phone is not allowed to install unknown apps from this source"*:
   - Tap **Settings**
   - Toggle **Allow from this source** to **ON**
   - Press the Back button
4. Tap **Install**.
5. Once installation finishes, tap **Open**. The Royal Blue **Neema Shop** app is now installed on your phone!

---

### Method 2: Open and Run with Android Studio
1. Double-click `mobile/open_in_android_studio.bat` (or open the `mobile/android` folder in Android Studio).
2. Connect your Android phone to your PC with a USB cable (with USB Debugging turned ON).
3. Click the green **Run (▶️)** button in Android Studio.
4. Android Studio will install and launch the app directly onto your phone.

---

## ⚙️ Initial Setup (Connecting to PythonAnywhere)

1. Open **Neema Shop** on your phone.
2. Tap the hamburger menu `[☰]` at the top left to open the slide-out navigation drawer.
3. Tap **🔄 Update App**.
4. In the **PythonAnywhere Cloud URL** box, enter your server URL:
   ```
   https://<your-username>.pythonanywhere.com
   ```
   *(Or keep `http://localhost:5000` / `http://192.168.x.x:5000` if testing locally).*
5. Tap **Save URL**.

---

## 🌟 Key Features Built for You

### 1. 100% Offline Mode & Phone-Storage Autonomy
- **All Data Stored Locally**: All products, sales, purchases, and receipt records live inside your phone's local storage.
- **Works with Zero Internet**: You can search items, view prices, review sales graphs, and record transactions even in airplane mode.
- **Instant UI**: Recording a daily sale or receiving inbound stock updates your local tables and calculations in 0.1 seconds.

### 2. Automatic Background Data Sync (Sales & Stock)
- **Zero manual sync buttons needed for data**: Whenever your phone connects to Wi-Fi or cellular data, pending offline records automatically push to PythonAnywhere.
- When your desktop PC runs, it pulls these updates into its database and pushes any new products back to PythonAnywhere.

### 3. Single-Button "Update" Tab (Code & Logic Updates)
- When you update calculations, tweak rules, or fix bugs in `app.js` or `style.css` on PythonAnywhere:
  1. Open the phone app $\rightarrow$ Open Drawer $\rightarrow$ Tap **🔄 Update App**.
  2. Tap the big button: **`[ 🚀 Check for & Install Latest Logic ]`**.
  3. The phone checks PythonAnywhere, downloads the updated files, and reloads in 2 seconds.
  4. **You never have to rebuild or reinstall an APK for code/logic changes!**

### 4. 🏦 Collected Money & Stock Funding
- **Total Money Collected**: Cumulative pool of drawer cash collected + daily M-Pesa sales.
- **Stock Attribution**: Any stock purchase not marked as paid directly from daily sales drawer cash (`paid_from_cash == 0`) is automatically deducted from the Collected Money pool.
- **Auto M-Pesa with Manual Override**: When entering a date, the day's M-Pesa sales are auto-populated from Daily Sales, but remain fully editable.
- **Remaining Balance**: Live calculation of `Total Money Collected - Total Money Used for Stock`.

### 5. Discrepancy & Audit Reconciliation Log
- At the bottom of the **Update App** tab, you have a chronological audit table of every transaction recorded on the phone with exact timestamps and sync statuses (`Synced to Cloud ✅` vs `Offline Stored ⏳`).
- If the desktop database ever has a discrepancy with the phone, check this table to immediately identify what was entered, when, and whether it synced.

---

## 🛠️ How to Rebuild the APK in the Future (Optional)
If you ever want to rebuild a fresh APK after native changes:
- Double-click `mobile/build_apk.bat`.
- It will automatically sync assets and run Gradle to build a new `NeemaShop-Mobile-v1.1.apk`.

