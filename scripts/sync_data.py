import csv
import io
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

SHEET_ID = os.environ.get("SHEET_ID", "1Igs2UoBWAb6e7dUcCNCC-mAuO2Qo1XLaGWYP15ZXDe8")
SHEET_GID = os.environ.get("SHEET_GID", "1098416256")
CSV_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={SHEET_GID}"

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
SNAPSHOT_PATH = DATA_DIR / "sheet_snapshot.json"
HISTORY_PATH = DATA_DIR / "sync_history.json"

TW_TZ = timezone(timedelta(hours=8))


def now_tw_iso():
    return datetime.now(TW_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+8)")


def fetch_sheet_csv():
    req = urllib.request.Request(CSV_URL, headers={"User-Agent": "Mozilla/5.0 (AEC-Dashboard-Sync/1.0)"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read().decode("utf-8-sig", errors="replace")
    if "<html" in raw[:300].lower():
        raise PermissionError("Google Sheets 回傳登入頁面，請確認已開啟「知道連結的任何人皆可檢視」。")
    rows = [r for r in csv.reader(io.StringIO(raw)) if any(cell.strip() for cell in r)]
    if not rows:
        return [], []
    headers = [h.strip() or f"欄位{i+1}" for i, h in enumerate(rows[0])]
    records = []
    for r in rows[1:]:
        padded = r + [""] * max(0, len(headers) - len(r))
        records.append({headers[i]: padded[i].strip() for i in range(len(headers))})
    return headers, records


def append_history(entry):
    history = []
    if HISTORY_PATH.exists():
        try:
            history = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        except Exception:
            history = []
    history.insert(0, entry)
    history = history[:30]
    HISTORY_PATH.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    ts = now_tw_iso()
    try:
        headers, records = fetch_sheet_csv()
        payload = {
            "status": "ok",
            "sheet_id": SHEET_ID,
            "gid": SHEET_GID,
            "csv_url": CSV_URL,
            "updated_at": ts,
            "row_count": len(records),
            "col_count": len(headers),
            "headers": headers,
            "rows": records,
            "message": f"同步成功，共 {len(records)} 筆資料、{len(headers)} 個欄位。",
        }
        SNAPSHOT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        append_history({"time": ts, "status": "ok", "rows": len(records), "cols": len(headers), "note": "雲端自動同步成功"})
        print(f"[OK] {ts} -> {len(records)} rows, {len(headers)} cols saved to {SNAPSHOT_PATH}")
    except (urllib.error.HTTPError, PermissionError, Exception) as exc:
        err_msg = str(exc)
        print(f"[WARN] {ts} -> Sync skipped/failed: {err_msg}")
        # Keep existing valid data if present; otherwise write structured placeholder
        if not SNAPSHOT_PATH.exists():
            placeholder = {
                "status": "pending_permission",
                "sheet_id": SHEET_ID,
                "gid": SHEET_GID,
                "csv_url": CSV_URL,
                "updated_at": ts,
                "row_count": 0,
                "col_count": 0,
                "headers": [],
                "rows": [],
                "message": "尚未取得試算表公開檢視權限。請在 Google 試算表點「共用」→「知道連結的任何人皆可檢視」，網頁將自動即時載入資料。",
            }
            SNAPSHOT_PATH.write_text(json.dumps(placeholder, ensure_ascii=False, indent=2), encoding="utf-8")
        append_history({"time": ts, "status": "error", "rows": 0, "cols": 0, "note": err_msg[:140]})


if __name__ == "__main__":
    main()
