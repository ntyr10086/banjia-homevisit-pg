# 伴家同行：MongoDB 版 與 PostgreSQL 版 比較

兩版功能、畫面、流程完全相同，只換掉資料層（`db.py`）和幾個寫入的地方。
MongoDB 版：<https://github.com/ntyr10086/banjia-homevisit>（Render：banjia.onrender.com）

## 一覽

| 項目 | MongoDB 版 | PostgreSQL 版 |
|---|---|---|
| 資料庫 | MongoDB（pymongo）；連不到就改用 `data/*.json` | PostgreSQL（SQLAlchemy Core＋psycopg 3）；沒設定 `DATABASE_URL` 就用 SQLite 檔 |
| 課程範圍 | ch6 教的內容 | 課程範圍以外的延伸 |
| 結構 | 10 個集合，明細嵌入陣列 | 10 張主表＋8 張明細表（`docs/schema.sql`） |
| 欄位型別 | 不檢查；日期是字串 | 每欄有型別；日期存 `TIMESTAMP`／`DATE`；勾選清單存 `JSONB` |
| 寫錯欄位名稱 | 默默多存一欄 | 直接報錯 |
| 參照完整性 | 沒有：紀錄可以指向不存在的案件或使用者 | 外鍵：`visits.case_id → cases`、`cases.worker_id → users`… |
| 重複資料 | 案號、帳號、訪視次數都可能重複 | `UNIQUE(case_no)`、`UNIQUE(username)`、`UNIQUE(case_id, seq)` |
| 非法狀態 | 狀態打錯字也能存 | `CHECK(status IN (...))`、`CHECK(grade BETWEEN 0 AND 4)` |
| 多筆一起寫入 | 各寫各的，中途出錯會只寫一半 | `db.transaction()`：一起成功或一起失敗 |
| 簽核歷程 | 陣列欄位；有些地方是「讀出整個陣列＋1 筆再整個寫回」 | 子表一關一列，`INSERT` 新增，不會蓋掉別人剛簽的 |
| 本機執行 | 要裝 MongoDB，或用 JSON 檔 | 不用裝任何東西（SQLite），要用 PostgreSQL 再設 `DATABASE_URL` |
| Render 部署 | 沒接 Atlas 時資料存在 JSON 檔，休眠或重新部署就回到範例資料 | 資料庫放 Neon 免費 PostgreSQL（不會到期），`DATABASE_URL` 在 Render 後台貼上；資料不會因休眠消失 |
| 測試 | 66 個 | 77 個（同樣 66 個＋11 個資料庫測試），SQLite 與 PostgreSQL 都通過 |

## 口試被問到的兩個問題

### 1. 訪視次數的競態（MongoDB 版 app.py `visit_new`，約第 563～566 行）

MongoDB 版：

```python
seq = db.visits.count({"case_id": cid}) + 1   # 兩個人同時讀到 4
...
db.visits.insert_one(visit)                    # 兩筆都寫成第 5 次
```

PostgreSQL 版（`app.py` 的 `save_new_visit`）：

```python
with db.transaction():
    db.cases.lock(cid)                         # SELECT ... FROM cases WHERE _id=? FOR UPDATE
    visit["seq"] = (db.visits.max_value("seq", {"case_id": cid}) or 0) + 1
    db.visits.insert_one(visit)                # 紀錄、錄音連結、案件狀態在同一個交易
    ...
```

- 第二個人要等第一個人的交易結束才能鎖到案件，算出來的一定是下一號。
- `UNIQUE(case_id, seq)` 是最後一道防線：萬一還是撞號，資料庫拒絕，程式重試。
- 測試 `test_concurrent_visits_get_distinct_seq`：8 個執行緒同時新增，次數 5～12 各一筆。

### 2. 多層簽核為什麼適合關聯式資料庫

訪視紀錄要「帶領社工 → 受案單位窗口 → 集中篩派案窗口 → 主管」，結案要三關，派案單要主管簽。每一關都是「看目前狀態 → 寫簽核 → 改狀態」。

MongoDB 版：

```python
visit = db.visits.find_one({"_id": vid})       # 讀到「待主管覆核」
...                                            # 這時另一個分頁已經按了退回
db.visits.update_one({"_id": vid}, {"$set": {"status": "核定"}, "$push": {"reviews": review}})
```

PostgreSQL 版：

```python
if not db.visits.update_one({"_id": vid, "status": visit["status"]},   # 條件帶目前狀態
                            {"$set": {"status": new_status}, "$push": {"reviews": review}}):
    flash("這筆資料剛剛已經被其他人處理過了")
```

- 底層是 `SELECT ... FOR UPDATE` 鎖住那一列，再 `UPDATE`＋`INSERT INTO visit_reviews`，同一個交易。
- 狀態已經變了就回傳 0，不會多一筆簽核、也不會把「退回」蓋成「核定」。
- 派案單簽署、結案三關、風險回報簽收、親權報告審閱都用同一個做法。

（公平地說：MongoDB 也能做到，`update_one` 的條件一樣可以帶狀態，4.0 以後也有多文件交易，但要接 replica set。關聯式資料庫是把這些保證放在資料表定義裡，誰寫程式都繞不過去。）

## 什麼時候 MongoDB 比較好

- 欄位常變、各縣市表單不一樣：PostgreSQL 版的親權訪視報告內文（法院格式，上百個欄位）也是用 `JSONB` 存，就是這個理由。
- 一次讀整份文件（案件＋成員＋聯繫紀錄）不用 JOIN；PostgreSQL 版要多查明細表再組回來（`db.py` 的 `_attach_children`）。
- 課程教的是 MongoDB，上手快，Atlas 免費方案不會到期。

## 部署限制（2026-12 查）

| | Neon 免費（本版採用） | Render 免費 PostgreSQL | MongoDB Atlas M0 |
|---|---|---|---|
| 到期 | 不會 | **建立 30 天後到期**，14 天內不升級就刪除 | 不會 |
| 容量 | 每個專案 1 GB | 1 GB | 512 MB |
| 休眠 | 閒置 5 分鐘休眠，連線自動喚醒 | 不休眠 | 不休眠 |
| 其他 | 每月 100 CU-hours | 沒有備份、每個 workspace 一個 | — |

來源：[Neon](https://neon.com/docs/introduction/free-plan)、[Render](https://render.com/docs/free)

## 改了哪些檔案

| 檔案 | 改動 |
|---|---|
| `db.py` | 全部重寫：資料表定義、型別、約束、交易、跟 MongoDB 版相同的 find／insert_one／update_one 介面 |
| `app.py` | 新增 `save_new_visit`（鎖＋交易）；所有簽核改成「條件帶目前狀態」並檢查回傳值；結案送出與核定包交易；案號重複的提示 |
| `seed.py` | 清空資料改用 `db.reset_all()`（依外鍵順序刪） |
| `tests/conftest.py` | 測試改用暫存 SQLite，可用 `TEST_DATABASE_URL` 指定 PostgreSQL |
| `tests/test_database.py` | 新增 11 個資料庫測試 |
| `render.yaml` | `DATABASE_URL` 改由 Render 後台貼上 Neon 連線字串（`sync: false`），pymongo 相關設定移除 |
| `pyproject.toml`、`requirements.txt` | `pymongo` 換成 `sqlalchemy`、`psycopg[binary]` |
| `docs/schema.sql` | `pg_dump --schema-only` 匯出的建表語法 |
