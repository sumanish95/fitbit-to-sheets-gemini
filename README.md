# Fitbit / Google Health to Google Sheets (Gemini-Ready)

A **100% free, completely hands-off** cloud automation that syncs your daily Fitbit / Google Health vitals and individual workout sessions into Google Sheets every night using GitHub Actions.

Once your data lives in a live Google Sheet, you can keep your laptop turned off for weeks and still open **Gemini** anytime on your phone or browser to ask real questions about your workouts, sleep, HRV, and heart-rate trends.

---

## How It Works

~~~text
Fitbit / Google Health API
        │
        ▼
Python Script on GitHub Actions (Free daily cloud runner)
        │
        ▼
Google Sheets (Fitbit_Log & Workouts_Log tabs)
        │
        ▼
Gemini (Ask questions directly against your live sheet)
~~~

### What Gets Synced Automatically
- **`Fitbit_Log` tab:** Daily summary metrics (`Date`, `Steps`, `Total_kcal`, `Active_kcal`, `Active_Zone_Mins`, `Workouts`, `Sleep_hrs`, `Resting_HR_bpm`, `HRV_ms`, and `Last_Synced`).
- **`Workouts_Log` tab:** Individual exercise sessions (`Date`, `Start_Time`, `Workout`, `Duration_min`, `Energy_kcal`, `Avg_HR_bpm`, `Max_HR_bpm`, `Est_Cardio_Load`, `Zone_Mins`, `Light_min`, `Moderate_min`, `Vigorous_min`, `Peak_min`, and `Last_Synced`).
- **Smart 7-Day Rolling Window:** Every nightly run refreshes the **last 7 days** of data. Older rows are left untouched, duplicates are prevented automatically, and delayed Fitbit syncs catch up on their own.

### Cost & Limits
- **GitHub Actions (Private Repo):** 2,000 free minutes/month. This script uses ~30 minutes/month (~1.5% of the free limit).
- **Google Cloud / Health / Sheets APIs:** Free within standard personal usage quotas. No credit card or paid tier required.

---

## Prerequisites

Before you start, make sure you have:
1. A **personal Google account** linked to Fitbit / Google Health *(legacy unmigrated Fitbit-only logins and Google Workspace accounts are not supported by the Google Health API)*.
2. A free **GitHub account**.
3. **Python 3.10+** installed on your computer *(needed only once during initial setup to generate your login tokens—after setup, your computer is never needed again)*.

---

## Step-by-Step Setup Guide (~15–20 Minutes)

### Step 1: Create Your Own Private Copy of This Repo

> **Important:** Your working copy **must be Private**. Never upload secrets or tokens to a public repository.

1. At the top of this page, click the green **Use this template** button and select **Create a new repository**.
2. Give your repository a name (for example, `my-fitbit-sync`).
3. Under **Visibility**, select **Private**.
4. Click **Create repository**.

---

### Step 2: Create Your Target Google Sheet

1. Go to [sheets.new](https://sheets.new) to create a blank Google Sheet.
2. Rename it to whatever you like (for example, `My Fitness Tracker`).
3. Look at the browser URL bar. It will look like this:
   ~~~text
   https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz1234567890/edit
   ~~~
4. Copy the long string between `/d/` and `/edit`. That is your **`SPREADSHEET_ID`**. Keep it handy in a notepad—you will need it in Steps 5 and 6.
   *(You do not need to create the `Fitbit_Log` or `Workouts_Log` tabs manually; the script handles that automatically.)*

---

### Step 3: Set Up Google Cloud & Enable the APIs

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and sign in with the personal Google account linked to your Fitbit and Google Sheet.
2. Click the project dropdown in the top-left bar and click **New Project**.
3. Name it `fitbit-data-sync` (or any name you prefer) and click **Create**.
4. Make sure your new project is selected in the top-left project dropdown.
5. In the top search bar, search for and **Enable** both of these APIs one by one:
   - **Google Health API**
   - **Google Sheets API**

---

### Step 4: Configure OAuth & Prevent 7-Day Token Expiry

By default, new Google Cloud apps stay in "Testing" mode, which forces login tokens to expire every **7 days**. Publishing the app to **In production** removes that 7-day limit so your cloud sync runs indefinitely without manual re-logins.

#### 4A. Fill Out the Branding Page
1. In Google Cloud Console, search for **Google Auth Platform** in the top search bar and open it.
2. In the left sidebar, click **Branding**.
   *(If prompted to get started, enter an App name like `Fitbit Sync`, pick your email for User support email, choose **External** as Audience, and enter your email for Contact information.)*
3. Scroll down to **App domain** and enter placeholder URLs (Google requires these before letting you publish, even for personal scripts):
   - **Application home page:** `https://github.com`
   - **Application privacy policy link:** `https://github.com`
   - *(Leave Terms of service blank and App logo blank.)*
4. Under **Authorised domains**, click **+ Add domain** and type `github.com`.
5. Click **Save** at the bottom.

#### 4B. Add Required Data Access Scopes
1. In the left sidebar of Google Auth Platform, click **Data access**.
2. Click **Add or remove scopes**.
3. Search for and check all **4** of these scopes:
   - `https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly`
   - `https://www.googleapis.com/auth/googlehealth.health_metrics_and_measurements.readonly`
   - `https://www.googleapis.com/auth/googlehealth.sleep.readonly`
   - `https://www.googleapis.com/auth/spreadsheets`
4. Click **Update**, then click **Save** at the bottom of the page.

#### 4C. Switch Publishing Status to "In Production"
1. In the left sidebar of Google Auth Platform, click **Audience**.
2. Under **Publishing status**, click **Publish app** and click **Confirm**.
3. You will see a yellow notice saying *"Your app requires verification."* **Ignore this completely.** Because you are the only person using this app, you do **not** need to submit it to Google for verification.

#### 4D. Download Your OAuth Client File (`credentials.json`)
1. In the left sidebar, click **Clients**.
2. Click **+ Create client**.
3. Set **Application type** to **Desktop app** and name it `Fitbit Sync Desktop`.
4. Click **Create**.
5. Click **Download JSON** in the confirmation popup.
6. Rename the downloaded file to **`credentials.json`**.

---

### Step 5: Generate Your OAuth Tokens Locally (One-Time Only)

Because Google requires a browser login screen the very first time you grant permission, you will run the script **once** on your computer to generate two separate token files (`token_health.json` and `token_sheets.json`). *(Google Health API requires Health scopes to be authorized separately from non-Health scopes like Sheets.)*

1. Create a folder on your computer (for example, `fitbit_sync`).
2. Download **`sync_fitbit.py`** and **`requirements.txt`** from your GitHub repo into that folder, and place your **`credentials.json`** file in the same folder.
3. Open a terminal (**Command Prompt** on Windows, or **Terminal** on macOS/Linux) inside that folder.
4. Create a virtual environment and install dependencies:

   **Windows (Command Prompt):**
   ~~~bat
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ~~~

   **macOS / Linux:**
   ~~~bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ~~~

5. Set your `SPREADSHEET_ID` environment variable (replace `YOUR_ID_HERE` with the ID from Step 2) and run the script:

   **Windows (Command Prompt):**
   ~~~bat
   set SPREADSHEET_ID=YOUR_ID_HERE
   python sync_fitbit.py
   ~~~

   **Windows (PowerShell):**
   ~~~powershell
   $env:SPREADSHEET_ID="YOUR_ID_HERE"
   python sync_fitbit.py
   ~~~

   **macOS / Linux:**
   ~~~bash
   export SPREADSHEET_ID="YOUR_ID_HERE"
   python3 sync_fitbit.py
   ~~~

6. **Approve both browser prompts:**
   - Your browser will open **twice**: first to authorize **Google Health**, and a few seconds later to authorize **Google Sheets**.
   - Because your personal app is unverified, Google will show a warning screen (*"Google hasn't verified this app"*). Click **Advanced** → **Go to Fitbit Sync (unsafe)** → **Continue** and allow the requested permissions.
7. Once the script finishes, check your folder. You should now see two newly created files:
   - `token_health.json`
   - `token_sheets.json`
8. Check your Google Sheet—your last 7 days of Fitbit data and workouts should already be populated!

---

### Step 6: Store Your Credentials Safely in GitHub Secrets

Now we hand the job over to GitHub's free cloud servers using encrypted secrets.

1. Open your **private** GitHub repository in your browser.
2. Click the **Settings** tab at the top.
3. In the left sidebar, go to **Secrets and variables** → **Actions**.
4. Click **New repository secret** and add these **4 secrets** one by one:

   | Secret Name | Value to Paste |
   | :--- | :--- |
   | `SPREADSHEET_ID` | Your Google Sheet ID from Step 2 |
   | `CREDENTIALS_JSON` | Open `credentials.json` in Notepad/TextEdit, select all (`Ctrl+A`), copy, and paste the full text |
   | `TOKEN_HEALTH_JSON` | Full text contents of `token_health.json` |
   | `TOKEN_SHEETS_JSON` | Full text contents of `token_sheets.json` |

> **Never upload** `credentials.json`, `token_health.json`, or `token_sheets.json` as files into your repository. Store them strictly in GitHub Secrets.

---

### Step 7: Turn On & Test Your Daily Cloud Sync

1. *(Optional — Change Timezone / Schedule):* Open `.github/workflows/daily_sync.yml` in your private repo and click the pencil icon to edit:
   - By default, it runs daily at **10:30 PM IST (`17:00 UTC`)** with `TZ: Asia/Kolkata`.
   - Update `cron:` (in UTC time) and `TZ:` to match your local timezone (e.g., `America/New_York`, `Europe/London`, `Asia/Singapore`), then commit.
2. Click the **Actions** tab at the top of your repository.
   *(If prompted that workflows are disabled, click the green button to enable them.)*
3. In the left sidebar, click **Daily Fitbit to Google Sheets Sync**.
4. Click the **Run workflow** dropdown on the right → click the green **Run workflow** button.
5. Wait ~25–30 seconds and refresh the page. You should see a **green checkmark** next to the run.
6. Open your Google Sheet and check the **`Last_Synced`** column—it will reflect the fresh timestamp from GitHub's cloud server.

You are completely done! You can shut down your computer—your Google Sheet will now update itself automatically every night. Keep your local `fitbit_sync` folder safely on your PC as a backup in case you ever want to run a historical backfill later.

---

## Asking Gemini Questions About Your Data

Once your Google Sheet is syncing daily, make sure the **Google Workspace** extension is enabled in Gemini, then ask prompts like:
- *"Check my fitness Google Sheet and summarize my strength training consistency over the last 30 days."*
- *"Compare my average sleep duration with my workout calories and max heart rate this month."*
- *"Plot my weekly Resting HR and HRV trend vs. daily step count from `Fitbit_Log`."*

---

## Optional: Backfilling Older Historical Data

The daily cloud job only syncs the last 7 days to keep runs fast. If you want to pull several months of older Fitbit history into your sheet, run the script once locally with the `--start` flag:

~~~bash
python sync_fitbit.py --start 2026-01-01
~~~

---

## Troubleshooting & FAQ

- **Why did only the bottom ~7 days update in `Last_Synced`?**
  That's expected. The script refreshes a rolling 7-day window on every run so older historical rows remain intact and API calls stay fast.
- **Why did Google show an "unverified app" warning during login?**
  You created this OAuth app inside your own Google Cloud project for personal use only. Clicking **Advanced → Go to app (unsafe)** only grants your own script permission to access your own account.
- **What if GitHub delays the scheduled run slightly?**
  GitHub Actions cron jobs can occasionally run 10–30 minutes late during peak load. Because the script always syncs the last 7 days, no data is ever missed even if a run slips past midnight.
- **Do my tokens expire?**
  As long as your app stays **In production** and the daily GitHub Action runs (keeping the OAuth client active at least once every 6 months), your refresh tokens stay valid indefinitely. If you ever manually revoke access, simply delete the two local `token_*.json` files, re-run Step 5, and update `TOKEN_HEALTH_JSON` and `TOKEN_SHEETS_JSON` in GitHub Secrets.

---

## Security Notice

- Always keep your personal working repository **Private**.
- Never commit `credentials.json`, `token_health.json`, `token_sheets.json`, or `.env` files to Git (`.gitignore` in this repo blocks them by default).

## License

MIT License — free to use, modify, and share.
