# Fitbit / Google Health to Google Sheets (Gemini-Ready)

A **100% free, completely hands-off** cloud automation that syncs your daily Fitbit / Google Health vitals and individual workout sessions into Google Sheets every night using GitHub Actions.

Once your data lives in a live Google Sheet, you can keep your laptop turned off for weeks and still open **Gemini** anytime on your phone or browser to ask real questions about your workouts, sleep, weight, and heart-rate trends.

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
- **`Fitbit_Log` tab:** Daily summary metrics (steps, sleep duration, calories burned, resting heart rate, weight, and daily vitals).
- **`Workouts_Log` tab:** Individual exercise sessions (date, start time, workout type, duration, calories, average/max heart rate, and heart-rate zones).
- **Smart 7-Day Rolling Window:** Every nightly run refreshes the **last 7 days** of data. Older rows are left untouched, duplicates are prevented automatically, and delayed Fitbit syncs catch up on their own.

### Cost & Limits
- **GitHub Actions (Private Repo):** 2,000 free minutes/month. This script uses ~30 minutes/month (~1.5% of the free limit).
- **Google Cloud / Health / Sheets APIs:** Free within standard personal usage quotas. No credit card or paid tier required.

---

## Prerequisites

Before you start, make sure you have:
1. A **Fitbit / Google account** synced with Google Health.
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

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and sign in with the Google account linked to your Fitbit and Google Sheet.
2. Click the project dropdown in the top-left bar and click **New Project**.
3. Name it `fitbit-data-sync` (or any name you prefer) and click **Create
