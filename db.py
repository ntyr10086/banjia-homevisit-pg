"""資料存取層（PostgreSQL 版）：SQLAlchemy Core + 關聯式資料表。

- 雲端／正式：PostgreSQL，連線字串讀自環境變數 DATABASE_URL（例如 Neon 免費 PostgreSQL，在 Render 後台設定）
- 本機沒有安裝 PostgreSQL：自動改用 SQLite 檔案 data/banjia.db，同一套資料表、外鍵與交易

為了讓 app.py 的寫法跟 MongoDB 版幾乎一樣、方便對照，每張主表仍提供
find / find_one / insert_one / update_one / count / delete_many；
但底層是真正的資料表：
- 每個欄位都有型別，寫入沒定義的欄位會直接報錯（不會像文件資料庫默默多存一個欄位）
- 外鍵：訪視紀錄一定屬於存在的案件、關訪員一定是存在的使用者
- 唯一約束：同一案件的訪視次數 (case_id, seq) 不會重複；帳號、案號不重複
- 檢查約束：狀態只能是定義過的值、評估等第只能是 0～4
- 簽核歷程（派案單簽署、訪視紀錄三關簽核、結案三關、親權報告審閱）拆成子表，一關一列
- update_one 回傳實際更新的筆數，搭配「目前狀態」當條件，就能做到「只有一個人簽得成功」
- db.transaction()：把多個寫入包成一個交易，一起成功或一起失敗
"""
import contextlib
import contextvars
import os
import uuid
from datetime import date, datetime

from dotenv import load_dotenv
from sqlalchemy import (JSON, BigInteger, Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, Index,
                        Integer, MetaData, String, Table, Text, UniqueConstraint, create_engine, event, func,
                        select)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import TypeDecorator

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

COLLECTIONS = ["users", "cases", "safety_checks", "visits", "alerts", "closures", "ai_logs", "audit_logs",
               "recordings", "custody_reports", "family_maps", "family_photos"]

# 狀態值：寫進 CHECK 約束，打錯字或流程跳關時資料庫直接拒絕
ROLE_VALUES = ("worker", "intern", "org_window", "window", "supervisor")
CASE_STATUS = ("待主管簽核", "派案退回", "待指派", "待約訪", "服務中", "待結案", "已結案", "已轉派", "社工退件")
VISIT_STATUS = ("草稿", "待帶領社工審核", "待受案單位簽署", "待派案窗口審核", "待主管覆核", "核定", "退回")
CLOSURE_STATUS = ("待受案單位簽署", "待窗口決定", "待主管覆核", "已核定")
ALERT_STATUS = ("待簽收", "已簽收")
SAFETY_STATUS = ("外訪中", "已報平安", "逾時未回報", "求救")


def new_id(prefix=""):
    """字串型主鍵（跟 MongoDB 版一樣），網址看起來一致，也方便兩版資料對照。"""
    return prefix + uuid.uuid4().hex[:8]


# ---------------------------------------------------------------- 欄位型別
class Stamp(TypeDecorator):
    """日期時間：資料庫存真正的 TIMESTAMP（可以排序、做日期運算），程式裡維持 "YYYY-MM-DD HH:MM" 字串。
    空字串存成 NULL，讀出來再還原成空字串。"""
    impl = DateTime
    cache_ok = True
    FMT = "%Y-%m-%d %H:%M"

    def process_bind_param(self, value, dialect):
        if value in (None, ""):
            return None
        if isinstance(value, datetime):
            return value
        value = value.replace("T", " ")
        for fmt in (self.FMT, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue
        raise ValueError(f"日期時間格式不正確：{value}")

    def process_result_value(self, value, dialect):
        return value.strftime(self.FMT) if value else ""


class Day(TypeDecorator):
    """日期：資料庫存 DATE，程式裡是 "YYYY-MM-DD"。"""
    impl = Date
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value in (None, ""):
            return None
        if isinstance(value, date):
            return value
        return datetime.strptime(value[:10], "%Y-%m-%d").date()

    def process_result_value(self, value, dialect):
        return value.strftime("%Y-%m-%d") if value else ""


class Ref(TypeDecorator):
    """外鍵欄位：程式裡「沒有」用空字串表示，資料庫裡存 NULL（外鍵才不會指到不存在的列）。"""
    impl = String(40)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value or None

    def process_result_value(self, value, dialect):
        return value or ""


# 清單、表單內文：PostgreSQL 用 JSONB，SQLite 用 JSON（存文字）
Json = JSON().with_variant(JSONB(), "postgresql")


def status_col(values, name):
    quoted = ", ".join(f"'{v}'" for v in values)
    return (Column("status", String(20), nullable=False),
            CheckConstraint(f"status IN ({quoted})", name=f"ck_{name}_status"))


metadata = MetaData()

# ---------------------------------------------------------------- 資料表
users = Table(
    "users", metadata,
    Column("_id", String(40), primary_key=True),
    Column("username", String(40), nullable=False, unique=True),
    Column("password", String(255), nullable=False),
    Column("name", String(40), nullable=False),
    Column("role", String(20), nullable=False),
    Column("org", String(80), nullable=False),
    Column("mentor_id", Ref, ForeignKey("users._id", ondelete="SET NULL")),  # 實習生的帶領社工
    Column("qualification", Json),  # 關訪員資格：培訓、專題、見習、審查
    CheckConstraint(f"role IN ({', '.join(repr(r) for r in ROLE_VALUES)})", name="ck_users_role"),
)

cases = Table(
    "cases", metadata,
    Column("_id", String(40), primary_key=True),
    Column("case_no", String(20), nullable=False, unique=True),
    Column("report_date", Day),
    Column("dispatch_date", Stamp),
    Column("case_type", String(40), nullable=False),
    Column("summary", Text, nullable=False, default=""),
    Column("address", String(200), nullable=False, default=""),
    Column("phone", String(30), nullable=False, default=""),
    Column("window_id", Ref, ForeignKey("users._id")),  # 填派案單的集中篩派案窗口
    Column("org", String(80), nullable=False),
    Column("worker_id", Ref, ForeignKey("users._id")),
    *status_col(CASE_STATUS, "cases"),
    Column("created_at", Stamp, nullable=False),
    Column("followups", Json),  # 訪視時填「不詳」的欄位：待補問／已補問
    Column("rejects", Json),    # 社工退件紀錄（誰、哪個單位、原因）
    Index("ix_cases_worker", "worker_id"),
    Index("ix_cases_org_status", "org", "status"),
)

case_members = Table(  # 派案單：家庭成員
    "case_members", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("case_id", String(40), ForeignKey("cases._id", ondelete="CASCADE"), nullable=False, index=True),
    Column("pos", Integer, nullable=False),
    Column("name", String(40), nullable=False),
    Column("relation", String(20), nullable=False, default=""),
    Column("birth", Day),
    Column("is_target", Boolean, nullable=False, default=False),
    Column("is_caregiver", Boolean, nullable=False, default=False),
)

case_items = Table(  # 派案單：派案事項
    "case_items", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("case_id", String(40), ForeignKey("cases._id", ondelete="CASCADE"), nullable=False, index=True),
    Column("pos", Integer, nullable=False),
    Column("item", String(80), nullable=False),
    Column("note", Text, nullable=False, default=""),
)

case_signs = Table(  # 派案單簽核歷程：集中篩派案窗口填寫簽署 → 縣市督導／主管簽署或退回
    "case_signs", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("case_id", String(40), ForeignKey("cases._id", ondelete="CASCADE"), nullable=False, index=True),
    Column("pos", Integer, nullable=False),
    Column("role", String(20), nullable=False),
    Column("by", String(40), nullable=False),
    Column("action", String(20), nullable=False),
    Column("comment", Text, nullable=False, default=""),
    Column("at", Stamp, nullable=False),
    Column("signature", Text, nullable=False, default=""),
)

case_contacts = Table(  # 聯繫紀錄（電話約訪）
    "case_contacts", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("case_id", String(40), ForeignKey("cases._id", ondelete="CASCADE"), nullable=False, index=True),
    Column("pos", Integer, nullable=False),
    Column("at", Stamp, nullable=False),
    Column("method", String(20), nullable=False),
    Column("target", String(40), nullable=False, default=""),
    Column("result", String(20), nullable=False),
    Column("appointment", String(16), nullable=False, default=""),
    Column("note", Text, nullable=False, default=""),
)

recordings = Table(
    "recordings", metadata,
    Column("_id", String(40), primary_key=True),
    Column("case_id", String(40), ForeignKey("cases._id", ondelete="CASCADE"), nullable=False, index=True),
    Column("case_no", String(20), nullable=False),
    # 錄音與訪視紀錄互相參照：先有錄音、帶入紀錄後才補上 visit_id
    Column("visit_id", Ref, ForeignKey("visits._id", ondelete="SET NULL", use_alter=True,
                                       name="fk_recordings_visit")),
    Column("consent", Json, nullable=False),  # 誰同意、口頭或書面、何時
    Column("uploader_id", Ref, ForeignKey("users._id"), nullable=False),
    Column("uploader_name", String(40), nullable=False),
    Column("uploader_role", String(20), nullable=False),
    Column("file", String(200), nullable=False, default=""),
    Column("ext", String(10), nullable=False, default=""),
    Column("mime", String(60), nullable=False, default=""),
    Column("size", BigInteger),
    Column("duration", Integer),
    Column("status", String(20), nullable=False),
    Column("engine", String(40)),
    Column("error", Text),
    Column("transcript", Text),
    Column("transcribed_at", Stamp),
    Column("edited_at", Stamp),
    Column("edited_by", String(40)),
    Column("summary", Text),
    Column("summary_mode", String(20)),
    Column("created_at", Stamp, nullable=False),
    Column("delete_after", Stamp),
    Column("audio_deleted_at", Stamp),
)

visits = Table(  # 關懷訪視紀錄表
    "visits", metadata,
    Column("_id", String(40), primary_key=True),
    Column("case_id", String(40), ForeignKey("cases._id", ondelete="CASCADE"), nullable=False),
    Column("worker_id", Ref, ForeignKey("users._id"), nullable=False),
    Column("seq", Integer, nullable=False),
    Column("author_id", Ref, ForeignKey("users._id")),
    Column("author_name", String(40)),
    Column("author_role", String(20)),
    Column("interval_note", Text),
    Column("recording_id", Ref, ForeignKey("recordings._id", ondelete="SET NULL")),
    Column("visit_date", Day, nullable=False),
    Column("place", String(40), nullable=False, default="案家"),
    Column("contact_changed", Boolean, nullable=False, default=False),
    Column("accept_status", String(20), nullable=False),
    Column("participants", Json, nullable=False),
    Column("saw_child", Boolean, nullable=False, default=False),
    Column("no_child_reason", Text, nullable=False, default=""),
    Column("child_view", Text, nullable=False, default=""),
    Column("services", Json, nullable=False),
    Column("has_risk", Boolean, nullable=False, default=False),
    Column("vulnerable", Json, nullable=False),
    Column("protection", Json, nullable=False),
    Column("risk_factors", Json, nullable=False),
    Column("risk_note", Text, nullable=False, default=""),
    Column("summary", Text, nullable=False, default=""),
    Column("unknowns", Json),   # 這次填「不詳」的欄位名稱
    *status_col(VISIT_STATUS, "visits"),
    Column("submitted_at", Stamp),
    # 同一案件的第 N 次訪視只能有一筆：就算兩個人同時送出，資料庫也不會讓次數重複
    UniqueConstraint("case_id", "seq", name="uq_visits_case_seq"),
    CheckConstraint("seq >= 1", name="ck_visits_seq"),
)

visit_assessments = Table(  # 五面向十子項四等第
    "visit_assessments", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("visit_id", String(40), ForeignKey("visits._id", ondelete="CASCADE"), nullable=False, index=True),
    Column("pos", Integer, nullable=False),
    Column("dim", String(20), nullable=False),
    Column("item", String(40), nullable=False),
    Column("grade", Integer, nullable=False),
    Column("note", Text, nullable=False, default=""),
    CheckConstraint("grade BETWEEN 0 AND 4", name="ck_assessment_grade"),
)

visit_reviews = Table(  # 訪視紀錄簽核歷程：帶領社工 → 受案單位窗口 → 集中篩派案窗口 → 主管
    "visit_reviews", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("visit_id", String(40), ForeignKey("visits._id", ondelete="CASCADE"), nullable=False, index=True),
    Column("pos", Integer, nullable=False),
    Column("by", String(40), nullable=False),
    Column("role", String(20), nullable=False),
    Column("action", String(20), nullable=False),
    Column("comment", Text, nullable=False, default=""),
    Column("at", Stamp, nullable=False),
    Column("signature", Text, nullable=False, default=""),
)

safety_checks = Table(  # 訪前安全評估與外訪報備
    "safety_checks", metadata,
    Column("_id", String(40), primary_key=True),
    Column("case_id", String(40), ForeignKey("cases._id", ondelete="CASCADE"), nullable=False, index=True),
    Column("case_no", String(20), nullable=False),
    Column("worker_id", Ref, ForeignKey("users._id"), nullable=False),
    Column("worker_name", String(40), nullable=False),
    Column("companion", String(40), nullable=False, default=""),
    Column("companion_id", Ref, ForeignKey("users._id")),
    Column("companion_name", String(40), nullable=False, default=""),
    Column("risks", Json, nullable=False),
    Column("emergency_contact", String(80), nullable=False, default=""),
    Column("notes", Text, nullable=False, default=""),
    Column("day_before_confirmed", Boolean, nullable=False, default=False),
    Column("unconfirmed_reason", Text, nullable=False, default=""),
    Column("after_hours", Boolean, nullable=False, default=False),
    Column("late_reason", Text, nullable=False, default=""),
    Column("depart_at", Stamp, nullable=False),
    Column("expected_return", Stamp, nullable=False),
    Column("checkin_at", Stamp),
    *status_col(SAFETY_STATUS, "safety"),
)

alerts = Table(  # 風險回報：保護情事 24 小時、脆弱需求 72 小時內簽收
    "alerts", metadata,
    Column("_id", String(40), primary_key=True),
    Column("type", String(20), nullable=False),
    Column("level", String(10), nullable=False),
    Column("case_id", String(40), ForeignKey("cases._id", ondelete="CASCADE"), nullable=False),
    Column("case_no", String(20), nullable=False),
    Column("visit_id", Ref, ForeignKey("visits._id", ondelete="SET NULL")),
    Column("items", Json, nullable=False),
    Column("message", Text, nullable=False),
    Column("by", String(40), nullable=False, default=""),
    Column("created_at", Stamp, nullable=False),
    Column("due_at", Stamp, nullable=False),
    *status_col(ALERT_STATUS, "alerts"),
    Column("ack_by", String(40), nullable=False, default=""),
    Column("ack_at", Stamp),
    Column("ack_signature", Text),
    Column("reported_to", String(40)),
    Column("reported_at", Stamp),
    Column("report_note", Text),
    Index("ix_alerts_status", "status"),
)

closures = Table(  # 結案評估表
    "closures", metadata,
    Column("_id", String(40), primary_key=True),
    Column("case_id", String(40), ForeignKey("cases._id", ondelete="CASCADE"), nullable=False, index=True),
    Column("eval_date", Day, nullable=False),
    Column("status_desc", Text, nullable=False),
    Column("reasons", Json, nullable=False),
    Column("risk_factors", Json, nullable=False),
    Column("resources_given", Text, nullable=False, default=""),
    *status_col(CLOSURE_STATUS, "closures"),
    Column("submitted_by", String(40), nullable=False),
    Column("created_at", Stamp, nullable=False),
    Column("decision", String(20), nullable=False, default=""),
    Column("chief_result", String(20), nullable=False, default=""),
)

closure_steps = Table(  # 結案簽核歷程
    "closure_steps", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("closure_id", String(40), ForeignKey("closures._id", ondelete="CASCADE"), nullable=False, index=True),
    Column("pos", Integer, nullable=False),
    Column("stage", String(20), nullable=False),
    Column("by", String(40), nullable=False),
    Column("role", String(20), nullable=False),
    Column("action", String(20), nullable=False),
    Column("note", Text, nullable=False, default=""),
    Column("at", Stamp, nullable=False),
    Column("signature", Text, nullable=False, default=""),
)

custody_reports = Table(  # 未成年監護（親權）社工訪視報告
    "custody_reports", metadata,
    Column("_id", String(40), primary_key=True),
    Column("author_id", Ref, ForeignKey("users._id"), nullable=False, index=True),
    Column("author_name", String(40), nullable=False),
    Column("status", String(20), nullable=False),
    # 法院報告格式欄位多、各法院不一，內文用 JSONB 存，查詢用到的欄位才拉成獨立欄位
    Column("data", Json, nullable=False),
    Column("parties", Json, nullable=False),
    Column("children", Json, nullable=False),
    Column("contacts", Json, nullable=False),
    Column("created_at", Stamp, nullable=False),
    Column("updated_at", Stamp),
    Column("submitted_at", Stamp),
)

custody_reviews = Table(
    "custody_reviews", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("report_id", String(40), ForeignKey("custody_reports._id", ondelete="CASCADE"), nullable=False,
           index=True),
    Column("pos", Integer, nullable=False),
    Column("by", String(40), nullable=False),
    Column("role", String(20), nullable=False),
    Column("action", String(20), nullable=False),
    Column("comment", Text, nullable=False, default=""),
    Column("at", Stamp, nullable=False),
    Column("signature", Text, nullable=False, default=""),
)

audit_logs = Table(  # 個資查看、錄音播放稽核：紀錄要留存，不跟著案件刪除，所以 case_id 不設外鍵
    "audit_logs", metadata,
    Column("_id", String(40), primary_key=True),
    Column("user_id", Ref, ForeignKey("users._id")),
    Column("user_name", String(40), nullable=False),
    Column("role", String(20), nullable=False),
    Column("action", String(40), nullable=False),
    Column("case_id", String(40)),
    Column("case_no", String(20)),
    Column("detail", Text),
    Column("ip", String(64)),
    Column("at", Stamp, nullable=False),
    Index("ix_audit_at", "at"),
)

family_photos = Table(  # 拍照辨識用的手繪家系圖照片（加密檔，到期刪除，只留辨識後的資料）
    "family_photos", metadata,
    Column("_id", String(40), primary_key=True),
    Column("case_id", String(40), ForeignKey("cases._id", ondelete="CASCADE"), nullable=False, index=True),
    Column("file", String(200), nullable=False, default=""),
    Column("mime", String(60), nullable=False),
    Column("by_id", Ref, ForeignKey("users._id"), nullable=False),
    Column("by_name", String(40), nullable=False),
    Column("mode", String(80)),
    Column("created_at", Stamp, nullable=False),
    Column("delete_after", Stamp),
)

family_maps = Table(  # 家系圖與生態圖：每存一次是一個版本
    "family_maps", metadata,
    Column("_id", String(40), primary_key=True),
    Column("case_id", String(40), ForeignKey("cases._id", ondelete="CASCADE"), nullable=False, index=True),
    Column("case_no", String(20), nullable=False),
    Column("version", Integer, nullable=False),
    Column("drawn_at", Day, nullable=False),
    Column("by_id", Ref, ForeignKey("users._id"), nullable=False),
    Column("by_name", String(40), nullable=False),
    Column("source", String(10), nullable=False),
    Column("photo_id", Ref, ForeignKey("family_photos._id", ondelete="SET NULL")),
    Column("informant", String(40)),
    # 成員、關係、外部系統：一起畫、一起存、一起讀，整張圖用 JSONB 存；檢查由 family_map.clean 負責
    Column("people", Json, nullable=False),
    Column("partners", Json, nullable=False),
    Column("children", Json, nullable=False),
    Column("emotions", Json, nullable=False),
    Column("systems", Json, nullable=False),
    Column("created_at", Stamp, nullable=False),
    UniqueConstraint("case_id", "version", name="uq_family_map_version"),  # 同一案件的版本號不重複
    CheckConstraint("source IN ('手繪', '拍照辨識')", name="ck_family_map_source"),
)

ai_logs = Table(
    "ai_logs", metadata,
    Column("_id", String(40), primary_key=True),
    Column("user_id", Ref, ForeignKey("users._id", ondelete="CASCADE"), nullable=False, index=True),
    Column("question", Text, nullable=False),
    Column("answer", Text, nullable=False),
    Column("mode", String(20)),
    Column("at", Stamp, nullable=False),
)

# 文件裡的清單欄位 → 子表（欄位名稱, 子表, 子表指回主表的外鍵）
CHILDREN = {
    "cases": {"members": (case_members, "case_id"), "dispatch_items": (case_items, "case_id"),
              "dispatch_signs": (case_signs, "case_id"), "contacts": (case_contacts, "case_id")},
    "visits": {"assessments": (visit_assessments, "visit_id"), "reviews": (visit_reviews, "visit_id")},
    "closures": {"steps": (closure_steps, "closure_id")},
    "custody_reports": {"reviews": (custody_reviews, "report_id")},
}

# 讀出來時 NULL 要還原成空字串的欄位以外，其他 NULL 欄位就當作「沒有這個欄位」（跟 MongoDB 版行為一致）
_KEEP_EMPTY = (Stamp, Day, Ref)


# ---------------------------------------------------------------- 連線
def database_url():
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        # Render、Heroku 給的是 postgres:// 或 postgresql://，SQLAlchemy 要指定驅動 psycopg（第 3 版）
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url
    os.makedirs(DATA_DIR, exist_ok=True)
    return "sqlite:///" + os.path.join(DATA_DIR, "banjia.db")


def make_engine(url):
    if url.startswith("sqlite"):
        engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 30})

        @event.listens_for(engine, "connect")
        def _sqlite_on_connect(dbapi_conn, _record):
            dbapi_conn.isolation_level = None  # 交易由下面的 BEGIN IMMEDIATE 自己開
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys = ON")  # SQLite 預設不檢查外鍵，要手動打開
            cur.execute("PRAGMA journal_mode = WAL")
            cur.close()

        @event.listens_for(engine, "begin")
        def _sqlite_begin(conn):
            # 交易一開始就拿寫入鎖：SQLite 沒有 SELECT ... FOR UPDATE，用這個達到同樣效果
            conn.exec_driver_sql("BEGIN IMMEDIATE")
        return engine
    # pool_pre_ping：Neon 閒置 5 分鐘會休眠，連線前先確認還活著，斷了就重連
    # prepare_threshold=None：不用伺服器端 prepared statement，接 Neon 的 pooled（PgBouncer）連線也不會出錯
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5, pool_recycle=240,
                         connect_args={"prepare_threshold": None})


_current = contextvars.ContextVar("banjia_db_conn", default=None)


@contextlib.contextmanager
def _conn(engine):
    """在 db.transaction() 裡就沿用同一個連線（同一個交易），否則每個操作自己一個交易。"""
    conn = _current.get()
    if conn is not None:
        yield conn
        return
    with engine.begin() as conn:
        yield conn


# ---------------------------------------------------------------- 查詢條件
def _where(table, flt):
    conds = []
    for key, cond in (flt or {}).items():
        col = table.c[key]
        if isinstance(cond, dict):
            for op, val in cond.items():
                if op == "$in":
                    conds.append(col.in_(val))
                elif op == "$ne":
                    conds.append(col.is_distinct_from(val) if val is not None else col.is_not(None))
                else:
                    raise ValueError(f"不支援的查詢條件 {op}")
        elif cond in ("", None) and isinstance(col.type, _KEEP_EMPTY):
            conds.append(col.is_(None))
        else:
            conds.append(col == cond)
    return conds


class Repo:
    """一張主表（加上它的子表）的存取介面。"""

    def __init__(self, database, table):
        self.database = database
        self.table = table
        self.children = CHILDREN.get(table.name, {})

    # -- 讀取
    def _row_to_doc(self, row):
        doc = {}
        for col in self.table.columns:
            val = row._mapping[col.name]
            if val is None and not isinstance(col.type, _KEEP_EMPTY):
                continue
            doc[col.name] = val
        return doc

    def _attach_children(self, conn, docs):
        if not docs or not self.children:
            return docs
        ids = [d["_id"] for d in docs]
        for field, (child, fk_col) in self.children.items():
            groups = {i: [] for i in ids}
            rows = conn.execute(select(child).where(child.c[fk_col].in_(ids)).order_by(child.c[fk_col], child.c.pos))
            names = [c.name for c in child.columns if c.name not in ("id", fk_col, "pos")]
            for row in rows:
                m = row._mapping
                item = {}
                for n in names:
                    v = m[n]
                    if v is None and not isinstance(child.c[n].type, _KEEP_EMPTY):
                        continue
                    item[n] = v
                groups[m[fk_col]].append(item)
            for d in docs:
                d[field] = groups[d["_id"]]
        return docs

    def find(self, flt=None, sort=None):
        stmt = select(self.table).where(*_where(self.table, flt))
        if sort:
            key, direction = sort
            col = self.table.c[key]
            stmt = stmt.order_by(col.desc() if direction < 0 else col.asc(), self.table.c["_id"])
        with _conn(self.database.engine) as conn:
            docs = [self._row_to_doc(r) for r in conn.execute(stmt)]
            return self._attach_children(conn, docs)

    def find_one(self, flt):
        stmt = select(self.table).where(*_where(self.table, flt)).limit(1)
        with _conn(self.database.engine) as conn:
            row = conn.execute(stmt).first()
            if row is None:
                return None
            return self._attach_children(conn, [self._row_to_doc(row)])[0]

    def count(self, flt=None):
        stmt = select(func.count()).select_from(self.table).where(*_where(self.table, flt))
        with _conn(self.database.engine) as conn:
            return conn.execute(stmt).scalar_one()

    # -- 寫入
    def _split(self, doc):
        cols, kids = {}, {}
        for key, val in doc.items():
            if key in self.children:
                kids[key] = val or []
            elif key in self.table.c:
                cols[key] = val
            else:
                raise KeyError(f"資料表 {self.table.name} 沒有欄位 {key}")
        return cols, kids

    def _insert_children(self, conn, parent_id, field, items, start=0):
        child, fk_col = self.children[field]
        if items:
            conn.execute(child.insert(), [dict(item, **{fk_col: parent_id, "pos": start + i})
                                          for i, item in enumerate(items)])

    def insert_one(self, doc):
        doc.setdefault("_id", new_id())
        cols, kids = self._split(doc)
        with _conn(self.database.engine) as conn:
            conn.execute(self.table.insert().values(**cols))
            for field, items in kids.items():
                self._insert_children(conn, doc["_id"], field, items)
        return doc["_id"]

    def update_one(self, flt, update):
        """更新第一筆符合條件的資料，回傳實際更新筆數（0 或 1）。
        條件裡放「目前狀態」（例如 status=待主管覆核），兩個人同時簽核時只有先到的那個會成功。"""
        sets, kids = self._split(update.get("$set", {}))
        pushes = update.get("$push", {})
        for field in pushes:
            if field not in self.children:
                raise KeyError(f"{self.table.name}.{field} 不是子表，不能 $push")
        t = self.table
        with _conn(self.database.engine) as conn:
            # 先鎖住要改的那一列（PostgreSQL：SELECT ... FOR UPDATE；SQLite 已經在交易開頭拿到寫入鎖）
            target = conn.execute(select(t.c["_id"]).where(*_where(t, flt)).limit(1).with_for_update()).scalar()
            if target is None:
                return 0
            if sets:
                conn.execute(t.update().where(t.c["_id"] == target).values(**sets))
            for field, items in kids.items():
                child, fk_col = self.children[field]
                conn.execute(child.delete().where(child.c[fk_col] == target))
                self._insert_children(conn, target, field, items)
            for field, item in pushes.items():
                child, fk_col = self.children[field]
                start = conn.execute(select(func.coalesce(func.max(child.c.pos) + 1, 0))
                                     .where(child.c[fk_col] == target)).scalar_one()
                self._insert_children(conn, target, field, [item], start)
            return 1

    def delete_many(self, flt=None):
        with _conn(self.database.engine) as conn:
            conn.execute(self.table.delete().where(*_where(self.table, flt)))

    def lock(self, _id):
        """在交易裡鎖住一列（例如鎖住案件再算下一個訪視次數），其他人要等這個交易結束。"""
        with _conn(self.database.engine) as conn:
            return conn.execute(select(self.table.c["_id"]).where(self.table.c["_id"] == _id)
                                .with_for_update()).scalar()

    def max_value(self, column, flt=None):
        with _conn(self.database.engine) as conn:
            return conn.execute(select(func.max(self.table.c[column])).where(*_where(self.table, flt))).scalar()


# ---------------------------------------------------------------- 舊資料庫升級
# create_all 只會建「還沒有的資料表」，已經存在的表不會自己長出新欄位。
# 雲端的 Neon 資料庫會一直留著，所以新版本加的欄位、改過的狀態清單要在啟動時補上。
NEW_COLUMNS = {"cases": ["followups", "rejects"], "visits": ["unknowns"]}


def upgrade_schema(engine):
    from sqlalchemy import inspect, text
    from sqlalchemy.schema import CreateTable
    with engine.begin() as conn:
        insp = inspect(conn)
        for tname, cols in NEW_COLUMNS.items():
            have = {c["name"] for c in insp.get_columns(tname)}
            for col in cols:
                if col not in have:
                    ctype = metadata.tables[tname].c[col].type.compile(dialect=engine.dialect)
                    conn.execute(text(f'ALTER TABLE {tname} ADD COLUMN "{col}" {ctype}'))
        # 狀態清單（CHECK 約束）多了新狀態：PostgreSQL 直接換約束
        if engine.dialect.name == "postgresql":
            current = conn.execute(text("SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                                        "WHERE conname = 'ck_cases_status'")).scalar() or ""
            if CASE_STATUS[-1] not in current:
                quoted = ", ".join(f"'{v}'" for v in CASE_STATUS)
                conn.execute(text("ALTER TABLE cases DROP CONSTRAINT IF EXISTS ck_cases_status"))
                conn.execute(text(f"ALTER TABLE cases ADD CONSTRAINT ck_cases_status CHECK (status IN ({quoted}))"))
            return
        ddl = conn.execute(text("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'cases'")).scalar() or ""
        if CASE_STATUS[-1] in ddl:
            return
        names = ", ".join(f'"{c["name"]}"' for c in insp.get_columns("cases"))
    # SQLite 不能改約束：照官方步驟（關外鍵 → 建新表 → 搬資料 → 換名字）重建 cases 表，其他表的外鍵照樣指向 cases
    raw = engine.raw_connection()
    try:
        cur = raw.cursor()
        cur.execute("PRAGMA foreign_keys = OFF")
        cur.execute("BEGIN IMMEDIATE")
        cur.execute(str(CreateTable(cases).compile(dialect=engine.dialect)).replace(
            "CREATE TABLE cases", "CREATE TABLE cases_new", 1))
        cur.execute(f"INSERT INTO cases_new ({names}) SELECT {names} FROM cases")
        cur.execute("DROP TABLE cases")
        cur.execute("ALTER TABLE cases_new RENAME TO cases")
        for idx in cases.indexes:
            from sqlalchemy.schema import CreateIndex
            cur.execute(str(CreateIndex(idx).compile(dialect=engine.dialect)))
        cur.execute("COMMIT")
        cur.execute("PRAGMA foreign_keys = ON")
        cur.close()
    finally:
        raw.close()


class Database:
    def __init__(self, url=None):
        self.connect(url)

    def connect(self, url=None):
        self.url = url or database_url()
        self.engine = make_engine(self.url)
        self.backend = "postgresql" if self.engine.dialect.name == "postgresql" else "sqlite"
        metadata.create_all(self.engine)
        upgrade_schema(self.engine)
        for name in COLLECTIONS:
            setattr(self, name, Repo(self, metadata.tables[name]))

    @contextlib.contextmanager
    def transaction(self):
        """把多個寫入包成一個交易：全部成功才寫入，中間出錯就全部還原。可以巢狀使用。"""
        if _current.get() is not None:
            yield self
            return
        with self.engine.begin() as conn:
            token = _current.set(conn)
            try:
                yield self
            finally:
                _current.reset(token)

    def reset_all(self):
        """清空所有資料（重設展示資料用）。依外鍵相依的反方向刪，子表先刪。"""
        with self.transaction():
            with _conn(self.engine) as conn:
                conn.execute(recordings.update().values(visit_id=None))  # 先拆掉錄音 ↔ 訪視的互相參照
                for table in reversed(metadata.sorted_tables):
                    conn.execute(table.delete())


db = Database()
