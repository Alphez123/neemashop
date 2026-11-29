# How to Deploy Neema Shop PWA to PythonAnywhere (Free Tier)

This guide takes 3 to 5 minutes to set up your free 24/7 cloud server for the Neema Shop PWA.

---

### Step 1: Create a Free Account
1. Go to [pythonanywhere.com](https://www.pythonanywhere.com) and click **"Pricing & signup"**.
2. Click **"Create a Beginner account"** (100% free, no credit card required).
3. Choose a username (e.g. `neemashop` or your name). Your PWA address will be:
   `https://<your-username>.pythonanywhere.com`

---

### Step 2: Upload the `pwa` Directory
1. On your computer, open `c:\Users\alpha\my-projects\neema-shop\`.
2. Zip the `pwa` folder into `pwa.zip` (Right-click `pwa` $\rightarrow$ Send to $\rightarrow$ Compressed (zipped) folder).
3. On PythonAnywhere:
   - Go to the **"Files"** tab.
   - Click the **"Upload a file"** button and upload `pwa.zip`.
   - Open a **"Bash console"** on PythonAnywhere and run:
     ```bash
     unzip -o pwa.zip
     pip install Flask
     ```

---

### Step 3: Configure the Web App
1. Go to the **"Web"** tab on PythonAnywhere.
2. Click **"Add a new web app"**.
3. Choose:
   - Framework: **Manual configuration** (or Flask)
   - Python version: **Python 3.10** (or 3.11)
4. Under the **Code** section:
   - **Source code**: `/home/<your-username>/pwa`
   - **Working directory**: `/home/<your-username>/pwa`
   - Click on the **WSGI configuration file** link (e.g. `/var/www/<your-username>_pythonanywhere_com_wsgi.py`).
5. Replace everything in the WSGI file with:
   ```python
   import sys
   import os

   project_home = '/home/neemashop/pwa'
   if project_home not in sys.path:
       sys.path.insert(0, project_home)

   from app import app as application
   ```
   *(Replace `<your-username>` with your actual PythonAnywhere username)*.
6. Click the blue **"Save"** button at the top right of the editor.

---

### Step 4: Enable HTTPS & Static Files
1. Back on the **"Web"** tab:
   - Under **Security**: Make sure **"Force HTTPS"** is toggled **ON**.
   - Under **Static files**:
     - URL: `/static/`
     - Directory: `/home/neemashop/pwa/static`
2. Scroll to the top and click the green **"Reload <your-username>.pythonanywhere.com"** button!

---

### Step 5: Test & Install on Phone
1. Open your phone's browser (Safari or Chrome) and visit:
   `https://<your-username>.pythonanywhere.com`
2. You will see your Neema Shop PWA with all 6 tabs!
3. Tap the browser menu and select **"Add to Home Screen"** or **"Install App"**. It will now appear as an app icon on your phone!

---

### Step 6: Connect with Desktop App
1. Open your Neema Shop desktop app on your PC.
2. Click the new **"🌐 Cloud & PWA Sync"** tab in the sidebar.
3. Under **Server Configuration**:
   - Change `http://localhost:5000` to `https://<your-username>.pythonanywhere.com`
   - Keep the default Sync Secret Token: `neema_secret_token_789`
   - Click **Save Settings** & **Test Connection**.
4. Click **"🚀 Push Store Info to PWA"** to upload your current products and prices!
5. Whenever someone adds daily sales or stock on mobile, open your desktop app and click **"📥 Update from PWA"** to automatically pull and save them!
