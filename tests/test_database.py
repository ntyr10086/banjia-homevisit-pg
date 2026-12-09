"""PostgreSQL 版才有的保證：外鍵、唯一約束、檢查約束、交易，以及兩個人同時操作時不會出錯。
預設跑在 SQLite（同一套資料表）；設定 TEST_DATABASE_URL 就跑在真正的 PostgreSQL。"""
import threading

import pytest
from sqlalchemy.exc import IntegrityError

import app as appmod
from db import new_id


def case_by_no(db, no):
    return db.cases.find_one({"case_no": no})


def minimal_visit(case, seq, **extra):
    v = {"_id": new_id("v"), "case_id": case["_id"], "worker_id": case["worker_id"], "seq": seq,
         "visit_date": "2026-12-01", "accept_status": "到宅後接受服務", "participants": [], "services": [],
         "vulnerable": [], "protection": [], "risk_factors": [], "status": "草稿", "assessments": [], "reviews": []}
    v.update(extra)
    return v


# ---------------------------------------------------------------- 約束
def test_visit_seq_is_unique_per_case(db):
    """同一案件不能有兩個「第 1 次訪視」：MongoDB 版沒有這個保證。"""
    case = case_by_no(db, "C115-0072")  # 已有 4 次訪視
    with pytest.raises(IntegrityError):
        db.visits.insert_one(minimal_visit(case, 1))


def test_visit_must_belong_to_existing_case(db):
    case = dict(case_by_no(db, "C115-0072"), _id="c_not_exist")
    with pytest.raises(IntegrityError):
        db.visits.insert_one(minimal_visit(case, 1))


def test_case_worker_must_be_existing_user(db):
    case = case_by_no(db, "C115-0101")
    with pytest.raises(IntegrityError):
        db.cases.update_one({"_id": case["_id"]}, {"$set": {"worker_id": "u_nobody"}})


def test_status_and_grade_are_checked(db):
    case = case_by_no(db, "C115-0072")
    with pytest.raises(IntegrityError):
        db.visits.insert_one(minimal_visit(case, 9, status="亂寫的狀態"))
    bad = [{"dim": "兒少", "item": "健康", "grade": 7, "note": ""}]
    with pytest.raises(IntegrityError):
        db.visits.insert_one(minimal_visit(case, 10, assessments=bad))


def test_unknown_field_is_rejected(db):
    """寫入資料表沒有的欄位會直接報錯，不會像文件資料庫默默多存一欄（打錯欄位名稱會馬上發現）。"""
    with pytest.raises(KeyError):
        db.alerts.update_one({"status": "已簽收"}, {"$set": {"stauts": "已簽收"}})


def test_case_no_is_unique(db):
    with pytest.raises(IntegrityError):
        db.cases.insert_one(dict(case_by_no(db, "C115-0101"), _id=new_id("c"),
                                 members=[], dispatch_items=[], dispatch_signs=[], contacts=[]))


# ---------------------------------------------------------------- 交易
def test_transaction_rolls_back_everything(db):
    """交易中途出錯，前面已經寫的也一起還原。"""
    case = case_by_no(db, "C115-0101")
    with pytest.raises(IntegrityError):
        with db.transaction():
            db.cases.update_one({"_id": case["_id"]}, {"$set": {"status": "服務中"}})
            db.visits.insert_one(minimal_visit(case, 1, worker_id="u_nobody"))  # 外鍵錯誤
    assert case_by_no(db, "C115-0101")["status"] == "待約訪"
    assert db.visits.count({"case_id": case["_id"]}) == 0


def test_sign_off_children_are_rows(db):
    """簽核歷程是子表的列，新增一關不會覆蓋前面的簽核。"""
    visit = db.visits.find_one({"status": "待主管覆核"})
    before = len(visit["reviews"])
    assert db.visits.update_one({"_id": visit["_id"], "status": "待主管覆核"},
                                {"$set": {"status": "核定"},
                                 "$push": {"reviews": {"by": "林督導", "role": "縣市督導／主管", "action": "覆核通過",
                                                       "comment": "", "at": "2026-12-09 10:00"}}}) == 1
    after = db.visits.find_one({"_id": visit["_id"]})
    assert len(after["reviews"]) == before + 1 and after["reviews"][-1]["action"] == "覆核通過"


# ---------------------------------------------------------------- 同時操作
def test_stale_sign_off_is_rejected(db, login):
    """主管已經覆核過，另一個分頁還停在舊畫面再按一次：第二次不會再多一筆簽核。"""
    visit = db.visits.find_one({"status": "待主管覆核"})
    c = login("super")
    c.post(f"/visits/{visit['_id']}/review", data={"action": "通過"})
    # 模擬舊畫面：直接用舊的狀態再更新一次
    n = db.visits.update_one({"_id": visit["_id"], "status": "待主管覆核"},
                             {"$set": {"status": "核定"}, "$push": {"reviews": {
                                 "by": "林督導", "role": "縣市督導／主管", "action": "覆核通過", "comment": "",
                                 "at": "2026-12-09 10:00"}}})
    assert n == 0
    reviews = db.visits.find_one({"_id": visit["_id"]})["reviews"]
    assert [r["action"] for r in reviews].count("覆核通過") == 1


def test_concurrent_visits_get_distinct_seq(db):
    """八個人同時新增同一案件的訪視紀錄：次數 5～12 各一筆，不會重複（MongoDB 版的 count()+1 會撞號）。"""
    case = case_by_no(db, "C115-0072")
    start = db.visits.count({"case_id": case["_id"]})
    errors, barrier = [], threading.Barrier(8)

    def worker():
        try:
            barrier.wait()
            appmod.save_new_visit(minimal_visit(case, 0), case)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    seqs = sorted(v["seq"] for v in db.visits.find({"case_id": case["_id"]}))
    assert seqs == list(range(1, start + 9))


def test_concurrent_alert_ack_only_one_wins(db):
    """兩位窗口同時簽收同一筆風險回報，只有一位成功。"""
    case = case_by_no(db, "C115-0072")
    alert = {"_id": new_id("a"), "type": "保護情事", "level": "danger", "case_id": case["_id"],
             "case_no": case["case_no"], "items": ["疑似身體虐待"], "message": "測試", "status": "待簽收",
             "created_at": "2026-12-09 09:00", "due_at": "2026-12-10 09:00"}
    db.alerts.insert_one(alert)
    results, barrier = [], threading.Barrier(2)

    def ack(name):
        barrier.wait()
        results.append(db.alerts.update_one({"_id": alert["_id"], "status": "待簽收"},
                                            {"$set": {"status": "已簽收", "ack_by": name}}))

    threads = [threading.Thread(target=ack, args=(n,)) for n in ("陳怡君", "林督導")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [0, 1]
