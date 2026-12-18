# fitbit-to-sheets-gemini
Free, hands-off pipeline syncing Fitbit / Google Health data to Google Sheets via GitHub Actions for AI analysis in Gemini.

# Fitbit / Google Health to Google Sheets (Gemini-Ready)

A 100% free, hands-off automation pipeline that syncs daily Fitbit / Google Health vitals and workout sessions into Google Sheets every night using GitHub Actions—making your personal fitness data instantly queryable inside Gemini.

## Architecture

`Fitbit / Google Health API` → `Python (GitHub Actions Daily Cron)` → `Google Sheets` → `Gemini`

## What Gets Synced
* **`Fitbit_Log` tab:** Daily steps, sleep, calories, resting heart rate, weight, and vitals.
* **`Workouts_Log` tab:** Individual workout sessions (activity type, duration, calories, heart-rate zones, and timestamps).
* **Rolling 7-day catch-up window:** Every nightly run refreshes the last 7 days so missed syncs backfill automatically without duplicating rows.

## Quick Setup (~15 Minutes)

1. **Create your own private copy:** Click **Use this template > Create a new repository** and set visibility to **Private**.
2. **Create a Google Sheet:** Create a blank Google Sheet and copy its **Spreadsheet ID** from the URL (`https://docs.google.com/spreadsheets/d/<SPREADSHEET_ID>/edit`).
3. **Enable Google APIs:**
   * Create a project in [Google Cloud Console](https://console.cloud.google.com/).
   * Enable the **Google Health API** and **Google Sheets API**.
   * Under **Google Auth Platform > Audience**, set Publishing status to **In production** (prevents the 7-day token expiry; verification is not needed for personal single-user use).
   * Create a **Desktop app** OAuth Client ID and download `credentials.json`.
4. **Generate OAuth tokens locally (one-time):**
   ```bash
   pip install -r requirements.txt
   export SPREADSHEET_ID="your-spreadsheet-id-here" # Windows CMD: set SPREADSHEET_ID=your-spreadsheet-id-here
   python sync_fitbit.py
