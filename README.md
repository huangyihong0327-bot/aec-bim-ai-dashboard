# 台灣土木・營造・BIM × AI 戰略與每日試算表即時儀表板（獨立網站）

本專案為**完全獨立、免伺服器維護、電腦不開機也會自動更新**的靜態雲端儀表板，部署於 **GitHub Pages** 並搭配 **GitHub Actions** 每天自動同步 Google 試算表數據。

## 核心運作機制（雙軌更新，365 天免開機）
1. **前端即時同步（Live Sync）**：
   - 每次打開網站（或點擊右上角「立即同步」），瀏覽器透過 Google Visualization JSONP 端點直接讀取目標試算表最新資料。
   - **只要試算表早上 08:00 更新，網頁 08:00:01 打開就是最新數據**，完全不依賴你的本機電腦開機。
2. **雲端每日自動備援（GitHub Actions Cron）**：
   - `.github/workflows/daily-sync-and-deploy.yml` 已設定 **每天台灣時間早上 08:15（UTC `00:15`）** 自動由 GitHub 雲端伺服器執行 `scripts/sync_data.py`，將最新試算表備份為 `data/sheet_snapshot.json` 並自動發布最新網站。

## 上線前唯二步驟（3 分鐘完成）

### 步驟一：開啟 Google 試算表公開檢視權限
1. 開啟你的 Google 試算表：  
   `https://docs.google.com/spreadsheets/d/1Igs2UoBWAb6e7dUcCNCC-mAuO2Qo1XLaGWYP15ZXDe8/edit?gid=1098416256`
2. 點右上角 **「共用」** → 一般存取權改為 **「知道連結的任何人」→「檢視者」** → 按完成。

### 步驟二：推送到 GitHub 並開啟 GitHub Pages
在 PowerShell 進入本資料夾執行：
```powershell
git init
git branch -M main
git add .
git commit -m "init: 建立獨立戰略儀表板與每日自動同步工作流"
gh repo create aec-bim-ai-dashboard --public --source=. --remote=origin --push
```
接著到 GitHub Repo 的 **Settings → Pages → Build and deployment → Source** 選擇 **`GitHub Actions`**，1 分鐘後即可獲得專屬 HTTPS 網址（手機與任何電腦皆可直接開啟）！
