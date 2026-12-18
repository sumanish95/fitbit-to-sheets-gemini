import argparse
import os
import sys
from datetime import date, datetime, timedelta
import requests
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# --- Configuration ---
SPREADSHEET_ID = os.environ.get("SPREADSHEET_ID", "").strip()
DAILY_SHEET_NAME = "Fitbit_Log"
WORKOUTS_SHEET_NAME = "Workouts_Log"
DEFAULT_DAYS_TO_SYNC = 7  # Rolling window used for daily scheduled runs

HEALTH_SCOPES = [
    "https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly",
    "https://www.googleapis.com/auth/googlehealth.health_metrics_and_measurements.readonly",
    "https://www.googleapis.com/auth/googlehealth.sleep.readonly",
]
SHEETS_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
]

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CREDENTIALS_FILE = os.path.join(BASE_DIR, "credentials.json")
HEALTH_TOKEN_FILE = os.path.join(BASE_DIR, "token_health.json")
SHEETS_TOKEN_FILE = os.path.join(BASE_DIR, "token_sheets.json")
HEALTH_API_BASE = "https://health.googleapis.com/v4/users/me/dataTypes"


def get_credentials(token_file, scopes, label):
    creds = None
    if os.path.exists(token_file):
        creds = Credentials.from_authorized_user_file(token_file, scopes)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                raise FileNotFoundError(
                    f"Missing '{CREDENTIALS_FILE}'. Download your OAuth Desktop client JSON "
                    "from Google Cloud Console and save it as credentials.json."
                )
            print(f"\nAuthorizing {label} in your browser...")
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, scopes)
            creds = flow.run_local_server(port=0)
        with open(token_file, "w", encoding="utf-8") as token:
            token.write(creds.to_json())
    return creds


def fmt_civil_date(d_obj):
    return f"{d_obj['year']:04d}-{d_obj['month']:02d}-{d_obj['day']:02d}"


def dur_to_mins(dur_raw):
    if not dur_raw:
        return 0
    return round(float(str(dur_raw).rstrip("s")) / 60, 1)


def parse_session_local_dt(interval, use_end=False):
    civil_key = "civilEndTime" if use_end else "civilStartTime"
    if civil_key in interval and "date" in interval[civil_key]:
        d = interval[civil_key]["date"]
        t = interval[civil_key].get("time", {})
        d_str = fmt_civil_date(d)
        t_str = f"{t.get('hours', 0):02d}:{t.get('minutes', 0):02d}"
        return d_str, t_str

    ts_key = "endTime" if use_end else "startTime"
    offset_key = "endUtcOffset" if use_end else "startUtcOffset"
    ts_str = interval.get(ts_key)
    if not ts_str:
        return None, ""

    dt_utc = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    offset_raw = interval.get(offset_key, "0s")
    offset_sec = int(float(str(offset_raw).rstrip("s"))) if offset_raw else 0
    local_dt = dt_utc + timedelta(seconds=offset_sec)
    return local_dt.date().isoformat(), local_dt.strftime("%H:%M")


def check_response(resp):
    if not resp.ok:
        print(f"API Error {resp.status_code}: {resp.text}")
        resp.raise_for_status()


def fetch_daily_rollup(headers, data_type, start_date, end_date_exclusive, chunk_days=85):
    url = f"{HEALTH_API_BASE}/{data_type}/dataPoints:dailyRollUp"
    points = []
    chunk_start = start_date
    while chunk_start < end_date_exclusive:
        chunk_end = min(chunk_start + timedelta(days=chunk_days), end_date_exclusive)
        body = {
            "range": {
                "start": {"date": {"year": chunk_start.year, "month": chunk_start.month, "day": chunk_start.day}},
                "end": {"date": {"year": chunk_end.year, "month": chunk_end.month, "day": chunk_end.day}},
            },
            "windowSizeDays": 1,
        }
        while True:
            resp = requests.post(url, headers=headers, json=body, timeout=30)
            check_response(resp)
            data = resp.json()
            points.extend(data.get("rollupDataPoints", []))
            next_token = data.get("nextPageToken")
            if not next_token:
                break
            body["pageToken"] = next_token
        chunk_start = chunk_end
    return points


def fetch_reconciled(headers, data_type, filter_expr):
    url = f"{HEALTH_API_BASE}/{data_type}/dataPoints:reconcile"
    params = {"filter": filter_expr}
    points = []
    while True:
        resp = requests.get(url, headers=headers, params=params, timeout=30)
        check_response(resp)
        data = resp.json()
        points.extend(data.get("dataPoints", []))
        next_token = data.get("nextPageToken")
        if not next_token:
            break
        params["pageToken"] = next_token
    return points


def fetch_workout_max_hr(headers, start_time, end_time):
    if not start_time or not end_time:
        return ""
    t1 = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
    t2 = datetime.fromisoformat(end_time.replace("Z", "+00:00"))
    dur_sec = max(60, int((t2 - t1).total_seconds()))

    url = f"{HEALTH_API_BASE}/heart-rate/dataPoints:rollUp"
    body = {
        "range": {"startTime": start_time, "endTime": end_time},
        "windowSize": f"{dur_sec}s",
    }
    resp = requests.post(url, headers=headers, json=body, timeout=30)
    if not resp.ok:
        return ""
    pts = resp.json().get("rollupDataPoints", [])
    max_vals = [
        float(p["heartRate"]["beatsPerMinuteMax"])
        for p in pts
        if "heartRate" in p and p["heartRate"].get("beatsPerMinuteMax") is not None
    ]
    return round(max(max_vals)) if max_vals else ""


def fetch_fitbit_data(creds, start_date):
    headers = {"Authorization": f"Bearer {creds.token}"}
    today = date.today()
    end_date_exclusive = today + timedelta(days=1)
    total_days = (end_date_exclusive - start_date).days

    print(f"Fetching Fitbit data from {start_date.isoformat()} to {today.isoformat()} ({total_days} days)...")

    daily = {}
    for i in range(total_days):
        d_str = (start_date + timedelta(days=i)).isoformat()
        daily[d_str] = {
            "steps": 0,
            "total_kcal": 0,
            "active_kcal": 0,
            "azm": 0,
            "workouts": [],
            "sleep_mins": 0,
            "rhr": "",
            "hrv": "",
        }

    workout_rows = {}

    # 1. Steps
    for pt in fetch_daily_rollup(headers, "steps", start_date, end_date_exclusive, chunk_days=85):
        d_str = fmt_civil_date(pt["civilStartTime"]["date"])
        if d_str in daily and "steps" in pt:
            daily[d_str]["steps"] = int(pt["steps"].get("countSum", 0))

    # 2. Total Calories / TDEE (max 14-day chunks)
    for pt in fetch_daily_rollup(headers, "total-calories", start_date, end_date_exclusive, chunk_days=14):
        d_str = fmt_civil_date(pt["civilStartTime"]["date"])
        if d_str in daily and "totalCalories" in pt:
            daily[d_str]["total_kcal"] = round(float(pt["totalCalories"].get("kcalSum", 0)))

    # 3. Active Calories
    for pt in fetch_daily_rollup(headers, "active-energy-burned", start_date, end_date_exclusive, chunk_days=85):
        d_str = fmt_civil_date(pt["civilStartTime"]["date"])
        if d_str in daily and "activeEnergyBurned" in pt:
            daily[d_str]["active_kcal"] = round(float(pt["activeEnergyBurned"].get("kcalSum", 0)))

    # 4. Active Zone Minutes
    for pt in fetch_daily_rollup(headers, "active-zone-minutes", start_date, end_date_exclusive, chunk_days=85):
        d_str = fmt_civil_date(pt["civilStartTime"]["date"])
        if d_str in daily and "activeZoneMinutes" in pt:
            azm = pt["activeZoneMinutes"]
            daily[d_str]["azm"] = (
                int(azm.get("sumInFatBurnHeartZone", 0))
                + int(azm.get("sumInCardioHeartZone", 0))
                + int(azm.get("sumInPeakHeartZone", 0))
            )

    # 5. Workouts / Exercise sessions + per-workout Max HR rollup
    ex_filter = (
        f'exercise.interval.civil_start_time >= "{start_date.isoformat()}" '
        f'AND exercise.interval.civil_start_time < "{end_date_exclusive.isoformat()}"'
    )
    exercises = fetch_reconciled(headers, "exercise", ex_filter)
    print(f"Found {len(exercises)} workouts. Fetching exact Max HR for each session...")

    for pt in exercises:
        ex = pt.get("exercise", {})
        interval = ex.get("interval", {})
        d_str, start_hm = parse_session_local_dt(interval, use_end=False)
        if not d_str or d_str not in daily:
            continue

        raw_name = ex.get("displayName") or ex.get("exerciseType", "Workout")
        ex_name = str(raw_name).replace("_", " ").title()

        if ex.get("activeDuration"):
            mins = dur_to_mins(ex["activeDuration"])
        elif interval.get("startTime") and interval.get("endTime"):
            t1 = datetime.fromisoformat(interval["startTime"].replace("Z", "+00:00"))
            t2 = datetime.fromisoformat(interval["endTime"].replace("Z", "+00:00"))
            mins = round((t2 - t1).total_seconds() / 60, 1)
        else:
            mins = 0

        ms = ex.get("metricsSummary", {})
        kcal = round(float(ms["caloriesKcal"])) if ms.get("caloriesKcal") is not None else ""
        avg_hr = round(float(ms["averageHeartRateBeatsPerMinute"])) if ms.get("averageHeartRateBeatsPerMinute") is not None else ""
        max_hr = fetch_workout_max_hr(headers, interval.get("startTime"), interval.get("endTime"))
        zone_mins = int(ms["activeZoneMinutes"]) if ms.get("activeZoneMinutes") is not None else ""

        zones = ms.get("heartRateZoneDurations", {})
        light_m = dur_to_mins(zones.get("lightTime"))
        mod_m = dur_to_mins(zones.get("moderateTime"))
        vig_m = dur_to_mins(zones.get("vigorousTime"))
        peak_m = dur_to_mins(zones.get("peakTime"))

        # Zone-weighted TRIMP estimate (since Fitbit's native Cardio Load isn't in v4 API)
        zone_total = light_m + mod_m + vig_m + peak_m
        est_cardio_load = round(light_m * 1 + mod_m * 2 + vig_m * 3 + peak_m * 4) if zone_total > 0 else ""

        label = f"{ex_name} ({round(mins)} min)" if mins > 0 else ex_name
        daily[d_str]["workouts"].append(label)

        key = f"{d_str}|{start_hm}|{ex_name}"
        workout_rows[key] = {
            "date": d_str,
            "start_time": start_hm,
            "workout": ex_name,
            "duration_min": mins,
            "energy_kcal": kcal,
            "avg_hr": avg_hr,
            "max_hr": max_hr,
            "est_cardio_load": est_cardio_load,
            "zone_mins": zone_mins,
            "light_min": light_m,
            "moderate_min": mod_m,
            "vigorous_min": vig_m,
            "peak_min": peak_m,
        }

    # 6. Sleep sessions
    sleep_filter = (
        f'sleep.interval.civil_end_time >= "{start_date.isoformat()}" '
        f'AND sleep.interval.civil_end_time < "{end_date_exclusive.isoformat()}"'
    )
    for pt in fetch_reconciled(headers, "sleep", sleep_filter):
        slp = pt.get("sleep", {})
        d_str, _ = parse_session_local_dt(slp.get("interval", {}), use_end=True)
        if d_str and d_str in daily:
            daily[d_str]["sleep_mins"] += int(slp.get("summary", {}).get("minutesAsleep", 0))

    # 7. Daily Resting Heart Rate
    rhr_filter = (
        f'daily_resting_heart_rate.date >= "{start_date.isoformat()}" '
        f'AND daily_resting_heart_rate.date < "{end_date_exclusive.isoformat()}"'
    )
    for pt in fetch_reconciled(headers, "daily-resting-heart-rate", rhr_filter):
        rhr = pt.get("dailyRestingHeartRate", {})
        if "date" in rhr and "beatsPerMinute" in rhr:
            d_str = fmt_civil_date(rhr["date"])
            if d_str in daily:
                daily[d_str]["rhr"] = int(rhr["beatsPerMinute"])

    # 8. Daily Heart Rate Variability (HRV)
    hrv_filter = (
        f'daily_heart_rate_variability.date >= "{start_date.isoformat()}" '
        f'AND daily_heart_rate_variability.date < "{end_date_exclusive.isoformat()}"'
    )
    for pt in fetch_reconciled(headers, "daily-heart-rate-variability", hrv_filter):
        hrv = pt.get("dailyHeartRateVariability", {})
        if "date" not in hrv:
            continue
        d_str = fmt_civil_date(hrv["date"])
        val = (
            hrv.get("averageHeartRateVariabilityMilliseconds")
            or hrv.get("rootMeanSquareOfSuccessiveDifferencesMilliseconds")
            or hrv.get("rmssd")
        )
        if d_str in daily and val is not None:
            daily[d_str]["hrv"] = round(float(val))

    return daily, workout_rows


def ensure_sheet_exists(service, sheet_name):
    meta = service.spreadsheets().get(spreadsheetId=SPREADSHEET_ID).execute()
    titles = [s["properties"]["title"] for s in meta.get("sheets", [])]
    if sheet_name not in titles:
        service.spreadsheets().batchUpdate(
            spreadsheetId=SPREADSHEET_ID,
            body={"requests": [{"addSheet": {"properties": {"title": sheet_name}}}]},
        ).execute()
        print(f"Created new tab: {sheet_name}")


def upsert_daily_sheet(service, daily_data, synced_at):
    ensure_sheet_exists(service, DAILY_SHEET_NAME)
    header = [
        "Date", "Steps", "Total_kcal", "Active_kcal", "Active_Zone_Mins",
        "Workouts", "Sleep_hrs", "Resting_HR_bpm", "HRV_ms", "Last_Synced",
    ]
    col_range = f"{DAILY_SHEET_NAME}!A:J"
    existing = service.spreadsheets().values().get(
        spreadsheetId=SPREADSHEET_ID, range=col_range
    ).execute().get("values", [])

    rows_by_date = {}
    if existing and existing[0] == header:
        for row in existing[1:]:
            if row and row[0]:
                padded = row + [""] * (len(header) - len(row))
                rows_by_date[row[0]] = padded[:len(header)]

    for d_str, m in daily_data.items():
        workouts_str = "; ".join(m["workouts"]) if m["workouts"] else "None"
        sleep_hrs = round(m["sleep_mins"] / 60, 1) if m["sleep_mins"] > 0 else ""
        rows_by_date[d_str] = [
            d_str, m["steps"], m["total_kcal"], m["active_kcal"], m["azm"],
            workouts_str, sleep_hrs, m["rhr"], m["hrv"], synced_at,
        ]

    sorted_rows = [header] + [rows_by_date[k] for k in sorted(rows_by_date.keys())]
    service.spreadsheets().values().clear(spreadsheetId=SPREADSHEET_ID, range=col_range).execute()
    service.spreadsheets().values().update(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{DAILY_SHEET_NAME}!A1",
        valueInputOption="USER_ENTERED",
        body={"values": sorted_rows},
    ).execute()
    print(f"Synced {len(daily_data)} days into '{DAILY_SHEET_NAME}' ({len(sorted_rows) - 1} total rows).")


def upsert_workouts_sheet(service, workout_rows, synced_at):
    ensure_sheet_exists(service, WORKOUTS_SHEET_NAME)
    header = [
        "Date", "Start_Time", "Workout", "Duration_min", "Energy_kcal",
        "Avg_HR_bpm", "Max_HR_bpm", "Est_Cardio_Load", "Zone_Mins",
        "Light_min", "Moderate_min", "Vigorous_min", "Peak_min", "Last_Synced",
    ]
    col_range = f"{WORKOUTS_SHEET_NAME}!A:N"
    existing = service.spreadsheets().values().get(
        spreadsheetId=SPREADSHEET_ID, range=col_range
    ).execute().get("values", [])

    rows_by_key = {}
    if existing and existing[0] == header:
        for row in existing[1:]:
            if len(row) >= 3 and row[0]:
                padded = row + [""] * (len(header) - len(row))
                rows_by_key[f"{row[0]}|{row[1]}|{row[2]}"] = padded[:len(header)]

    for key, w in workout_rows.items():
        rows_by_key[key] = [
            w["date"], w["start_time"], w["workout"], w["duration_min"], w["energy_kcal"],
            w["avg_hr"], w["max_hr"], w["est_cardio_load"], w["zone_mins"],
            w["light_min"], w["moderate_min"], w["vigorous_min"], w["peak_min"], synced_at,
        ]

    sorted_rows = [header] + [rows_by_key[k] for k in sorted(rows_by_key.keys())]
    service.spreadsheets().values().clear(spreadsheetId=SPREADSHEET_ID, range=col_range).execute()
    service.spreadsheets().values().update(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{WORKOUTS_SHEET_NAME}!A1",
        valueInputOption="USER_ENTERED",
        body={"values": sorted_rows},
    ).execute()
    print(f"Synced {len(workout_rows)} workouts into '{WORKOUTS_SHEET_NAME}' ({len(sorted_rows) - 1} total rows).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sync Google Health Fitbit data to Google Sheets.")
    parser.add_argument("--start", help="Start date in YYYY-MM-DD format (default: last 7 days)")
    args = parser.parse_args()

    if not SPREADSHEET_ID:
        print("Error: SPREADSHEET_ID environment variable is not set.", file=sys.stderr)
        print("Set it first, e.g.: export SPREADSHEET_ID='your-sheet-id' (Windows CMD: set SPREADSHEET_ID=your-sheet-id)", file=sys.stderr)
        sys.exit(1)

    start_dt = date.fromisoformat(args.start) if args.start else date.today() - timedelta(days=DEFAULT_DAYS_TO_SYNC - 1)

    health_creds = get_credentials(HEALTH_TOKEN_FILE, HEALTH_SCOPES, "Google Health API")
    daily_data, workout_rows = fetch_fitbit_data(health_creds, start_dt)

    sheets_creds = get_credentials(SHEETS_TOKEN_FILE, SHEETS_SCOPES, "Google Sheets API")
    sheets_service = build("sheets", "v4", credentials=sheets_creds)
    synced_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    upsert_daily_sheet(sheets_service, daily_data, synced_at)
    upsert_workouts_sheet(sheets_service, workout_rows, synced_at)
