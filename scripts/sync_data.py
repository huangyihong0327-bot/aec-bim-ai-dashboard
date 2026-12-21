import csv
import io
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

SHEET_ID = os.environ.get("SHEET_ID", "1Igs2UoBWAb6e7dUcCNCC-mAuO2Qo1XLaGWYP15ZXDe8")
TABS = [
    {"key": "overview", "name": "總覽與指標", "gid": "0", "header_row": None},
    {"key": "companies", "name": "轉型企業清單", "gid": "1", "header_row": 0},
    {"key": "community", "name": "社群與論壇聲量", "gid": "2", "header_row": 0},
    {"key": "opportunities", "name": "罕見服務與3年商機", "gid": "3", "header_row": 0},
    {"key": "topics", "name": "專題與外掛選題庫", "gid": "1129861988", "header_row": 1},
    {"key": "daily_log", "name": "每日更新紀錄", "gid": "4", "header_row": 0},
]

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
SNAPSHOT_PATH = DATA_DIR / "sheet_snapshot.json"
HISTORY_PATH = DATA_DIR / "sync_history.json"
TW_TZ = timezone(timedelta(hours=8))


def now_tw_iso():
    return datetime.now(TW_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+8)")


def fetch_csv_by_gid(gid):
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={gid}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (AEC-Dashboard-Sync/2.0)"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read().decode("utf-8-sig", errors="replace")
    if "<html" in raw[:300].lower():
        raise PermissionError(f"gid={gid} 需要公開檢視權限")
    return [r for r in csv.reader(io.StringIO(raw)) if any(cell.strip() for cell in r)]


def parse_overview(rows):
    # Extract clean KPI cards and tables from the dashboard overview sheet (gid=0)
    title = ""
    note = ""
    kpis = []
    if len(rows) >= 1:
        title = next((c.strip() for c in rows[0] if c.strip()), "")
    if len(rows) >= 2:
        note = next((c.strip() for c in rows[1] if c.strip()), "")
    if len(rows) >= 5:
        lbl_row, val_row, sub_row = rows[2], rows[3], rows[4]
        for col_idx in [1, 4, 7, 10]:
            lbl = lbl_row[col_idx].strip() if col_idx < len(lbl_row) else ""
            val = val_row[col_idx].strip() if col_idx < len(val_row) else ""
            sub = sub_row[col_idx].strip() if col_idx < len(sub_row) else ""
            if lbl and val:
                kpis.append({"label": lbl, "value": val, "sub": sub})
    # Also extract AIF industry index table (cols 1..3) and MIC table (cols 5..7) and Readiness table (cols 9..11)
    aif_industries, mic_rates, readiness = [], [], []
    for r in rows[7:]:
        def g(i):
            return r[i].strip() if i < len(r) else ""
        if g(1) and g(2):
            aif_industries.append({"industry": g(1), "score": g(2), "diff": g(3)})
        if g(5) and g(6) and not g(5).startswith("2026-"):
            mic_rates.append({"item": g(5), "rate": g(6), "note": g(7)})
        if g(9) and g(10) and g(9) not in ("營建業 AI 成熟度分布",):
            readiness.append({"item": g(9), "pct": g(10), "note": g(11)})
    return {
        "title": title,
        "note": note,
        "kpis": kpis,
        "aif_industries": aif_industries,
        "mic_rates": mic_rates,
        "readiness": readiness,
    }


def parse_table(rows, header_row_idx):
    if len(rows) <= header_row_idx:
        return [], []
    headers = [h.strip() or f"欄位{i+1}" for i, h in enumerate(rows[header_row_idx])]
    # Drop trailing completely empty header columns
    while headers and headers[-1].startswith("欄位") and all(
        (len(r) <= len(headers) - 1 or not r[len(headers) - 1].strip()) for r in rows[header_row_idx + 1 :]
    ):
        headers.pop()
    records = []
    for r in rows[header_row_idx + 1 :]:
        padded = r + [""] * max(0, len(headers) - len(r))
        rec = {headers[i]: padded[i].strip() for i in range(len(headers))}
        if any(rec.values()):
            records.append(rec)
    return headers, records


def main():
    ts = now_tw_iso()
    result = {
        "status": "ok",
        "sheet_id": SHEET_ID,
        "updated_at": ts,
        "overview": {},
        "tabs": {},
    }
    total_rows = 0
    for tab in TABS:
        try:
            rows = fetch_csv_by_gid(tab["gid"])
            if tab["key"] == "overview":
                result["overview"] = parse_overview(rows)
            else:
                headers, records = parse_table(rows, tab["header_row"])
                result["tabs"][tab["key"]] = {
                    "name": tab["name"],
                    "gid": tab["gid"],
                    "headers": headers,
                    "rows": records,
                    "count": len(records),
                }
                total_rows += len(records)
            print(f"[OK] {tab['name']} (gid={tab['gid']})")
        except Exception as exc:
            print(f"[WARN] {tab['name']} (gid={tab['gid']}) failed: {exc}")

    SNAPSHOT_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    history = []
    if HISTORY_PATH.exists():
        try:
            history = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        except Exception:
            history = []
    history.insert(0, {"time": ts, "status": "ok", "total_records": total_rows, "tabs": len(result["tabs"])})
    HISTORY_PATH.write_text(json.dumps(history[:30], ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] Saved snapshot ({total_rows} total records across {len(result['tabs'])} data tabs) -> {SNAPSHOT_PATH}")


if __name__ == "__main__":
    main()
