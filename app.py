import streamlit as st
import psycopg2
from sqlalchemy import create_engine
from contextlib import contextmanager
import pandas as pd
import os
import time
import base64  # 🌟 改用 base64，這是可逆的編碼套件
import requests  # 🌟 新增：用於向 API 查詢 IP 的地理位置
import datetime
import extra_streamlit_components as stx
from psycopg2 import pool  # 👈 🌟 請加入這一行，引入高速連線池套件

# 👇 🌟 新增這段：讀取 Zeabur 上的 1shop 金鑰
ONESHOP_APP_ID = os.getenv("ONESHOP_APP_ID")
ONESHOP_SECRET = os.getenv("ONESHOP_SECRET")

# --- 密碼編解碼工具 ---
def encode_pw(pw):
    """將密碼編碼隱藏 (存入資料庫時使用)"""
    return base64.b64encode(pw.encode('utf-8')).decode('utf-8')

def decode_pw(pw_encoded):
    """將密碼解碼回明文 (顯示在後台畫面上時使用)"""
    try:
        return base64.b64decode(pw_encoded.encode('utf-8')).decode('utf-8')
    except:
        return pw_encoded  # 萬一解碼失敗，就顯示原字串

# --- 1. 基礎設定與整地 ---
os.makedirs("product_images", exist_ok=True)
st.set_page_config(page_title="強盛集團 ERP", layout="wide", initial_sidebar_state="expanded")

# 👇 覆蓋開始：升級為企業級專業 ERP 視覺視覺語法 (修復側邊欄按鈕字體隱形問題) 👇
enterprise_erp_style = """
            <style>
            /* 1. 隱藏 Streamlit 官方浮水印與徽章 */
            footer {visibility: hidden;}    
            div[class^="viewerBadge_container"] { display: none !important; }
            div[class^="styles_viewerBadge"] { display: none !important; }
            .viewerBadge_container__1QSob { display: none !important; }
            .styles_viewerBadge__1yB5_ { display: none !important; }
            
            /* 2. 全域字體與專業商務背景 */
            html, body, [data-testid="stAppViewContainer"] {
                font-family: "Inter", "Segoe UI", "SF Pro Display", "Microsoft JhengHei", sans-serif !important;
                background-color: #F4F6F9 !important;
            }
            
            /* 3. 側邊欄 (Sidebar) 企業化高階深色調 */
            [data-testid="stSidebar"] {
                background-color: #0F172A !important; 
                border-right: 1px solid #1E293B !important;
            }
            /* 🌟 確保側邊欄大部分字體是白色 */
            [data-testid="stSidebar"] * {
                color: #F8FAFC !important;
            }
            /* 🌟 排除條款：強制一般按鈕維持深黑色 */
            [data-testid="stSidebar"] button[kind="secondary"] * {
                color: #0F172A !important;
            }
            /* 🌟 確保側邊欄輸入框、下拉選單的文字與背景不被全域白色覆蓋 */
            [data-testid="stSidebar"] input,
            [data-testid="stSidebar"] input[type="number"],
            [data-testid="stSidebar"] div[data-baseweb="input"] input, 
            [data-testid="stSidebar"] div[data-baseweb="select"] * {
                color: #0F172A !important;
                -webkit-text-fill-color: #0F172A !important; /* 🌟 修復 Chrome/Safari 強制變白的問題 */
                background-color: #FFFFFF !important;
            }

            /* 4. 頂部功能標籤頁 (Tabs) */
            button[data-baseweb="tab"] {
                font-size: 14px !important;
                font-weight: 600 !important;
                color: #475569 !important;
                border-bottom: 2px solid transparent !important;
                padding: 10px 16px !important;
            }
            button[data-baseweb="tab"][aria-selected="true"] {
                color: #2563EB !important; 
                border-bottom: 2px solid #2563EB !important;
                background-color: rgba(37, 99, 235, 0.04) !important;
            }

            /* 5. 卡片式容器升級 (st.container) */
            div[data-testid="stElementContainer"] > div[style*="border"] {
                background-color: #FFFFFF !important;
                border: 1px solid #E2E8F0 !important;
                border-radius: 6px !important;
                box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05) !important;
                padding: 18px !important;
                margin-bottom: 12px !important;
            }

            /* 6. 核心數據指標 (st.metric) */
            div[data-testid="stMetric"] {
                background-color: #FFFFFF !important;
                border: 1px solid #E2E8F0 !important;
                border-radius: 6px !important;
                padding: 14px 18px !important;
                box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05) !important;
            }
            div[data-testid="stMetricLabel"] > div {
                color: #475569 !important; 
                font-weight: 600 !important;
            }
            div[data-testid="stMetricValue"] > div {
                color: #0F172A !important; 
                font-weight: 700 !important;
            }

            /* 7. 系統按鈕 (st.button) 結構優化 */
            button[kind="primary"] {
                background-color: #2563EB !important;
                border-radius: 4px !important;
                border: none !important;
            }
            button[kind="primary"] * {
                color: #FFFFFF !important;
                font-weight: 600 !important;
            }
            button[kind="primary"]:hover { background-color: #1D4ED8 !important; }
            
            button[kind="secondary"] {
                background-color: #FFFFFF !important;
                border-radius: 4px !important;
                border: 1px solid #CBD5E1 !important;
            }
            button[kind="secondary"] * {
                color: #0F172A !important;
                font-weight: 500 !important;
            }
            button[kind="secondary"]:hover {
                border-color: #94A3B8 !important;
                background-color: #F8FAFC !important;
            }

            /* 8. 確保所有輸入框的文字是深色，背景是白色 */
            div[data-baseweb="input"],
            div[data-baseweb="input"] input, 
            div[data-baseweb="select"] div,
            textarea {
                color: #0F172A !important;
                background-color: #FFFFFF !important;
                border-radius: 4px !important;
            }
            
            /* 🌟 終極修正：暴力鎖定所有 Streamlit 的 + / - 按鈕 (包含 SVG, Button, Div 結構)，強制顯示深黑色！ */
            [data-testid="stNumberInputStepDown"], 
            [data-testid="stNumberInputStepUp"],
            [data-testid="stNumberInputStepDown"] svg, 
            [data-testid="stNumberInputStepUp"] svg,
            div[data-baseweb="input"] button,
            div[data-baseweb="input"] button svg,
            div[data-baseweb="input"] div[role="button"],
            div[data-baseweb="input"] div[role="button"] svg {
                fill: #0F172A !important;
                color: #0F172A !important;
            }
            </style>
            """
st.markdown(enterprise_erp_style, unsafe_allow_html=True)
# 👆 覆蓋結束 👆

# --- 2. 穩定的資料庫連線 (終極智能包裝器 + 高速連線池) ---
@st.cache_resource
def get_connection_pool():
    db_url = os.getenv("DB_URL")
    if not db_url:
        # 🌟 防呆：如果找不到網址，溫柔地阻斷執行，防止伺服器發生 500 死機
        st.error("⚠️ 本機測試錯誤：找不到資料庫網址！請設定 DB_URL 環境變數。")
        st.stop() 
        
    return pool.ThreadedConnectionPool(
        1, 20, 
        db_url, 
        keepalives=1,
        keepalives_idle=30,     
        keepalives_interval=10, 
        keepalives_count=5      
    )

class PostgresCursorWrapper:
    def __init__(self, cursor):
        self.cursor = cursor
        
    def execute(self, query, params=None):
        pg_query = query.replace("?", "%s")
        if "INSERT OR REPLACE INTO products" in pg_query:
            pg_query = pg_query.replace("INSERT OR REPLACE INTO products", "INSERT INTO products")
            pg_query += " ON CONFLICT (編碼) DO UPDATE SET 類別=EXCLUDED.類別, 品牌=EXCLUDED.品牌, 名稱=EXCLUDED.名稱, 備註=EXCLUDED.備註, 圖片路徑=EXCLUDED.圖片路徑"
            
        if params:
            self.cursor.execute(pg_query, params)
        else:
            self.cursor.execute(pg_query)
        return self
        
    def __getattr__(self, attr):
        return getattr(self.cursor, attr)

class PostgresConnWrapper:
    def __init__(self, conn):
        self.conn = conn
    def cursor(self):
        return PostgresCursorWrapper(self.conn.cursor())
    def execute(self, query, params=None):
        cur = self.cursor()
        cur.execute(query, params)
        return cur
    def commit(self):
        self.conn.commit()
    def rollback(self):              # 👈 🌟 補上這個救命指令
        self.conn.rollback()         # 👈 🌟 補上這個救命指令
    def close(self):
        pass # 交給連線池管理

@contextmanager
def get_db():
    db_pool = get_connection_pool()
    conn = None
    
    # 🌟 核心修正：把取得連線 (getconn) 放進 try 裡面，防止網路中斷時直接當機
    for _ in range(3):
        try:
            conn = db_pool.getconn() 
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.close()
            break # 資料庫有回應！跳出迴圈
        except (psycopg2.OperationalError, psycopg2.DatabaseError):
            if conn:
                db_pool.putconn(conn, close=True)
                conn = None
                
    if not conn:
        st.error("🚨 無法連線至雲端資料庫，請檢查網路狀態。")
        st.stop()
        
    try:
        yield PostgresConnWrapper(conn)
    finally:
        db_pool.putconn(conn)
        
# ==========================================
# 👇 🌟 請將這整段完整貼在 finally: db_pool.putconn(conn) 的正下方 👇
# ==========================================

# 1. 給 Pandas 專用的引擎 (🌟 加上快取，防止無限建立連線撐爆記憶體！)
@st.cache_resource
def get_db_engine():
    db_url = os.getenv("DB_URL") or os.getenv("DATABASE_URL") or ""
    if db_url:
        # 加入 pool_size 限制，保護資料庫連線不溢出
        return create_engine(db_url.replace("postgres://", "postgresql://"), pool_size=5, max_overflow=10)
    return None

# 2. 🌟 攔截 Pandas 警告並優化記憶體 (終極安全綁定版) 
import warnings
warnings.filterwarnings('ignore', category=UserWarning, module='pandas')

# 確保只會被攔截一次，且原始函數綁定在 pd 本身上，不怕 Streamlit 失憶
if not hasattr(pd, '_erp_orig_read_sql'):
    pd._erp_orig_read_sql = pd.read_sql
    
    def _erp_safe_read_sql(sql, con, *args, **kwargs):
        # 如果發現使用的是自訂的連線包裝器，就自動切換成我們的高速快取引擎
        if isinstance(con, PostgresConnWrapper):
            engine = get_db_engine()
            if engine is not None:
                con = engine
                # 自動修正語法：將 SQLite 的 ? 參數替換為 PostgreSQL 專用的 %s
                if isinstance(sql, str) and kwargs.get('params') is not None:
                    sql = sql.replace("?", "%s")
        return pd._erp_orig_read_sql(sql, con, *args, **kwargs)

    pd.read_sql = _erp_safe_read_sql

# ==========================================
# 👆 🌟 貼上到此結束，下方緊接著就是 init_db_v7() 👆
# ==========================================
    
# --- 3. 初始化資料庫與預設權限 ---
@st.cache_resource
def init_db_v7():
    with get_db() as conn:
        cursor = conn.cursor()
        
        # 1. 建立系統核心表格
        cursor.execute('''CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT, nickname TEXT DEFAULT '', last_active REAL DEFAULT 0, admin_remark TEXT DEFAULT '')''')
        
        cursor.execute('''CREATE TABLE IF NOT EXISTS permissions (role TEXT, module TEXT, can_view BOOLEAN, can_edit BOOLEAN, can_upload BOOLEAN, can_download BOOLEAN)''')
        
        cursor.execute('''CREATE TABLE IF NOT EXISTS user_perms (username TEXT, module TEXT, can_view BOOLEAN DEFAULT FALSE, can_edit BOOLEAN DEFAULT FALSE, can_upload BOOLEAN DEFAULT FALSE, can_download BOOLEAN DEFAULT FALSE, PRIMARY KEY (username, module))''')
        
        # 2. 商品資料表
        cursor.execute('''CREATE TABLE IF NOT EXISTS products (編碼 TEXT PRIMARY KEY, 類別 TEXT, 品牌 TEXT, 名稱 TEXT, 備註 TEXT, 圖片路徑 TEXT)''')
        
        # 3. 庫存管理表 (SQLite 的 AUTOINCREMENT 在 PG 叫做 SERIAL)
        cursor.execute('''CREATE TABLE IF NOT EXISTS inventory (id SERIAL PRIMARY KEY, 編碼 TEXT, 倉庫位置 TEXT, 數量 INTEGER, 單支成本_RMB REAL, 採購廠商 TEXT, 採購金額_RMB REAL, 進貨日期 DATE)''')
        
        # 4. 匯率設定表 (取代 INSERT OR IGNORE)
        cursor.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value REAL)''')
        cursor.execute("INSERT INTO settings (key, value) VALUES ('exchange_rate', 4.5) ON CONFLICT (key) DO NOTHING")
        
        # 5. 採購單與明細表
        cursor.execute('''CREATE TABLE IF NOT EXISTS procurement_orders (order_id TEXT PRIMARY KEY, date DATE, supplier TEXT, total_qty INTEGER, total_amount_rmb REAL, total_amount_twd REAL, warehouse TEXT, staff TEXT, status TEXT DEFAULT '待驗收')''')
        cursor.execute('''CREATE TABLE IF NOT EXISTS procurement_items (id SERIAL PRIMARY KEY, order_id TEXT, code TEXT, qty INTEGER, unit_price_rmb REAL, total_price_rmb REAL)''')

        # 6. 動態倉庫與日誌表
        cursor.execute('''CREATE TABLE IF NOT EXISTS warehouses (name TEXT PRIMARY KEY)''')
        cursor.execute("SELECT count(*) FROM warehouses")
        if cursor.fetchone()[0] == 0:
            for w in ['台灣黃興-商品', '東莞熙元-商品', '台灣黃興-樣品', '退換貨倉']:
                cursor.execute("INSERT INTO warehouses (name) VALUES (%s) ON CONFLICT (name) DO NOTHING", (w,))
                
        cursor.execute('''CREATE TABLE IF NOT EXISTS login_logs (id SERIAL PRIMARY KEY, username TEXT, login_time TEXT, ip TEXT, location TEXT, device TEXT)''')
        
        # 7. 預設 Admin 帳號
        cursor.execute("INSERT INTO users (username, password, nickname, role) VALUES ('admin', %s, '總管理員', 'Admin') ON CONFLICT (username) DO NOTHING", (encode_pw('123456'),))

        # 🌟 自動建立指定的 CS 訪客/客服帳號
        cursor.execute("INSERT INTO users (username, password, nickname, role) VALUES ('CS', %s, '客服', 'CS') ON CONFLICT (username) DO NOTHING", (encode_pw('123456'),))
        
        # 🌟 為 CS 帳號預設設定：僅允許查看「訂單明細」，其餘全部關閉
        default_cs_perms = [
            ("CS", "首頁", False, False, False, False),
            ("CS", "商品訊息", False, False, False, False),
            ("CS", "商品庫存", False, False, False, False),
            ("CS", "採購管理", False, False, False, False),
            ("CS", "訂單明細", True, False, False, False),  # 僅允許查看
            ("CS", "財務報表", False, False, False, False),
        ]
        for p in default_cs_perms:
            cursor.execute("""
                INSERT INTO user_perms (username, module, can_view, can_edit, can_upload, can_download) 
                VALUES (%s, %s, %s, %s, %s, %s) 
                ON CONFLICT (username, module) DO NOTHING
            """, p)
        
        # 8. 日誌表
        cursor.execute('''CREATE TABLE IF NOT EXISTS product_logs (id SERIAL PRIMARY KEY, timestamp TEXT, operator TEXT, action_type TEXT, details TEXT)''')
        cursor.execute('''CREATE TABLE IF NOT EXISTS inventory_logs (id SERIAL PRIMARY KEY, timestamp TEXT, operator TEXT, action_type TEXT, details TEXT)''')
        cursor.execute('''CREATE TABLE IF NOT EXISTS system_logs (id SERIAL PRIMARY KEY, timestamp TEXT, module TEXT, operator TEXT, action_type TEXT, details TEXT)''')
        
        # 9. 客戶訂單明細表
        cursor.execute('''CREATE TABLE IF NOT EXISTS customer_orders (
            訂單編號 TEXT PRIMARY KEY, 訂單日期 DATE, 訂單連結 TEXT, 姓名 TEXT, 電話 TEXT, 門市 TEXT, 店號 TEXT,
            品項內容 TEXT, 下單總數 INTEGER, 包裹應收 REAL, 商品成本 REAL, 物流運費 REAL, 物流運費_RMB REAL DEFAULT 0.0,
            出貨成本 REAL, 訂單損益 REAL, 物流編號 TEXT, 取貨狀態 TEXT DEFAULT '待出貨', 取貨日期 DATE,
            信箱 TEXT DEFAULT '', 顧客備註 TEXT DEFAULT '', 商家備註 TEXT DEFAULT ''
        )''')
        
        # 👇 新增 10. 每日廣告費紀錄表 👇
        cursor.execute('''CREATE TABLE IF NOT EXISTS daily_ad_spend (
            date DATE PRIMARY KEY, 
            spend_usd REAL, 
            exchange_rate REAL, 
            spend_twd REAL
        )''')
        
        # 👇 🌟 新增 11. 系統異動時間戳記表 (用來實現秒開又即時的黑科技) 👇
        cursor.execute('''CREATE TABLE IF NOT EXISTS system_status (
            table_name TEXT PRIMARY KEY,
            last_modified REAL
        )''')
        # 確保重要的大表都有初始時間戳
        for t in ['customer_orders', 'products', 'inventory', 'daily_ad_spend', 'procurement_orders']:
            cursor.execute("INSERT INTO system_status (table_name, last_modified) VALUES (%s, %s) ON CONFLICT (table_name) DO NOTHING", (t, time.time()))

        conn.commit()
        
init_db_v7()

# 👇 🌟 終極秒開 + 絕對即時引擎：Smart Session State 👇
def get_smart_data(table_name, sql_query):
    """
    智能數據引擎：只花 0.001 秒問資料庫有沒有人改過資料。
    沒人改過 -> 瞬間丟出記憶體裡的資料 (秒開)。
    有人改過 -> 拉取最新資料並存進記憶體 (絕對即時)。
    """
    state_key_df = f"smart_df_{table_name}"
    state_key_time = f"smart_time_{table_name}"
    
    with get_db() as conn:
        # 1. 瞬間查詢資料庫中該表的「最後異動時間」
        cursor = conn.cursor()
        cursor.execute("SELECT last_modified FROM system_status WHERE table_name = %s", (table_name,))
        res = cursor.fetchone()
        db_last_modified = res[0] if res else time.time()
        
        # 2. 檢查記憶體：如果記憶體沒資料，或是記憶體裡的時間比資料庫舊 -> 重新拉資料！
        if state_key_df not in st.session_state or st.session_state.get(state_key_time, 0) < db_last_modified:
            df = pd.read_sql(sql_query, conn)
            st.session_state[state_key_df] = df
            st.session_state[state_key_time] = db_last_modified
            return df
        else:
            # 3. 如果時間一樣，代表沒人改過資料 -> 瞬間吐出記憶體裡的資料！
            return st.session_state[state_key_df]

def mark_table_changed(table_name):
    """當我們有新增、修改、刪除資料時，呼叫這個函數，標記該表已經被更動"""
    with get_db() as conn:
        # 👇 升級：使用 INSERT ON CONFLICT，確保即使是新表也能自動加入時間監控！
        conn.execute("""
            INSERT INTO system_status (table_name, last_modified) 
            VALUES (%s, %s) 
            ON CONFLICT (table_name) DO UPDATE SET last_modified = EXCLUDED.last_modified
        """, (table_name, time.time()))
        conn.commit()
# 👆 智能引擎設定結束 👆

# --- 日誌自動寫入工具群 ---
def log_inventory_change(operator, action_type, details):
    with get_db() as conn:
        conn.execute("INSERT INTO inventory_logs (timestamp, operator, action_type, details) VALUES (%s, %s, %s, %s)", (time.strftime('%Y-%m-%d %H:%M:%S'), operator, action_type, details))
        conn.commit()
        
def log_product_change(operator, action_type, details):
    with get_db() as conn:
        conn.execute("INSERT INTO product_logs (timestamp, operator, action_type, details) VALUES (%s, %s, %s, %s)", (time.strftime('%Y-%m-%d %H:%M:%S'), operator, action_type, details))
        conn.commit()

def log_system_action(module, operator, action_type, details):
    with get_db() as conn:
        conn.execute("INSERT INTO system_logs (timestamp, module, operator, action_type, details) VALUES (%s, %s, %s, %s, %s)", (time.strftime('%Y-%m-%d %H:%M:%S'), module, operator, action_type, details))
        conn.commit()

# --- 自動抓取並記錄登入歷程工具 ---
def log_login_event(username):
    try:
        headers = st.context.headers
        # 🌟 強化：一次抓取多種常見的代理 IP 標頭 (優先度：CF > Forwarded > Real)
        ip_raw = headers.get("CF-Connecting-IP") or headers.get("X-Forwarded-For") or headers.get("X-Real-IP") or ""
        
        if ip_raw:
            ip = ip_raw.split(",")[0].strip()
        else:
            ip = "未知 IP"
            
        # 抓取瀏覽器裝置資訊
        device = headers.get("User-Agent", "未知裝置/瀏覽器")
    except Exception:
        ip, device = "未知 IP", "無法辨識裝置"

    location = "未知地點"
    
    # 判斷是否為內網 IP
    is_local = not ip or ip == "未知 IP" or ip == "127.0.0.1" or ip == "::1" or ip.startswith("192.168.") or ip.startswith("10.")

    try:
        if not is_local:
            # 🌟 只在有真實外網 IP 時去查詢 (絕對不查伺服器本身的 IP)
            api_url = f"http://ip-api.com/json/{ip}?lang=zh-TW"
            response = requests.get(api_url, timeout=5).json()
            
            if response.get("status") == "success":
                country = response.get('country', '')
                city = response.get('city', response.get('regionName', ''))
                location = f"{country}－{city}" if city else country
            else:
                location = "無法解析該 IP 地理位置"
        else:
            location = "內部區域網路 (無真實對外 IP)"
    except Exception:
        location = "地理定位查詢超時"

    with get_db() as conn:
        conn.execute("INSERT INTO login_logs (username, login_time, ip, location, device) VALUES (?, ?, ?, ?, ?)", 
                     (username, time.strftime('%Y-%m-%d %H:%M:%S'), ip, location, device))
        conn.commit()
    # 👇 🌟 標記資料庫異動：告訴智能引擎有新登入紀錄了
    mark_table_changed("login_logs")

# --- 🌟 4. 全新顆粒化權限檢查工具 ---
def check_perm(role_string, module, action="can_view"):
    """動態檢查當前登入者是否具備特定模組的 View/Edit/Upload/Download 權限"""
    if str(role_string) == "Admin": 
        return True
    
    # 抓取登入時存在 Session 的權限字典
    perms = st.session_state.get('perms', {})
    mod_perms = perms.get(module, {})
    return bool(mod_perms.get(action, False))

# --- 5. 系統登入 ---
# --- 🌟 初始化 Cookie 管理器 ---
cookie_manager = stx.CookieManager(key="cookie_manager")

# 👇 🌟 終極殺手鐧：強迫系統在剛打開網頁時等待，確保抓到瀏覽器的 Cookie 👇
if 'cookie_synced' not in st.session_state:
    with st.spinner("🔄 正在安全驗證連線與同步環境..."):
        st.session_state['cookie_synced'] = True
        time.sleep(1)  # 放寬至 1 秒，確保手機 APP (較慢) 的 Webview 也能成功掛載
        st.rerun()
# 👆 殺手鐧結束 👆

TIMEOUT_SECONDS = 3 * 3600  # 核心設定：3 小時完全無動作即判定超時 (3小時 * 3600秒)

# 1. 狀況 A：如果目前已經在登入狀態中，持續監控當前操作是否超時，並即時同步至資料庫
if 'logged_in' in st.session_state and st.session_state['logged_in']:
    current_time = time.time()
    last_active = st.session_state.get('last_active', current_time)
    
    # 檢查是否在不知不覺中閒置超過 3 小時
    if current_time - last_active > TIMEOUT_SECONDS:
        username_to_clear = st.session_state.get('user')
        st.session_state.clear()
        
        # 🌟 關鍵新增：設定一個標記，讓重整後的登入畫面知道是因為「超時」才被踢出來的
        st.session_state['timeout_logged_out'] = True 
        
        if cookie_manager.get('erp_auto_login'):
            cookie_manager.delete('erp_auto_login', key="del_cookie_timeout")
        with get_db() as conn:
            conn.execute("UPDATE users SET last_active = 0 WHERE username = ?", (str(username_to_clear),))
            conn.commit()
            
        # 🌟 移除原本會被刷掉的 st.warning 與 sleep，直接重整
        st.rerun()
    else:
        # 有任何點擊或切換模組的短時間操作，刷新 Session 暫存，並立刻回寫資料庫存檔
        st.session_state['last_active'] = current_time
        with get_db() as conn:
            # 🌟 這裡加上 str()，防止純數字帳號讓 PostgreSQL 崩潰
            conn.execute("UPDATE users SET last_active = ? WHERE username = ?", (current_time, str(st.session_state['user'])))
            conn.commit()

# 2. 狀況 B：若網頁剛被重開 (Session 暫存全空)，嘗試由 Cookie 與資料庫時間核對進行安全登入
if 'logged_in' not in st.session_state:
    auto_login_user = cookie_manager.get(cookie="erp_auto_login")
    
    # 🌟 偵錯提示：如果 Cookie 抓不到，嘗試強迫瀏覽器重新整理一次
    if auto_login_user:
        with get_db() as conn:
            cursor = conn.cursor()
            # 🌟 第 1 處修改
            cursor.execute("SELECT role, nickname, last_active FROM users WHERE username = %s", (str(auto_login_user),))
            res = cursor.fetchone()
            if res:
                user_role, user_nick, db_last_active = res[0], res[1], (res[2] if res[2] else 0)
                
                if time.time() - db_last_active < TIMEOUT_SECONDS:
                    # 🌟 第 2 處修改：加上 str()
                    cursor.execute("SELECT module, can_view, can_edit, can_upload, can_download FROM user_perms WHERE username=?", (str(auto_login_user),))
                    perms_data = cursor.fetchall()
                    perm_dict = {row[0]: {'can_view': bool(row[1]), 'can_edit': bool(row[2]), 'can_upload': bool(row[3]), 'can_download': bool(row[4])} for row in perms_data}
                    
                    st.session_state.update({
                        'logged_in': True, 'role': user_role, 'user': auto_login_user, 
                        'nickname': user_nick if user_nick else auto_login_user, 'perms': perm_dict,
                        'last_active': time.time()
                    })
                    # 🌟 第 3 處修改：加上 str()
                    conn.execute("UPDATE users SET last_active = ? WHERE username = ?", (time.time(), str(auto_login_user)))
                    conn.commit()
                    st.rerun() # 成功登入，重整進入系統
                else:
                    cookie_manager.delete('erp_auto_login', key="del_cookie_expired")
    else:
        # 🌟 如果這時候還是沒抓到，且不是第一次進入，可能是被 Chrome 攔截了
        # 我們設定一個標記，強制跳過一次重新嘗試
        if 'retry_count' not in st.session_state:
            st.session_state['retry_count'] = 1
            st.rerun() # 這裡會強制讓網頁閃爍一次，讓 Chrome 有第二次機會加載 Cookie
            
# 3. 狀況 C：完全未登入或已超時，顯示傳統登入介面
if 'logged_in' not in st.session_state:
    
    # 🌟 關鍵新增：在這裡攔截剛剛留下的標記，成功顯示給使用者看！
    if st.session_state.get('timeout_logged_out'):
        st.warning("⚠️ 由於長時間未操作，為保護系統安全，已為您自動登出。")
        st.session_state['timeout_logged_out'] = False # 顯示完畢後清除標記
        
    st.title("📦 強盛集團 | ERP 系統")
    
    mode = st.radio("請選擇模式", ["登入", "註冊"], horizontal=True)
    
    if mode == "登入":
        # 🌟 加回 st.form 限制，強制抓取瀏覽器自動填入的數值
        with st.form("login_form"):
            user = st.text_input("帳號", autocomplete="username")
            pw = st.text_input("密碼", type="password", autocomplete="current-password")
            keep_logged_in = st.checkbox("記住帳號密碼", value=True)
            
            # 使用 form_submit_button，按下的瞬間會強制同步所有輸入框
            submitted = st.form_submit_button("登入", type="primary", use_container_width=True)
            
        if submitted:
            if not user or not pw:
                st.error("請輸入帳號與密碼！")
            else:
                res = None
                with get_db() as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT role, nickname FROM users WHERE username=%s AND password=%s", (user, encode_pw(pw)))
                    res = cursor.fetchone()

                if res:
                    # ✅ 比對成功：觸發登入
                    user_role, user_nick = res[0], res[1]
                    
                    with get_db() as conn:
                        cursor = conn.cursor()
                        cursor.execute("SELECT module, can_view, can_edit, can_upload, can_download FROM user_perms WHERE username=?", (user,))
                        perms_data = cursor.fetchall()
                        perm_dict = {row[0]: {'can_view': bool(row[1]), 'can_edit': bool(row[2]), 'can_upload': bool(row[3]), 'can_download': bool(row[4])} for row in perms_data}
                        
                        current_now = time.time()
                        st.session_state.update({
                            'logged_in': True, 'role': user_role, 'user': user, 
                            'nickname': user_nick if user_nick else user, 'perms': perm_dict,
                            'last_active': current_now
                        })
                        
                        cursor.execute("UPDATE users SET last_active = ? WHERE username = ?", (current_now, user))
                        conn.commit()
                        
                    if keep_logged_in:
                        st.session_state['auto_login_key'] = user
                        cookie_manager.set('erp_auto_login', user, key="set_cookie_login", max_age=604800, same_site="none", secure=True)
                    else:
                        cookie_manager.set('erp_auto_login', user, key="set_cookie_login", same_site="none", secure=True)
                    
                    time.sleep(0.5) 
                    log_login_event(user)
                    st.rerun()
                else:
                    # ❌ 密碼錯誤
                    st.error("帳號或密碼錯誤！")
    else: 
        with st.form("register_form"):
            new_user = st.text_input("設定新帳號", autocomplete="username")
            new_pw = st.text_input("設定新密碼", type="password", autocomplete="new-password")
            confirm_pw = st.text_input("確認密碼", type="password", autocomplete="new-password")
            
            if st.form_submit_button("註冊"):
                if not new_user or not new_pw:
                    st.error("帳號與密碼不可為空！")
                elif new_pw != confirm_pw:
                    st.error("兩次密碼輸入不一致！")
                else:
                    try:
                        with get_db() as conn:
                            cursor = conn.cursor()
                            cursor.execute("INSERT INTO users (username, password, nickname, role) VALUES (?, ?, '', 'CS')", (new_user, encode_pw(new_pw)))
                            conn.commit()
                            st.success(f"註冊成功！帳號【{new_user}】已建立，請通知管理員開放權限後登入。")
                    # 🌟 將 sqlite3 改成 psycopg2
                    except psycopg2.IntegrityError:
                        st.error("❌ 該帳號名稱已被註冊。")
    st.stop()

# --- 6. 側邊欄設計 ---
st.sidebar.title("🏢 強盛集團 ERP")

# 🌟 側邊欄顯示與修改暱稱 (僅修改自己的暱稱)
show_name = st.session_state.get('nickname', st.session_state['user'])

# 使用 HTML 與 Flexbox 確保圖示與文字絕對對齊，並帶有質感的提示框背景
st.sidebar.markdown(f"""
<div style="background-color: rgba(37,99,235,0.1); padding: 12px 16px; border-radius: 6px; border: 1px solid rgba(37,99,235,0.3); margin-bottom: 15px;">
    <div style="display: flex; align-items: center; margin-bottom: 6px;">
        <span style="min-width: 32px; font-size: 16px;">👤</span>
        <span style="font-size: 15px;">登入者： <b>{show_name}</b></span>
    </div>
    <div style="display: flex; align-items: center;">
        <span style="min-width: 32px; font-size: 16px;">🆔</span>
        <span style="font-size: 15px;">帳號： <b>{st.session_state['user']}</b></span>
    </div>
</div>
""", unsafe_allow_html=True)

# 👇 🌟 隱藏 CS 帳號的修改暱稱功能
if st.session_state.get('user') != 'CS':
    with st.sidebar.expander("✏️ 修改我的顯示暱稱"):
        new_nick = st.text_input("輸入新暱稱", value=show_name if show_name != st.session_state['user'] else "")
        if st.button("更新暱稱", use_container_width=True):
            with get_db() as conn:
                conn.execute("UPDATE users SET nickname = ? WHERE username = ?", (new_nick, st.session_state['user']))
                conn.commit()
            st.session_state['nickname'] = new_nick
            st.success("暱稱已更新！")
            time.sleep(0.5)
            st.rerun()

# 👇 更改主動登出按鈕邏輯，徹底清除 Cookie 與資料庫紀錄 👇
if st.sidebar.button("登出系統", use_container_width=True): 
    username_to_clear = st.session_state.get('user')
    st.session_state.clear()
    if cookie_manager.get('erp_auto_login'):
        cookie_manager.delete('erp_auto_login', key="del_cookie_manual")
    with get_db() as conn:
        conn.execute("UPDATE users SET last_active = 0 WHERE username = ?", (username_to_clear,))
        conn.commit()
    time.sleep(0.5) # 確保前端與資料庫寫入完畢
    st.rerun()
    
st.sidebar.divider()

# 🌟 先取得當前使用者的角色，才能進行權限判斷
role = st.session_state['role']

# 👇 1. 動態根據權限生成側邊欄選單 👇
available_modules = []
current_user_id = st.session_state.get('user')

if current_user_id == 'CS':
    # 🌟 特規：帳號名稱為 'CS' 的訪客，強迫只能看到訂單明細，且不重複添加
    available_modules.append("訂單明細")
else:
    # 🌟 一般員工與管理員：預設開放首頁，其餘依照資料庫權限勾選判定
    if check_perm(role, "首頁", "can_view"): available_modules.append("首頁")
    if check_perm(role, "商品訊息", "can_view"): available_modules.append("商品訊息")
    if check_perm(role, "商品庫存", "can_view"): available_modules.append("商品庫存")
    if check_perm(role, "採購管理", "can_view"): available_modules.append("採購管理")
    if check_perm(role, "訂單明細", "can_view"): available_modules.append("訂單明細")
    if check_perm(role, "財務報表", "can_view"): available_modules.append("財務報表")
    if role == "Admin" or current_user_id == 'admin': available_modules.append("權限管理")

# 🌟 防呆：如果該帳號完全沒有任何權限，顯示警告
if not available_modules:
    st.error("🚨 您的帳號目前沒有任何模組的瀏覽權限，請聯絡管理員開通。")
    st.stop()

# 👇 3. 將過濾後的可用清單渲染到側邊欄 👇
menu = st.sidebar.radio(
    "請選擇功能模組：", 
    available_modules,
    key="main_menu"
)
# 👆 動態選單替換結束 👆

# --- 7. 各大模組骨架預覽 ---

if menu == "首頁":
    st.title("🏠 營運儀表板")
    st.write("一眼掌握今日與昨日的關鍵營業數據，包含廣告成效 (ROAS) 追蹤。")
    
    # ==========================================
    # --- 1. 先把所有資料撈出來 (這樣才能放在最上面計算月度總覽) ---
    # ==========================================
    today = pd.Timestamp.today().date()
    yesterday = today - pd.Timedelta(days=1)
    
    # 🌟 呼叫智能引擎 (保證秒開又絕對即時)
    df_orders = get_smart_data("customer_orders", "SELECT 訂單日期, 取貨狀態, 包裹應收, 商品成本, 物流運費 FROM customer_orders").copy()
    df_ad = get_smart_data("daily_ad_spend", "SELECT date, spend_twd FROM daily_ad_spend").copy()

    # 資料清洗與型別轉換
    if not df_orders.empty:
        df_orders['訂單日期_dt'] = pd.to_datetime(df_orders['訂單日期'], errors='coerce').dt.date
        df_orders['包裹應收'] = pd.to_numeric(df_orders['包裹應收'], errors='coerce').fillna(0.0)
        df_orders['商品成本'] = pd.to_numeric(df_orders['商品成本'], errors='coerce').fillna(0.0)
        df_orders['物流運費'] = pd.to_numeric(df_orders['物流運費'], errors='coerce').fillna(0.0)
        df_orders['取貨狀態'] = df_orders['取貨狀態'].fillna('待出貨')
    else:
        df_orders = pd.DataFrame(columns=['訂單日期_dt', '取貨狀態', '包裹應收', '商品成本', '物流運費'])
        
    if not df_ad.empty:
        df_ad['date_dt'] = pd.to_datetime(df_ad['date']).dt.date
    else:
        df_ad = pd.DataFrame(columns=['date_dt', 'spend_twd'])

    # ==========================================
    # --- 4. 計算今日與昨日看板數據 ---
    # ==========================================
    df_today = df_orders[df_orders['訂單日期_dt'] == today]
    df_yest = df_orders[df_orders['訂單日期_dt'] == yesterday]
    
    today_orders_cnt = len(df_today)
    today_rev = df_today['包裹應收'].sum()

    yesterday_orders_cnt = len(df_yest)
    yesterday_rev = df_yest['包裹應收'].sum()

    # --- 3. 畫面渲染：今日/昨日看板 ---
    with st.container(border=True):
        st.markdown("#### 📊 今日與昨日營收概況")
        c1, c2, c3, c4 = st.columns(4)
        
        c1.metric("🟢 今日訂單數", f"{today_orders_cnt} 筆", help="訂單日期為今日的總單數")
        c2.metric("🟢 今日營業額", f"${today_rev:,.0f}", help="訂單日期為今日的『包裹應收』總和")
        c3.metric("🔵 昨日訂單數", f"{yesterday_orders_cnt} 筆", help="訂單日期為昨日的總單數")
        c4.metric("🔵 昨日營業額", f"${yesterday_rev:,.0f}", help="訂單日期為昨日的『包裹應收』總和")

    st.divider()
    
    # ==========================================
    # --- 2. 🏆 每月營運總覽 (顯示在最上方的 10 項關鍵指標) ---
    # ==========================================
    st.markdown("### 🏆 每月營運總覽")
    
    # 建立年月選擇器 (預設為當前年月)
    c_y, c_m, _ = st.columns([1, 1, 2])
    year_options = list(range(2025, 2030))
    default_y_idx = year_options.index(today.year) if today.year in year_options else 1
    sel_y = c_y.selectbox("選擇年份", year_options, index=default_y_idx, key="month_y")
    sel_m = c_m.selectbox("選擇月份", list(range(1, 13)), index=today.month - 1, key="month_m")

    # 篩選出該月份的所有訂單與廣告費
    mask_orders_m = (pd.to_datetime(df_orders['訂單日期_dt']).dt.year == sel_y) & (pd.to_datetime(df_orders['訂單日期_dt']).dt.month == sel_m)
    df_m_orders = df_orders[mask_orders_m]
    
    mask_ad_m = (pd.to_datetime(df_ad['date_dt']).dt.year == sel_y) & (pd.to_datetime(df_ad['date_dt']).dt.month == sel_m)
    df_m_ad = df_ad[mask_ad_m]

    # --- 每月各項基礎數據計算 ---
    ad_m = df_m_ad['spend_twd'].sum() if not df_m_ad.empty else 0
    orders_cnt_m = len(df_m_orders)
    rev_m = df_m_orders['包裹應收'].sum()
    prod_cost_m = df_m_orders['商品成本'].sum()
    ship_fee_m = df_m_orders['物流運費'].sum()

    # 月度狀態篩選 (針對已簽收的實際收入)
    picked_mask_m = df_m_orders['取貨狀態'].isin(['簽收'])
    picked_cnt_m = picked_mask_m.sum()
    actual_rev_m = df_m_orders.loc[picked_mask_m, '包裹應收'].sum()
    actual_prod_m = df_m_orders.loc[picked_mask_m, '商品成本'].sum()

    # --- 10 大關鍵指標深度計算 ---
    actual_cost_m = actual_prod_m + ship_fee_m
    est_profit_m = rev_m - prod_cost_m - ship_fee_m - ad_m
    actual_profit_m = actual_rev_m - actual_cost_m - ad_m
    
    # 百分比與小數點格式轉換
    pickup_rate_m = (picked_cnt_m / orders_cnt_m * 100) if orders_cnt_m > 0 else 0
    
    est_total_cost_m = prod_cost_m + ship_fee_m + ad_m
    est_roi_m = (est_profit_m / est_total_cost_m) if est_total_cost_m > 0 else 0
    
    actual_total_cost_m = actual_cost_m + ad_m
    actual_roi_m = (actual_profit_m / actual_total_cost_m) if actual_total_cost_m > 0 else 0
    
    # 👇 改名為 實際 ROAS (維持使用總營業額 rev_m 計算)
    total_roas_m = (rev_m / ad_m) if ad_m > 0 else 0
    
    ad_pct_m = (ad_m / rev_m * 100) if rev_m > 0 else 0
    prod_pct_m = (prod_cost_m / rev_m * 100) if rev_m > 0 else 0

    # 渲染月度看板 (重新排列為三排配置，完美容納 12 個指標，維持寬敞不擠壓)
    with st.container(border=True):
        # 第一排：營收與利潤指標 (4個) - 將預估與實際左右對比
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("營業額", f"${rev_m:,.0f}", help="該月所有訂單的『包裹應收』總和")
        m2.metric("預估利潤", f"${est_profit_m:,.0f}", help="營業額 - (該月總商品成本 + 總運費 + 總廣告費)")
        # 👇 新增：實取金額 (直接讀取上面算好的 actual_rev_m)
        m3.metric("實取金額", f"${actual_rev_m:,.0f}", help="僅計算狀態為「簽收」的包裹應收總和")
        m4.metric("實際利潤", f"${actual_profit_m:,.0f}", help="實取金額 - (已簽收的商品成本 + 該月所有訂單的總運費 + 總廣告費)")
        
        st.divider()
        
        # 第二排：物流與廣告開銷 (4個)
        m5, m6, m7, m8 = st.columns(4)
        m5.metric("取件率", f"{pickup_rate_m:.1f}%", help="狀態為「簽收」的訂單數 ÷ 該月總訂單數")    # 👈 從第一排移下來
        m6.metric("預估 ROI", f"{est_roi_m:.2f}", help="預估利潤 ÷ (總商品成本 + 總運費 + 總廣告費)")
        m7.metric("實際 ROI", f"{actual_roi_m:.2f}", help="實際利潤 ÷ (已簽收的商品成本 + 該月總運費 + 總廣告費)")
        m8.metric("實際 ROAS", f"{total_roas_m:.2f}", help="營業額 ÷ 總廣告費")

        st.divider()
        
        # 第三排：商品成本與投資報酬率 (4個)
        m9, m10, m11, m12 = st.columns(4) 
        m9.metric("商品佔比", f"{prod_pct_m:.1f}%", help="總商品成本 ÷ 營業額")     # 👈 從第二排移下來
        m10.metric("總運費", f"${ship_fee_m:,.0f}", help="該月份所有訂單的物流運費總和")
        m11.metric("廣告佔比", f"{ad_pct_m:.1f}%", help="總廣告費 ÷ 營業額")
        m12.metric("總廣告費", f"${ad_m:,.0f}", help="手動輸入的分攤後當月廣告花費總計")

    st.divider()

    # ==========================================
    # --- 3. 🤖 系統智能營運解析 (自動診斷數據) ---
    # ==========================================
    with st.expander("🤖 點此查看本月【系統智能營運解析】", expanded=True):
        if orders_cnt_m == 0:
            st.info("💡 本月尚無任何訂單資料，系統暫時無法進行解析。")
        else:
            st.markdown("#### 📊 系統自動診斷報告")
            
            # 1. 取貨健康度解析
            if pickup_rate_m >= 70:
                st.success(f"✅ **取件健康度極佳 ({pickup_rate_m:.1f}%)**：顧客黏著度與購買意願非常高，物流未取損耗極低，請繼續保持！")
            elif pickup_rate_m >= 50:
                st.warning(f"⚠️ **取件健康度尚可 ({pickup_rate_m:.1f}%)**：未取件率開始吃掉您的利潤。建議加強「出貨簡訊通知」或客服手動追蹤未取客。")
            else:
                st.error(f"🚨 **取件健康度危險 ({pickup_rate_m:.1f}%)**：退件運費損耗過大！請立刻檢查是否遭惡意下單、物流是否卡關，或是否過度投放低意願客群。")

            # 2. 廣告效益解析 (ROAS)
            if ad_m > 0:
                if total_roas_m >= 4.0:
                    st.success(f"🔥 **廣告成效卓越 (實際 ROAS {total_roas_m:.2f})**：您每花 1 元廣告費，就能帶回 {total_roas_m:.2f} 元的營業額。目前受眾精準，強烈建議可考慮擴大廣告預算。")
                elif total_roas_m >= 2.0:
                    st.info(f"⚖️ **廣告成效平穩 (實際 ROAS {total_roas_m:.2f})**：廣告有正常轉換。但請注意，廣告費用佔了整體營收的 {ad_pct_m:.1f}%，需隨時盯緊實際簽收後的利潤空間。")
                else:
                    st.error(f"💸 **廣告成效亮紅燈 (實際 ROAS {total_roas_m:.2f})**：您的廣告佔比高達 {ad_pct_m:.1f}%！建議立即暫停表現不佳的廣告，重新調整素材或受眾。")
            else:
                st.info("💡 **無廣告支出**：本月您未花費任何廣告費，目前的營收皆為自然流量或舊客回購，這是利潤率最高的完美狀態。")

            # 3. 獲利結構與 ROI 深度解析 (新增 ROI 分析)
            profit_gap = est_profit_m - actual_profit_m  # 👈 就是剛剛漏掉了這行！
            
            if actual_profit_m > 0:
                if actual_roi_m >= 1.0:
                    st.success(f"💰 **整體獲利能力極強 (實際 ROI {actual_roi_m:.2f})**：您投入的每一塊錢總成本 (商品+運費+廣告)，能為您淨賺 {actual_roi_m:.2f} 元。商業模式非常健康，請繼續保持！")
                elif actual_roi_m >= 0.5:
                    st.info(f"⚖️ **整體獲利能力平穩 (實際 ROI {actual_roi_m:.2f})**：利潤結構正常。商品成本佔營收 {prod_pct_m:.1f}%，廣告佔 {ad_pct_m:.1f}%，各項開銷掌控得宜，本月為穩定的淨利狀態。")
                else:
                    st.warning(f"📉 **整體獲利微薄 (實際 ROI {actual_roi_m:.2f})**：雖然有賺錢，但資金利用效率偏低。您的「商品成本」佔了營收的 {prod_pct_m:.1f}%，建議檢視是否能「提高客單價/組合包裝」或「降低進貨與物流成本」，以拉高毛利空間。")
            else:
                st.error(f"🩸 **本月目前呈現虧損狀態 (實際利潤 ${actual_profit_m:,.0f}，實際 ROI {actual_roi_m:.2f})**：請立即止血！優先檢視是否廣告費超支，或退貨運費佔比過高導致成本大於營收。")

            # 4. 預估與實際的落差揭露
            if profit_gap > 0 and pickup_rate_m < 100:
                st.markdown(f"> 👻 **隱藏損失提醒**：您的「預估利潤」與「實際利潤」相差了 **${profit_gap:,.0f}** 元。這主要是因為「未簽收/退回」的包裹不僅沒讓您賺到錢，您還**白白倒賠了寄出的運費與包裝耗材**。這就是為什麼提升取件率比提高營收更重要的原因！")

            # ==========================================
            # 🌟 新增：自訂目標利潤分析 (進階決策版)
            # ==========================================
            st.divider()
            st.markdown("#### 🎯 達標模擬器")
            st.caption("💡 設定您的「目標利潤」與「預估取件率」，系統將為您推算【還差多少】、【規模擴張】與【體質優化】的達標策略！")
            
            if orders_cnt_m > 0:
                # 1. 提取共用的基礎單效指標 (Unit Economics)
                aov = rev_m / orders_cnt_m  # 客單價
                avg_prod_cost = prod_cost_m / orders_cnt_m # 單均商品成本
                avg_ship_fee = ship_fee_m / orders_cnt_m # 單均運費
                avg_ad_cost = ad_m / orders_cnt_m # 單均廣告費
                
                # 2. 計算智能校正取件率 (作為輸入框的預設值，最貼近真實情況)
                abnormal_mask_m = df_m_orders['取貨狀態'].isin(['退回', '已取消', '客訴', '已上架', '已重出'])
                abnormal_cnt_m = abnormal_mask_m.sum()
                resolved_orders = picked_cnt_m + abnormal_cnt_m
                smart_pickup_rate = (picked_cnt_m / resolved_orders * 100) if resolved_orders > 0 else 85.0
                
                # 橫向排列兩個輸入框
                c_sim1, c_sim2 = st.columns(2)
                target_profit = c_sim1.number_input("請輸入本月期望的『目標利潤』 (TWD)", min_value=0, step=10000, value=1000000, key="target_profit_sim")
                
                # 🌟 直接將預估取件率預設為 70%，當作營運及格線底線
                est_pickup_rate_input = c_sim2.number_input("請設定預估『取件率』 (%)", min_value=1.0, max_value=100.0, step=1.0, value=70.0, key="est_pickup_rate_sim")
                est_pickup_rate = est_pickup_rate_input / 100.0
                
                # 差距計算
                gap_profit = target_profit - actual_profit_m
                if gap_profit <= 0:
                    gap_text = f"🎉 恭喜！您目前的實際利潤已超越目標 ${abs(gap_profit):,.0f}"
                else:
                    gap_text = f"⚠️ 距離目標尚差：${gap_profit:,.0f}"
                
                # 👇 即時動態格式化顯示 (加入差距提示)
                st.markdown(f"<div style='margin-top: -10px; margin-bottom: 15px; color: #2563EB; font-size: 15px; font-weight: 600;'>🎯 目標淨利：${target_profit:,.0f} ｜ 📈 預估取件率：{est_pickup_rate_input}% ｜ {gap_text}</div>", unsafe_allow_html=True)
                
                # 3. 算出極度精準的「單件模型」淨利 (加入退回運費損耗)
                # 💡 成功簽收的單：賺到 (客單價 - 成本 - 去程運費 - 廣告費)
                profit_if_picked = aov - avg_prod_cost - avg_ship_fee - avg_ad_cost
                
                # 💡 未取退回的單：沒賺錢，還要倒賠 (去程運費 + 退回運費 + 廣告費)
                # 預設退回運費等於去程運費，若不同可自行調整
                loss_if_returned = avg_ship_fee + avg_ship_fee + avg_ad_cost 
                
                # 預估退件率
                est_return_rate = 1.0 - est_pickup_rate
                
                # 🏆 綜合機率後的真實期望淨利
                unit_net_profit = (profit_if_picked * est_pickup_rate) - (loss_if_returned * est_return_rate)
                
                # 👇 🌟 核心修正：算出整月的【預估最終利潤】
                expected_final_profit = orders_cnt_m * unit_net_profit
                
                if unit_net_profit <= 0:
                    st.error(f"🚨 **系統體質警訊**：\n依據您設定的取件率 ({est_pickup_rate*100:.1f}%) 與目前的客單價、廣告費，您每出一單預估會 **虧損 ${abs(unit_net_profit):,.0f}**。\n👉 **解決方案**：必須先提高客單價、壓低單均獲客成本 (提升ROAS)，或進一步調高取件率，否則單量放大只會賠更多。")
                else:
                    # ----------------------------------------------------
                    # 🚀 策略一：規模擴張 (維持客單價與成本，靠增加單量達標)
                    # ----------------------------------------------------
                    req_orders = int(target_profit / unit_net_profit) + 1
                    req_revenue = req_orders * aov
                    req_ad_spend = req_orders * avg_ad_cost
                    req_roas_scale = (req_revenue / req_ad_spend) if req_ad_spend > 0 else 0
                    
                    est_total_actual_cost_scale = (req_orders * avg_prod_cost * est_pickup_rate) + (req_orders * avg_ship_fee) + req_ad_spend
                    req_roi_scale = target_profit / est_total_actual_cost_scale if est_total_actual_cost_scale > 0 else 0
                    
                    # ----------------------------------------------------
                    # 🧠 策略二：體質優化 (單量與廣告費一毛不加，靠優化指標達標)
                    # ----------------------------------------------------
                    req_collected_margin_total = target_profit + ship_fee_m + ad_m
                    
                    # 建議客單價 (維持目前成本)
                    rec_aov = (req_collected_margin_total / (orders_cnt_m * est_pickup_rate)) + avg_prod_cost
                    rec_total_rev = rec_aov * orders_cnt_m
                    rec_roas_opt = rec_total_rev / ad_m if ad_m > 0 else 0
                    
                    opt_total_actual_cost = (avg_prod_cost * orders_cnt_m * est_pickup_rate) + ship_fee_m + ad_m
                    rec_roi_opt = target_profit / opt_total_actual_cost if opt_total_actual_cost > 0 else 0
                    
                    # 建議客單價 (維持目前成本)
                    rec_aov = (req_collected_margin_total / (orders_cnt_m * est_pickup_rate)) + avg_prod_cost
                    rec_total_rev = rec_aov * orders_cnt_m
                    rec_roas_opt = rec_total_rev / ad_m if ad_m > 0 else 0
                    
                    opt_total_actual_cost = (avg_prod_cost * orders_cnt_m * est_pickup_rate) + ship_fee_m + ad_m
                    rec_roi_opt = target_profit / opt_total_actual_cost if opt_total_actual_cost > 0 else 0
                    
                    # 🌟 移除不切實際的「壓低成本」計算
                    
                    st.success(f"📈 **推演完成！** 要達成 **${target_profit:,.0f}** 的淨利，團隊可以選擇以下兩種策略方向：")
                    
                    # 🌟 修正 1：將過長的「維持現狀」數值移到標題旁邊作為小字補充，解決「...」截斷問題
                    # 🌟 修正 2：直接抓取上方算好的「實際 ROI (actual_roi_m)」與「實際 ROAS (total_roas_m)」顯示，確保數字完全一致
                    st.markdown(f"##### 🚀 策略一：規模擴張 (客單價/成本不變，靠衝單量達標) <span style='font-size: 14px; font-weight: normal; color: #64748b;'>&nbsp; ⚖️ 維持目前實際 ROAS: {total_roas_m:.2f} ｜ 實際 ROI: {actual_roi_m:.2f}</span>", unsafe_allow_html=True)
                    
                    # 移除第四格，還原成更寬敞的三格排版
                    c_r1, c_r2, c_r3 = st.columns(3)
                    c_r1.metric("📦 目標總出貨單數", f"{req_orders:,} 單", f"需再增加 {req_orders - orders_cnt_m:,} 單")
                    c_r2.metric("💰 目標總營業額", f"${req_revenue:,.0f}", f"需再增加 ${(req_revenue - rev_m):,.0f}")
                    c_r3.metric("💸 需準備廣告費", f"${req_ad_spend:,.0f}", f"需再投入 ${(req_ad_spend - ad_m):,.0f}")
                    
                    st.markdown(f"##### 🧠 策略二：體質優化 (單量與廣告費一毛不加，靠優化指標達標) <span style='font-size: 14px; font-weight: normal; color: #64748b;'>&nbsp; ⚖️ 維持目前單量: {orders_cnt_m:,} 單 ｜ 廣告費: ${ad_m:,.0f}</span>", unsafe_allow_html=True)
                    
                    c_o1, c_o2, c_o3 = st.columns(3)
                    c_o1.metric("🛒 建議『商品客單價』", f"${rec_aov:,.0f}", f"每單需提高 ${(rec_aov - aov):,.0f}")
                    c_o2.metric("🔥 建議達標 ROAS", f"{rec_roas_opt:.2f}", f"需提高 {(rec_roas_opt - total_roas_m):.2f}")
                    c_o3.metric("🏆 建議達標 ROI", f"{rec_roi_opt:.2f}", f"需提高 {(rec_roi_opt - actual_roi_m):.2f}")
            else:
                st.info("💡 當月尚無訂單，系統無法進行智能模擬。")
    
    # ==========================================
    # --- 3. 廣告費區間輸入與漏填檢查 (僅限管理員) ---
    # ==========================================
    if role == "Admin" or st.session_state.get('user') == 'admin' or check_perm(role, "首頁", "can_edit"):
        with st.expander("✍️ 手動輸入區間廣告費 (USD) 與 漏填檢查", expanded=False):
            
            # 👇 升級 1：自動比對並列出漏填廣告費的日期
            if not df_orders.empty:
                # 找出有訂單的日期集合，與有廣告費的日期集合
                order_dates = set(df_orders['訂單日期_dt'].dropna())
                ad_dates = set(df_ad['date_dt'].dropna()) if not df_ad.empty else set()
                # 兩者相減，得出漏填的日期，並由舊到新排序
                missing_dates = sorted(list(order_dates - ad_dates))
            else:
                missing_dates = []
                
            if missing_dates:
                missing_str = ", ".join([d.strftime('%Y-%m-%d') for d in missing_dates[:7]])
                if len(missing_dates) > 7:
                    missing_str += f" ...等共 {len(missing_dates)} 天"
                st.warning(f"⚠️ 發現有訂單但【未填廣告費】的日期：\n{missing_str}")
            else:
                st.success("✅ 太棒了！目前所有有訂單的日期皆已填寫廣告費。")

            # 👇 升級 2：區間廣告費表單
            with st.form("ad_spend_form"):
                st.caption("💡 提示：輸入這段期間的『總花費』，系統會自動幫您平均分攤到每一天。")
                c_start, c_end, c_usd, c_rate = st.columns(4)
                start_date = c_start.date_input("開始日期", value=today)
                end_date = c_end.date_input("結束日期", value=today)
                total_usd = c_usd.number_input("區間【總】花費(USD)", min_value=0.0, step=1.0)
                input_rate = c_rate.number_input("美金轉台幣匯率", value=32.0, step=0.1)
                
                if st.form_submit_button("💾 儲存並均分廣告費", type="primary", use_container_width=True):
                    if start_date > end_date:
                        st.error("❌ 開始日期不能晚於結束日期！")
                    else:
                        # 計算總天數與每日平均花費
                        days_diff = (end_date - start_date).days + 1
                        daily_usd = total_usd / days_diff
                        daily_twd = daily_usd * input_rate
                        
                        with get_db() as conn:
                            # 迴圈將每一天的平均花費寫入資料庫
                            for i in range(days_diff):
                                curr_d = start_date + pd.Timedelta(days=i)
                                conn.execute("""
                                    INSERT INTO daily_ad_spend (date, spend_usd, exchange_rate, spend_twd) 
                                    VALUES (?, ?, ?, ?) 
                                    ON CONFLICT (date) DO UPDATE SET 
                                    spend_usd=EXCLUDED.spend_usd, exchange_rate=EXCLUDED.exchange_rate, spend_twd=EXCLUDED.spend_twd
                                """, (str(curr_d), daily_usd, input_rate, daily_twd))
                            conn.commit()
                            
                        # 👇 🌟 新增：告訴系統廣告費被修改了，下一秒要拿最新資料！
                        mark_table_changed("daily_ad_spend")
                            
                        st.success(f"✅ 成功分攤！區間 {start_date} ~ {end_date} (共 {days_diff} 天)。每日均分台幣約為 ${daily_twd:,.0f}")
                        time.sleep(1.5)
                        st.rerun()

    st.divider()

    # ==========================================
    # --- 4. 單月數據詳細分析 (自動連動總覽月份) ---
    # ==========================================
    st.markdown(f"### 📅 {sel_y} 年 {sel_m} 月營運詳細數據 (每日明細)")
    st.caption("💡 此區塊數據已自動與上方『每月營運總覽』的年月選擇連動。")
    
    # 直接讀取上方營運總覽的 sel_y 與 sel_m
    target_year = sel_y
    target_month = sel_m
    
    # 利用 Pandas 自動計算該月份有幾天
    days_in_month = pd.Timestamp(year=target_year, month=target_month, day=1).days_in_month
    
    monthly_data = []
    
    # 建立統計變數 (為了最後算合計)
    sum_orders = sum_rev = sum_prod_cost = sum_ship_fee = sum_ad = 0
    sum_picked = sum_actual_rev = sum_actual_cost = 0
    sum_processing = sum_abnormal = 0  # 👈 🌟 新增：為了最後算兩項新指標的總計

    # 迴圈執行該月的每一天 (1 到 days_in_month)
    for d in range(1, days_in_month + 1):
        current_d = pd.Timestamp(year=target_year, month=target_month, day=d).date()
        day_str = current_d.strftime('%m/%d')
        # 根據日期取得對應星期 (0是週一, 6是週日)
        weekday_str = ["一", "二", "三", "四", "五", "六", "日"][current_d.weekday()]
        
        # 篩選當天訂單與廣告費
        df_d = df_orders[df_orders['訂單日期_dt'] == current_d]
        ad_d = df_ad[df_ad['date_dt'] == current_d]['spend_twd'].sum() if not df_ad.empty else 0
        
        # 基本指標
        orders_cnt = len(df_d)
        rev = df_d['包裹應收'].sum()
        prod_cost = df_d['商品成本'].sum()
        ship_fee = df_d['物流運費'].sum()
        
        # 狀態篩選 (判斷是否已簽收、已完結)
        picked_up_mask = df_d['取貨狀態'].isin(['簽收'])
        resolved_mask = df_d['取貨狀態'].isin(['簽收', '退回', '已取消', '客訴', '已上架', '已重出'])
        
        # 👇 🌟 新增：針對你要求的狀態進行分類計算
        processing_mask = df_d['取貨狀態'].isin(['待出貨', '備貨中', '配送中', '已送達待取'])
        abnormal_mask = df_d['取貨狀態'].isin(['退回', '已取消', '客訴', '已上架', '已重出'])
        
        picked_cnt = picked_up_mask.sum()
        processing_cnt = processing_mask.sum()  # 👈 🌟 新增：計算處理中數量
        abnormal_cnt = abnormal_mask.sum()      # 👈 🌟 新增：計算異常/取消數量
        
        actual_rev = df_d.loc[picked_up_mask, '包裹應收'].sum()
        actual_prod_cost = df_d.loc[picked_up_mask, '商品成本'].sum()
        
        # 成本與利潤計算
        actual_cost = actual_prod_cost + ship_fee
        
        est_profit = rev - prod_cost - ship_fee - ad_d
        actual_profit = actual_rev - actual_cost - ad_d
        
        pickup_rate = (picked_cnt / orders_cnt * 100) if orders_cnt > 0 else 0
        
        actual_roas = (rev / ad_d) if ad_d > 0 else 0
        
        est_total_cost = prod_cost + ship_fee + ad_d
        est_roi = (est_profit / est_total_cost) if est_total_cost > 0 else 0
        
        actual_total_cost = actual_cost + ad_d
        actual_roi = (actual_profit / actual_total_cost) if actual_total_cost > 0 else 0
        
        # 判斷當日單是否全部跑完流程
        if orders_cnt == 0:
            status_label = "-"
        elif (~resolved_mask).sum() == 0:
            status_label = "✅ 完成"
        else:
            status_label = "⏳ 進行"
            
        monthly_data.append({
            "日期": f"{day_str} ({weekday_str})", "狀態": status_label,
            "訂單總數": orders_cnt, "已簽收數": picked_cnt, 
            "處理/配送": processing_cnt, "退回/取消": abnormal_cnt,  # 👈 🌟 修改這兩個名稱
            "取件率": pickup_rate,
            "廣告費": ad_d, "物流運費": ship_fee, "商品成本": prod_cost,
            "營業額": rev, "預估利潤": est_profit, "預估ROI": est_roi,
            "實際收入": actual_rev, "實際成本": actual_cost, "實際利潤": actual_profit, 
            "實際ROAS": actual_roas, "實際ROI": actual_roi
        })
        
        # 累加合計數據
        sum_orders += orders_cnt; sum_picked += picked_cnt
        sum_rev += rev; sum_prod_cost += prod_cost; sum_ship_fee += ship_fee; sum_ad += ad_d
        sum_actual_rev += actual_rev; sum_actual_cost += actual_cost
        sum_processing += processing_cnt  # 👈 🌟 新增累加
        sum_abnormal += abnormal_cnt      # 👈 🌟 新增累加

    # 建立總計列
    sum_est_profit = sum_rev - sum_prod_cost - sum_ship_fee - sum_ad
    sum_actual_profit = sum_actual_rev - sum_actual_cost - sum_ad
    
    sum_pickup_rate = (sum_picked / sum_orders * 100) if sum_orders > 0 else 0
    
    sum_actual_roas = (sum_rev / sum_ad) if sum_ad > 0 else 0
    
    sum_est_total_cost = sum_prod_cost + sum_ship_fee + sum_ad
    sum_est_roi = (sum_est_profit / sum_est_total_cost) if sum_est_total_cost > 0 else 0
    sum_actual_total_cost = sum_actual_cost + sum_ad
    sum_actual_roi = (sum_actual_profit / sum_actual_total_cost) if sum_actual_total_cost > 0 else 0

    monthly_data.append({
        "日期": "🌟 該月合計", "狀態": "-", 
        "訂單總數": sum_orders, "已簽收數": sum_picked, 
        "處理/配送": sum_processing, "退回/取消": sum_abnormal, # 👈 🌟 修改這兩個名稱
        "取件率": sum_pickup_rate,
        "廣告費": sum_ad, "物流運費": sum_ship_fee, "商品成本": sum_prod_cost,
        "營業額": sum_rev, "預估利潤": sum_est_profit, "預估ROI": sum_est_roi,
        "實際收入": sum_actual_rev, "實際成本": sum_actual_cost, "實際利潤": sum_actual_profit,
        "實際ROAS": sum_actual_roas, "實際ROI": sum_actual_roi
    })
    # 轉為 DataFrame 並在前端顯示
    df_monthly = pd.DataFrame(monthly_data)
    
    st.dataframe(
        df_monthly,
        use_container_width=True,
        hide_index=True,
        column_config={
            "處理/配送": st.column_config.NumberColumn(format="%d", help="包含：待出貨、備貨中、配送中、已送達待取"), # 👈 🌟 修改這行
            "退回/取消": st.column_config.NumberColumn(format="%d", help="包含：退回、已取消、客訴、已上架、已重出"), # 👈 🌟 修改這行
            "取件率": st.column_config.NumberColumn(format="%.1f%%", help="已簽收數 ÷ 訂單總數"),
            "物流運費": st.column_config.NumberColumn(format="$ %.0f", help="當日所有訂單的物流運費總和"), 
            "商品成本": st.column_config.NumberColumn(format="$ %.0f", help="當日所有訂單的商品成本總和"),
            "廣告費": st.column_config.NumberColumn(format="$ %.0f", help="當日分攤的廣告花費"),
            "營業額": st.column_config.NumberColumn(format="$ %.0f", help="當日所有訂單的『包裹應收』總和"),
            "預估利潤": st.column_config.NumberColumn(format="$ %.0f", help="營業額 - (商品成本 + 物流運費 + 廣告費)"),
            "預估ROI": st.column_config.NumberColumn(format="%.2f", help="預估利潤 ÷ (商品成本 + 物流運費 + 廣告費)"), 
            "實際收入": st.column_config.NumberColumn(format="$ %.0f", help="當日狀態為「簽收」的包裹應收總和"),
            "實際成本": st.column_config.NumberColumn(format="$ %.0f", help="當日已簽收的商品成本 + 當日「所有」物流運費"), 
            "實際利潤": st.column_config.NumberColumn(format="$ %.0f", help="實際收入 - 實際成本 - 廣告費"),
            "實際ROAS": st.column_config.NumberColumn(format="%.2f", help="營業額 ÷ 當日廣告費"), 
            "實際ROI": st.column_config.NumberColumn(format="%.2f", help="實際利潤 ÷ (實際成本 + 廣告費)")
        }
    )  
    
    # ==========================================
    # --- 5. 歷史物流代收結款核對 (每週自動總結) ---
    # ==========================================
    st.markdown("### 🚚 歷史物流代收結款核對 (每週)")
    st.caption("💡 系統已自動幫您撈取歷史以來『已簽收』的訂單，按【取貨日期】的週次匯總。並自動依據包裹金額計算對應手續費，算出最終預估結款金額。")

    # 新增台幣換算人民幣的匯率輸入框
    c_rate_logi, _ = st.columns([1, 3])
    # 預設 4.5 代表 1 人民幣 = 4.5 台幣 (依您的實際請款匯率修改)
    logi_rate = c_rate_logi.number_input("💵 結款匯率 (1 人民幣 = ? 台幣)", value=4.90, step=0.01)

    # 👇 修正重點：不拿現有的 df_orders，直接讓這個區塊去資料庫把需要的「取貨日期」撈出來！
    with get_db() as conn:
        df_picked = pd.read_sql("SELECT 包裹應收, 取貨日期 FROM customer_orders WHERE 取貨狀態='簽收'", conn)

    recon_data = []
    
    # 預設合計變數為 0
    total_orders = 0
    total_twd = 0
    total_fee = 0
    total_rmb = 0

    if not df_picked.empty:
        import numpy as np
        
        # 確保應收金額是數字格式，避免運算錯誤
        df_picked['包裹應收'] = pd.to_numeric(df_picked['包裹應收'], errors='coerce').fillna(0.0)
        
        # 2. 自動計算每筆訂單的手續費
        # 規則：包裹0-9999收30，10000-19999收160 (以10000為分界線)
        conditions = [
            df_picked['包裹應收'] <= 9999,
            df_picked['包裹應收'] >= 10000
        ]
        choices = [30, 160]
        df_picked['單筆手續費'] = np.select(conditions, choices, default=30)
        
        # 3. 處理取貨日期
        df_picked['取貨日期_dt'] = pd.to_datetime(df_picked['取貨日期'], errors='coerce')
        
        # 排除沒有填寫取貨日期的異常單 (確保排週次不會報錯)
        df_picked = df_picked.dropna(subset=['取貨日期_dt'])
        
        if not df_picked.empty:
            # 找出該筆訂單取貨日期的週一與週日
            df_picked['週一'] = df_picked['取貨日期_dt'] - pd.to_timedelta(df_picked['取貨日期_dt'].dt.weekday, unit='D')
            df_picked['週日'] = df_picked['週一'] + pd.Timedelta(days=6)
            
            # 建立週次字串，例如 07/13-07/19
            df_picked['週次'] = df_picked['週一'].dt.strftime('%m/%d') + "-" + df_picked['週日'].dt.strftime('%m/%d')
            
            # 4. 依照「週一」分組加總數據
            df_grouped = df_picked.groupby(['週一', '週次']).agg(
                簽收單數=('包裹應收', 'size'),
                應收台幣=('包裹應收', 'sum'),
                總手續費=('單筆手續費', 'sum')
            ).reset_index()
            
            # 5. 時間排序：由新到舊 (最新的一週在最上面)
            df_grouped = df_grouped.sort_values(by='週一', ascending=False)
            
            # 6. 計算預估結款並整理為表格資料
            for _, row in df_grouped.iterrows():
                # 應結給您的台幣 = 應收台幣 - 系統算出的總手續費
                net_twd = row['應收台幣'] - row['總手續費']
                # 換算預估應收人民幣
                est_rmb = (net_twd / logi_rate) if logi_rate > 0 else 0
                
                # 累加合計數據
                total_orders += int(row['簽收單數'])
                total_twd += float(row['應收台幣'])
                total_fee += float(row['總手續費'])
                total_rmb += float(est_rmb)
                
                # 💡 智能推算：當週的週一加上 11 天，剛好就是「下週五」
                auto_settle_date = row['週一'] + pd.Timedelta(days=11)
                
                recon_data.append({
                    "週次": row['週次'],
                    "簽收單數": int(row['簽收單數']),
                    "應收台幣 (TWD)": float(row['應收台幣']),
                    "手續費 (TWD)": float(row['總手續費']),
                    "預估結款 (RMB)": float(est_rmb),
                    "預估結款日期": auto_settle_date.date()  # 👈 改成預估結款日期
                })

    df_recon = pd.DataFrame(recon_data)

    if df_recon.empty:
        st.info("目前尚無任何具備『取貨日期』的已簽收訂單可以核對。")
    else:
        # 👇 將合計獨立拉出來，變成精美的看板顯示在表格上方
        with st.container(border=True):
            st.markdown("#### 🌟 歷史總結算")
            c_tot1, c_tot2, c_tot3, c_tot4 = st.columns(4)
            c_tot1.metric("總簽收單數", f"{total_orders} 單")
            c_tot2.metric("總應收台幣", f"${total_twd:,.0f}")
            c_tot3.metric("總手續費", f"-$ {total_fee:,.0f}")
            c_tot4.metric("總預估結款", f"¥ {total_rmb:,.2f}")
            
        st.write("") # 增加一點間距

        # 👇 既然不需手動輸入資料了，改用 st.dataframe 呈現純報表，防呆又清晰
        st.dataframe(
            df_recon,
            use_container_width=True,
            hide_index=True,
            column_config={
                "週次": st.column_config.TextColumn("週次"),
                "簽收單數": st.column_config.NumberColumn("簽收單數", format="%d 單"),
                "應收台幣 (TWD)": st.column_config.NumberColumn("應收台幣 (TWD)", format="$ %.0f"),
                "手續費 (TWD)": st.column_config.NumberColumn("手續費 (TWD)", format="-$ %.0f"),
                "預估結款 (RMB)": st.column_config.NumberColumn("預估結款 (RMB)", format="¥ %.2f"),
                "預估結款日期": st.column_config.DateColumn("預估結款日期"),
            }
        )

elif menu == "商品訊息":
    st.title("📦 商品訊息管理")
    current_operator = st.session_state.get('user', 'admin')
    is_admin = (st.session_state.get('role') == 'Admin')  # 🌟 判斷是否為管理員
    
    if check_perm(role, "商品訊息", "can_view"):
        # 🌟 動態生成分頁：一般員工只會看到前三個，Admin 才會被 push 第四個
        tabs_list = ["📋 列表瀏覽與編輯", "➕ 新增商品", "📁 批次作業"]
        if is_admin:
            tabs_list.append("📜 變動歷程日誌 (僅管理員可見)")
            
        tabs = st.tabs(tabs_list)
        
        with tabs[0]:
            if 'edit_item_code' not in st.session_state:
                st.session_state['edit_item_code'] = None
                
            if st.session_state['edit_item_code'] is None:
                
                # 👇 🌟 新增：近 30 日熱銷排行 (智能引擎版) 👇
                def get_hot_items_ranking():
                    state_key_hot = "smart_hot_items"
                    state_key_img = "smart_img_map"
                    state_key_time = "smart_time_ranking"
                    
                    with get_db() as conn:
                        cursor = conn.cursor()
                        # 檢查 orders 和 products 兩張表的最後異動時間 (取最新的一個)
                        cursor.execute("SELECT MAX(last_modified) FROM system_status WHERE table_name IN ('customer_orders', 'products')")
                        res = cursor.fetchone()
                        db_last_modified = res[0] if res and res[0] else time.time()
                        
                        # 檢查記憶體是否過期
                        if state_key_hot not in st.session_state or st.session_state.get(state_key_time, 0) < db_last_modified:
                            thirty_days_ago = (pd.Timestamp.today() - pd.Timedelta(days=30)).strftime('%Y-%m-%d')
                            df_recent_orders = pd.read_sql("SELECT 品項內容 FROM customer_orders WHERE 訂單日期 >= %s", conn, params=(thirty_days_ago,))
                            df_prods_for_rank = pd.read_sql("SELECT 編碼, 名稱, 圖片路徑 FROM products", conn)
                            
                            prod_map_rank = {}
                            img_map_rank = {}
                            for _, r in df_prods_for_rank.iterrows():
                                c = str(r['編碼']).strip()
                                n = str(r['名稱']).strip() if pd.notna(r['名稱']) else ""
                                if c:
                                    prod_map_rank[c] = n
                                    if n: 
                                        img_map_rank[n] = r['圖片路徑']
                                        
                            sorted_codes_rank = sorted(prod_map_rank.keys(), key=len, reverse=True)

                            def translate_rank_items(text):
                                res = str(text) if pd.notna(text) else ""
                                if not res or res.strip() in ['nan', 'None']: return ""
                                for code in sorted_codes_rank:
                                    if code in res:
                                        res = res.replace(code, prod_map_rank[code])
                                return res
                            
                            import re
                            from collections import defaultdict
                            sales_counter = defaultdict(int)
                            
                            if not df_recent_orders.empty:
                                for items_str in df_recent_orders['品項內容'].dropna():
                                    translated_str = translate_rank_items(items_str)
                                    parts = re.split(r'[\n、,，]', str(translated_str).replace('•', ''))
                                    for part in parts:
                                        part = part.strip()
                                        if not part: continue
                                        match = re.search(r'(.*?)[\*xX×]\s*(\d+)$', part)
                                        if match:
                                            item_name = match.group(1).strip()
                                            qty = int(match.group(2))
                                        else:
                                            item_name = part
                                            qty = 1
                                        if item_name:
                                            sales_counter[item_name] += qty
                            
                            hot_items = {k: v for k, v in sales_counter.items() if v >= 10}
                            
                            # 存入 Session State
                            st.session_state[state_key_hot] = hot_items
                            st.session_state[state_key_img] = img_map_rank
                            st.session_state[state_key_time] = db_last_modified
                            return hot_items, img_map_rank
                        else:
                            return st.session_state[state_key_hot], st.session_state[state_key_img]
                
                with st.expander("🔥 近 30 日熱銷商品排行 (總下單 10 件以上)", expanded=True):
                    # 💡 移除手動刷新按鈕，因為系統已經全自動了！
                    st.markdown("##### 🏆 爆款前三名殿堂")
                    
                    hot_items, img_map_rank = get_hot_items_ranking()

                    if not hot_items:
                        st.info("近 30 日內尚無單一商品被下單達 10 件以上。")
                    else:
                        df_hot = pd.DataFrame([{"商品名稱": k, "近30日銷量": v} for k, v in hot_items.items()])
                        df_hot = df_hot.sort_values(by="近30日銷量", ascending=False)
                        
                        top3_df = df_hot.head(3)
                        
                        cols = st.columns(3)
                        medals = ["🥇 冠軍", "🥈 亞軍", "🥉 季軍"]
                        colors = ["#d4af37", "#9ca3af", "#b08d57"] 
                        
                        for i, (idx, row) in enumerate(top3_df.iterrows()):
                            name = row["商品名稱"]
                            qty = row["近30日銷量"]
                            img_path = img_map_rank.get(name)
                            
                            with cols[i]:
                                with st.container(border=True):
                                    st.markdown(f"<div style='text-align:center; font-size:18px; font-weight:900; color:{colors[i]}; margin-bottom: 10px;'>{medals[i]}</div>", unsafe_allow_html=True)
                                    
                                    _, img_col, _ = st.columns([1, 1.5, 1])
                                    with img_col:
                                        if img_path:
                                            if str(img_path).startswith('data:image'):
                                                st.image(img_path, use_container_width=True)
                                            elif os.path.exists(img_path):
                                                st.image(img_path, use_container_width=True)
                                            else:
                                                st.markdown("<div style='text-align:center; color:gray; padding:20px; font-size:13px;'>🚫 無圖片</div>", unsafe_allow_html=True)
                                        else:
                                            st.markdown("<div style='text-align:center; color:gray; padding:20px; font-size:13px;'>🚫 無圖片</div>", unsafe_allow_html=True)
                                        
                                    st.markdown(f"<div style='text-align:center; margin-top:12px; font-size:14px; font-weight:bold;'>{name}</div>", unsafe_allow_html=True)
                                    st.markdown(f"<div style='text-align:center; color:#e63946; font-size:18px; font-weight:900; margin-top:5px;'>售出 {qty} 件</div>", unsafe_allow_html=True)
                        
                        st.write("---") 
                        
                        st.dataframe(
                            df_hot,
                            use_container_width=True,
                            hide_index=True,
                            column_config={
                                "商品名稱": st.column_config.TextColumn("📦 完整入榜商品清單", width="large"),
                                "近30日銷量": st.column_config.ProgressColumn(
                                    "🔥 累積被下單數量",
                                    format="%d 件",
                                    min_value=0,
                                    max_value=int(df_hot["近30日銷量"].max())
                                )
                            }
                        )
                # 👆 新增結束 👆

                # 🌟 呼叫智能引擎 (強制更新快取，打破舊資料)
                df_raw = get_smart_data("products_v5", "SELECT * FROM products ORDER BY 編碼 ASC").copy()
                
                # 👇 🌟 終極防護：確保篩選功能需要的欄位絕對存在！
                required_prod_cols = ['編碼', '類別', '品牌', '名稱', '備註', '圖片路徑']
                if df_raw.empty:
                    df = pd.DataFrame(columns=required_prod_cols)
                else:
                    for col in required_prod_cols:
                        if col not in df_raw.columns:
                            df_raw[col] = ''
                    df = df_raw.copy()
                
                if df.empty:
                    st.info("目前商品庫中沒有任何資料。")
                else:
                    st.subheader("🔍 篩選條件")
                    filter_col1, filter_col2 = st.columns(2)
                    
                    category_list = ["全部"] + sorted([str(x) for x in df["類別"].unique() if x and str(x).strip() != ""])
                    brand_list = ["全部"] + sorted([str(x) for x in df["品牌"].unique() if x and str(x).strip() != ""])
                    
                    selected_category = filter_col1.selectbox("選擇類別", category_list)
                    selected_brand = filter_col2.selectbox("選擇品牌", brand_list)
                    
                    filtered_df = df.copy()
                    if selected_category != "全部": filtered_df = filtered_df[filtered_df["類別"] == selected_category]
                    if selected_brand != "全部": filtered_df = filtered_df[filtered_df["品牌"] == selected_brand]
                    
                    st.divider()
                    c_info, c_batch = st.columns([1, 1])
                    c_info.caption(f"📊 顯示結果：共找到 {len(filtered_df)} 筆符合條件的商品")
                    
                    if check_perm(role, "商品訊息", "can_edit") and not filtered_df.empty:
                        with c_batch.expander("🗑️ 展開批量刪除工具"):
                            del_list = st.multiselect("請選擇要刪除的商品編碼：", filtered_df['編碼'].tolist())
                            if st.button("🚨 執行批量刪除", type="primary", use_container_width=True) and del_list:
                                with get_db() as conn:
                                    placeholders = ','.join(['?'] * len(del_list))
                                    conn.execute(f"DELETE FROM products WHERE 編碼 IN ({placeholders})", del_list)
                                    conn.commit()
                                # 👇 標記資料異動 (跟著上面的 with 區塊退回一格)
                                mark_table_changed("products")
                                log_product_change(current_operator, "批量刪除", f"移除了 {len(del_list)} 筆商品：{', '.join(del_list)}")
                                st.success(f"✅ 已成功批量刪除 {len(del_list)} 筆商品！")
                                time.sleep(1.5)
                                st.rerun()
                    
                    if filtered_df.empty:
                        st.warning("沒有符合此篩選條件的商品，請嘗試其他組合。")
                    else:
                        for _, row in filtered_df.iterrows():
                            with st.container(border=True):
                                img_col, info_col, remark_col, action_col = st.columns([2, 3, 5, 2])
                                # 🌟 支援讀取 Base64 永久字串，同時兼容舊的本地路徑
                                if isinstance(row['圖片路徑'], str) and row['圖片路徑'].strip():
                                    if str(row['圖片路徑']).startswith('data:image'):
                                        img_col.image(row['圖片路徑'], use_container_width=True)
                                    elif os.path.exists(row['圖片路徑']):
                                        img_col.image(row['圖片路徑'], use_container_width=True)
                                    else:
                                        img_col.markdown("<div style='text-align:center; color:gray; padding-top:20px;'>📷 暫無圖片</div>", unsafe_allow_html=True)
                                else:
                                    img_col.markdown("<div style='text-align:center; color:gray; padding-top:20px;'>📷 暫無圖片</div>", unsafe_allow_html=True)
                                    
                                info_col.subheader(f"🆔 {row['編碼']}")
                                info_col.write(f"類別: {row['類別']}")
                                info_col.write(f"品牌: {row['品牌']}")
                                info_col.write(f"名稱: {row['名稱']}")
                                remark_col.write("📝 備註:")
                                remark_col.caption(row['備註'])
                                
                                with action_col:
                                    if check_perm(role, "商品訊息", "can_edit"):
                                        if st.button("✏️ 編輯", key=f"edit_{row['編碼']}", use_container_width=True):
                                            st.session_state['edit_item_code'] = row['編碼']
                                            st.rerun()
                                        if st.button("🗑️ 刪除", key=f"del_{row['編碼']}", type="primary", use_container_width=True):
                                            with get_db() as conn:
                                                conn.execute("DELETE FROM products WHERE 編碼=?", (row['編碼'],))
                                                conn.commit()
                                            # 👇 標記資料異動
                                            mark_table_changed("products")
                                            log_product_change(current_operator, "單筆刪除", f"移除了商品：{row['編碼']} - {row['名稱']}")
                                            st.toast(f"已成功刪除商品：{row['編碼']}！")
                                            time.sleep(1)
                                            st.rerun()
            else:
                edit_code = st.session_state['edit_item_code']
                if st.button("🔙 放棄修改並返回列表"):
                    st.session_state['edit_item_code'] = None
                    st.rerun()
                st.divider()
                
                with get_db() as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT 類別, 品牌, 名稱, 備註, 圖片路徑 FROM products WHERE 編碼=?", (edit_code,))
                    target = cursor.fetchone()
                
                if target:
                    st.subheader(f"✏️ 編輯商品：{edit_code}")
                    with st.form("edit_single_form"):
                        col_a, col_b = st.columns(2)
                        edit_cat = col_a.text_input("類別", value=target[0])
                        edit_brand = col_b.text_input("品牌", value=target[1])
                        edit_name = st.text_input("商品名稱", value=target[2])
                        edit_remark = st.text_area("備註說明", value=target[3])
                        edit_img = st.file_uploader("更換圖片 (若不更換請留空)", type=['jpg', 'png', 'jpeg'])
                        
                        if st.form_submit_button("💾 儲存修改", type="primary"):
                            new_path = target[4]
                            if edit_img:
                                # 🌟 改為直接轉 Base64 文字存入 Supabase 資料庫！
                                encoded_string = base64.b64encode(edit_img.getvalue()).decode("utf-8")
                                new_path = f"data:image/jpeg;base64,{encoded_string}"
                            
                            with get_db() as conn:
                                conn.execute("UPDATE products SET 類別=?, 品牌=?, 名稱=?, 備註=?, 圖片路徑=? WHERE 編碼=?", (edit_cat, edit_brand, edit_name, edit_remark, new_path, edit_code))
                                conn.commit()
                            # 👇 標記資料異動
                            mark_table_changed("products")
                            
                            log_msg = f"更新了商品 {edit_code} 資料。"
                            if edit_name != target[2]: log_msg += f" 名稱: {target[2]} ➔ {edit_name}。"
                            if edit_cat != target[0]: log_msg += f" 類別: {target[0]} ➔ {edit_cat}。"
                            if edit_brand != target[1]: log_msg += f" 品牌: {target[1]} ➔ {edit_brand}。"
                            log_product_change(current_operator, "編輯商品", log_msg)
                            
                            st.success(f"✅ 商品 {edit_code} 資料已成功更新！")
                            st.session_state['edit_item_code'] = None
                            time.sleep(1.5)
                            st.rerun()
                
        with tabs[1]:
            if check_perm(role, "商品訊息", "can_edit"):
                st.subheader("➕ 新增單筆商品")
                with st.form("add_new_form", clear_on_submit=True):
                    code = st.text_input("商品編碼 (必填，不可與現有商品重複)")
                    col_a, col_b = st.columns(2)
                    category = col_a.text_input("類別")
                    brand = col_b.text_input("品牌")
                    name = st.text_input("商品名稱")
                    remark = st.text_area("備註說明")
                    img_file = st.file_uploader("上傳商品圖片", type=['jpg', 'png', 'jpeg'])
                    
                    if st.form_submit_button("💾 確認新增"):
                        if not code:
                            st.error("❌ 商品編碼為必填項目！")
                        else:
                            try:
                                path = ""
                                if img_file:
                                    # 🌟 改為直接轉 Base64 文字存入 Supabase 資料庫！
                                    encoded_string = base64.b64encode(img_file.getvalue()).decode("utf-8")
                                    path = f"data:image/jpeg;base64,{encoded_string}"
                                
                                with get_db() as conn:
                                    conn.execute("INSERT INTO products (編碼, 類別, 品牌, 名稱, 備註, 圖片路徑) VALUES (?,?,?,?,?,?)", (code, category, brand, name, remark, path))
                                    conn.commit()
                                # 👇 標記資料異動
                                mark_table_changed("products")
                                
                                log_product_change(current_operator, "新增單筆", f"建檔了新商品：{code} - {name} (品牌: {brand})")
                                st.success(f"🎉 成功新增商品：【{code}】 {name}！")
                                time.sleep(1.5)
                                st.rerun()
                            except psycopg2.IntegrityError: # 🌟 修正：升級為 PostgreSQL 對應的錯誤捕捉
                                st.error(f"❌ 錯誤：編碼 【{code}】 已經存在！如需修改請至『列表瀏覽』點擊編輯。")
            else:
                st.error("🚫 您沒有編輯商品的權限")

        with tabs[2]:
            st.subheader("📥 批量下載完整商品表")
            if check_perm(role, "商品訊息", "can_download"):
                with get_db() as conn:
                    df_all = pd.read_sql("SELECT 編碼, 類別, 品牌, 名稱, 備註 FROM products ORDER BY 編碼 ASC", conn)
                from io import BytesIO
                output = BytesIO()
                with pd.ExcelWriter(output, engine='openpyxl') as writer:
                    df_all.to_excel(writer, index=False, sheet_name='Sheet1')
                
                st.download_button(label="💾 下載商品清單 (Excel格式)", data=output.getvalue(), file_name="products.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            else:
                st.warning("🔒 您沒有下載商品資料的權限。")  # 👈 補上這行，體驗更好！
            
            st.divider()
            st.subheader("📤 批量上傳商品資料")
            if check_perm(role, "商品訊息", "can_upload"):
                uploaded_file = st.file_uploader("選擇上傳檔案 (支援 CSV 或 Excel)", type=["csv", "xlsx"])
                if uploaded_file and st.button("🚀 執行批量匯入", type="primary"):
                    try:
                        # 讀取檔案
                        df_new = pd.read_csv(uploaded_file) if uploaded_file.name.endswith('.csv') else pd.read_excel(uploaded_file, engine='openpyxl')
                        df_insert = df_new[["編碼", "類別", "品牌", "名稱", "備註"]].fillna("---")
                        
                        # 👇 恢復使用你原本的自動關閉連線寫法
                        with get_db() as conn:
                            cursor = conn.cursor()
                            
                            for _, row in df_insert.iterrows():
                                cursor.execute("""
                                    INSERT INTO products (編碼, 類別, 品牌, 名稱, 備註) 
                                    VALUES (%s, %s, %s, %s, %s)
                                    ON CONFLICT (編碼) DO UPDATE SET 
                                        類別 = EXCLUDED.類別,
                                        品牌 = EXCLUDED.品牌,
                                        名稱 = EXCLUDED.名稱,
                                        備註 = EXCLUDED.備註;
                                """, (str(row["編碼"]), str(row["類別"]), str(row["品牌"]), str(row["名稱"]), str(row["備註"])))
                            
                            conn.commit()
                        # 👇 標記資料異動
                        mark_table_changed("products")
                        
                        log_product_change(current_operator, "批量匯入", f"透過 Excel/CSV 檔案批次更新/新增了 {len(df_insert)} 筆商品資料")
                        st.success("✅ 批量商品資料匯入完成！")
                        time.sleep(1.5)
                        st.rerun()
                        
                    except Exception as e:
                        st.error(f"❌ 匯入錯誤：{str(e)}")
            else:
                st.error("🚫 您沒有上傳商品的權限")

        # 🌟 僅有 Admin 能展開與觀看的隱藏分頁
        if is_admin:
            with tabs[3]:
                st.subheader("📜 商品異動審查軌跡 (Admin 專屬)")
                st.write("此處顯示所有人員進行「新增、編輯、刪除、批量操作」的歷史紀錄。")
                with get_db() as conn:
                    df_prod_logs = pd.read_sql("SELECT timestamp as 操作時間, operator as 操作人員, action_type as 動作類別, details as 變動詳情說明 FROM product_logs ORDER BY id DESC", conn)
                    
                if df_prod_logs.empty:
                    st.caption("✨ 目前尚無任何商品更動日誌紀錄。")
                else:
                    st.dataframe(df_prod_logs, use_container_width=True, hide_index=True)
                    st.write("")
                    if st.checkbox("⚠️ 啟用清除歷史日誌安全授權"):
                        if st.button("🗑️ 清空所有商品變更日誌紀錄", type="primary"):
                            with get_db() as conn:
                                conn.execute("DELETE FROM product_logs")
                                conn.commit()
                            st.success("日誌紀錄已清空。")
                            time.sleep(1)
                            st.rerun()
    else:
        st.error("🚫 您無權限訪問此模組")

elif menu == "商品庫存":
    st.title("🏭 商品庫存與物料倉庫管理")
    current_operator = st.session_state.get('user', 'admin')
    is_admin = (st.session_state.get('role') == 'Admin')

    with get_db() as conn:
        rate = conn.execute("SELECT value FROM settings WHERE key='exchange_rate'").fetchone()[0]
        wh_df = pd.read_sql("SELECT name FROM warehouses", conn)
        wh_list = wh_df['name'].tolist()
        prod_df = pd.read_sql("SELECT 編碼 FROM products ORDER BY 編碼 ASC", conn)
        all_products = prod_df['編碼'].tolist()
    
    new_rate = st.sidebar.number_input("當前人民幣匯率 (RMB to TWD)", value=rate, step=0.01)
    if st.sidebar.button("更新匯率"):
        with get_db() as conn:
            conn.execute("UPDATE settings SET value=? WHERE key='exchange_rate'", (new_rate,))
            conn.commit()
        st.rerun()

    if check_perm(role, "商品庫存", "can_view"):
        # 🌟 動態隱藏分頁
        tabs_list = ["📊 庫存數據總覽", "🛠️ 庫存批次明細維護 (編輯/刪除)", "🏢 倉庫位置管理"]
        if is_admin:
            tabs_list.append("📜 歷史異動軌跡日誌 (僅管理員可見)")
            
        tabs = st.tabs(tabs_list)
        
        with tabs[0]:
            c_wh, c_status = st.columns(2)
            selected_wh = c_wh.selectbox("🔍 篩選特定分倉庫存", ["所有倉庫"] + wh_list, key="inv_wh_filter")
            show_type = c_status.radio("依庫存水位篩選", ["顯示所有", "僅顯示有庫存", "僅顯示缺貨"], horizontal=True, key="inv_status_filter")
            
            # 👇 🌟 全面升級：改用智能引擎，並加上欄位遺失防護與快取強制更新！
            df_p_raw = get_smart_data("products_v4", "SELECT * FROM products ORDER BY 編碼 ASC").copy()
            
            # 確保 df_p 絕對不會因為缺少欄位而報錯
            prod_req_cols = ['圖片路徑', '編碼', '名稱', '類別', '品牌']
            if df_p_raw.empty:
                df_p = pd.DataFrame(columns=prod_req_cols)
            else:
                for col in prod_req_cols:
                    if col not in df_p_raw.columns:
                        df_p_raw[col] = ''
                df_p = df_p_raw[prod_req_cols].copy()
                
            df_i = get_smart_data("inventory_v2", "SELECT * FROM inventory ORDER BY id DESC").copy()
            
            # 🌟 終極防呆：處理 PostgreSQL 英文自動轉小寫的問題
            if not df_i.empty:
                if '單支成本_rmb' in df_i.columns:
                    df_i = df_i.rename(columns={'單支成本_rmb': '單支成本_RMB'})
                if '採購金額_rmb' in df_i.columns:
                    df_i = df_i.rename(columns={'採購金額_rmb': '採購金額_RMB'})
            
            if not df_i.empty:
                # 若有選擇特定倉庫，先過濾庫存表
                if selected_wh != "所有倉庫":
                    df_i = df_i[df_i['倉庫位置'] == selected_wh]
                
                # 計算該商品的總數量與平均成本
                agg_i = df_i.groupby('編碼').agg(
                    總庫存=('數量', 'sum'),
                    總採購金額_RMB=('採購金額_RMB', 'sum'),
                    平均成本_RMB=('單支成本_RMB', 'mean')
                ).reset_index()
                
                # 將計算結果合併回主商品表
                df = pd.merge(df_p, agg_i, on='編碼', how='left')
                
                # 處理各分倉數量的 Pivot Table
                if not df_i.empty:
                    wh_pivot = df_i.pivot_table(index='編碼', columns='倉庫位置', values='數量', aggfunc='sum').fillna(0).astype(int)
                    df = df.merge(wh_pivot, on='編碼', how='left')
                    wh_cols = list(wh_pivot.columns)
                    for c in wh_cols: df[c] = df[c].fillna(0).astype(int)
                else:
                    wh_cols = []
            else:
                df = df_p.copy()
                df['總庫存'] = 0
                df['總採購金額_RMB'] = 0.0
                df['平均成本_RMB'] = 0.0
                wh_cols = []

            # 確保沒有空值導致報錯
            df['總庫存'] = df['總庫存'].fillna(0).astype(int)
            df['平均成本_RMB'] = df['平均成本_RMB'].fillna(0.0) 
            df['總庫存金額_RMB'] = df['總採購金額_RMB'].fillna(0.0)
            df['總庫存金額_TWD'] = df['總庫存金額_RMB'] * new_rate
            df['平均成本_TWD'] = df['平均成本_RMB'] * new_rate
            
            # 👇 🌟 終極修復：兼顧「看圖」與「不塞爆連線」的完美解法！
            def get_image_thumbnail_base64(path):
                if pd.isna(path) or not str(path).strip(): 
                    return None
                try:
                    import io
                    from PIL import Image
                    
                    img_data = None
                    if str(path).startswith('data:image'):
                        # 處理現有的 Base64 字串
                        header, encoded = str(path).split(',', 1)
                        img_data = base64.b64decode(encoded)
                    elif os.path.exists(path):
                        # 處理實體圖片檔案
                        with open(path, "rb") as f:
                            img_data = f.read()
                            
                    if img_data:
                        # 🚀 啟動壓縮引擎：將原圖縮小到最大 150x150，大幅降低 Websocket 傳輸負擔
                        img = Image.open(io.BytesIO(img_data))
                        # 轉換為 RGB 模式，防止 PNG 透明底色轉 JPG 時報錯
                        if img.mode in ("RGBA", "P"): 
                            img = img.convert("RGB")
                            
                        img.thumbnail((150, 150))
                        buffered = io.BytesIO()
                        img.save(buffered, format="JPEG", quality=70)
                        
                        return f"data:image/jpeg;base64,{base64.b64encode(buffered.getvalue()).decode('utf-8')}"
                except Exception as e:
                    # 萬一發生任何解析錯誤（或沒裝 Pillow），退回不顯示，避免當機
                    return None
                return None

            df['商品圖片'] = df['圖片路徑'].apply(get_image_thumbnail_base64)
            
            cols = ['商品圖片', '編碼', '名稱', '類別', '品牌', '總庫存'] + wh_cols + ['平均成本_RMB', '平均成本_TWD', '總庫存金額_RMB', '總庫存金額_TWD']
            filtered_df = df[cols].copy()
            if show_type == "僅顯示有庫存": filtered_df = filtered_df[filtered_df["總庫存"] > 0]
            elif show_type == "僅顯示缺貨": filtered_df = filtered_df[filtered_df["總庫存"] <= 0]
            
            # 👇 修改開始：設定欄位權限，並將 st.dataframe 改為 st.data_editor
            can_edit_inv = check_perm(role, "商品庫存", "can_edit")
            
            col_cfg = {
                "商品圖片": st.column_config.ImageColumn("圖片"),  # 👈 確保這行有設定好
                "編碼": st.column_config.TextColumn(disabled=True),
                "名稱": st.column_config.TextColumn(disabled=True),
                "類別": st.column_config.TextColumn(disabled=True),
                "品牌": st.column_config.TextColumn(disabled=True),
                "總庫存": st.column_config.NumberColumn("🔥 總計", format="%d 支", disabled=True),
                # 🌟 核心：只開放「平均成本_RMB」允許編輯
                "平均成本_RMB": st.column_config.NumberColumn("單支成本 (¥) ✏️", format="¥ %.2f", disabled=not can_edit_inv),
                "平均成本_TWD": st.column_config.NumberColumn("單支成本 (NT$)", format="$ %.2f", disabled=True),
                "總庫存金額_RMB": st.column_config.NumberColumn(format="¥ %.2f", disabled=True),
                "總庫存金額_TWD": st.column_config.NumberColumn(format="$ %.2f", disabled=True)
            }
            for w in wh_cols: col_cfg[w] = st.column_config.NumberColumn(f"📍 {w}", format="%d", disabled=True)
            
            st.info("💡 提示：您可以直接在下方表格中的 **『單支成本 (¥) ✏️』** 欄位點擊修改金額。修改後系統會自動跳出儲存按鈕！")
            
            edited_df = st.data_editor(
                filtered_df, 
                use_container_width=True, 
                hide_index=True, 
                column_config=col_cfg,
                key="inv_overview_editor"
            )
            
            # 🌟 新增：偵測成本變更並寫入資料庫
            if can_edit_inv:
                # 比對修改前後的成本差異
                diff_mask = edited_df['平均成本_RMB'] != filtered_df['平均成本_RMB']
                if diff_mask.any():
                    changed_rows = edited_df[diff_mask]
                    if st.button(f"💾 儲存這 {len(changed_rows)} 項商品的成本變更", type="primary"):
                        try:
                            with get_db() as conn:
                                cursor = conn.cursor()
                                for _, row in changed_rows.iterrows():
                                    new_cost = float(row['平均成本_RMB'])
                                    item_code = str(row['編碼'])
                                    
                                    cursor.execute("SELECT count(*) FROM inventory WHERE 編碼 = ?", (item_code,))
                                    if cursor.fetchone()[0] > 0:
                                        cursor.execute("UPDATE inventory SET 單支成本_RMB = ?, 採購金額_RMB = 數量 * ? WHERE 編碼 = ?", (new_cost, new_cost, item_code))
                                    else:
                                        default_wh = wh_list[0] if wh_list else "未指定"
                                        today_str = str(pd.Timestamp.today().date())
                                        cursor.execute("INSERT INTO inventory (編碼, 倉庫位置, 數量, 單支成本_RMB, 採購廠商, 採購金額_RMB, 進貨日期) VALUES (?, ?, 0, ?, '系統初始成本設定', 0, ?)", (item_code, default_wh, new_cost, today_str))
                                conn.commit()
                                # 👇 標記資料庫異動
                                mark_table_changed("inventory")

                                # 🌟 新增：一次性完美連動！只有在你按下儲存庫存的這一刻，才去更新歷史訂單成本
                                rate_val = cursor.execute("SELECT value FROM settings WHERE key='exchange_rate'").fetchone()[0]
                                df_costs = pd.read_sql("SELECT 編碼, AVG(單支成本_RMB) as avg_cost FROM inventory GROUP BY 編碼", conn)
                                inv_code_cost = dict(zip(df_costs['編碼'], df_costs['avg_cost']))
                                df_prods = pd.read_sql("SELECT 編碼, 名稱 FROM products", conn)
                                inv_name_code = {str(r['名稱']).strip(): r['編碼'] for _, r in df_prods.iterrows() if pd.notna(r['名稱']) and str(r['名稱']).strip()}
                                
                                sorted_inv_codes = sorted([str(c) for c in inv_code_cost.keys() if str(c)], key=len, reverse=True)
                                sorted_inv_names = sorted(inv_name_code.keys(), key=len, reverse=True)
                                
                                def temp_calc_rmb(items_string):
                                    if not items_string: return 50.0
                                    import re
                                    parts = re.split(r'[\n、,，]', str(items_string).replace('•', ''))
                                    total_rmb = 0.0
                                    has_match = False
                                    for part in parts:
                                        part = part.strip()
                                        if not part: continue
                                        match = re.search(r'[\*xX×]\s*(\d+)', part)
                                        qty = int(match.group(1)) if match else 1
                                        item_rmb = 50.0
                                        matched = False
                                        for code in sorted_inv_codes:
                                            if code in part:
                                                item_rmb = inv_code_cost[code]; matched = True; break
                                        if not matched:
                                            for name in sorted_inv_names:
                                                if name in part:
                                                    item_rmb = inv_code_cost.get(inv_name_code[name], 50.0); matched = True; break
                                        if matched: has_match = True
                                        total_rmb += (item_rmb * qty)
                                    if not has_match and total_rmb == 0:
                                        qty_sum = sum([int(re.search(r'[\*xX×]\s*(\d+)', p).group(1)) if re.search(r'[\*xX×]\s*(\d+)', p) else 1 for p in parts if p.strip()])
                                        total_rmb = (qty_sum if qty_sum > 0 else 1) * 50.0
                                    return total_rmb

                                cursor.execute("SELECT 訂單編號, 品項內容, 商品成本 FROM customer_orders")
                                for r_oid, r_items, r_cost in cursor.fetchall():
                                    new_rmb = temp_calc_rmb(r_items)
                                    new_twd = new_rmb * rate_val
                                    if abs(float(r_cost or 0) - new_twd) > 0.1:
                                        cursor.execute("UPDATE customer_orders SET 商品成本=?, 出貨成本=?+物流運費, 訂單損益=包裹應收-(?+物流運費) WHERE 訂單編號=?", 
                                                       (new_twd, new_twd, new_twd, r_oid))
                                conn.commit()
                                
                            # 👇 標記資料庫異動 (如果這裡沒有，請補上這兩行)
                            mark_table_changed("inventory")
                            mark_table_changed("customer_orders") # 因為連動修改了訂單成本，所以訂單表也要標記！
                                
                            log_inventory_change(current_operator, "表格直接修改成本", f"在總覽表批次修改了 {len(changed_rows)} 項商品的單支成本")
                            st.success(f"✅ 成功更新庫存成本，並且已同步刷新所有歷史訂單的利潤！")
                            time.sleep(1.5)
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ 儲存失敗：{e}")
            # 👆 修改結束 👆
            
            from io import BytesIO
            output = BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                # 👇 確保這裡是 drop(['商品圖片'])
                filtered_df.drop(columns=['商品圖片']).to_excel(writer, index=False, sheet_name='Inventory')
            
            if check_perm(role, "商品庫存", "can_download"):
                st.download_button("💾 下載當前篩選庫存報表", data=output.getvalue(), file_name=f"inventory_{selected_wh}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            else:
                st.caption("🔒 您沒有下載庫存報表的權限。")

        with tabs[1]:
            st.subheader("🛠️ 原始進貨批次明細修正區")
            if not check_perm(role, "商品庫存", "can_edit"):
                st.warning("🔒 您的權限僅能查看明細，無法執行修正或刪除作業。")
            else:
                # 👇 🌟 新增：手動新增庫存與設定成本的區塊 👇
                with st.expander("➕ 手動新增庫存與成本 (不經由採購單)", expanded=False):
                    with st.form("manual_add_inventory_form", clear_on_submit=True):
                        st.info("💡 採購模組尚未就緒前，您可以在此處直接為商品建立庫存，並設定「單支成本(RMB)」。此成本將會自動連動到後續的訂單中！")
                        c_m1, c_m2 = st.columns(2)
                        new_inv_code = c_m1.selectbox("選擇商品", all_products)
                        new_inv_wh = c_m2.selectbox("存放倉庫", wh_list)
                        
                        c_m3, c_m4, c_m5 = st.columns(3)
                        new_inv_qty = c_m3.number_input("入庫數量", min_value=1, step=1, value=10)
                        new_inv_cost = c_m4.number_input("單支成本 (RMB)", min_value=0.0, step=0.1, value=50.0)
                        new_inv_vendor = c_m5.text_input("廠商/備註 (選填)", value="期初手動建檔")
                        
                        if st.form_submit_button("🚀 確認手動入庫", type="primary"):
                            calc_rmb = new_inv_qty * new_inv_cost
                            today_str = str(pd.Timestamp.today().date())
                            try:
                                with get_db() as conn:
                                    conn.execute("INSERT INTO inventory (編碼, 倉庫位置, 數量, 單支成本_RMB, 採購廠商, 採購金額_RMB, 進貨日期) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                                 (new_inv_code, new_inv_wh, new_inv_qty, new_inv_cost, new_inv_vendor, calc_rmb, today_str))
                                    conn.commit()
                                # 👇 標記資料庫異動 (如果這裡沒有，請補上)
                                mark_table_changed("inventory")
                                
                                log_inventory_change(current_operator, "手動入庫", f"手動建檔：{new_inv_code} 數量 {new_inv_qty}，成本 ¥{new_inv_cost}")
                                st.success(f"✅ 成功手動入庫！{new_inv_code} 數量 {new_inv_qty} 已加入 {new_inv_wh}。")
                                time.sleep(1.5)
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ 寫入失敗：{e}")
                # 👆 手動新增區塊結束 👆
                
                st.write("不論是手動匯入或是由採購單點收進來的個別紀錄，皆會在下方展開。您可以選取對應的序號進行精準修正或刪除。")
                with get_db() as conn:
                    df_raw_inv = pd.read_sql('SELECT i.id as 流水號, i.編碼, p.名稱 as 商品名稱, i.倉庫位置, i.數量, i.單支成本_RMB as "單支成本(RMB)", i.採購廠商, i.進貨日期 FROM inventory i LEFT JOIN products p ON i.編碼 = p.編碼 ORDER BY i.id DESC', conn)
                    
                if df_raw_inv.empty:
                    st.info("目前庫存流水表中無任何原始資料。")
                else:
                    st.dataframe(df_raw_inv, use_container_width=True, hide_index=True)
                    st.divider()
                    
                    st.markdown("#### ✍️ 執行特定批次庫存更正作業")
                    select_id = st.selectbox("請指定您要修正或刪除的庫存「流水號 (ID)」：", ["請選擇 ID..."] + df_raw_inv['流水號'].tolist())
                    
                    if select_id != "請選擇 ID...":
                        old_row = df_raw_inv[df_raw_inv['流水號'] == select_id].iloc[0]
                        with st.form(f"edit_inventory_form_{select_id}"):
                            st.info(f"正在維護流水號 ID: {select_id} ｜ 原品項：{old_row['編碼']} - {old_row['商品名稱']}")
                            m_c1, m_c2 = st.columns(2)
                            edit_code = m_c1.selectbox("更正商品編碼", all_products, index=all_products.index(old_row['編碼']) if old_row['編碼'] in all_products else 0)
                            edit_wh = m_c2.selectbox("更正存放倉庫位置", wh_list, index=wh_list.index(old_row['倉庫位置']) if old_row['倉庫位置'] in wh_list else 0)
                            
                            m_c3, m_c4, m_c5 = st.columns(3)
                            edit_qty = m_c3.number_input("修正後數量", min_value=0, step=1, value=int(old_row['數量']))
                            edit_cost = m_c4.number_input("修正後人民幣單價", min_value=0.0, step=0.1, value=float(old_row['單支成本(RMB)']))
                            edit_vendor = m_c5.text_input("更正採購廠商", value=str(old_row['採購廠商']))
                            edit_date = st.date_input("修正進貨日期", value=pd.to_datetime(old_row['進貨日期']))
                            
                            col_btn1, col_btn2 = st.columns(2)
                            save_submit = col_btn1.form_submit_button("💾 儲存此筆更正變更", type="primary", use_container_width=True)
                            delete_submit = col_btn2.form_submit_button("🗑️ 徹底刪除此筆庫存紀錄", use_container_width=True)
                            
                            if save_submit:
                                calc_amt_rmb = edit_qty * edit_cost
                                try:
                                    with get_db() as conn:
                                        conn.execute("UPDATE inventory SET 編碼=?, 倉庫位置=?, 數量=?, 單支成本_RMB=?, 採購廠商=?, 採購金額_RMB=?, 進貨日期=? WHERE id=?", (edit_code, edit_wh, edit_qty, edit_cost, edit_vendor.strip(), calc_amt_rmb, str(edit_date), select_id))
                                        conn.commit()
                                    # 👇 標記資料庫異動
                                    mark_table_changed("inventory")
                                    
                                    log_details = f"修改流水號 {select_id}。原資料:[品項:{old_row['編碼']},數量:{old_row['數量']},倉:{old_row['倉庫位置']}] ➡️ 新資料:[品項:{edit_code},數量:{edit_qty},倉:{edit_wh},單價:{edit_cost} RMB]"
                                    log_inventory_change(current_operator, "修正庫存", log_details)
                                    st.success(f"✅ 流水號 【{select_id}】 庫存明細更正成功！")
                                    time.sleep(1)
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"❌ 修正失敗：{e}")
                                    
                            if delete_submit:
                                try:
                                    with get_db() as conn:
                                        conn.execute("DELETE FROM inventory WHERE id=?", (select_id,))
                                        conn.commit()
                                    # 👇 標記資料庫異動
                                    mark_table_changed("inventory")
                                    
                                    log_details = f"徹底刪除流水號 {select_id} 紀錄。原內含品項:{old_row['編碼']}, 移除數量:{old_row['數量']} 支, 原倉庫:{old_row['倉庫位置']}, 廠商:{old_row['採購廠商']}"
                                    log_inventory_change(current_operator, "刪除庫存", log_details)
                                    st.success(f"🗑️ 庫存流水號 【{select_id}】 已成功從資料庫中移除！")
                                    time.sleep(1)
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"❌ 刪除動作失敗：{e}")

        with tabs[2]:
            st.subheader("🏢 系統倉庫位置管理")
            with get_db() as conn:
                df_wh_edit = pd.read_sql("SELECT name as 倉庫名稱 FROM warehouses", conn)
                
            can_edit_wh = check_perm(role, "商品庫存", "can_edit")
            edited_wh = st.data_editor(
                df_wh_edit, num_rows="dynamic" if can_edit_wh else "fixed", use_container_width=True,
                disabled=not can_edit_wh,
                column_config={"倉庫名稱": st.column_config.TextColumn("📦 倉庫名稱 (必填，不可重複)", required=True)}
            )
            
            if can_edit_wh:
                if st.button("💾 儲存所有倉庫設定", type="primary"):
                    current_whs = [w.strip() for w in edited_wh['倉庫名稱'].dropna().astype(str).tolist() if w.strip() != '']
                    if not current_whs:
                        st.error("❌ 系統至少需要保留一個倉庫！")
                    else:
                        try:
                            with get_db() as conn:
                                cursor = conn.cursor()
                                cursor.execute("DELETE FROM warehouses")
                                for w in current_whs: cursor.execute("INSERT INTO warehouses (name) VALUES (?)", (w,))
                                conn.commit()
                            st.success("✅ 倉庫名單已成功更新！系統將自動重載。")
                            time.sleep(1)
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ 儲存失敗：{str(e)}")
            else:
                st.caption("🔒 您沒有編輯倉庫名稱的權限。")

        # 🌟 僅有 Admin 能觀看的庫存異動日誌
        if is_admin:
            with tabs[3]:
                st.subheader("📜 庫存操作變動審查軌跡 (Admin 專屬)")
                st.write("此處會即時顯示系統中所有人工進行「修正庫存」或「刪除庫存」的歷史操作紀錄，時間依最新時間排序。")
                with get_db() as conn:
                    df_logs = pd.read_sql("SELECT timestamp as 操作時間, operator as 操作人員, action_type as 動作類別, details as 變動詳情說明 FROM inventory_logs ORDER BY id DESC", conn)
                    
                if df_logs.empty:
                    st.caption("✨ 目前尚無任何庫存更動日誌紀錄，系統營運正常。")
                else:
                    st.dataframe(df_logs, use_container_width=True, hide_index=True)
                    st.write("")
                    if st.checkbox("⚠️ 啟用清除歷史日誌安全授權 (僅限 Admin)"):
                        if st.button("🗑️ 清空所有變更日誌歷史紀錄", type="primary"):
                            with get_db() as conn:
                                conn.execute("DELETE FROM inventory_logs")
                                conn.commit()
                            st.success("日誌紀錄已清空。")
                            time.sleep(1)
                            st.rerun()
    else:
        st.error("🚫 您無權限訪問此模組")

elif menu == "採購管理":
    st.title("🛒 採購與進貨管理系統")
    current_operator = st.session_state.get('user', 'admin')
    is_admin = (st.session_state.get('role') == 'Admin')
    
    if not check_perm(role, "採購管理", "can_view"):
        st.error("🚫 您無權限訪問此模組")
        st.stop()

    with get_db() as conn:
        rate = conn.execute("SELECT value FROM settings WHERE key='exchange_rate'").fetchone()[0]

    # 🌟 動態隱藏分頁
    tabs_list = ["📝 新增採購單", "📋 採購單歷史與點收驗收", "📊 批次作業 (導入/導出)"]
    if is_admin:
        tabs_list.append("📜 採購異動日誌 (僅管理員可見)")
        
    tabs = st.tabs(tabs_list)

    with tabs[0]:
        st.subheader("✍️ 建立新採購單單據")
        if not check_perm(role, "採購管理", "can_edit"):
            st.warning("🔒 您的權限無法新增採購單。")
        else:
            with get_db() as conn:
                # 🌟 升級為智能引擎，瞬間拉取商品清單供選單使用
                prod_df = get_smart_data("products", "SELECT 編碼, 名稱, 圖片路徑 FROM products ORDER BY 編碼 ASC").copy()
                wh_df = pd.read_sql("SELECT name FROM warehouses", conn)
                
            prod_df['顯示選單'] = prod_df['編碼'] + " | " + prod_df['名稱']
            valid_product_options = prod_df['顯示選單'].tolist()
            valid_warehouses = wh_df['name'].tolist() 
            
            if not valid_product_options:
                st.warning("⚠️ 目前商品訊息庫中沒有任何商品資料，請先至『商品訊息』建立基本商品再進行採購。")
            elif not valid_warehouses:
                st.warning("⚠️ 系統偵測不到任何倉庫！請先至『商品庫存』分頁建立至少一個倉庫位置。")
            else:
                col_m1, col_m2, col_m3, col_m4 = st.columns(4)
                date_input = col_m1.date_input("採購日期")
                supplier_input = col_m2.text_input("採購廠商 (供應商名稱)", placeholder="例如：法國香氛總倉")
                warehouse_input = col_m3.selectbox("購入的倉庫", valid_warehouses)
                staff_input = col_m4.text_input("採購人員", value=current_operator)
                
                st.write("📌 **請於下方表格中挑選採購品項及金額：**")
                if "po_editor_df_v2" not in st.session_state:
                    st.session_state.po_editor_df_v2 = pd.DataFrame(columns=["挑選商品", "數量", "人民幣單價"])
                    
                edited_items = st.data_editor(
                    st.session_state.po_editor_df_v2, num_rows="dynamic", use_container_width=True, key="po_items_editor_v2",
                    column_config={
                        "挑選商品": st.column_config.SelectboxColumn("📦 選擇商品 (編碼 | 名稱)", options=valid_product_options, required=True),
                        "數量": st.column_config.NumberColumn("🔢 採購數量", min_value=1, step=1, default=1),
                        "人民幣單價": st.column_config.NumberColumn("💰 人民幣單價 (RMB)", min_value=0.0, step=0.01, default=0.0)
                    }
                )
                
                if not edited_items.empty and not edited_items["挑選商品"].isnull().all():
                    st.write("🖼️ **已選商品圖片確認區** (預防選錯防呆)")
                    preview_cols = st.columns(6)
                    col_idx = 0
                    for _, row in edited_items.iterrows():
                        if pd.notna(row['挑選商品']) and str(row['挑選商品']).strip():
                            raw_code = str(row['挑選商品']).split(" | ")[0].strip()
                            matching_row = prod_df[prod_df['編碼'] == raw_code]
                            if not matching_row.empty:
                                img_path = matching_row['圖片路徑'].values[0]
                                with preview_cols[col_idx % 6]:
                                    st.markdown(f"<div style='text-align:center; font-size:14px; font-weight:bold;'>{raw_code}</div>", unsafe_allow_html=True)
                                    if img_path:
                                        if str(img_path).startswith('data:image'):
                                            st.image(img_path, use_container_width=True)
                                        elif os.path.exists(img_path):
                                            st.image(img_path, use_container_width=True)
                                        else:
                                            st.info("無圖片")
                                    else:
                                        st.info("無圖片")
                                col_idx += 1
                    st.write("") 
                    
                if not edited_items.empty:
                    edited_items['數量'] = pd.to_numeric(edited_items['數量']).fillna(0).astype(int)
                    edited_items['人民幣單價'] = pd.to_numeric(edited_items['人民幣單價']).fillna(0.0)
                    edited_items['總金額_RMB'] = edited_items['數量'] * edited_items['人民幣單價']
                    
                    total_qty = int(edited_items['數量'].sum())
                    total_rmb = float(edited_items['總金額_RMB'].sum())
                    total_twd = total_rmb * rate
                else:
                    total_qty, total_rmb, total_twd = 0, 0.0, 0.0
                    
                st.divider()
                sum_c1, sum_c2, sum_c3 = st.columns(3)
                sum_c1.metric("📦 總採購數量", f"{total_qty} 支")
                sum_c2.metric("¥ 人民幣總金額", f"{total_rmb:,.2f} RMB")
                sum_c3.metric("$ 台幣總金額 (自動換算)", f"{total_twd:,.2f} TWD", f"目前匯率: {rate}")
                
                if st.button("🚀 提交並儲存此採購單", type="primary", use_container_width=True):
                    if not supplier_input.strip():
                        st.error("❌ 儲存失敗：採購廠商為必填項目，請勿留空！")
                    elif edited_items.empty or total_qty == 0:
                        st.error("❌ 儲存失敗：採購單內必須包含至少一項商品且數量大於 0！")
                    else:
                        try:
                            order_id = f"PO-{time.strftime('%Y%m%d')}-{int(time.time())%100000:05d}"
                            with get_db() as conn:
                                cursor = conn.cursor()
                                cursor.execute("INSERT INTO procurement_orders (order_id, date, supplier, total_qty, total_amount_rmb, total_amount_twd, warehouse, staff, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, '待驗收')", 
                                               (order_id, str(date_input), supplier_input.strip(), total_qty, total_rmb, total_twd, warehouse_input, staff_input))
                                
                                for _, row in edited_items.iterrows():
                                    if pd.notna(row['挑選商品']) and str(row['挑選商品']).strip() and row['數量'] > 0:
                                        raw_code = str(row['挑選商品']).split(" | ")[0].strip()
                                        item_total_rmb = int(row['數量']) * float(row['人民幣單價'])
                                        cursor.execute("INSERT INTO procurement_items (order_id, code, qty, unit_price_rmb, total_price_rmb) VALUES (?, ?, ?, ?, ?)", 
                                                       (order_id, raw_code, int(row['數量']), float(row['人民幣單價']), item_total_rmb))
                                conn.commit()
                            # 👇 標記資料庫異動
                            mark_table_changed("procurement_orders")
                            
                            # 🌟 寫入日誌
                            log_system_action("採購管理", current_operator, "建立採購單", f"單號: {order_id}，廠商: {supplier_input}，共 {total_qty} 件，金額 {total_rmb:,.2f} RMB")
                                
                            st.success(f"✅ 採購單 【{order_id}】 建立並保存成功！請至核對頁面辦理點收。")
                            st.session_state.po_editor_df_v2 = pd.DataFrame(columns=["挑選商品", "數量", "人民幣單價"]) 
                            time.sleep(1.5)
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ 資料庫寫入異常，單據儲存失敗！錯誤詳情：{str(e)}")

    with tabs[1]:
        st.subheader("📋 採購單據維護與點收庫存作業")
        # 🌟 升級為智能引擎，瞬間拉取歷史採購單
        df_orders = get_smart_data("procurement_orders", "SELECT order_id as 採購單號, date as 日期, supplier as 廠商, total_qty as 總數量, total_amount_rmb as 人民幣總額, total_amount_twd as 台幣總額, warehouse as 購入倉庫, staff as 採購人員, status as 狀態 FROM procurement_orders ORDER BY 日期 DESC, order_id DESC").copy()
            
        if df_orders.empty:
            st.info("目前系統中無任何採購歷史紀錄。")
        else:
            st.dataframe(df_orders, use_container_width=True, hide_index=True)
            st.divider()
            
            selected_po = st.selectbox("🔍 請選取採購單號以展開「詳細明細內容」與辦理進貨點收入庫：", df_orders['採購單號'].tolist())
            if selected_po:
                order_meta = df_orders[df_orders['採購單號'] == selected_po].iloc[0]
                with get_db() as conn:
                    df_items = pd.read_sql("SELECT i.code as 編碼, p.名稱 as 名稱, p.圖片路徑, i.qty as 數量, i.unit_price_rmb as 單價, i.total_price_rmb as 總金額 FROM procurement_items i LEFT JOIN products p ON i.code = p.編碼 WHERE i.order_id = ?", conn, params=(selected_po,))
                    
                st.write(f"📁 **採購單號：** `{selected_po}` ｜ **狀態：** `{order_meta['狀態']}` ｜ **目的地倉庫：** `{order_meta['購入倉庫']}`")
                
                for _, item in df_items.iterrows():
                    with st.container(border=True):
                        img_c, details_c = st.columns([1.2, 6])
                        if item['圖片路徑']:
                            if str(item['圖片路徑']).startswith('data:image'):
                                img_c.image(item['圖片路徑'], width=90)
                            elif os.path.exists(item['圖片路徑']):
                                img_c.image(item['圖片路徑'], width=90)
                            else:
                                img_c.write("無商品圖片")
                        else:
                            img_c.write("無商品圖片")
                            
                        details_c.markdown(
                            f"🆔 **商品編碼**：`{item['編碼']}`  &nbsp;&nbsp;&nbsp;&nbsp; 📦 **商品名稱**：**{item['名稱']}**\n\n"
                            f"🔢 **採購數量**：`{item['數量']}` 支 ｜ 💰 **人民幣單價**：`{item['單價']}` RMB ｜ 🧾 **項目總金額**：`{item['總金額']}` RMB"
                        )
                        
                if order_meta['狀態'] == '待驗收':
                    st.write("")
                    if check_perm(role, "採購管理", "can_edit"):
                        # 🌟 新增：將按鈕拆分為左右兩欄 (7:3 比例)
                        c_recv, c_del = st.columns([7, 3])
                        
                        if c_recv.button(f"🚚 點收完成！確認將單號 {selected_po} 的商品數量正式撥入『商品庫存』", type="primary", use_container_width=True):
                            try:
                                with get_db() as conn:
                                    cursor = conn.cursor()
                                    for _, item in df_items.iterrows():
                                        cursor.execute("INSERT INTO inventory (編碼, 倉庫位置, 數量, 單支成本_RMB, 採購廠商, 採購金額_RMB, 進貨日期) VALUES (?, ?, ?, ?, ?, ?, ?)", 
                                                       (item['編碼'], order_meta['購入倉庫'], item['數量'], item['單價'], order_meta['廠商'], item['總金額'], order_meta['日期']))
                                    cursor.execute("UPDATE procurement_orders SET status = '已入庫' WHERE order_id = ?", (selected_po,))
                                    conn.commit()
                                # 👇 標記資料庫異動 (採購單狀態變了、庫存也增加了)
                                mark_table_changed("procurement_orders")
                                mark_table_changed("inventory")
                                
                                # 🌟 寫入日誌
                                log_system_action("採購管理", current_operator, "點收入庫", f"單號: {selected_po} 已成功驗收，並撥入倉庫 {order_meta['購入倉庫']}")
                                
                                st.success(f"✅ 點收入庫成功！採購單 {selected_po} 已正式與庫存完成連動，數量已匯入庫存。")
                                time.sleep(1.5)
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ 庫存撥配連動過程中發生異常錯誤：{str(e)}")
                                
                        # 🌟 新增：刪除待驗收採購單的按鈕與邏輯
                        if c_del.button("🗑️ 刪除此採購單", use_container_width=True):
                            try:
                                with get_db() as conn:
                                    conn.execute("DELETE FROM procurement_orders WHERE order_id = ?", (selected_po,))
                                    conn.execute("DELETE FROM procurement_items WHERE order_id = ?", (selected_po,))
                                    conn.commit()
                                # 👇 標記資料庫異動
                                mark_table_changed("procurement_orders")
                                
                                log_system_action("採購管理", current_operator, "刪除採購單", f"刪除了尚未驗收的採購單: {selected_po}")
                                st.success(f"🗑️ 採購單 {selected_po} 已成功刪除！")
                                time.sleep(1.5)
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ 刪除失敗：{str(e)}")
                    else:
                        st.warning("🔒 您的權限僅能查看明細，無法執行點收入庫或刪除作業。")
                else:
                    st.write("")
                    st.success("🎉 此採購單已完成點收入庫驗收，商品數量已在『商品庫存管理』核算中。")
                    
                    # 🌟 新增：允許刪除已入庫的歷史紀錄，但給予防呆提示
                    if check_perm(role, "採購管理", "can_edit"):
                        if st.button("🗑️ 刪除此歷史採購單紀錄", use_container_width=True):
                            try:
                                with get_db() as conn:
                                    conn.execute("DELETE FROM procurement_orders WHERE order_id = ?", (selected_po,))
                                    conn.execute("DELETE FROM procurement_items WHERE order_id = ?", (selected_po,))
                                    conn.commit()
                                # 👇 標記資料庫異動
                                mark_table_changed("procurement_orders")
                                
                                log_system_action("採購管理", current_operator, "刪除歷史採購單", f"刪除了已入庫的歷史採購單: {selected_po}")
                                st.success(f"🗑️ 歷史採購單 {selected_po} 已成功刪除！(⚠️ 提醒：這不會影響已經撥入庫存的商品數量)")
                                time.sleep(2)
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ 刪除失敗：{str(e)}")
                                
    with tabs[2]:
        st.subheader("📤 導出公司完整採購報表")
        if not check_perm(role, "採購管理", "can_download"):
            st.warning("🔒 您沒有下載採購報表的權限。")
        else:
            try:
                with get_db() as conn:
                    df_report = pd.read_sql("SELECT o.order_id as 採購單號, o.date as 日期, o.supplier as 廠商, o.warehouse as 購入倉庫, o.staff as 採購人員, o.status as 狀態, i.code as 商品編碼, i.qty as 採購數量, i.unit_price_rmb as 人民幣單價, i.total_price_rmb as 人民幣總額 FROM procurement_orders o JOIN procurement_items i ON o.order_id = i.order_id ORDER BY o.date DESC, o.order_id DESC", conn)
                from io import BytesIO
                output_excel = BytesIO()
                with pd.ExcelWriter(output_excel, engine='openpyxl') as writer:
                    df_report.to_excel(writer, index=False, sheet_name='採購明細總表')
                st.download_button(label="💾 點擊下載完整採購歷史明細報表 (Excel 格式)", data=output_excel.getvalue(), file_name="procurement_global_report.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
            except Exception as e:
                st.error(f"❌ 報表導出模組發生例外錯誤：{str(e)}")

        st.divider()
        st.subheader("📥 導入外部採購單資料")
        if not check_perm(role, "採購管理", "can_upload"):
            st.warning("🔒 您沒有上傳外部採購單的權限。")
        else:
            st.caption("💡 批次匯入 Excel / CSV 欄位名稱順序必須包含：日期, 廠商, 購入倉庫, 採購人員, 商品編碼, 數量, 人民幣單價")
            uploaded_po = st.file_uploader("選擇您要上傳的批次採購檔案", type=["csv", "xlsx"])
            if uploaded_po and st.button("🚀 執行批量採購單據匯入作業", type="primary"):
                try:
                    df_imp = pd.read_csv(uploaded_po) if uploaded_po.name.endswith('.csv') else pd.read_excel(uploaded_po, engine='openpyxl')
                    required_cols = ["日期", "廠商", "購入倉庫", "採購人員", "商品編碼", "數量", "人民幣單價"]
                    
                    if not all(c in df_imp.columns for c in required_cols):
                        st.error(f"❌ 匯入失敗：檔案內必填欄位不符，必須完整包含：{required_cols}")
                    else:
                        df_imp['Group_Key'] = df_imp['日期'].astype(str) + "_" + df_imp['廠商'].astype(str) + "_" + df_imp['購入倉庫'].astype(str)
                        with get_db() as conn:
                            cursor = conn.cursor()
                            for g_key, group in df_imp.groupby('Group_Key'):
                                base_row = group.iloc[0]
                                order_id = f"PO-IMP-{time.strftime('%Y%m%d')}-{int(time.time())%100000:05d}"
                                time.sleep(0.02)
                                
                                g_qty = int(group['數量'].sum())
                                g_rmb = float((group['數量'] * group['人民幣單價']).sum())
                                g_twd = g_rmb * rate
                                
                                cursor.execute("INSERT INTO procurement_orders (order_id, date, supplier, total_qty, total_amount_rmb, total_amount_twd, warehouse, staff, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, '待驗收')", 
                                               (order_id, str(base_row['日期']), str(base_row['廠商']), g_qty, g_rmb, g_twd, str(base_row['購入倉庫']), str(base_row['採購人員'])))
                                
                                for _, row in group.iterrows():
                                    item_rmb = int(row['數量']) * float(row['人民幣單價'])
                                    cursor.execute("INSERT INTO procurement_items (order_id, code, qty, unit_price_rmb, total_price_rmb) VALUES (?, ?, ?, ?, ?)", 
                                                   (order_id, str(row['商品編碼']), int(row['數量']), float(row['人民幣單價']), item_rmb))
                            conn.commit()
                        # 👇 標記資料庫異動
                        mark_table_changed("procurement_orders")
                        
                        # 🌟 寫入日誌
                        log_system_action("採購管理", current_operator, "批次匯入採購單", f"從 Excel/CSV 成功匯入外部單據")
                            
                        st.success("✅ 外部採購單據批次匯入作業成功完成！所有新單據預設為『待驗收』狀態。")
                        time.sleep(1.5)
                        st.rerun()
                except Exception as e:
                    st.error(f"❌ 批量解析匯入失敗：格式不正確或資料有誤。詳情：{str(e)}")

    # 🌟 僅 Admin 可見的採購日誌分頁
    if is_admin:
        with tabs[3]:
            st.subheader("📜 採購管理日誌 (Admin 專屬)")
            st.write("顯示新增採購單、點收入庫、匯入等所有操作歷史。")
            with get_db() as conn:
                df_sys_logs = pd.read_sql("SELECT timestamp as 操作時間, operator as 操作人員, action_type as 動作類別, details as 變動詳情說明 FROM system_logs WHERE module='採購管理' ORDER BY id DESC", conn)
                
            if df_sys_logs.empty:
                st.caption("✨ 目前尚無採購紀錄日誌。")
            else:
                st.dataframe(df_sys_logs, use_container_width=True, hide_index=True)
                st.write("")
                # 👇 補上與其他模組一致的「清空日誌」防呆功能
                if st.checkbox("⚠️ 啟用清除歷史日誌安全授權 (僅限 Admin)"):
                    if st.button("🗑️ 清空所有採購變更日誌紀錄", type="primary"):
                        with get_db() as conn:
                            conn.execute("DELETE FROM system_logs WHERE module='採購管理'")
                            conn.commit()
                        st.success("採購日誌紀錄已清空。")
                        time.sleep(1)
                        st.rerun()
                
elif menu == "訂單明細":
    st.title("🧾 客戶訂單明細")
    current_operator = st.session_state.get('user', 'admin')
    
    if not check_perm(role, "訂單明細", "can_view"):
        st.error("🚫 您無權限訪問此模組")
        st.stop()

    # === 🌟 智能成本連動引擎 (負責解析品項並去庫存表抓真實成本) ===
    with get_db() as conn:
        df_costs = pd.read_sql("SELECT 編碼, AVG(單支成本_RMB) as avg_cost FROM inventory GROUP BY 編碼", conn)
        code_cost_map = dict(zip(df_costs['編碼'], df_costs['avg_cost']))
        df_products = pd.read_sql("SELECT 編碼, 名稱 FROM products", conn)
        name_to_code = {str(r['名稱']).strip(): r['編碼'] for _, r in df_products.iterrows() if pd.notna(r['名稱']) and str(r['名稱']).strip()}
        
        all_codes = sorted([str(c) for c in code_cost_map.keys() if str(c)], key=len, reverse=True)
        all_names = sorted(name_to_code.keys(), key=len, reverse=True)

    def calculate_dynamic_rmb_cost(items_string):
        """根據品項字串，智能比對庫存表中的真實成本。若無紀錄則預設 50"""
        if not items_string: return 50.0
        import re
        parts = re.split(r'[\n、,，]', str(items_string).replace('•', ''))
        total_rmb = 0.0
        has_match = False
        
        for part in parts:
            part = part.strip()
            if not part: continue
            
            match = re.search(r'[\*xX×]\s*(\d+)', part)
            qty = int(match.group(1)) if match else 1
            
            item_rmb = 50.0
            matched = False
            
            # 1. 優先以編碼比對
            for code in all_codes:
                if code in part:
                    item_rmb = code_cost_map[code]
                    matched = True; break
            # 2. 若無編碼，以商品名稱比對
            if not matched:
                for name in all_names:
                    if name in part:
                        c = name_to_code[name]
                        item_rmb = code_cost_map.get(c, 50.0)
                        matched = True; break
                        
            if matched: has_match = True
            total_rmb += (item_rmb * qty)
            
        # 都沒配對到任何商品時，用總數量 * 50 盲算
        if not has_match and total_rmb == 0:
            qty_sum = sum([int(re.search(r'[\*xX×]\s*(\d+)', p).group(1)) if re.search(r'[\*xX×]\s*(\d+)', p) else 1 for p in parts if p.strip()])
            total_rmb = (qty_sum if qty_sum > 0 else 1) * 50.0
            
        return total_rmb
    # === 引擎設定結束 ===

    # 輕量級讀取：單獨獲取當前匯率 (確保每次點擊頁面都能拿到最新匯率)
    with get_db() as conn:
        rate = conn.execute("SELECT value FROM settings WHERE key='exchange_rate'").fetchone()[0]

    # 👇 🌟 隱藏 CS 帳號的側邊欄匯率更新功能
    if current_operator != 'CS':
        new_rate = st.sidebar.number_input("當前人民幣匯率 (RMB to TWD)", value=rate, step=0.01, key="order_sidebar_rate")
        if st.sidebar.button("更新匯率", key="btn_update_order_rate"):
            with get_db() as conn:
                conn.execute("UPDATE settings SET value=? WHERE key='exchange_rate'", (new_rate,))
                # 🌟 核心修正：自動根據新的匯率，重新核算所有訂單的台幣運費、出貨總成本與損益！(保留原本的 RMB 運費完全不變)
                conn.execute("""
                    UPDATE customer_orders 
                    SET 物流運費 = 物流運費_RMB * ?,
                        出貨成本 = 商品成本 + (物流運費_RMB * ?),
                        訂單損益 = 包裹應收 - (商品成本 + (物流運費_RMB * ?))
                    WHERE 物流運費_RMB > 0
                """, (new_rate, new_rate, new_rate))
                conn.commit()
            st.toast(f"✅ 匯率已更新為 {new_rate}！系統已自動幫您重新核算所有訂單的台幣運費與利潤。")
            time.sleep(1.5)
            st.rerun()

    # 🌟 1. 取得資料庫資料 (強制更新快取名稱，打破所有舊的壞快取)
    df_orders = get_smart_data("customer_orders_v4", "SELECT * FROM customer_orders ORDER BY 訂單日期 DESC").copy()
    
    # 👇 🌟 終極修復：必須在骨架防護「之前」把小寫的 rmb 換成大寫，否則會產生兩個一樣的欄位！
    if '物流運費_rmb' in df_orders.columns:
        df_orders = df_orders.rename(columns={'物流運費_rmb': '物流運費_RMB'})
    # 暴力清除任何可能重複的欄位名稱 (防呆保險)
    df_orders = df_orders.loc[:, ~df_orders.columns.duplicated()].copy()

    # 訂單表骨架防護
    required_cols = [
        '訂單編號', '訂單日期', '訂單連結', '姓名', '電話', '門市', '店號',
        '品項內容', '下單總數', '包裹應收', '商品成本', '物流運費', '物流運費_RMB',
        '出貨成本', '訂單損益', '物流編號', '取貨狀態', '取貨日期',
        '信箱', '顧客備註', '商家備註'
    ]
    
    if df_orders.empty:
        df_orders = pd.DataFrame(columns=required_cols)
    else:
        for col in required_cols:
            if col not in df_orders.columns:
                df_orders[col] = '' if col in ['姓名', '電話', '信箱', '顧客備註', '商家備註', '訂單編號', '品項內容', '物流編號', '取貨狀態', '門市', '店號', '訂單連結'] else 0.0
    
    # 🌟 商品表骨架防護 (強制更新快取名稱)
    df_prods_raw = get_smart_data("products_v4", "SELECT * FROM products ORDER BY 編碼 ASC").copy()
    prod_req_cols = ['編碼', '品牌', '名稱']
    
    if df_prods_raw.empty:
        df_prods = pd.DataFrame(columns=prod_req_cols)
    else:
        # 溫柔補齊缺少的欄位，避免 KeyError
        for col in prod_req_cols:
            if col not in df_prods_raw.columns:
                df_prods_raw[col] = ''
        df_prods = df_prods_raw[prod_req_cols].copy()

    # 🌟 2. 資料預處理與重複客偵測
    if not df_orders.empty:
        # 👇 🌟 終極防護：強制重置整張表的索引，徹底杜絕 cannot reindex on an axis with duplicate labels 的崩潰錯誤！
        df_orders = df_orders.reset_index(drop=True)
        
        # 防呆補空值
        df_orders['姓名'] = df_orders['姓名'].fillna('').astype(str)
        df_orders['電話'] = df_orders['電話'].fillna('').astype(str)
        df_orders['信箱'] = df_orders['信箱'].fillna('').astype(str)
        df_orders['顧客備註'] = df_orders['顧客備註'].fillna('').astype(str)
        df_orders['商家備註'] = df_orders['商家備註'].fillna('').astype(str)

        # 電話與店號自動補 0
        def fix_phone(val):
            s = str(val).replace('.0', '').strip()
            if s and s not in ['nan', 'None', '']: return '0' + s if not s.startswith('0') else s
            return ""

        def fix_store_id(row):
            s = str(row['店號']).replace('.0', '').strip()
            if s and s not in ['nan', 'None', '']:
                if '全家' in str(row['門市']) and not s.startswith('0'): return '0' + s
                return s
            return ""

        df_orders['電話'] = df_orders['電話'].apply(fix_phone)
        df_orders['店號'] = df_orders.apply(fix_store_id, axis=1)

        # 👇 核心新增：建立商品編碼對應字典與翻譯函數
        prod_map = {}
        for _, r in df_prods.iterrows():
            c = str(r['編碼']).strip()
            if c:
                # 只抓取「名稱」欄位，不組合「品牌」，避免疊字重複
                n = str(r['名稱']).strip() if pd.notna(r['名稱']) else ""
                prod_map[c] = n
                
        # 依編碼長度由長到短排序，避免短編碼錯誤蓋掉長編碼的一部分 (例如 P02 被 P02B 蓋過)
        sorted_codes = sorted(prod_map.keys(), key=len, reverse=True)

        def translate_items(text):
            res = str(text) if pd.notna(text) else ""
            if not res or res.strip() in ['nan', 'None']: return ""
            for code in sorted_codes:
                if code in res:
                    # 執行精準替換
                    res = res.replace(code, prod_map[code])
            return res
        # 👆 新增結束

        def clean_and_preview(val):
            if pd.isna(val) or str(val).strip() in ['nan', 'None']: return ""
            return str(val)
        df_orders['品項內容_原始'] = df_orders['品項內容'].apply(clean_and_preview)
        
        # 👇 變更：產生翻譯後的品項內容，並用於主表格預覽顯示
        df_orders['品項翻譯'] = df_orders['品項內容_原始'].apply(translate_items)
        df_orders['品項預覽'] = df_orders['品項翻譯'].apply(lambda x: x.replace('\n', ' ｜ '))
        # 👆 變更結束
        
        # 🌟 終極修復：確保有資料才做數值轉換！
        if len(df_orders) > 0:
            for col in ['包裹應收', '商品成本', '物流運費', '物流運費_RMB', '出貨成本', '訂單損益']:
                if col in df_orders.columns:
                    # 使用 list(df_orders[col]) 強制轉為一維列表，避免因索引問題導致 TypeError
                    df_orders[col] = pd.to_numeric(list(df_orders[col]), errors='coerce')
                    df_orders[col] = df_orders[col].fillna(0.0)

        # 👇 智能重複客偵測邏輯 (只要姓名、電話或信箱其一重複大於1次，就標記)
        name_counts = df_orders[df_orders['姓名'] != '']['姓名'].value_counts()
        phone_counts = df_orders[df_orders['電話'] != '']['電話'].value_counts()
        email_counts = df_orders[df_orders['信箱'] != '']['信箱'].value_counts()

        def check_repeat(row):
            if row['姓名'] and name_counts.get(row['姓名'], 0) > 1: return True
            if row['電話'] and phone_counts.get(row['電話'], 0) > 1: return True
            if row['信箱'] and email_counts.get(row['信箱'], 0) > 1: return True
            return False

        df_orders['is_repeat'] = df_orders.apply(check_repeat, axis=1)

    # 🌟 3. 營運數據看板 (加入特規：對 CS 帳號隱藏)
    if st.session_state.get('user') != 'CS':
        st.subheader("📊 營運數據看板")
        c_time, c_custom = st.columns([1, 2])
        # 👇 這裡新增了「本週」選項
        time_filter = c_time.selectbox("📅 選擇統計區間", ["全部", "今日", "本週", "本月", "本季", "今年", "自訂區間"])
        
        df_dash = df_orders.copy()
        if not df_dash.empty:
            df_dash['訂單日期_dt'] = pd.to_datetime(df_dash['訂單日期'], errors='coerce')
            now = pd.Timestamp.today()
            
            if time_filter == "今日": 
                df_dash = df_dash[df_dash['訂單日期_dt'].dt.date == now.date()]
            elif time_filter == "本週": 
                current_year = now.isocalendar().year
                current_week = now.isocalendar().week
                df_dash = df_dash[(df_dash['訂單日期_dt'].dt.isocalendar().year == current_year) & (df_dash['訂單日期_dt'].dt.isocalendar().week == current_week)]
            elif time_filter == "本月": 
                df_dash = df_dash[(df_dash['訂單日期_dt'].dt.year == now.year) & (df_dash['訂單日期_dt'].dt.month == now.month)]
            elif time_filter == "本季":
                current_quarter = (now.month - 1) // 3 + 1
                df_dash = df_dash[(df_dash['訂單日期_dt'].dt.year == now.year) & (df_dash['訂單日期_dt'].dt.quarter == current_quarter)]
            elif time_filter == "今年": 
                df_dash = df_dash[df_dash['訂單日期_dt'].dt.year == now.year]
            elif time_filter == "自訂區間":
                import datetime
                today = datetime.datetime.today()
                year_list = list(range(2025, 2030))
                default_year_idx = year_list.index(today.year) if today.year in year_list else 1
                default_month_idx = today.month - 1
                default_day_idx = today.day - 1

                st.write("🗓️ **請設定日期範圍**")
                c1, c2, c3 = st.columns(3)
                start_y = c1.selectbox("開始年份", year_list, index=default_year_idx)
                start_m = c2.selectbox("開始月份", list(range(1, 13)), index=default_month_idx)
                start_d = c3.selectbox("開始日期", list(range(1, 32)), index=default_day_idx)
                
                c4, c5, c6 = st.columns(3)
                end_y = c4.selectbox("結束年份", year_list, index=default_year_idx)
                end_m = c5.selectbox("結束月份", list(range(1, 13)), index=11) 
                end_d = c6.selectbox("結束日期", list(range(1, 32)), index=30) 
                
                try:
                    start_dt = pd.Timestamp(year=start_y, month=start_m, day=start_d)
                    end_dt = pd.Timestamp(year=end_y, month=end_m, day=end_d)
                    if start_dt > end_dt:
                        st.error("❌ 開始日期不能晚於結束日期！")
                    else:
                        df_dash = df_dash[(df_dash['訂單日期_dt'] >= start_dt) & (df_dash['訂單日期_dt'] <= end_dt)]
                except ValueError:
                    st.warning("⚠️ 請確認選擇的日期是否合理")
        
        total_orders = len(df_dash)
        total_revenue = df_dash['包裹應收'].sum() if not df_dash.empty else 0
        prod_cost = df_dash['商品成本'].sum() if not df_dash.empty else 0
        total_shipping = df_dash['物流運費'].sum() if not df_dash.empty else 0
        
        # 預估總利潤 = 總營業額 - 純商品成本 - 總運費 (此處不含廣告費)
        total_est_profit = total_revenue - prod_cost - total_shipping
        
        picked_up = len(df_dash[df_dash['取貨狀態'] == '簽收']) if not df_dash.empty else 0
        unclaimed = len(df_dash[df_dash['取貨狀態'].isin(['退回', '已上架', '已重出', '客訴'])]) if not df_dash.empty else 0
        pending = len(df_dash[df_dash['取貨狀態'] == '待出貨']) if not df_dash.empty else 0
        # 👇 🌟 新增：精細分類「配送中」與「待取件」的數量
        delivering = len(df_dash[df_dash['取貨狀態'].isin(['備貨中', '配送中'])]) if not df_dash.empty else 0
        awaiting_pickup = len(df_dash[df_dash['取貨狀態'] == '已送達待取']) if not df_dash.empty else 0
        cancelled = len(df_dash[df_dash['取貨狀態'] == '已取消']) if not df_dash.empty else 0
        
        # 🌟 對齊首頁算法：實際利潤 = (已簽收應收) - (已簽收商品成本) - (該區間【所有】運費)
        actual_profit = 0
        if not df_dash.empty:
            picked_mask = df_dash['取貨狀態'].isin(['簽收'])
            actual_rev = df_dash.loc[picked_mask, '包裹應收'].sum()
            actual_prod_cost = df_dash.loc[picked_mask, '商品成本'].sum()
            
            actual_cost = actual_prod_cost + total_shipping
            actual_profit = actual_rev - actual_cost

        st.markdown("""
        <style>
        div[data-testid="metric-container"] {
            background-color: #f8f9fa; border: 1px solid #e9ecef; padding: 10px; border-radius: 8px;
        }
        </style>
        """, unsafe_allow_html=True)
        
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("📦 總訂單數", f"{total_orders:,}", help="當前篩選區間內的總訂單數量")
        m2.metric("💰 總營業額", f"${total_revenue:,.0f}", help="當前篩選區間內的所有訂單『包裹應收』總和")
        m3.metric("📈 總預估利潤", f"${total_est_profit:,.0f}", help="總營業額 - (該區間所有商品成本 + 該區間所有運費)")
        m4.metric("💎 總實際利潤", f"${actual_profit:,.0f}", help="實際利潤 = (簽收的包裹應收) - (簽收的商品成本) - (該區間內所有訂單的總運費)")
        
        st.markdown("<br>", unsafe_allow_html=True) 

        m5, m6, m7, m8 = st.columns(4)
        # 👇 變更：將總成本拆開，這裡只單純顯示純「商品成本」
        m5.metric("🛒 總商品成本", f"${prod_cost:,.0f}", help="該區間內的所有純商品進貨成本總和")
        m6.metric("🚚 總運費", f"${total_shipping:,.0f}", help="該區間內的所有物流運費總和")
        m7.metric("✅ 總簽收數", f"{picked_up:,}", help="僅計算狀態為「簽收」的訂單")
        m8.metric("❌ 總退回數", f"{unclaimed:,}", help="包含：退回、已上架、已重出、客訴")
        
        st.markdown("<br>", unsafe_allow_html=True)

        # 第三排：物流過程狀態與取消數 (填滿 4 個位置，資訊更透明)
        m9, m10, m11, m12 = st.columns(4)
        m9.metric("⏳ 未處理訂單", f"{pending:,}", help="僅計算狀態為「待出貨」的訂單")
        m10.metric("🚚 配送中", f"{delivering:,}", help="包含：備貨中、配送中")
        m11.metric("📍 待取件", f"{awaiting_pickup:,}", help="僅計算狀態為「已送達待取」的訂單")
        m12.metric("🚫 總取消數", f"{cancelled:,}", help="僅計算狀態為「已取消」的訂單")

        st.divider()
    else:
        # CS 帳號：隱藏儀表板，並預設只給「當月」資料
        df_dash = df_orders.copy()
        if not df_dash.empty:
            df_dash['訂單日期_dt'] = pd.to_datetime(df_dash['訂單日期'], errors='coerce')
            now = pd.Timestamp.today()
            # 👇 🌟 修改這裡：過濾條件改為「大於等於現在時間扣除3個月」
            df_dash = df_dash[df_dash['訂單日期_dt'] >= (now - pd.DateOffset(months=3))]
    
    can_edit = check_perm(role, "訂單明細", "can_edit")
    can_download = check_perm(role, "訂單明細", "can_download") # 👈 新增下載權限變數
    is_admin = (st.session_state.get('role') == 'Admin')
    current_user_id = st.session_state.get('user')
    
    # 🌟 動態生成 Tab 分頁 (CS 帳號只給一個分頁，不顯示其他分頁標籤)
    if current_user_id == 'CS':
        tabs_list = ["📄 訂單總表與追蹤"]
        tabs = st.tabs(tabs_list)
        t1 = tabs[0]
    else:
        tabs_list = ["📄 訂單總表與追蹤", "📊 產品銷售統計", "✍️ 手動新增單筆", "📥 批量導入與更新"]
        if is_admin:
            tabs_list.append("📜 訂單異動日誌 (僅管理員可見)")
        tabs = st.tabs(tabs_list)
        t1, t2, t3, t4 = tabs[0], tabs[1], tabs[2], tabs[3]
    
    # 🌟 共用新的狀態清單
    STATUS_LIST = ["待出貨", "備貨中", "配送中", "已送達待取", "簽收", "退回", "已取消", "客訴", "已上架", "已重出"]

    with t1:
        # 🌟 針對 CS 帳號隱藏自動防護偵測的藍色提示字眼
        if current_user_id != 'CS':
            st.info("💡 **自動防護偵測**：若表格前方的「⚠️ 警示」欄位顯示「🚨 重複」，代表該顧客（依姓名、電話或信箱比對）在系統內有 **2筆以上** 紀錄，方便一眼識別常客或潛在惡意未取顧客。若要查看完整備註與信箱，請開啟上方「展開顯示所有詳細欄位」。")

        if df_orders.empty:
            st.warning("目前尚無任何訂單資料。請至「批次匯入與建檔」上傳 Excel/CSV。")

        # 🌟 修改：還原為 3 欄排版，移除獨立日期篩選，改為與上方「營運數據看板」同步
        c_search, c_status, c_toggle = st.columns([2, 1, 1.2])
        with c_search: search_kw = st.text_input("🔍 搜尋訂單 (輸入姓名、電話、信箱或單號)", "")
        with c_status: status_filter = st.selectbox("📌 狀態篩選", ["全部"] + STATUS_LIST)
        with c_toggle:
            st.write(""); st.write("")
            # 👇 🌟 修復：針對 CS 帳號隱藏展開按鈕，因為他的欄位已經鎖死了
            if current_user_id != 'CS':
                show_all_cols = st.toggle("🔍 展開顯示所有詳細欄位", value=False)
            else:
                show_all_cols = False

        # 🌟 核心修正：直接使用已經被上方「營運數據看板」篩選好的 df_dash，取代原始的 df_orders
        df_display = df_dash.copy()
        
        if not df_display.empty:
            # 1. 執行狀態篩選
            if status_filter != "全部": 
                df_display = df_display[df_display['取貨狀態'] == status_filter]
                
            # 2. 執行關鍵字搜尋
            if search_kw.strip():
                mask = (
                    df_display['訂單編號'].astype(str).str.contains(search_kw, case=False, na=False) |
                    df_display['姓名'].astype(str).str.contains(search_kw, case=False, na=False) |
                    df_display['電話'].astype(str).str.contains(search_kw, case=False, na=False) |
                    df_display['信箱'].astype(str).str.contains(search_kw, case=False, na=False) |
                    df_display['物流編號'].astype(str).str.contains(search_kw, case=False, na=False)
                )
                df_display = df_display[mask]

        if not df_display.empty:
            select_all = st.checkbox(f"☑️ 全選下方所有顯示的 {len(df_display)} 筆訂單")
            df_display.insert(0, "🗑️ 勾選", select_all)
        
        # 定義高亮重複客的風格套用函數 (僅針對姓名、電話、信箱個別上色)
        def highlight_repeats(row):
            styles = [''] * len(row)
            for i, col in enumerate(row.index):
                val = row.get(col, '')
                # 若該格有值，且在重複次數統計中大於 1，則標記黃底黑字 (加上黑字確保暗黑模式也看得清楚)
                if col == '姓名' and val and name_counts.get(val, 0) > 1:
                    styles[i] = 'background-color: #ffcc00; color: #000000;'
                elif col == '電話' and val and phone_counts.get(val, 0) > 1:
                    styles[i] = 'background-color: #ffcc00; color: #000000;'
                elif col == '信箱' and val and email_counts.get(val, 0) > 1:
                    styles[i] = 'background-color: #ffcc00; color: #000000;'
            return styles

        col_cfg = {
            "🗑️ 勾選": st.column_config.CheckboxColumn("🗑️ 刪除", default=False),
            "⚠️ 警示": st.column_config.TextColumn("⚠️ 警示", disabled=True),
            # 👇 新增這行：設定為 DatetimeColumn，並指定顯示格式包含時分秒 👇
            "訂單日期": st.column_config.DatetimeColumn("訂單日期", format="YYYY-MM-DD HH:mm", disabled=True),
            # 👆 新增結束 👆
            "訂單編號": st.column_config.TextColumn("訂單編號", disabled=True),
            "訂單連結": st.column_config.LinkColumn("🔗 訂單連結"),
            "包裹應收": st.column_config.NumberColumn("包裹應收", format="$ %.0f"),
            "商品成本": st.column_config.NumberColumn("商品成本", format="$ %.0f"),
            "物流運費": st.column_config.NumberColumn("物流運費", format="$ %.0f"),
            "出貨成本": st.column_config.NumberColumn("出貨成本", format="$ %.0f", disabled=True),
            "訂單損益": st.column_config.NumberColumn("訂單損益", format="$ %.0f", disabled=True),
            "取貨狀態": st.column_config.SelectboxColumn("狀態", options=STATUS_LIST),
            "品項預覽": st.column_config.TextColumn("📦 品項內容 (預覽)", disabled=True),
            "信箱": st.column_config.TextColumn("📧 信箱"),
            "顧客備註": st.column_config.TextColumn("👤 顧客備註"),
            "商家備註": st.column_config.TextColumn("🏪 商家備註")
        }

        # 🚀 終極解決方案：不再與 Streamlit 的底層 CSS 渲染機制打架
        # 改用我們已經算好的 is_repeat，轉換成一個極度顯眼的專屬標籤欄位
        if not df_display.empty:
            df_display['⚠️ 警示'] = df_display['is_repeat'].apply(lambda x: '🚨 重複' if x else '')

        # 🌟 針對 CS 帳號與一般管理員套用不同的顯示欄位
        if st.session_state.get('user') == 'CS':
            # 嚴格對應你要求的 15 個欄位：訂單日期、訂單編號、訂單連結、姓名、電話、信箱、門市、店號、品項內容、包裹應收、物流編號、狀態、取貨日期、顧客備註、商家備註
            display_cols = [
                "訂單日期", "訂單編號", "訂單連結", "姓名", "電話", "信箱", 
                "門市", "店號", "品項預覽", "包裹應收", "物流編號", 
                "取貨狀態", "取貨日期", "顧客備註", "商家備註"
            ]
        else:
            if show_all_cols:
                display_cols = ["🗑️ 勾選", "⚠️ 警示", "訂單日期", "訂單編號", "訂單連結", "姓名", "電話", "信箱", "門市", "店號", "品項預覽", "包裹應收", "商品成本", "物流運費", "出貨成本", "訂單損益", "物流編號", "取貨狀態", "取貨日期", "顧客備註", "商家備註"]
            else:
                display_cols = ["🗑️ 勾選", "⚠️ 警示", "訂單編號", "訂單日期", "姓名", "電話", "品項預覽", "包裹應收", "出貨成本", "訂單損益", "物流編號", "取貨狀態"]

        if not df_display.empty:
            # 1. 確保訂單日期是真正的 datetime 格式 (才能精準排序與格式化)
            df_display['訂單日期'] = pd.to_datetime(df_display['訂單日期'], errors='coerce')
            
            # 2. 依照訂單日期排序 (由新到舊，最新的在最上面)
            df_display = df_display.sort_values(by='訂單日期', ascending=False)
            
            # 3. 只保留要顯示的欄位
            df_display = df_display[display_cols]
        else:
            df_display = pd.DataFrame(columns=display_cols)
            
        # 動態將我們新增的警示欄位加入設定，並設為不可編輯
        col_cfg["⚠️ 警示"] = st.column_config.TextColumn("⚠️ 警示", disabled=True)

        # 直接放入乾淨的 DataFrame，徹底放棄會導致系統錯亂的 styled_df
        edited_orders = st.data_editor(
            df_display,
            disabled=not can_edit,
            hide_index=True,
            use_container_width=True,
            num_rows="fixed", 
            column_config=col_cfg,
            key="orders_editor"
        )
        
        # 👇 🌟 終極防護：CS 帳號專屬阻斷點！看完表格程式立刻停止，隱藏下方所有按鈕與分頁
        if st.session_state.get('user') == 'CS':
            st.stop()
        # 👆 ==========================================

        # 🌟 權限分離：將導出按鈕改由 can_download 控制，刪除按鈕由 can_edit 控制
        # 👇 按照您的要求，完美排序為: 詳細資料(1), 重出單(2), 列印面單(3), 金蝶倒出(4), 刪除(5)
        c_export_detail, c_export_reship, c_export_label, c_export_kingdee, c_del = st.columns(5)
        
        # 取得被勾選的訂單編號
        selected_orders = edited_orders[edited_orders["🗑️ 勾選"] == True]['訂單編號'].tolist() if not edited_orders.empty and "🗑️ 勾選" in edited_orders.columns else []

        # 1. 導出完整詳細資料區塊
        with c_export_detail:
            if can_download:
                if len(selected_orders) > 0:
                    import io
                    df_selected_detail = df_orders[df_orders['訂單編號'].isin(selected_orders)].copy()
                    
                    df_selected_detail['品項內容'] = df_selected_detail['品項翻譯']
                    cols_to_drop = ['is_repeat', '品項內容_原始', '品項預覽', '品項翻譯', '下單總數', '物流運費_RMB']
                    df_selected_detail = df_selected_detail.drop(columns=[c for c in cols_to_drop if c in df_selected_detail.columns])

                    output_detail = io.BytesIO()
                    with pd.ExcelWriter(output_detail, engine='openpyxl') as writer:
                        df_selected_detail.to_excel(writer, index=False, sheet_name='訂單詳細資料')
                    
                    file_name_detail = f"訂單詳細匯出_{pd.Timestamp.today().strftime('%Y%m%d_%H%M')}.xlsx"

                    st.download_button(
                        label=f"📊 詳細資料 ({len(selected_orders)} 筆)",
                        data=output_detail.getvalue(),
                        file_name=file_name_detail,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        type="primary",  # 👈 🌟 加上這行，讓它變成藍色按鈕
                        use_container_width=True
                    )
                else:
                    st.button("📊 請先勾選", disabled=True, use_container_width=True, key="btn_no_detail")
            else:
                st.button("🔒 無下載權限", disabled=True, use_container_width=True, key="btn_lock_detail")

        # 2. 深港台重出表格導出區塊
        with c_export_reship:
            if can_download:
                if len(selected_orders) > 0:
                    import io
                    df_selected_reship = df_orders[df_orders['訂單編號'].isin(selected_orders)].copy()
                    df_reship = pd.DataFrame()
                    
                    df_reship['主號'] = ""
                    df_reship['袋號'] = ""
                    df_reship['原單號'] = ""
                    df_reship['運單重量'] = ""
                    df_reship['收件人電話'] = df_selected_reship['電話']
                    df_reship['收件人姓名'] = df_selected_reship['姓名']
                    df_reship['超商代碼'] = df_selected_reship['店號']
                    df_reship['超商名稱'] = df_selected_reship['門市']
                    df_reship['超商地址'] = ""
                    df_reship['代收貨款'] = df_selected_reship['包裹應收']
                    df_reship['貨物價值'] = ""
                    df_reship['品名'] = '香水'
                    df_reship['寄件人公司'] = '深港台'
                    df_reship['寄件人姓名'] = '深港台'
                    df_reship['寄件人電話'] = '03-4498990'
                    df_reship['寄件人地址'] = '桃園市中壢區內定八街790號'

                    output_reship = io.BytesIO()
                    with pd.ExcelWriter(output_reship, engine='openpyxl') as writer:
                        df_reship.to_excel(writer, index=False, sheet_name='Sheet1')
                    
                    file_name_reship = f"深港台重出{pd.Timestamp.today().strftime('%m%d')}.xlsx"

                    st.download_button(
                        label=f"📦 重出單 ({len(selected_orders)} 筆)",
                        data=output_reship.getvalue(),
                        file_name=file_name_reship,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True
                    )
                else:
                    st.button("📦 請先勾選", disabled=True, use_container_width=True, key="btn_no_reship")
            else:
                st.button("🔒 無下載權限", disabled=True, use_container_width=True, key="btn_lock_reship")

        # 3. 導出列印面單區塊
        with c_export_label:
            if can_download:
                if len(selected_orders) > 0:
                    df_selected = df_orders[df_orders['訂單編號'].isin(selected_orders)].copy()
                    df_export = pd.DataFrame()
                    
                    df_export['订单号'] = df_selected['訂單編號']
                    df_export['运单号'] = '系統获取单号'
                    df_export['备注'] = df_selected['品項預覽']
                    df_export['货物类型'] = '商业件普货'
                    df_export['货物数量'] = '1'
                    df_export['品名'] = '香水'
                    df_export['目的地'] = '台湾'
                    df_export['时效'] = '空运'
                    df_export['承运商'] = df_selected['門市'].apply(lambda x: '銥熙-全家' if '全家' in str(x) else '銥熙7-11')
                    df_export['代收货款'] = df_selected['包裹應收']
                    df_export['包税(1包税2不包税)'] = ''
                    df_export['收件人地址'] = ''
                    df_export['收件人手机'] = df_selected['電話']
                    df_export['收件人姓名'] = df_selected['姓名']
                    df_export['申报数量'] = '1'
                    df_export['申报价值'] = '1'
                    df_export['申报单价'] = '10'
                    df_export['门店名称'] = df_selected['門市']
                    df_export['门店号码'] = df_selected['店號']
                    
                    import io
                    output = io.BytesIO()
                    with pd.ExcelWriter(output, engine='openpyxl') as writer:
                        df_export.to_excel(writer, index=False, sheet_name='Sheet1')
                    
                    file_name = f"资料导入(代收付)_{pd.Timestamp.today().strftime('%Y%m%d_%H%M')}.xlsx"
                    
                    def mark_as_preparing():
                        try:
                            with get_db() as conn:
                                cursor = conn.cursor()
                                placeholders = ','.join(['?'] * len(selected_orders))
                                # 👇 🌟 修復：嚴格限制只有「待出貨」的訂單，印面單時才允許自動轉成「備貨中」，保護已取消/退回的單！
                                cursor.execute(f"UPDATE customer_orders SET 取貨狀態='備貨中' WHERE 訂單編號 IN ({placeholders}) AND 取貨狀態 = '待出貨'", tuple(selected_orders))
                                conn.commit()
                        except Exception as e:
                            pass

                    st.download_button(
                        label=f"📥 列印面單 ({len(selected_orders)} 筆)",
                        data=output.getvalue(),
                        file_name=file_name,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True,
                        on_click=mark_as_preparing
                    )
                else:
                    st.button("📥 請先勾選", disabled=True, use_container_width=True, key="btn_no_label")
            else:
                st.button("🔒 無下載權限", disabled=True, use_container_width=True, key="btn_lock_label")

        # 4. 金蝶數據導入表格導出區塊
        with c_export_kingdee:
            if can_download:
                if len(selected_orders) > 0:
                    import io
                    import re
                    df_selected_kingdee = df_orders[df_orders['訂單編號'].isin(selected_orders)].copy()
                    
                    df_selected_kingdee['訂單日期_dt'] = pd.to_datetime(df_selected_kingdee['訂單日期'], errors='coerce')
                    df_selected_kingdee = df_selected_kingdee.sort_values(by='訂單日期_dt', ascending=True)
                    
                    kingdee_data = []
                    export_suffix = pd.Timestamp.today().strftime('%m%d%H')
                    
                    for _, row in df_selected_kingdee.iterrows():
                        oid = row.get('訂單編號', '')
                        customer_name = row.get('姓名', '')  
                        
                        odate_obj = row['訂單日期_dt']
                        if pd.notna(odate_obj):
                            date_str = odate_obj.strftime('%Y%m%d')
                            billdate_str = f"{odate_obj.year}/{odate_obj.month}/{odate_obj.day}"
                        else:
                            now = pd.Timestamp.today()
                            date_str = now.strftime('%Y%m%d')
                            billdate_str = f"{now.year}/{now.month}/{now.day}"
                            
                        billno = f"XSDD-{date_str}-{export_suffix}"
                        total_amount = float(row.get('包裹應收', 0.0))
                        
                        raw_items = str(row.get('品項內容_原始', '')).replace('•', '')
                        parts = re.split(r'[\n、,，]', raw_items)
                        parsed_items = []
                        for part in parts:
                            part = part.strip()
                            if not part: continue
                            match = re.search(r'[\*xX×]\s*(\d+)', part)
                            if match:
                                qty = int(match.group(1))
                                item_raw = part[:match.start()].strip()
                            else:
                                qty = 1
                                item_raw = part.strip()
                            parsed_items.append({'code': item_raw, 'qty': qty})
                            
                        for idx, item in enumerate(parsed_items):
                            item_code = item['code']
                            for k in prod_map.keys():
                                if k in item_code:
                                    item_code = k
                                    break
                                    
                            if idx == 0:
                                line_allamount = total_amount
                                line_taxprice = total_amount / item['qty'] if item['qty'] > 0 else 0
                                is_free = ''
                                row_comment = customer_name
                            else:
                                line_allamount = 0
                                line_taxprice = 0
                                is_free = '是'
                                row_comment = ''
                                
                            kingdee_data.append({
                                '*单据编号 # billno': billno,
                                '*单据日期 # billdate': billdate_str,
                                '*客户.名称 # customerid.name': '线上平台',
                                '业务员.名称 # empid.name': '光廷',
                                '部门.名称 # deptid.name': '强盛集团本部',
                                '*币别.名称 # currencyid.name': '台币',
                                '*汇率 # exchangerate': 5.05,
                                '单据备注 # remark': '',
                                '结算日期 # duedate': '',
                                '*商品.编码 # materialid.number': item_code,
                                '商品.名称 # materialid.name': '',
                                '仓库.名称 # stockid.name': '东莞-待结款仓',
                                '*单位.名称 # unit.name': 'ml',
                                '*数量 # qty': item['qty'],
                                '含税单价 # taxprice': round(line_taxprice, 2),
                                '增值税税率（%） # cess': '',
                                '税额 # taxamount': '',
                                '价税合计 # allamount': round(line_allamount, 2),
                                '预计交货日期 # deliverydate': '',
                                '商品行备注 # comment': row_comment,
                                '是否赠品 # is_free': is_free
                            })
                            
                    df_kingdee = pd.DataFrame(kingdee_data)

                    output_kingdee = io.BytesIO()
                    with pd.ExcelWriter(output_kingdee, engine='openpyxl') as writer:
                        df_kingdee.to_excel(writer, index=False, sheet_name='Sheet1')
                    
                    file_name_kingdee = f"金蝶數據導入_{pd.Timestamp.today().strftime('%m%d')}.xlsx"

                    st.download_button(
                        label=f"🦋 金蝶導出 ({len(selected_orders)} 筆)",
                        data=output_kingdee.getvalue(),
                        file_name=file_name_kingdee,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True
                    )
                else:
                    st.button("🦋 請先勾選", disabled=True, use_container_width=True, key="btn_no_kingdee")
            else:
                st.button("🔒 無下載權限", disabled=True, use_container_width=True, key="btn_lock_kingdee")
            
        # 5. 刪除訂單區塊 (受 can_edit 嚴格控制)
        with c_del:
            if can_edit:
                if len(selected_orders) > 0:
                    if st.button(f"⚠️ 刪除 ({len(selected_orders)} 筆)", type="primary", use_container_width=True):
                        try:
                            with get_db() as conn:
                                cursor = conn.cursor()
                                placeholders = ','.join(['?'] * len(selected_orders))
                                cursor.execute(f"DELETE FROM customer_orders WHERE 訂單編號 IN ({placeholders})", tuple(selected_orders))
                                conn.commit()
                            # 👇 標記資料庫異動
                            mark_table_changed("customer_orders")
                            
                            log_system_action("訂單明細", current_operator, "刪除訂單資料", f"刪除了 {len(selected_orders)} 筆訂單")
                            st.success(f"✅ 成功刪除 {len(selected_orders)} 筆訂單！")
                            time.sleep(1); st.rerun()
                        except Exception as e:
                            st.error(f"❌ 刪除失敗：{str(e)}")
                else:
                    st.button("⚠️ 請先勾選", disabled=True, use_container_width=True, key="btn_no_del")
            else:
                st.button("🔒 無編輯權限", disabled=True, use_container_width=True, key="btn_lock_del")

        st.divider()

        # 👇 單筆訂單完整詳細檢視與獨立編輯區 👇
        st.subheader("🔍 單筆訂單完整詳細檢視與編輯")
        
        # 🌟 核心防護：直接封殺 CS 帳號查看單筆明細的權限，防止成本洩漏！
        if st.session_state.get('user') == 'CS':
            st.warning("🔒 您的權限級別無法使用單筆訂單編輯功能。")
        elif not df_orders.empty:
            detail_options = {}
            for _, row in df_orders.iterrows():
                logi_info = row.get('物流編號', '').strip()
                logi_str = f" ｜ 物流: {logi_info}" if logi_info else ""
                label = f"[{row['訂單編號']}] {row.get('姓名', '')}{logi_str}"
                detail_options[label] = row['訂單編號']
            
            selected_label = st.selectbox("💡 支援直接點擊此處，用鍵盤打字搜尋「物流單號」、「姓名」或「訂單編號」：", options=list(detail_options.keys()))
            selected_order = detail_options.get(selected_label)
            
            if selected_order:
                target_order = df_orders[df_orders['訂單編號'] == selected_order].iloc[0]
                
                with st.form(f"detail_edit_form_{selected_order}"):
                    st.markdown(f"### 🧾 訂單編號：`{selected_order}`")
                    
                    # 🚀 新增：智能顯示重複客詳細資訊 (包含歷史訂單狀態)
                    if target_order.get('is_repeat', False):
                        dup_msgs = []
                        
                        if target_order['姓名'] and name_counts.get(target_order['姓名'], 0) > 1:
                            dup_df = df_orders[(df_orders['姓名'] == target_order['姓名']) & (df_orders['訂單編號'] != selected_order)]
                            dup_info = [f"{row['訂單編號']} ({row.get('取貨狀態', '未知')})" for _, row in dup_df.iterrows()]
                            dup_msgs.append(f"👤 姓名【{target_order['姓名']}】👉 歷史單號：{', '.join(dup_info)}")
                            
                        if target_order['電話'] and phone_counts.get(target_order['電話'], 0) > 1:
                            dup_df = df_orders[(df_orders['電話'] == target_order['電話']) & (df_orders['訂單編號'] != selected_order)]
                            dup_info = [f"{row['訂單編號']} ({row.get('取貨狀態', '未知')})" for _, row in dup_df.iterrows()]
                            dup_msgs.append(f"📞 電話【{target_order['電話']}】👉 歷史單號：{', '.join(dup_info)}")
                            
                        if target_order['信箱'] and email_counts.get(target_order['信箱'], 0) > 1:
                            dup_df = df_orders[(df_orders['信箱'] == target_order['信箱']) & (df_orders['訂單編號'] != selected_order)]
                            dup_info = [f"{row['訂單編號']} ({row.get('取貨狀態', '未知')})" for _, row in dup_df.iterrows()]
                            dup_msgs.append(f"📧 信箱【{target_order['信箱']}】👉 歷史單號：{', '.join(dup_info)}")
                        
                        if dup_msgs:
                            st.error("🚨 **系統偵測此為重複客，歷史紀錄與狀態對比：**\n\n" + "\n\n".join(dup_msgs))
                    
                    c1, c2, c3, c4, c5 = st.columns(5)
                    edit_date = c1.text_input("訂單日期", value=target_order.get('訂單日期', ''))
                    edit_name = c2.text_input("顧客姓名", value=target_order.get('姓名', ''))
                    edit_phone = c3.text_input("聯絡電話", value=target_order.get('電話', ''))
                    edit_email = c4.text_input("📧 聯絡信箱", value=target_order.get('信箱', ''))
                    edit_link = c5.text_input("訂單連結", value=target_order.get('訂單連結', ''))

                    # 🌟 將 4 欄改成 5 欄，新增取貨日期編輯框
                    c6, c7, c8, c9, c9a = st.columns(5)
                    edit_store = c6.text_input("取件門市", value=target_order.get('門市', ''))
                    edit_store_id = c7.text_input("門市店號", value=target_order.get('店號', ''))
                    edit_logistics = c8.text_input("物流編號", value=target_order.get('物流編號', ''))
                    
                    status_opts = STATUS_LIST.copy()
                    current_status = target_order.get('取貨狀態', '待出貨')
                    if current_status not in status_opts: status_opts.append(current_status)
                    edit_status = c9.selectbox("取貨狀態", options=status_opts, index=status_opts.index(current_status))
                    
                    # 🌟 將取貨日期改為「日期選擇器 (日曆)」，並安全解析舊資料
                    raw_pickup = target_order.get('取貨日期', None)
                    parsed_date = None
                    if pd.notna(raw_pickup) and str(raw_pickup).strip() not in ['', 'nan', 'None']:
                        try:
                            parsed_date = pd.to_datetime(raw_pickup).date()
                        except:
                            parsed_date = None
                    
                    edit_pickup = c9a.date_input("取貨日期", value=parsed_date, format="YYYY/MM/DD")

                    st.markdown("##### 💰 金額與成本核算 (應收為台幣，成本與運費請輸入人民幣)")
                    c10, c11, c12 = st.columns(3)
                    edit_revenue = c10.number_input("包裹應收 (TWD)", value=float(target_order.get('包裹應收', 0.0)), step=10.0)
                    
                    # 👇 將原本存的台幣成本反推回 RMB 顯示，預設空單為 50 RMB
                    current_cost_twd = float(target_order.get('商品成本', 0.0))
                    current_cost_rmb = (current_cost_twd / rate) if current_cost_twd > 0 else 50.0
                    
                    # 🌟 修改提示，讓人員知道可以改成 0 讓系統算
                    edit_cost_rmb = c11.number_input("商品成本 (RMB) [填0或改品項自動重算]", value=current_cost_rmb, step=5.0)
                    edit_cost = edit_cost_rmb * rate  # 自動轉成台幣供後續存檔運算
                    c11.caption(f"🔄 預估台幣成本：**{edit_cost:,.0f}** TWD")
                    
                    # 🌟 絕對防禦：不管 raw_rmb 抓到什麼鬼東西（字串、NaN、甚至是 Pandas 的 Series），強制轉成浮點數！
                    raw_rmb = target_order.get('物流運費_RMB', 0.0)
                    
                    # 先試圖把 Series 解包成單一數值
                    if isinstance(raw_rmb, pd.Series):
                        raw_rmb = raw_rmb.iloc[0] if not raw_rmb.empty else 0.0
                        
                    try:
                        # 處理 NaN、None 或空字串
                        if pd.isna(raw_rmb) or str(raw_rmb).strip() == '':
                            current_shipping_rmb = 0.0
                        else:
                            current_shipping_rmb = float(raw_rmb)
                    except (ValueError, TypeError):
                        current_shipping_rmb = 0.0
                    
                    edit_shipping_rmb = c12.number_input("物流運費 (RMB)", value=current_shipping_rmb, step=1.0)
                    edit_shipping = edit_shipping_rmb * rate  # 換算為台幣供後續運算
                    
                    c12.caption(f"🔄 預估台幣運費：**{edit_shipping:,.0f}** TWD (依匯率 {rate})")

                    db_ship_cost = float(target_order.get('出貨成本', 0.0))
                    db_profit = float(target_order.get('訂單損益', 0.0))
                    st.caption(f"📝 目前存檔狀態 👉 系統結算之出貨總成本：**{db_ship_cost:,.0f}** ｜ 訂單最終損益：**{db_profit:,.0f}**")

                    # 👇 更改提示字眼
                    new_items = st.text_area("📦 品項內容 (修改後請按下方『儲存』按鈕，圖片才會更新)", value=target_order.get('品項內容_原始', ''), height=150)
                    
                    st.write("##### 👁️ 系統智能圖文對照預覽")
                    
                    # 🌟 智能升級：解析品項並自動抓出商品圖片顯示
                    import re
                    # 💡 修復 1：直接讀取上方編輯框的變數，而不是讀取資料庫舊資料
                    raw_preview_text = str(new_items) 
                    parts = re.split(r'[\n、,，]', raw_preview_text.replace('•', ''))
                    
                    found_items = []
                    for part in parts:
                        part = part.strip()
                        if not part: continue
                        
                        match = re.search(r'[\*xX×]\s*(\d+)', part)
                        qty = int(match.group(1)) if match else 1
                        
                        matched_code = None
                        matched_name = None
                        
                        # 💡 修復 2：把「商品總表(df_prods)」的所有編碼都抓進來，不再只抓有庫存的！
                        all_product_codes = [str(c).strip() for c in df_prods['編碼'].dropna() if str(c).strip() != ""]
                        combined_codes = sorted(list(set(list(code_cost_map.keys()) + all_product_codes)), key=len, reverse=True)
                        
                        # 比對編碼
                        for code in combined_codes:
                            if code in part:
                                matched_code = code
                                matched_name = prod_map.get(code, "未知商品")
                                break
                                
                        # 若無編碼，比對名稱
                        if not matched_code:
                            for name in all_names:
                                if name in part:
                                    matched_code = name_to_code.get(name)
                                    matched_name = name
                                    break
                                    
                        if matched_code:
                            found_items.append({"code": matched_code, "name": matched_name, "qty": qty})
                        else:
                            # 沒配對到任何東西，當作未知文字顯示
                            found_items.append({"code": None, "name": part, "qty": qty})
                            
                    if found_items:
                        st.markdown("<br>", unsafe_allow_html=True) # 加點距離
                        
                        with get_db() as conn:
                            cursor = conn.cursor()
                            
                            # 將商品以每 6 個為一排 (Chunk) 進行網格分組渲染
                            for i in range(0, len(found_items), 6):
                                chunk = found_items[i:i+6]
                                preview_cols = st.columns(6) # 永遠切成 6 等份，鎖定縮圖比例
                                
                                for j, item in enumerate(chunk):
                                    with preview_cols[j]:
                                        st.markdown(f"<div style='text-align:center; font-size:13px; font-weight:bold;'>{item['code']} (*{item['qty']})</div>", unsafe_allow_html=True)
                                        
                                        if item["code"]:
                                            # 去資料庫撈圖片
                                            cursor.execute("SELECT 圖片路徑 FROM products WHERE 編碼=?", (item["code"],))
                                            img_res = cursor.fetchone()
                                            img_path = img_res[0] if img_res else None
                                            
                                            if img_path and str(img_path).startswith('data:image'):
                                                st.image(img_path, use_container_width=True)
                                            elif img_path and os.path.exists(img_path):
                                                st.image(img_path, use_container_width=True)
                                            else:
                                                st.markdown("<div style='text-align:center; color:gray; font-size:12px; padding:10px;'>🚫 無圖片</div>", unsafe_allow_html=True)
                                        else:
                                            # 沒配對到的品項
                                            st.markdown(f"<div style='text-align:center; font-size:13px; color: #d97706;'>❓ 未知品項</div>", unsafe_allow_html=True)
                                            st.markdown("<div style='text-align:center; color:gray; font-size:12px; padding:10px;'>➖</div>", unsafe_allow_html=True)
                                            
                                        st.caption(f"<div style='text-align:center;'>{item['name']}</div>", unsafe_allow_html=True)
                                        
                        st.write("") # 加個空行拉開距離
                    else:
                        st.info("無法解析任何商品品項。")        
                    
                    c14, c15 = st.columns(2)
                    edit_cust_note = c14.text_area("👤 顧客備註", value=target_order.get('顧客備註', ''))
                    edit_merch_note = c15.text_area("🏪 商家備註", value=target_order.get('商家備註', ''))

                    if can_edit:
                        if st.form_submit_button("💾 儲存這筆訂單的所有完整變更", type="primary", use_container_width=True):
                            try:
                                # 🌟 智能連動升級：偵測品項是否被修改，或成本被清空為 0
                                orig_items = target_order.get('品項內容_原始', '')
                                final_cost_rmb = edit_cost_rmb
                                
                                # 如果手動輸入 0，或者「改了品項卻沒改原本的成本金額」 -> 自動重新抓庫存算成本！
                                if final_cost_rmb == 0 or (new_items.strip() != orig_items.strip() and final_cost_rmb == current_cost_rmb):
                                    final_cost_rmb = calculate_dynamic_rmb_cost(new_items)
                                
                                final_cost_twd = final_cost_rmb * rate
                                
                                calc_single_ship_cost = final_cost_twd + edit_shipping
                                calc_single_profit = edit_revenue - calc_single_ship_cost
                                
                                # 🌟 這裡是最關鍵的防呆：純日期物件轉換，絕對不能有 .strip()
                                sql_pickup = edit_pickup.strftime('%Y-%m-%d') if edit_pickup else None
                                
                                with get_db() as conn:
                                    # 🌟 寫入資料庫時加上 取貨日期，並寫入最新的 final_cost_twd
                                    conn.execute("""
                                        UPDATE customer_orders SET 
                                        訂單日期=?, 姓名=?, 電話=?, 信箱=?, 訂單連結=?, 
                                        門市=?, 店號=?, 物流編號=?, 取貨狀態=?, 取貨日期=?,
                                        包裹應收=?, 商品成本=?, 物流運費=?, 物流運費_RMB=?, 出貨成本=?, 訂單損益=?,
                                        品項內容=?, 顧客備註=?, 商家備註=?
                                        WHERE 訂單編號=?
                                    """, (
                                        edit_date, edit_name, edit_phone, edit_email, edit_link,
                                        edit_store, edit_store_id, edit_logistics, edit_status, sql_pickup,
                                        edit_revenue, final_cost_twd, edit_shipping, edit_shipping_rmb, calc_single_ship_cost, calc_single_profit,
                                        new_items, edit_cust_note, edit_merch_note, selected_order
                                    ))
                                    conn.commit()
                                # 👇 標記資料庫異動
                                mark_table_changed("customer_orders")
                                
                                log_system_action("訂單明細", current_operator, "編輯單筆完整訂單", f"全面更新了訂單 {selected_order} 的詳細資訊與備註")
                                st.success(f"✅ 訂單 {selected_order} 資訊更新成功！出貨成本結算為 {calc_single_ship_cost:,.0f}，損益為 {calc_single_profit:,.0f}。")
                                time.sleep(1.5); st.rerun()
                            except Exception as e:
                                st.error(f"❌ 更新失敗：{str(e)}")
                    else:
                        st.form_submit_button("🔒 您無權限編輯這筆訂單", disabled=True)

                # 🌟 新增功能：已上架訂單的重出作業 (獨立於上方的編輯表單外)
                if target_order.get('取貨狀態') == '已上架' and can_edit:
                    st.markdown("---")
                    st.markdown("#### 🔄 庫存轉單重出作業")
                    st.info("💡 此功能可將目前這筆「已上架」的包裹，直接轉配給另一位「待出貨 / 備貨中」的客人。系統將自動為雙方加上備註，並幫新訂單計算重出的運費成本。")
                    
                    # 尋找可以接收此包裹的訂單 (待出貨或備貨中)
                    pending_orders = df_orders[df_orders['取貨狀態'].isin(['待出貨', '備貨中'])]
                    if pending_orders.empty:
                        st.warning("目前系統中沒有「待出貨」或「備貨中」的訂單可供轉配。")
                    else:
                        # 準備選單字典，避免同名覆蓋
                        pending_opts = {}
                        for _, prow in pending_orders.iterrows():
                            plabel = f"[{prow['訂單編號']}] {prow.get('姓名','')} (應收: ${float(prow.get('包裹應收',0)):,.0f})"
                            pending_opts[plabel] = prow['訂單編號']
                        
                        c_transfer1, c_transfer2 = st.columns([2, 1])
                        with c_transfer1:
                            target_pending_label = st.selectbox("🎯 選擇接收此包裹的新訂單：", options=list(pending_opts.keys()))
                            target_pending_oid = pending_opts[target_pending_label]
                        with c_transfer2:
                            reship_fee_rmb = st.number_input("💸 本次重出的新運費 (RMB)", value=0.0, step=1.0)
                            reship_fee_twd = reship_fee_rmb * rate
                            st.caption(f"預估台幣：**{reship_fee_twd:,.0f}** TWD")
                            
                        if st.button("🚀 確認執行轉單重出", type="primary", use_container_width=True):
                            try:
                                with get_db() as conn:
                                    cursor = conn.cursor()
                                    
                                    # 1. 更新原訂單 (改為已重出，加上追蹤備註)
                                    orig_merch_note = target_order.get('商家備註', '')
                                    new_orig_note = f"{orig_merch_note}\n[系統] 於 {pd.Timestamp.today().strftime('%Y-%m-%d')} 轉單重出給 {target_pending_oid}".strip()
                                    cursor.execute("UPDATE customer_orders SET 取貨狀態='已重出', 商家備註=? WHERE 訂單編號=?", (new_orig_note, selected_order))
                                    
                                    # 2. 獲取原包裹 (已上架) 的實際品項與商品成本 (準備轉移)
                                    orig_items = str(target_order.get('品項內容_原始', target_order.get('品項內容', ''))).strip()
                                    orig_cost = float(target_order.get('商品成本', 0.0))
                                    
                                    # 3. 獲取目標接收訂單的現有資訊 (保留它自己的包裹應收，因為這是新客人的成交價)
                                    target_row = pending_orders[pending_orders['訂單編號'] == target_pending_oid].iloc[0]
                                    t_old_items = str(target_row.get('品項內容_原始', target_row.get('品項內容', ''))).strip()
                                    t_merch_note = target_row.get('商家備註', '')
                                    t_rev = float(target_row.get('包裹應收', 0.0))  # 保持新訂單原有的應收金額
                                    
                                    # 重新結算新訂單出貨成本 (原包裹商品成本 + 本次重出的新運費)
                                    calc_t_ship_cost = orig_cost + reship_fee_twd
                                    # 重新結算訂單損益 (新訂單的應收金額 - 剛算出的出貨成本)
                                    calc_t_profit = t_rev - calc_t_ship_cost
                                    
                                    # 將新訂單原本點的商品，記錄到商家備註中備查
                                    new_t_note = f"{t_merch_note}\n[系統] 接收物流上架包裹 {selected_order}，並支付重出運費 RMB {reship_fee_rmb}。\n[系統] 客戶原訂商品保留紀錄：{t_old_items}".strip()
                                    
                                    # 更新資料庫：寫入新品項、新成本、新運費，並推進狀態 (包裹應收保持不變)
                                    cursor.execute("""
                                        UPDATE customer_orders 
                                        SET 品項內容=?, 商品成本=?, 物流運費_RMB=?, 物流運費=?, 出貨成本=?, 訂單損益=?, 取貨狀態='備貨中', 商家備註=?
                                        WHERE 訂單編號=?
                                    """, (orig_items, orig_cost, reship_fee_rmb, reship_fee_twd, calc_t_ship_cost, calc_t_profit, new_t_note, target_pending_oid))
                                    
                                    conn.commit()
                                # 👇 標記資料庫異動
                                mark_table_changed("customer_orders")
                                    
                                log_system_action("訂單明細", current_operator, "轉單重出", f"將已上架訂單 {selected_order} 重出給 {target_pending_oid}")
                                st.success(f"✅ 成功將包裹轉配給 {target_pending_oid}！原訂單已標記為「已重出」。")
                                time.sleep(1.5)
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ 轉單失敗：{str(e)}")

    # =========== 以下為新增的【運費漏填檢查區】 ===========
        st.markdown("---")
        st.subheader("⚠️ 運費漏填檢查區 (有物流單號但無運費)")
        
        # 篩選出：有物流編號、但沒有填寫運費(RMB)、且不是已取消的單
        mask_missing_fee = (
            (df_orders['物流編號'].astype(str).str.strip() != "") & 
            (df_orders['物流編號'].notna()) &
            (df_orders['物流運費_RMB'].fillna(0.0) <= 0.0) &
            (df_orders['取貨狀態'] != '已取消')
        )
        df_missing_fee = df_orders[mask_missing_fee].copy()
        
        if df_missing_fee.empty:
            st.success("🎉 太棒了！目前系統內所有已產生『物流編號』的訂單，皆已完整填寫運費，利潤計算精準無誤。")
        else:
            # 🌟 權限控管：依照權限顯示不同提示語
            if can_edit:
                st.warning(f"🚨 系統偵測到以下 {len(df_missing_fee)} 筆訂單已有『物流編號』，但尚未填寫『運費 (RMB)』。請複製單號至上方搜尋並補齊運費，以免導致利潤虛增：")
            else:
                st.warning(f"🚨 系統偵測到以下 {len(df_missing_fee)} 筆訂單漏填運費。您目前僅有『查看』權限，請通知管理員或有編輯權限的同仁補齊資料：")
                
            show_missing_cols = ['訂單編號', '訂單日期', '姓名', '取貨狀態', '物流編號']
            df_show_missing = df_missing_fee[show_missing_cols].copy()
            
            # 將訂單日期轉回字串，切掉秒數，讓畫面更乾淨
            df_show_missing['訂單日期'] = pd.to_datetime(df_show_missing['訂單日期'], errors='coerce').dt.strftime('%Y-%m-%d')
            
            # 使用 st.dataframe 顯示，並加上專屬的點擊複製體驗
            st.dataframe(
                df_show_missing,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "訂單編號": st.column_config.TextColumn("🧾 訂單編號 (點擊可複製)"),
                    "訂單日期": st.column_config.TextColumn("📅 訂單日期"),
                    "姓名": st.column_config.TextColumn("👤 姓名"),
                    "取貨狀態": st.column_config.TextColumn("📌 狀態"),
                    "物流編號": st.column_config.TextColumn("🚚 物流編號")
                }
            )
        # =========== 【運費漏填檢查區】結束 ===========
        
    with t2:
        st.subheader("📊 產品銷售總數統計")
        st.info("💡 統計範圍：上方選擇的「日期區間」內所有訂單。")
        
        # 直接使用已經被上方「營運數據看板」篩選好時間區間的 df_dash
        if df_dash.empty:
            st.warning("此區間內尚無任何訂單資料可供統計。")
        else:
            # 智能解析品項與數量引擎
            import re
            from collections import defaultdict
            sales_counter = defaultdict(int)
            
            for items_str in df_dash['品項翻譯'].dropna():
                # 切割每一個品項 (支援換行、頓號、逗號)
                parts = re.split(r'[\n、,，]', str(items_str).replace('•', ''))
                for part in parts:
                    part = part.strip()
                    if not part: continue
                    
                    # 尋找結尾處的數量標記 (例如：香水 *2, 手機 x3)
                    match = re.search(r'(.*?)[\*xX×]\s*(\d+)$', part)
                    if match:
                        item_name = match.group(1).strip()
                        qty = int(match.group(2))
                    else:
                        item_name = part
                        qty = 1
                    
                    if item_name:
                        sales_counter[item_name] += qty
                        
            # 產出排行榜與視覺化呈現
            if sales_counter:
                df_sales_result = pd.DataFrame([
                    {"商品名稱 (已翻譯)": k, "銷售總數量": v} for k, v in sales_counter.items()
                ]).sort_values(by="銷售總數量", ascending=False)
                
                st.markdown(f"#### 🏆 區間結算結果：共售出 **{df_sales_result['銷售總數量'].sum()}** 件商品")
                
                st.dataframe(
                    df_sales_result,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "商品名稱 (已翻譯)": st.column_config.TextColumn("📦 系統判定商品名稱", width="large"),
                        "銷售總數量": st.column_config.ProgressColumn(
                            "📈 銷售總數量",
                            format="%d 件",
                            min_value=0,
                            max_value=int(df_sales_result["銷售總數量"].max())
                        )
                    }
                )
            else:
                st.info("無法從這些訂單中解析出有效的商品名稱與數量。")
    
    with t3:
        st.subheader("✍️ 手動新增單筆訂單")
        if not can_edit:
            st.warning("🔒 您沒有新增訂單的權限。")
        else:
            with st.form("manual_add_order_form"):
                c_ma1, c_ma2, c_ma3 = st.columns(3)
                ma_oid = c_ma1.text_input("訂單編號 (必填)*")
                ma_date = c_ma2.text_input("訂單日期 (如: 2026-07-08)", value=pd.Timestamp.today().strftime('%Y-%m-%d'))
                ma_name = c_ma3.text_input("顧客姓名")
                
                c_ma4, c_ma5, c_ma6 = st.columns(3)
                ma_phone = c_ma4.text_input("聯絡電話")
                ma_email = c_ma5.text_input("聯絡信箱")
                ma_link = c_ma6.text_input("訂單連結")
                
                c_ma7, c_ma8, c_ma9 = st.columns(3)
                ma_store = c_ma7.text_input("取件門市 (承運商)")
                ma_store_id = c_ma8.text_input("門市店號")
                ma_status = c_ma9.selectbox("初始狀態", options=STATUS_LIST, index=0)
                
                c_ma10, c_ma11, c_ma12 = st.columns(3)
                ma_revenue = c_ma10.number_input("包裹應收 (TWD)", value=0.0, step=10.0)
                
                # 👇 升級：設為 0 時自動抓取庫存成本
                ma_cost_rmb = c_ma11.number_input("商品成本 (RMB) [填0將自動連動庫存]", value=0.0, step=5.0)
                
                # 🌟 新增時運費改為輸入 RMB 並自動換算台幣存檔
                ma_shipping_rmb = c_ma12.number_input("物流運費 (RMB)", value=0.0, step=1.0)
                ma_shipping = ma_shipping_rmb * rate  # 儲存時自動轉回台幣
                c_ma12.caption(f"🔄 預估台幣運費：**{ma_shipping:,.0f}** TWD (依匯率 {rate})")
                
                ma_items = st.text_area("📦 品項內容 (支援多行備註)")
                
                c_ma13, c_ma14 = st.columns(2)
                ma_c_note = c_ma13.text_area("👤 顧客備註")
                ma_m_note = c_ma14.text_area("🏪 商家備註")
                
                if st.form_submit_button("🚀 儲存並新增這筆訂單", type="primary", use_container_width=True):
                    if not ma_oid.strip():
                        st.error("❌ 『訂單編號』不可為空！")
                    else:
                        try:
                            if ma_cost_rmb == 0:
                                ma_cost_rmb = calculate_dynamic_rmb_cost(ma_items)
                            ma_cost = ma_cost_rmb * rate
                            ma_ship_cost = ma_cost + ma_shipping
                            ma_profit = ma_revenue - ma_ship_cost
                            with get_db() as conn:
                                # 🌟 將 ma_shipping_rmb 一併寫入資料庫
                                conn.execute("""
                                    INSERT INTO customer_orders 
                                    (訂單編號, 訂單日期, 姓名, 電話, 信箱, 訂單連結, 門市, 店號, 品項內容, 包裹應收, 商品成本, 物流運費, 物流運費_RMB, 出貨成本, 訂單損益, 物流編號, 取貨狀態, 顧客備註, 商家備註, 下單總數)
                                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?, 0)
                                """, (
                                    ma_oid.strip(), ma_date, ma_name, ma_phone, ma_email, ma_link, ma_store, ma_store_id,
                                    ma_items, ma_revenue, ma_cost, ma_shipping, ma_shipping_rmb, ma_ship_cost, ma_profit, ma_status, ma_c_note, ma_m_note
                                ))
                                conn.commit()
                            # 👇 標記資料庫異動
                            mark_table_changed("customer_orders")
                            
                            log_system_action("訂單明細", current_operator, "手動新增訂單", f"新增了單筆訂單 {ma_oid}")
                            st.success(f"✅ 訂單 {ma_oid} 新增成功！")
                            time.sleep(1); st.rerun()
                        except Exception as e:
                            if "UNIQUE constraint failed" in str(e):
                                st.error("❌ 此訂單編號已存在資料庫中！請確認是否重複。")
                            else:
                                st.error(f"❌ 新增失敗：{str(e)}")

    with t4:
        st.subheader("📥 批量導入與更新工具")
        
        # 🌟 核心修正：將權限檢查移到最外層，保護整個 t4 分頁的所有功能！
        if not check_perm(role, "訂單明細", "can_upload"):
            st.warning("🔒 您沒有權限從外部 (1shop 或 Excel) 導入或同步訂單資料。")
        else:
            # 👇 🌟 新增的 1shop 自動串接測試區塊 👇
            st.markdown("---")
            st.subheader("🛒 1shop API 自動同步")
            if st.button("🔄 點我從 1shop 抓取最新訂單", type="primary"):
                if not ONESHOP_APP_ID or not ONESHOP_SECRET:
                    st.error("❌ 找不到 1shop 金鑰！請確認 Zeabur 的 Variables 是否設定正確。")
                else:
                    with st.spinner("正在向 1shop 請求資料中，請稍候..."):
                        try:
                            # === 第一階段：抓取訂單列表 ===
                            base_url = "https://api.1shop.tw/v1/order" 
                            params = {
                                "appid": ONESHOP_APP_ID,
                                "secret": ONESHOP_SECRET,
                                "progress_status": "all",
                                "payment_status": "all",
                                "logistic_status": "all"
                            }
                            
                            response = requests.get(base_url, params=params, timeout=10)
                            
                            if response.status_code == 200:
                                data = response.json()
                                if data.get("success") == 0: 
                                    orders_list = data.get("data", {}).get("order", [])
                                    
                                    if not orders_list:
                                        st.warning("⚠️ 1shop 目前沒有新的訂單可以同步。")
                                    else:
                                        success_count = 0
                                        with get_db() as conn:
                                            for basic_order in orders_list:
                                                # 1. 取得基本資料
                                                oid = str(basic_order.get("order_number", "")).strip()
                                                if not oid: continue
                                                
                                                odate = str(basic_order.get("create_date", ""))
                                                name = str(basic_order.get("name", ""))
                                                phone = str(basic_order.get("phone", ""))
                                                email = str(basic_order.get("email", ""))
                                                store = str(basic_order.get("cvs_store_name", ""))
                                                store_id = str(basic_order.get("cvs_store_id", ""))
                                                rev = float(basic_order.get("total_price", 0.0))
                                                c_note = str(basic_order.get("note", ""))
                                                m_note = str(basic_order.get("shop_note", ""))
                                                
                                                # 👇 狀態邏輯：預設「待出貨」，若進度為已取消(cancelled)或其他(other)則設為「已取消」
                                                raw_progress_status = str(basic_order.get("progress_status", "")).strip()
                                                if raw_progress_status in ["cancelled", "other"]:
                                                    init_status = "已取消"
                                                else:
                                                    init_status = "待出貨"
                                                
                                                # === 第二階段：拿著訂單號碼，去抓「詳細訂單」API ===
                                                detail_url = f"https://api.1shop.tw/v1/order/{oid}"
                                                
                                                # 🌟 對抗 1shop 「10秒10次」限制的減速防呆
                                                time.sleep(1.2)
                                                
                                                detail_response = requests.get(detail_url, params={"appid": ONESHOP_APP_ID, "secret": ONESHOP_SECRET}, timeout=10)
                                                
                                                items_str = "未抓取到品項"
                                                item_count = 0
                                                o_url = ""  # 預設訂單連結為空
                                                
                                                if detail_response.status_code == 200:
                                                    detail_data = detail_response.json()
                                                    if detail_data.get("success") == 0:
                                                        
                                                        # 👇 抓取訂單連結 (order_url 存在於詳細訂單的 order 中)
                                                        detail_order_info = detail_data.get("data", {}).get("order", {})
                                                        o_url = str(detail_order_info.get("order_url", ""))
                                                        
                                                        products = detail_data.get("data", {}).get("cart", {}).get("products") or []
                                                        item_lines = []
                                                        
                                                        for p in products:
                                                            p_type = p.get("product_type", "single")
                                                            
                                                            if p_type == "charge": 
                                                                continue
                                                                
                                                            # 🌟 嚴格依照要求：只抓取 SKU (系統會自動翻譯名稱) + 數量
                                                            if p_type == "bundle":
                                                                bundle_contents = p.get("bundle", [])
                                                                bundle_qty = int(p.get("quantity", 1)) 
                                                                
                                                                if isinstance(bundle_contents, list) and len(bundle_contents) > 0:
                                                                    for b_item in bundle_contents:
                                                                        b_sku = str(b_item.get("sku", "")).strip()
                                                                        b_item_qty = int(b_item.get("quantity", 1)) * bundle_qty 
                                                                        item_lines.append(f"• {b_sku} *{b_item_qty}")
                                                                        item_count += b_item_qty
                                                                else:
                                                                    # 防呆：如果組合包沒寫內容物，抓這個組合包的 SKU
                                                                    p_sku = str(p.get("sku", "")).strip()
                                                                    item_lines.append(f"• {p_sku} *{bundle_qty}")
                                                                    item_count += bundle_qty
                                                                    
                                                            else:
                                                                p_sku = str(p.get("sku", "")).strip()
                                                                qty = int(p.get("quantity", 1))
                                                                item_lines.append(f"• {p_sku} *{qty}")
                                                                item_count += qty

                                                        if item_lines:
                                                            items_str = "\n".join(item_lines)
                                                        else:
                                                            items_str = f"系統解析異常，原始資料: {str(products)}"
                                                            
                                                elif detail_response.status_code == 429:
                                                    items_str = "⚠️ 抓取失敗：請求過快被 1shop 阻擋 (429)"
                                                else:
                                                    items_str = f"⚠️ 抓取異常 (狀態碼: {detail_response.status_code})"
                                                
                                                if item_count == 0: item_count = 1
                                                
                                                # 3. 計算成本與寫入資料庫
                                                dynamic_cost_rmb = calculate_dynamic_rmb_cost(items_str)
                                                default_cost_twd = dynamic_cost_rmb * rate
                                                init_profit = rev - default_cost_twd

                                                conn.execute("""
                                                    INSERT INTO customer_orders 
                                                    (訂單編號, 訂單日期, 姓名, 電話, 信箱, 訂單連結, 門市, 店號, 品項內容, 下單總數, 包裹應收, 商品成本, 物流運費, 出貨成本, 訂單損益, 物流編號, 取貨狀態, 顧客備註, 商家備註)
                                                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0.0, ?, ?, '', ?, ?, ?)
                                                    ON CONFLICT(訂單編號) DO UPDATE SET
                                                        姓名 = excluded.姓名,
                                                        電話 = excluded.電話,
                                                        信箱 = excluded.信箱,
                                                        訂單連結 = excluded.訂單連結,
                                                        門市 = excluded.門市,
                                                        店號 = excluded.店號,
                                                        品項內容 = excluded.品項內容,
                                                        下單總數 = excluded.下單總數,
                                                        包裹應收 = excluded.包裹應收,
                                                        商品成本 = excluded.商品成本,
                                                        出貨成本 = excluded.出貨成本,
                                                        訂單損益 = excluded.訂單損益,
                                                        取貨狀態 = CASE WHEN excluded.取貨狀態 = '已取消' THEN '已取消' ELSE customer_orders.取貨狀態 END,
                                                        顧客備註 = excluded.顧客備註,
                                                        商家備註 = excluded.商家備註;
                                                """, (
                                                    oid, odate, name, phone, email, o_url, store, store_id, items_str, item_count, rev,
                                                    default_cost_twd, default_cost_twd, init_profit, init_status, c_note, m_note
                                                ))
                                                success_count += 1
                                            conn.commit()
                                        # 👇 標記資料庫異動
                                        mark_table_changed("customer_orders")
                                            
                                        log_system_action("訂單明細", current_operator, "1shop API 同步", f"透過 API 自動同步了 {success_count} 筆訂單")
                                        st.success(f"✅ 大功告成！成功寫入 {success_count} 筆訂單，並且完美解析了商品明細！")
                                        time.sleep(1.5)
                                        st.rerun() 
                                else:
                                    st.error(f"❌ 1shop 回傳錯誤：{data.get('msg')}")
                            else:
                                st.error(f"❌ 連線失敗，狀態碼：{response.status_code}")
                                
                        except Exception as e:
                            st.error(f"❌ 發生例外錯誤：{str(e)}")
        st.markdown("---")
        # 👆 1shop 區塊結束 👆

        if not check_perm(role, "訂單明細", "can_upload"):
            st.warning("🔒 您沒有上傳外部訂單的權限。")
        else:
            exp1 = st.expander("📝 1. 批量導入【新訂單建立】 (將新訂單資料寫入系統)", expanded=True)
            with exp1:
                st.caption("💡 系統會自動過濾外部欄位並合併複數品項。若包含『信箱』、『顧客備註』、『商家備註』系統也會一併抓取匯入。")
                uploaded_order = st.file_uploader("選擇訂單檔案", type=["csv", "xlsx"], key="order_uploader")
                
                if uploaded_order and st.button("🚀 執行【建立新訂單】匯入", type="primary", key="btn_imp_orders"):
                    try:
                        df_imp = pd.read_csv(uploaded_order) if uploaded_order.name.endswith('.csv') else pd.read_excel(uploaded_order, engine='openpyxl')
                        
                        # 👇 🌟 新增：針對 1shop 匯出格式，自動合併「商品名稱」與「數量」
                        if '商品名稱' in df_imp.columns and '數量' in df_imp.columns:
                            df_imp['品項內容'] = df_imp['商品名稱'].astype(str) + " *" + df_imp['數量'].astype(str)
                        elif '商品名稱' in df_imp.columns:
                            df_imp['品項內容'] = df_imp['商品名稱'].astype(str)
                            
                        # 👇 擴充表頭對應字典，加入 1shop 常見的欄位名稱
                        col_mapping = {
                            # 舊版兼容格式
                            '訂單編號': '訂單編號', '建立日期': '訂單日期', '收件人': '姓名', '貨號': '品項內容',
                            '總計金額': '包裹應收', '聯絡電話': '電話', '連絡電話': '電話', 'Email': '信箱', '信箱': '信箱', 
                            '運送超商': '門市', '超商代號': '店號',
                            '顧客備註': '顧客備註', '商家備註': '商家備註',
                            '超商寄貨編號(拋單後取得)': '物流編號', '物流編號': '物流編號',
                            
                            # 🌟 新增：1shop 預設匯出報表的對應欄位
                            '訂單號碼': '訂單編號', 
                            '下單時間': '訂單日期', 
                            '收件人姓名': '姓名', 
                            '訂單總額': '包裹應收',
                            '總金額': '包裹應收',
                            '手機': '電話', 
                            '超商名稱': '門市', 
                            '超商代碼': '店號',
                            '買家備註': '顧客備註',
                            '物流單號': '物流編號'
                        }
                        df_imp = df_imp.rename(columns=col_mapping)

                        # 👇 新增這段：在資料被 fillna 和 groupby 破壞前，強制鎖定格式 (年-月-日 時:分) 👇
                        if '訂單日期' in df_imp.columns:
                            df_imp['訂單日期'] = pd.to_datetime(df_imp['訂單日期'], errors='coerce').dt.strftime('%Y-%m-%d %H:%M')
                        # 👆 新增結束 👆
                        
                        if '訂單編號' not in df_imp.columns:
                            st.error("❌ 匯入失敗：檔案中找不到『訂單編號』欄位。")
                        else:
                            df_imp = df_imp[df_imp['訂單編號'].astype(str).str.strip() != ""]
                            
                            if '包裹應收' in df_imp.columns:
                                if df_imp['包裹應收'].dtype == object: df_imp['包裹應收'] = df_imp['包裹應收'].astype(str).str.replace(',', '')
                                df_imp['包裹應收'] = pd.to_numeric(df_imp['包裹應收'], errors='coerce').fillna(0.0)
                                
                            df_imp = df_imp.fillna("")
                            agg_funcs = {}
                            for col in df_imp.columns:
                                if col == '訂單編號': continue
                                elif col == '品項內容': agg_funcs[col] = lambda x: '\n'.join([f"• {str(i).strip()}" for i in x if str(i).strip() != ""])
                                else: agg_funcs[col] = 'first' 
                                    
                            df_grouped = df_imp.groupby('訂單編號', as_index=False).agg(agg_funcs)

                            # 🌟 1. 取得總筆數，並初始化新訂單匯入的進度條
                            total_rows = len(df_grouped)
                            progress_bar = st.progress(0, text=f"準備匯入 {total_rows} 筆訂單...")

                            with get_db() as conn:
                                cursor = conn.cursor()
                                count = 0
                                # 🌟 2. 加入 enumerate 來追蹤目前的迴圈次數 (i)
                                for i, (_, row) in enumerate(df_grouped.iterrows()):
                                    rev = float(row.get('包裹應收', 0.0))
                                    
                                    raw_order_status = str(row.get('訂單狀態', row.get('订单状态', ''))).strip()
                                    if raw_order_status in ['已取消', '其他']:
                                        init_status = '已取消'
                                    else:
                                        init_status = '待出貨'

                                    # 修正日期時間抓取：使用 Pandas 內建功能確保時間格式被完整保留
                                    raw_date = row.get('訂單日期')
                                    if pd.isna(raw_date) or str(raw_date).strip() == '':
                                        order_date = None
                                    else:
                                        # 嘗試將任何格式轉回標準的 YYYY-MM-DD HH:MM:SS 字串
                                        try:
                                            order_date = pd.to_datetime(raw_date).strftime('%Y-%m-%d %H:%M:%S')
                                        except:
                                            # 如果轉換失敗，就保留原始文字
                                            order_date = str(raw_date).strip()
                                    
                                    store_name = str(row.get('門市', '')).strip()
                                    raw_logi = str(row.get('物流編號', '')).strip()
                                    
                                    if raw_logi and raw_logi.lower() not in ['nan', 'none']:
                                        if raw_logi.endswith('.0'): raw_logi = raw_logi[:-2] 
                                        if '全家' in store_name and not raw_logi.startswith('0'):
                                            raw_logi = '0' + raw_logi
                                    else:
                                        raw_logi = ''

                                    # 👇 🌟 核心修正：拋棄寫死的 50 元，全面改用智能成本連動引擎
                                    items_str = str(row.get('品項內容', ''))
                                    dynamic_cost_rmb = calculate_dynamic_rmb_cost(items_str)
                                    default_cost_twd = dynamic_cost_rmb * rate
                                    
                                    init_profit = rev - default_cost_twd
                                    
                                    cursor.execute("""
                                        INSERT INTO customer_orders 
                                        (訂單編號, 訂單日期, 姓名, 電話, 信箱, 門市, 店號, 品項內容, 下單總數, 包裹應收, 商品成本, 物流運費, 出貨成本, 訂單損益, 物流編號, 取貨狀態, 取貨日期, 顧客備註, 商家備註)
                                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, 0.0, ?, ?, ?, ?, NULL, ?, ?)
                                        ON CONFLICT(訂單編號) DO UPDATE SET
                                            訂單日期 = excluded.訂單日期,
                                            姓名 = excluded.姓名,
                                            電話 = excluded.電話,
                                            信箱 = excluded.信箱,
                                            門市 = excluded.門市,
                                            店號 = excluded.店號,
                                            品項內容 = excluded.品項內容,
                                            包裹應收 = excluded.包裹應收,
                                            商品成本 = CASE WHEN COALESCE(customer_orders.商品成本, 0) = 0 THEN excluded.商品成本 ELSE customer_orders.商品成本 END,
                                            出貨成本 = CASE WHEN COALESCE(customer_orders.商品成本, 0) = 0 THEN excluded.出貨成本 ELSE customer_orders.出貨成本 END,
                                            訂單損益 = excluded.包裹應收 - (CASE WHEN COALESCE(customer_orders.商品成本, 0) = 0 THEN excluded.出貨成本 ELSE customer_orders.出貨成本 END),
                                            物流編號 = CASE WHEN excluded.物流編號 != '' THEN excluded.物流編號 ELSE customer_orders.物流編號 END,
                                            取貨狀態 = CASE WHEN excluded.取貨狀態 = '已取消' THEN '已取消' ELSE customer_orders.取貨狀態 END,
                                            顧客備註 = excluded.顧客備註,
                                            商家備註 = excluded.商家備註;
                                    """, (
                                        str(row['訂單編號']).strip(), 
                                        order_date,
                                        str(row.get('姓名', '')),
                                        str(row.get('電話', '')), 
                                        str(row.get('信箱', '')), 
                                        store_name, 
                                        str(row.get('店號', '')),
                                        str(row.get('品項內容', '')), 
                                        rev, 
                                        default_cost_twd,  # 👈 寫入台幣商品成本 (50RMB*匯率)
                                        default_cost_twd,  # 👈 初始出貨成本 (因為還沒算運費，所以先等於商品成本)
                                        init_profit,       # 👈 初始利潤 (應收 - 成本)
                                        raw_logi, 
                                        init_status,
                                        str(row.get('顧客備註', '')), 
                                        str(row.get('商家備註', ''))
                                    ))
                                    count += 1
                                    
                                    # 🌟 3. 每次迴圈結束更新進度條與文字
                                    progress_bar.progress((i + 1) / total_rows, text=f"匯入進度：{i + 1} / {total_rows} 筆 (成功寫入: {count} 筆)")
                                    
                                conn.commit()
                            # 👇 標記資料庫異動
                            mark_table_changed("customer_orders")
                                
                            log_system_action("訂單明細", current_operator, "匯入訂單資料", f"成功批次合併與匯入了 {count} 筆訂單，並更新了物流單號")
                            st.success(f"✅ 成功匯入並智能合併為 {count} 筆獨立訂單！")
                            time.sleep(1.5); st.rerun()
                    except Exception as e:
                        st.error(f"❌ 匯入失敗，詳情：{str(e)}")
            
            exp2 = st.expander("🚚 2. 批量導入【更新物流單號、狀態與運費】", expanded=False)
            with exp2:
                st.caption("💡 系統會以表格內的『訂單編號/订单号』尋找系統中對應的單號，並替換該單的【狀態】、【物流單號/运单号】、【運費/运费】。並重新幫您核算單筆利潤。")
                
                st.info(f"💱 系統將自動套用側邊欄目前的匯率：**{rate}**。若物流單內填寫的是人民幣，系統會自動轉換為台幣存檔。")
                uploaded_logi = st.file_uploader("選擇物流更新檔案", type=["csv", "xlsx"], key="logi_uploader")
                
                exchange_rate = rate
                
                if uploaded_logi and st.button("🚀 執行【物流資訊】比對更新", type="primary", key="btn_update_logi"):
                        try:
                            df_logi = pd.read_csv(uploaded_logi) if uploaded_logi.name.endswith('.csv') else pd.read_excel(uploaded_logi, engine='openpyxl')
                            
                            l_map = {
                                '订单号': '訂單編號', '订单编号': '訂單編號', '訂單號': '訂單編號', '订单号码': '訂單編號',
                                '状态': '狀態', '订单状态': '狀態', '取貨狀態': '狀態',
                                '承运单号': '物流編號', '交货单号': '物流編號',  '物流單號': '物流編號',
                                '运费': '物流運費', '实际运费': '物流運費',
                                '末条时间': '取貨日期', '取货时间': '取貨日期'
                            }
                            df_logi = df_logi.rename(columns=l_map)
                            
                            if '訂單編號' not in df_logi.columns:
                                st.error("❌ 檔案中找不到基準欄位『訂單編號』(或订单号码)，無法比對。")
                            else:
                                df_logi = df_logi[df_logi['訂單編號'].astype(str).str.strip() != ""]
                                
                                has_status = '狀態' in df_logi.columns
                                has_logi_num = '物流編號' in df_logi.columns
                                has_fee = '物流運費' in df_logi.columns
                                has_date = '取貨日期' in df_logi.columns
                                
                                if not (has_status or has_logi_num or has_fee or has_date):
                                    st.error("❌ 檔案中必須包含『狀態』、『发货单号』、『運費』或『末条时间』至少其中一欄。")
                                else:
                                    if has_fee:
                                        if df_logi['物流運費'].dtype == object: df_logi['物流運費'] = df_logi['物流運費'].astype(str).str.replace(',', '')
                                        df_logi['物流運費'] = pd.to_numeric(df_logi['物流運費'], errors='coerce').fillna(0.0)
                                        
                                    df_logi = df_logi.fillna("")
                                    update_count = 0
                                    
                                    # 🌟 4. 取得總筆數，並初始化物流更新的進度條
                                    total_logi_rows = len(df_logi)
                                    progress_bar_logi = st.progress(0, text=f"準備比對更新 {total_logi_rows} 筆物流資料...")
                                    
                                    with get_db() as conn:
                                        cursor = conn.cursor()
                                        # 🌟 5. 加入 enumerate 來追蹤目前的迴圈次數 (i)
                                        for i, (_, row) in enumerate(df_logi.iterrows()):
                                            oid = str(row['訂單編號']).strip()
                                            
                                            cursor.execute("SELECT 包裹應收, 商品成本, 物流運費, 物流運費_RMB FROM customer_orders WHERE 訂單編號=?", (oid,))
                                            db_row = cursor.fetchone()
                                            
                                            if db_row:
                                                db_revenue, db_cost, db_shipping, db_shipping_rmb = db_row
                                                
                                                raw_status = str(row['狀態']).strip() if has_status and str(row['狀態']).strip() != "" else None
                                                
                                                status_map = {
                                                    '在途': '配送中', '待取件': '已送達待取', '签收': '簽收',
                                                    '退回': '退回', '退货上架': '已上架', '客诉': '客訴', '已重出': '已重出'
                                                }
                                                
                                                new_status = None
                                                if raw_status in status_map:
                                                    new_status = status_map[raw_status]
                                                elif raw_status in STATUS_LIST:
                                                    new_status = raw_status
                                                    
                                                new_logi_num = str(row['物流編號']).strip() if has_logi_num and str(row['物流編號']).strip() != "" else None
                                                
                                                if has_fee and str(row['物流運費']).strip() != "":
                                                    new_fee_rmb = float(row['物流運費'])
                                                    new_fee_twd = new_fee_rmb * exchange_rate
                                                else:
                                                    new_fee_rmb = float(db_shipping_rmb if db_shipping_rmb is not None else 0.0)
                                                    new_fee_twd = float(db_shipping)
                                                    
                                                if new_logi_num and not new_status:
                                                    new_status = '配送中'

                                                new_date = None
                                                if new_status == '簽收' and has_date and str(row['取貨日期']).strip() != "":
                                                    new_date = str(row['取貨日期']).strip()
                                                    
                                                calc_ship = float(db_cost) + new_fee_twd
                                                calc_profit = float(db_revenue) - calc_ship
                                                
                                                updates, params = [], []
                                                if new_status: updates.append("取貨狀態=?"); params.append(new_status)
                                                if new_logi_num: updates.append("物流編號=?"); params.append(new_logi_num)
                                                if new_date: updates.append("取貨日期=?"); params.append(new_date)
                                                
                                                updates.append("物流運費=?"); params.append(new_fee_twd)
                                                updates.append("物流運費_RMB=?"); params.append(new_fee_rmb)
                                                updates.append("出貨成本=?"); params.append(calc_ship)
                                                updates.append("訂單損益=?"); params.append(calc_profit)
                                                
                                                params.append(oid)
                                                
                                                if updates:
                                                    cursor.execute(f"UPDATE customer_orders SET {', '.join(updates)} WHERE 訂單編號=?", tuple(params))
                                                    update_count += 1
                                            
                                            # 🌟 6. 每次迴圈結束更新進度條與文字
                                            progress_bar_logi.progress((i + 1) / total_logi_rows, text=f"更新進度：{i + 1} / {total_logi_rows} 筆 (成功比對: {update_count} 筆)")
                                            
                                        conn.commit()
                                    # 👇 標記資料庫異動
                                    mark_table_changed("customer_orders")
                                        
                                    log_system_action("訂單明細", current_operator, "批量更新物流", f"比對更新了 {update_count} 筆訂單資訊，匯率設定：{exchange_rate}")
                                    st.success(f"✅ 成功為 {update_count} 筆訂單掛載了最新物流與狀態資訊！(已依匯率 {exchange_rate} 轉換為台幣)")
                                    time.sleep(1.5); st.rerun()
                        except Exception as e:
                            st.error(f"❌ 更新失敗，詳情：{str(e)}")
                            
            # =========== 以下為新增的 exp3：依物流單號(承运单号)對應更新 ===========
            exp3 = st.expander("💰 3. 批量導入【依物流單號更新運費與狀態】", expanded=False)
            with exp3:
                st.caption("💡 系統會以表格內的『承运单号』尋找系統中對應的『物流編號』，並替換該單的【狀態】(状态) 與【運費】(运费)，若狀態為簽收則同步更新【取貨時間】(末条时间)，同時重新核算單筆利潤。")
                st.info(f"💱 系統將自動套用側邊欄目前的匯率：**{rate}**。若運費欄填寫的是人民幣，系統會自動轉換為台幣存檔。")
                
                uploaded_track = st.file_uploader("選擇依物流單號更新之檔案", type=["csv", "xlsx"], key="track_uploader")
                
                if uploaded_track and st.button("🚀 執行【依物流單號】比對更新", type="primary", key="btn_update_by_track"):
                    try:
                        df_track = pd.read_csv(uploaded_track) if uploaded_track.name.endswith('.csv') else pd.read_excel(uploaded_track, engine='openpyxl')
                        
                        # 🌟 新增：將「末条时间」、「取货时间」加入映射字典
                        t_map = {
                            '承运单号': '物流編號', '承運單號': '物流編號', '物流單號': '物流編號', '物流单号': '物流編號',
                            '状态': '狀態', '狀態': '狀態', '订单状态': '狀態', '取貨狀態': '狀態',
                            '运费': '物流運費', '運費': '物流運費', '实际运费': '物流運費',
                            '末条时间': '取貨日期', '末條時間': '取貨日期', '取货时间': '取貨日期', '取貨時間': '取貨日期'
                        }
                        df_track = df_track.rename(columns=t_map)
                        
                        if '物流編號' not in df_track.columns:
                            st.error("❌ 檔案中找不到基準欄位『承运单号』(或物流編號)，無法比對。")
                        else:
                            # 過濾掉空值的物流編號
                            df_track = df_track[df_track['物流編號'].astype(str).str.strip() != ""]
                            
                            has_status = '狀態' in df_track.columns
                            has_fee = '物流運費' in df_track.columns
                            has_date = '取貨日期' in df_track.columns  # 🌟 新增：偵測是否有時間欄位
                            
                            if not (has_status or has_fee or has_date):
                                st.error("❌ 檔案中必須包含『状态』、『运费』或『末条时间』至少其中一欄。")
                            else:
                                if has_fee:
                                    if df_track['物流運費'].dtype == object: df_track['物流運費'] = df_track['物流運費'].astype(str).str.replace(',', '')
                                    df_track['物流運費'] = pd.to_numeric(df_track['物流運費'], errors='coerce').fillna(0.0)
                                    
                                df_track = df_track.fillna("")
                                update_count = 0
                                
                                total_track_rows = len(df_track)
                                progress_bar_track = st.progress(0, text=f"準備依物流單號比對更新 {total_track_rows} 筆資料...")
                                
                                with get_db() as conn:
                                    cursor = conn.cursor()
                                    
                                    # 🌟 新增：紀錄這次上傳處理過的訂單，用來累加同訂單的多筆運費
                                    processed_orders = set()
                                    
                                    for i, (_, row) in enumerate(df_track.iterrows()):
                                        t_num = str(row['物流編號']).strip()
                                        
                                        # ⚠️ 極度重要防呆：如果單號是空的，直接跳過，避免搜尋到全部訂單
                                        if not t_num: 
                                            continue
                                        
                                        # 🌟 修改 1：多抓出「取貨狀態」與「商家備註」來做比對
                                        cursor.execute("SELECT 訂單編號, 包裹應收, 商品成本, 物流運費_RMB, 取貨狀態, 商家備註 FROM customer_orders WHERE 物流編號 LIKE ?", (f"%{t_num}%",))
                                        db_rows = cursor.fetchall() 
                                        
                                        if db_rows:
                                            for db_row in db_rows:
                                                oid, db_revenue, db_cost, db_shipping_rmb, db_status, db_note = db_row
                                                
                                                raw_status = str(row['狀態']).strip() if has_status and str(row['狀態']).strip() != "" else None
                                                
                                                status_map = {
                                                    '在途': '配送中', '待取件': '已送達待取', '签收': '簽收',
                                                    '退回': '退回', '退货上架': '已上架', '客诉': '客訴', '已重出': '已重出'
                                                }
                                                
                                                new_status = None
                                                if raw_status in status_map:
                                                    new_status = status_map[raw_status]
                                                elif raw_status in STATUS_LIST:
                                                    new_status = raw_status

                                                new_date = None
                                                if new_status == '簽收' and has_date and str(row['取貨日期']).strip() != "":
                                                    new_date = str(row['取貨日期']).strip()
                                                    
                                                # 👇 🌟 核心新增：智能偵測「部分取件」衝突，並自動寫入商家備註
                                                conflict_note = ""
                                                if db_status == '簽收' and new_status in ['退回', '已取消', '客訴', '已上架', '已重出']:
                                                    if '部分取件' not in str(db_note):
                                                        conflict_note = f"\n[系統] 偵測多包裹分歧 (前包裹簽收，此包裹{new_status})，標記為【部分取件】"
                                                elif db_status in ['退回', '已取消', '客訴', '已上架', '已重出'] and new_status == '簽收':
                                                    if '部分取件' not in str(db_note):
                                                        conflict_note = f"\n[系統] 偵測多包裹分歧 (前包裹{db_status}，此包裹簽收)，標記為【部分取件】"
                                                        
                                                # 🌟 修改 2：多包裹的智能運費累加邏輯 (防覆蓋)
                                                if has_fee and str(row['物流運費']).strip() != "":
                                                    current_row_fee = float(row['物流運費'])
                                                    
                                                    if oid not in processed_orders:
                                                        new_fee_rmb = current_row_fee
                                                        processed_orders.add(oid)
                                                    else:
                                                        cursor.execute("SELECT 物流運費_RMB FROM customer_orders WHERE 訂單編號=?", (oid,))
                                                        latest_fee_row = cursor.fetchone()
                                                        latest_fee = float(latest_fee_row[0]) if latest_fee_row and latest_fee_row[0] is not None else 0.0
                                                        new_fee_rmb = latest_fee + current_row_fee
                                                else:
                                                    new_fee_rmb = float(db_shipping_rmb if db_shipping_rmb is not None else 0.0)
                                                    
                                                new_fee_twd = new_fee_rmb * rate
                                                calc_ship = float(db_cost) + new_fee_twd
                                                calc_profit = float(db_revenue) - calc_ship
                                                
                                                updates, params = [], []
                                                if new_status: 
                                                    updates.append("取貨狀態=?")
                                                    params.append(new_status)
                                                    
                                                if new_date:
                                                    updates.append("取貨日期=?")
                                                    params.append(new_date)
                                                
                                                # 👇 🌟 新增：如果發現衝突，將備註也加進更新清單中
                                                if conflict_note:
                                                    updates.append("商家備註=?")
                                                    params.append(str(db_note if db_note else '') + conflict_note)
                                                
                                                updates.append("物流運費_RMB=?"); params.append(new_fee_rmb)
                                                updates.append("物流運費=?"); params.append(new_fee_twd)
                                                updates.append("出貨成本=?"); params.append(calc_ship)
                                                updates.append("訂單損益=?"); params.append(calc_profit)
                                                
                                                params.append(oid)
                                                
                                                if updates:
                                                    cursor.execute(f"UPDATE customer_orders SET {', '.join(updates)} WHERE 訂單編號=?", tuple(params))
                                                    update_count += 1
                                                    
                                        progress_bar_track.progress((i + 1) / total_track_rows, text=f"更新進度：{i + 1} / {total_track_rows} 筆 (成功比對並更新: {update_count} 筆訂單)")
                                        
                                    conn.commit()
                                # 👇 標記資料庫異動
                                mark_table_changed("customer_orders")
                                    
                                log_system_action("訂單明細", current_operator, "依物流單號更新", f"比對更新了 {update_count} 筆訂單，匯率設定：{rate}")
                                st.success(f"✅ 成功依物流單號為 {update_count} 筆訂單更新了運費、狀態與時間！")
                                time.sleep(1.5); st.rerun()
                    except Exception as e:
                        st.error(f"❌ 更新失敗，詳情：{str(e)}")
            # =========== exp3 結束 ===========

    # 🌟 僅 Admin 可見的訂單日誌分頁
    if is_admin:
        with tabs[4]:
            st.subheader("📜 訂單操作變動審查軌跡 (Admin 專屬)")
            st.write("此處顯示新增訂單、編輯、刪除、匯入及轉單重出等所有操作歷史。")
            with get_db() as conn:
                df_sys_logs = pd.read_sql("SELECT timestamp as 操作時間, operator as 操作人員, action_type as 動作類別, details as 變動詳情說明 FROM system_logs WHERE module='訂單明細' ORDER BY id DESC", conn)
                
            if df_sys_logs.empty:
                st.caption("✨ 目前尚無訂單紀錄日誌。")
            else:
                st.dataframe(df_sys_logs, use_container_width=True, hide_index=True)
                st.write("")
                if st.checkbox("⚠️ 啟用清除歷史日誌安全授權 (僅限 Admin)", key="chk_clear_order_log"):
                    if st.button("🗑️ 清空所有訂單變更日誌紀錄", type="primary", key="btn_clear_order_log"):
                        with get_db() as conn:
                            conn.execute("DELETE FROM system_logs WHERE module='訂單明細'")
                            conn.commit()
                        st.success("訂單日誌紀錄已清空。")
                        time.sleep(1)
                        st.rerun()

elif menu == "財務報表":
    st.title("📈 財務與利潤分析")
    current_operator = st.session_state.get('user', 'admin') # 👈 🌟 補上這一行，讓系統知道現在是誰在操作
    
    if check_perm(role, "財務報表", "can_view"):
        is_admin = (st.session_state.get('role') == 'Admin')
        
        # 🌟 動態生成 Tab 分頁，為管理員新增日誌頁籤
        tabs_list = ["🚚 物流結款核對 (詳細版)", "💰 收支總表", "🏆 品牌/單品毛利分析", "💱 匯率與成本設定"]
        if is_admin:
            tabs_list.append("📜 財務異動日誌 (僅管理員可見)")
            
        tabs = st.tabs(tabs_list)
        t1, t2, t3, t4 = tabs[0], tabs[1], tabs[2], tabs[3]
        
        with t2: st.info("統整銷售收入與採購支出。")
        with t3: st.info("利用 FIFO (先進先出) 邏輯，精準計算各品牌與單品的實際利潤率。")
        
        # ==========================================
        # --- 新增的第 3 頁籤：物流結款核對詳細版 ---
        # ==========================================
        with t1:
            st.info("💡 這裡為您展示系統內【每日】的結款預估明細。您可直接查看應收帳款，或在下方上傳物流收據進行自動抓錯！")
            
            # 確保系統有一個專門儲存「物流結款紀錄」的資料庫表
            with get_db() as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS logistics_settlements (
                        物流編號 TEXT PRIMARY KEY,
                        結款日期 TEXT,
                        物流簽收金額 REAL,
                        物流手續費 REAL,
                        物流結款人民幣 REAL
                    )
                """)
                conn.commit()

            c_rate, _ = st.columns([1, 3])
            logi_rate = c_rate.number_input("💵 本次核對匯率 (1 人民幣 = ? 台幣)", value=4.90, step=0.01, key="fin_logi_rate")
            
            # ---------------------------------------------------------
            # 🌟 第一步：系統自帶的「每日」詳細結款預估 (免上傳即可看)
            # ---------------------------------------------------------
            st.markdown("### 📅 系統每日簽收與預估帳單")
            st.caption("以下資料來自系統內部紀錄。如果該單已經核對儲存過，系統會自動帶入『實際結款』。")
            
            # 👇 🌟 套用秒開智能引擎與防呆骨架 (完全不用再每次開啟都去要資料了)
            query_c = "SELECT 訂單編號, 物流編號, 包裹應收, 訂單日期, 取貨狀態, 商家備註 FROM customer_orders WHERE 物流編號 IS NOT NULL AND 物流編號 != ''"
            df_c_all = get_smart_data("fin_customer_orders_v1", query_c).copy()
            if df_c_all.empty:
                df_c_all = pd.DataFrame(columns=['訂單編號', '物流編號', '包裹應收', '訂單日期', '取貨狀態', '商家備註'])
                
            query_s = "SELECT 物流編號, 結款日期 AS 已存結款日期, 物流結款人民幣 AS 已存實際結款 FROM logistics_settlements"
            df_s = get_smart_data("fin_logistics_settlements_v1", query_s).copy()
            if df_s.empty:
                df_s = pd.DataFrame(columns=['物流編號', '已存結款日期', '已存實際結款'])
                
            if df_c_all.empty:
                st.warning("系統目前沒有具備物流單號的訂單。")
            else:
                # 自動剃除應收為 0 的單 (無須結帳)
                df_c_all['系統應收台幣'] = pd.to_numeric(df_c_all['包裹應收'], errors='coerce').fillna(0.0)
                df_c_all = df_c_all[df_c_all['系統應收台幣'] > 0].copy()
                
                # 處理合併物流單號 (自動將含斜線、逗號的字串拆成多筆獨立紀錄)
                df_c_all['物流編號'] = df_c_all['物流編號'].astype(str).str.replace(' ', '')
                df_c_all['物流編號'] = df_c_all['物流編號'].str.split(r'[/,、]')
                df_c_all = df_c_all.explode('物流編號')
                df_c_all['物流編號'] = df_c_all['物流編號'].str.strip()
                df_c_all = df_c_all[df_c_all['物流編號'] != ""]
                
                # 結合資料庫結款紀錄 (總表)
                df_all_sys = pd.merge(df_c_all, df_s, on='物流編號', how='left')
                
                # 👇 🌟 救回遺失的計算邏輯：幫總表無死角算好手續費與人民幣！
                import numpy as np
                conditions = [df_all_sys['系統應收台幣'] <= 9999, df_all_sys['系統應收台幣'] >= 10000]
                choices = [30, 160]
                df_all_sys['系統手續費'] = np.select(conditions, choices, default=30)
                
                df_all_sys['系統結款_TWD'] = df_all_sys['系統應收台幣'] - df_all_sys['系統手續費']
                df_all_sys['系統結款_RMB'] = (df_all_sys['系統結款_TWD'] / logi_rate).round(2)
                # 👆 救回完畢 👆

                # 🌟 升級 2：智能過濾！UI上只顯示「簽收」、「已結清」、或備註含有「部分取件」的單！
                mask_signed = df_all_sys['取貨狀態'] == '簽收'
                mask_settled = df_all_sys['已存結款日期'].notna()
                mask_partial = df_all_sys['商家備註'].astype(str).str.contains('部分取件', na=False)
                
                df_sys = df_all_sys[mask_signed | mask_settled | mask_partial].copy()
                
                df_sys['訂單日期_dt'] = pd.to_datetime(df_sys['訂單日期'], errors='coerce')
                
                import numpy as np
                conditions = [df_sys['系統應收台幣'] <= 9999, df_sys['系統應收台幣'] >= 10000]
                choices = [30, 160]
                df_sys['系統手續費'] = np.select(conditions, choices, default=30)
                
                df_sys['系統結款_TWD'] = df_sys['系統應收台幣'] - df_sys['系統手續費']
                df_sys['系統結款_RMB'] = (df_sys['系統結款_TWD'] / logi_rate).round(2)
                
                # 產生每日匯總表
                # 🌟 新增：計算每日的「已結單數」與「未結單數」
                # 👇 智能修復：先依「結款日期」排序，把有結款的包裹頂到最上面，防止部分取件的未結退回單「蓋台」！
                df_sys_unique = df_sys.sort_values(by='已存結款日期', na_position='last').drop_duplicates('訂單編號').copy()
                df_sys_unique['is_settled'] = df_sys_unique['已存結款日期'].notna()
                
                daily_est = df_sys_unique.groupby(df_sys_unique['訂單日期_dt'].dt.strftime('%m/%d')).agg(
                    訂單數=('訂單編號', 'count'),
                    已結單數=('is_settled', 'sum'),                     # 👈 🌟 新增
                    未結單數=('is_settled', lambda x: (~x).sum()),      # 👈 🌟 新增
                    應收台幣=('系統應收台幣', 'sum'),
                    手續費=('系統手續費', 'sum'),
                    預估結款=('系統結款_RMB', 'sum')
                ).reset_index().rename(columns={'訂單日期_dt': '日期'})
                
                # 實際部分：將所有拆解出來的物流單據實際結款加總
                daily_act = df_sys.groupby(df_sys['訂單日期_dt'].dt.strftime('%m/%d')).agg(
                    實際結款=('已存實際結款', 'sum')
                ).reset_index().rename(columns={'訂單日期_dt': '日期'})
                
                daily_sys = pd.merge(daily_est, daily_act, on='日期', how='left').fillna(0)
                
                # 計算差額
                daily_sys['差額'] = (daily_sys['實際結款'] - daily_sys['預估結款']).round(2)
                
                # 👇 🌟 新增：智能備註生成邏輯
                def generate_remark(row):
                    remarks = []
                    if row['未結單數'] > 0:
                        remarks.append(f"尚有 {int(row['未結單數'])} 單未收到款項")
                    
                    if row['實際結款'] > 0 and abs(row['差額']) > 1:
                        # 只有在有實際結款，且有差額時才判定原因
                        if row['差額'] > 0:
                            remarks.append("物流實撥金額高於系統預估")
                        else:
                            remarks.append("物流實撥金額低於系統預估 (可能是匯率落差、手續費多扣、或包裹損壞賠償等)")
                    
                    return "；".join(remarks) if remarks else "✅ 帳務吻合"

                daily_sys['備註'] = daily_sys.apply(generate_remark, axis=1)
                
                daily_sys = daily_sys.sort_values('日期', ascending=False)
                
                # 🌟 重新排列 DataFrame 的欄位順序以符合要求
                cols_order = ['日期', '訂單數', '已結單數', '未結單數', '應收台幣', '手續費', '預估結款', '實際結款', '差額', '備註']
                daily_sys = daily_sys[cols_order]
                
                st.data_editor(
                    daily_sys,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "日期": st.column_config.TextColumn(disabled=True),
                        "訂單數": st.column_config.NumberColumn(format="%d 單", disabled=True),
                        "已結單數": st.column_config.NumberColumn(format="%d 單", disabled=True), # 👈 🌟 新增
                        "未結單數": st.column_config.NumberColumn(format="%d 單", disabled=True), # 👈 🌟 新增
                        "應收台幣": st.column_config.NumberColumn(format="$ %.0f", disabled=True),
                        "手續費": st.column_config.NumberColumn(format="-$ %.0f", disabled=True),
                        "預估結款": st.column_config.NumberColumn(format="¥ %.2f", disabled=True),
                        "實際結款": st.column_config.NumberColumn(format="¥ %.2f", disabled=True),
                        "差額": st.column_config.NumberColumn(format="¥ %.2f", disabled=True),
                        "備註": st.column_config.TextColumn(disabled=True)                       # 👈 🌟 新增
                    }
                )

                st.divider()
                
                # ---------------------------------------------------------
                # 🌟 第二步：物流對帳單上傳與自動抓錯
                # ---------------------------------------------------------
                st.markdown("### 📥 智能物流對帳與存檔")
                st.caption("請選擇結款日期並上傳報表。比對無誤後，可一鍵將資料永久存入系統，下次對帳自動略過已結清單！")
                
                col_d, col_u = st.columns([1, 2])
                settle_date = col_d.date_input("🗓️ 選擇本次結款日期", value=pd.Timestamp.today())
                
                # 🌟 補上上傳權限控管
                if check_perm(role, "財務報表", "can_upload"):
                    uploaded_receipt = col_u.file_uploader("上傳物流明細 (需包含: 轉單號, 到付款, 手续费, 應退款)", type=["csv", "xlsx"])
                else:
                    uploaded_receipt = None
                    col_u.warning("🔒 您沒有上傳物流對帳單的權限。")
                
                df_logi_for_exclusion = None # 👇 新增：用來記錄本次上傳的資料，方便稍後丟給未結清清單做排除
                
                if uploaded_receipt:
                    try:
                        if uploaded_receipt.name.endswith('.csv'):
                            df_logi = pd.read_csv(uploaded_receipt, dtype=str)
                        else:
                            df_logi = pd.read_excel(uploaded_receipt, dtype=str, engine='openpyxl')
                            
                        # 強制清除物流表頭的換行與空白防呆
                        df_logi.columns = df_logi.columns.astype(str).str.replace(r'\s+', '', regex=True)
                        
                        col_mappings = {
                            '物流編號': ['轉單號', '物流編號', '运单号', '承运单号'],
                            '物流簽收金額': ['到付款（TWD）', '到付款(TWD)', '簽收金額', '代收金额', '签收金额'],
                            '物流手續費': ['手续费（TWD）', '手续费(TWD)', '手續費', '手续费'],
                            '物流結款人民幣': ['應退款(人民币)', '应退款(人民币)', '應退款（人民币）', '結款的人民幣', '结款金额', '应结人民币']
                        }
                        
                        for target_col, aliases in col_mappings.items():
                            matched_cols = [c for c in df_logi.columns if c in aliases]
                            if matched_cols:
                                df_logi = df_logi.rename(columns={matched_cols[0]: target_col})
                                if len(matched_cols) > 1:
                                    df_logi = df_logi.drop(columns=matched_cols[1:])
                                    
                        if '物流編號' not in df_logi.columns:
                            st.error("❌ 檔案中找不到基準欄位『轉單號』，無法比對。請檢查表頭名稱。")
                        else:
                            df_logi['物流編號'] = df_logi['物流編號'].astype(str).str.strip()
                            df_logi = df_logi[df_logi['物流編號'] != ""]
                            df_logi = df_logi[df_logi['物流編號'] != "nan"]
                            
                            for col in ['物流簽收金額', '物流手續費', '物流結款人民幣']:
                                if col in df_logi.columns:
                                    df_logi[col] = pd.to_numeric(df_logi[col].astype(str).str.replace(',', ''), errors='coerce').fillna(0.0)
                                else:
                                    df_logi[col] = 0.0
                            
                            df_logi_for_exclusion = df_logi.copy() # 備份起來，提供給下方未結清清單使用
                                    
                            # 🌟 升級 3：上傳比對時，使用包含所有狀態的 df_all_sys，確保狀態是退回的單也能被核銷配對到！
                            merged = pd.merge(df_all_sys, df_logi, on='物流編號', how='left', indicator=True)
                            
                            matched_df = merged[merged['_merge'] == 'both'].copy()
                            matched_df['金額差'] = matched_df['物流簽收金額'] - matched_df['系統應收台幣']
                            matched_df['手續費差'] = matched_df['物流手續費'] - matched_df['系統手續費']
                            matched_df['人民幣差'] = matched_df['物流結款人民幣'] - matched_df['系統結款_RMB']
                            matched_df['結款日期'] = settle_date.strftime('%Y-%m-%d')
                            
                            st.success(f"✅ 自動比對完成！本次設定結款日：{settle_date.strftime('%Y-%m-%d')}。共成功配對 {len(matched_df)} 筆訂單。")
                            
                            if not matched_df.empty:
                                if st.button("💾 確認無誤，將本次上傳資料存入系統 (消單)", type="primary", use_container_width=True):
                                    with get_db() as conn:
                                        for _, row in df_logi.iterrows():
                                            conn.execute("""
                                                INSERT INTO logistics_settlements (物流編號, 結款日期, 物流簽收金額, 物流手續費, 物流結款人民幣)
                                                VALUES (?, ?, ?, ?, ?)
                                                ON CONFLICT(物流編號) DO UPDATE SET
                                                結款日期=excluded.結款日期, 物流簽收金額=excluded.物流簽收金額, 
                                                物流手續費=excluded.物流手續費, 物流結款人民幣=excluded.物流結款人民幣
                                            """, (
                                                row['物流編號'], settle_date.strftime('%Y-%m-%d'), 
                                                row['物流簽收金額'], row['物流手續費'], row['物流結款人民幣']
                                            ))
                                        conn.commit()
                                        
                                    # 👇 🌟 標記資料庫異動：告訴智能引擎對帳單更新了，下次秒開要拿最新的！
                                    mark_table_changed("logistics_settlements")
                                        
                                    # 🌟 補上這行寫入日誌：
                                    log_system_action("財務報表", current_operator, "匯入物流對帳", f"上傳並結清了 {len(df_logi)} 筆物流款項，結款日：{settle_date.strftime('%Y-%m-%d')}")
                                    
                                    st.success("✅ 資料已成功存入系統！頁面將在 2 秒後重新整理...")
                                    import time
                                    time.sleep(2)
                                    st.rerun()

                            st.markdown("#### 🚨 比對異常清單 (需人工確認)")
                            error_mask = (
                                (matched_df['金額差'].abs() > 1) | 
                                (matched_df['手續費差'].abs() > 1) | 
                                (matched_df['人民幣差'].abs() > 1)
                            )
                            error_full_df = matched_df[error_mask].copy()
                            
                            if error_full_df.empty:
                                st.info("🎉 太完美了！已配對的訂單中，所有金額與手續費皆與系統計算完全吻合！")
                            else:
                                def get_error_reason(row):
                                    reasons = []
                                    if abs(row['金額差']) > 1:
                                        msg = f"物流少收 ${abs(row['金額差']):.0f}" if row['金額差'] < 0 else f"物流多收 ${row['金額差']:.0f}"
                                        reasons.append(msg)
                                    if abs(row['手續費差']) > 1:
                                        msg = f"手續費少扣 ${abs(row['手續費差']):.0f}" if row['手續費差'] < 0 else f"手續費多扣 ${row['手續費差']:.0f}"
                                        reasons.append(msg)
                                    if abs(row['人民幣差']) > 1:
                                        msg = f"人民幣少給 ¥{abs(row['人民幣差']):.2f}" if row['人民幣差'] < 0 else f"人民幣多給 ¥{row['人民幣差']:.2f}"
                                        reasons.append(msg)
                                    return "、".join(reasons)
                                
                                error_full_df['📌 異常原因'] = error_full_df.apply(get_error_reason, axis=1)
                                show_error_df = error_full_df[[
                                    '📌 異常原因', '結款日期', '訂單編號', '物流編號', 
                                    '系統應收台幣', '物流簽收金額', 
                                    '系統手續費', '物流手續費', 
                                    '系統結款_RMB', '物流結款人民幣'
                                ]]
                                st.error(f"⚠️ 發現 {len(show_error_df)} 筆帳務不符，請核對以下異常原因：")
                                st.dataframe(show_error_df, use_container_width=True, hide_index=True)
                                
                    except Exception as e:
                        st.error(f"❌ 處理檔案時發生錯誤：{str(e)}")

                st.divider()
                
                # ---------------------------------------------------------
                # 🌟 第三步：永遠顯示的「未結清清單」(已移到 if uploaded_receipt 之外！)
                # ---------------------------------------------------------
                st.markdown("#### ⏳ 系統已簽收但【未結清】清單")
                st.caption("以下是歷史以來所有真正還沒結到款的漏網之魚！(若您有上傳檔案，系統會暫時隱藏本次準備結清的單)")
                
                # 🌟 智能修復 1：找出已經有「任何一個包裹」成功結清的訂單編號
                settled_oids = df_sys[df_sys['已存結款日期'].notna()]['訂單編號'].unique()
                
                # 🌟 智能修復 2：排除掉那些「已經有部分包裹結清」的訂單 (解決退回單卡住的問題)
                df_unsettled_raw = df_sys[
                    (df_sys['已存結款日期'].isna()) & 
                    (~df_sys['訂單編號'].isin(settled_oids))
                ].copy()
                
                if df_logi_for_exclusion is not None and not df_logi_for_exclusion.empty:
                    # 有上傳檔案：排除本次上傳名單
                    merged_unsettled = pd.merge(df_unsettled_raw, df_logi_for_exclusion, on='物流編號', how='left', indicator=True)
                    unsettled_df = merged_unsettled[merged_unsettled['_merge'] == 'left_only'].copy()
                else:
                    # 沒上傳檔案：直接顯示系統內所有未結的單
                    unsettled_df = df_unsettled_raw.copy()
                
                if unsettled_df.empty:
                    st.success("✅ 恭喜！歷史以來所有已簽收的訂單，全部都已經結清了！")
                else:
                    # 🌟 智能修復 3：將同一個訂單的多個包裹合併為一行，防止「未結金額」翻倍計算！
                    unsettled_df = unsettled_df.groupby('訂單編號').agg({
                        '物流編號': lambda x: '、'.join(x.dropna().unique()),
                        '訂單日期_dt': 'first',
                        '訂單日期': 'first',
                        '系統應收台幣': 'first',
                        '系統手續費': 'first',
                        '系統結款_RMB': 'first'
                    }).reset_index()
                    
                    # 按照訂單日期從舊排到新
                    unsettled_df = unsettled_df.sort_values(by='訂單日期_dt', ascending=True)
                    
                    # 👇 1. 計算未結清的總計數據
                    unsettled_count = len(unsettled_df)
                    unsettled_twd = unsettled_df['系統應收台幣'].sum()
                    unsettled_fee = unsettled_df['系統手續費'].sum()
                    unsettled_rmb = unsettled_df['系統結款_RMB'].sum()
                    
                    st.warning(f"📌 歷史以來，共有 {unsettled_count} 筆簽收單尚未收到款項：")
                    
                    # 👇 2. 顯示精美的未結清看板
                    with st.container(border=True):
                        st.markdown("##### 🚨 尚未結清總結算")
                        c_u1, c_u2, c_u3, c_u4 = st.columns(4)
                        c_u1.metric("未結清單數", f"{unsettled_count} 單")
                        c_u2.metric("未結應收台幣", f"${unsettled_twd:,.0f}")
                        c_u3.metric("未結手續費", f"-$ {unsettled_fee:,.0f}")
                        c_u4.metric("預估未結人民幣", f"¥ {unsettled_rmb:,.2f}")
                        
                    st.write("") # 增加一點間距
                    
                    # 3. 顯示明細表格
                    show_unsettled = unsettled_df[['訂單編號', '物流編號', '訂單日期', '系統應收台幣', '系統手續費', '系統結款_RMB']]
                    st.dataframe(show_unsettled, use_container_width=True, hide_index=True)
                    
                st.divider()
                
                # ---------------------------------------------------------
                # 🌟 第四步：新增歷史已結款清單
                # ---------------------------------------------------------
                st.markdown("#### 🏦 歷史已結款清單 (已消帳)")
                st.caption("以下是歷史以來所有已經透過物流對帳單成功『消帳』的單據明細。")
                
                # 抓出已經有「結款日期」的單
                df_settled_sys = df_sys[df_sys['已存結款日期'].notna()].copy()
                
                if df_settled_sys.empty:
                    st.info("目前還沒有任何已經成功結款的歷史紀錄。")
                else:
                    # 按照結款日期由新到舊排序
                    df_settled_sys['結款日期_dt'] = pd.to_datetime(df_settled_sys['已存結款日期'], errors='coerce')
                    df_settled_sys = df_settled_sys.sort_values(by='結款日期_dt', ascending=False)
                    
                    # 顯示明細表格
                    show_settled = df_settled_sys[['已存結款日期', '訂單編號', '物流編號', '系統結款_RMB', '已存實際結款']].copy()
                    show_settled = show_settled.rename(columns={
                        '已存結款日期': '結帳入庫日',
                        '系統結款_RMB': '系統當時預估(RMB)',
                        '已存實際結款': '實際核銷金額(RMB)'
                    })
                    
                    # 加入當筆差額計算
                    show_settled['當筆差額(RMB)'] = (show_settled['實際核銷金額(RMB)'] - show_settled['系統當時預估(RMB)']).round(2)
                    
                    st.dataframe(
                        show_settled, 
                        use_container_width=True, 
                        hide_index=True,
                        column_config={
                            "結帳入庫日": st.column_config.TextColumn("結帳入庫日"),
                            "系統當時預估(RMB)": st.column_config.NumberColumn(format="¥ %.2f"),
                            "實際核銷金額(RMB)": st.column_config.NumberColumn(format="¥ %.2f"),
                            "當筆差額(RMB)": st.column_config.NumberColumn(format="¥ %.2f")
                        }
                    )
                    
        with t4: st.info("設定當前人民幣/外幣匯率，讓進貨成本自動轉換為台幣。")
        
        # 🌟 僅 Admin 可見的財務日誌分頁
        if is_admin:
            with tabs[4]:
                st.subheader("📜 財務操作變動審查軌跡 (Admin 專屬)")
                st.write("此處顯示上傳物流對帳單、結清款項等所有操作歷史。")
                with get_db() as conn:
                    df_sys_logs = pd.read_sql("SELECT timestamp as 操作時間, operator as 操作人員, action_type as 動作類別, details as 變動詳情說明 FROM system_logs WHERE module='財務報表' ORDER BY id DESC", conn)
                    
                if df_sys_logs.empty:
                    st.caption("✨ 目前尚無財務紀錄日誌。")
                else:
                    st.dataframe(df_sys_logs, use_container_width=True, hide_index=True)
                    st.write("")
                    if st.checkbox("⚠️ 啟用清除歷史日誌安全授權 (僅限 Admin)", key="chk_clear_fin_log"):
                        if st.button("🗑️ 清空所有財務變更日誌紀錄", type="primary", key="btn_clear_fin_log"):
                            with get_db() as conn:
                                conn.execute("DELETE FROM system_logs WHERE module='財務報表'")
                                conn.commit()
                            st.success("財務日誌紀錄已清空。")
                            time.sleep(1)
                            st.rerun()
                            
    else:
        st.error("🚫 您無權限訪問此模組")

elif menu == "權限管理":
    st.title("🔐 系統權限與帳號管理")
    current_operator = st.session_state.get('user', 'admin')
    
    if st.session_state.get('user') != 'admin' and role != "Admin": 
        st.error("🚫 僅限總管理員訪問此頁面")
        st.stop()
        
    # 🌟 擴充加入第四個分頁「📜 權限變更日誌」
    t_acct, t_perm, t_login_log, t_audit = st.tabs(["👥 帳號基本資料管理", "⚙️ 細部模組權限配置", "📜 帳號登入歷程紀錄", "📜 權限變更日誌"])
    
    # === Tab A: 帳號管理 ===
    with t_acct:
        st.info("管理員工帳號。您可以查看員工自訂的暱稱，並在『私密備註』欄位填寫僅限管理員可見的內部標記。")
        with get_db() as conn:
            df_users = pd.read_sql("SELECT username as 帳號, password as 密碼, nickname as 員工自訂暱稱, admin_remark as 管理員私密備註 FROM users", conn)
            df_users['密碼'] = df_users['密碼'].apply(decode_pw)
            
        edited_users = st.data_editor(
            df_users, num_rows="dynamic", use_container_width=True,
            column_config={
                "帳號": st.column_config.TextColumn("👤 登入帳號", required=True),
                "密碼": st.column_config.TextColumn("🔑 密碼", required=True),
                "員工自訂暱稱": st.column_config.TextColumn("📝 自訂暱稱"),
                "管理員私密備註": st.column_config.TextColumn("🔒 備註")
            }
        )
        
        if st.button("💾 儲存帳號基本資料", type="primary"):
            current_users = [u.strip() for u in edited_users['帳號'].dropna().astype(str).tolist() if u.strip() != '']
            
            if 'admin' not in current_users:
                st.error("❌ 系統防護：禁止刪除預設的 'admin' 總帳號！")
            else:
                try:
                    with get_db() as conn:
                        cursor = conn.cursor()
                        # 刪除被移除的帳號
                        placeholders = ','.join(['?'] * len(current_users))
                        cursor.execute(f"DELETE FROM users WHERE username NOT IN ({placeholders})", current_users)
                        
                        # 更新或新增帳號資料
                        for _, row in edited_users.iterrows():
                            u_name, u_pwd = str(row['帳號']).strip(), str(row['密碼']).strip()
                            u_nick = str(row['員工自訂暱稱']).strip() if pd.notna(row['員工自訂暱稱']) else ""
                            u_remark = str(row['管理員私密備註']).strip() if pd.notna(row['管理員私密備註']) else ""
                            if not u_name or u_name == 'nan': continue
                            
                            u_role = 'Admin' if u_name == 'admin' else 'CS'
                            
                            # 檢查是否存在，避免覆寫掉使用者的 last_active 狀態
                            cursor.execute("SELECT 1 FROM users WHERE username=?", (u_name,))
                            if cursor.fetchone():
                                cursor.execute("UPDATE users SET password=?, nickname=?, admin_remark=?, role=? WHERE username=?", 
                                               (encode_pw(u_pwd), u_nick, u_remark, u_role, u_name))
                            else:
                                cursor.execute("INSERT INTO users (username, password, nickname, admin_remark, role, last_active) VALUES (?, ?, ?, ?, ?, 0)", 
                                               (u_name, encode_pw(u_pwd), u_nick, u_remark, u_role))
                        conn.commit()
                        
                    # 🌟 寫入日誌
                    log_system_action("權限管理", current_operator, "修改帳號資料", f"更新了系統使用者帳號清單與資訊，當前共有 {len(current_users)} 個帳號")
                        
                    st.success("✅ 帳號資料更新成功！")
                    time.sleep(1)
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ 儲存失敗發生異常：{str(e)}")

    # === Tab B: 細部權限設定 ===
    with t_perm:
        st.info("💡 針對指定員工設定各模組權限。若勾選『全選/全開』並按下儲存，系統將自動開啟該模組所有權限。")
        with get_db() as conn:
            user_list = pd.read_sql("SELECT username, nickname FROM users WHERE username != 'admin'", conn)
            
        if user_list.empty:
            st.warning("目前系統只有 admin 帳號，請先至『帳號基本資料管理』新增員工帳號。")
        else:
            user_options = [f"{r['username']} ({r['nickname']})" if r['nickname'] else r['username'] for _, r in user_list.iterrows()]
            selected_str = st.selectbox("🔍 請選擇要設定權限的帳號：", user_options)
            select_u = selected_str.split(" (")[0]
            
            modules = ["首頁", "商品訊息", "商品庫存", "採購管理", "訂單明細", "財務報表"]
            with get_db() as conn:
                df_p = pd.read_sql("SELECT module, can_view, can_edit, can_upload, can_download FROM user_perms WHERE username=?", conn, params=(select_u,))
                
            perm_records = []
            for m in modules:
                match = df_p[df_p['module'] == m]
                if not match.empty:
                    perm_records.append({"模組": m, "👁️ 查看": bool(match.iloc[0]['can_view']), "✏️ 編輯": bool(match.iloc[0]['can_edit']), "📤 上傳": bool(match.iloc[0]['can_upload']), "📥 下載": bool(match.iloc[0]['can_download']), "🌟 全選/全開": False})
                else:
                    perm_records.append({"模組": m, "👁️ 查看": False, "✏️ 編輯": False, "📤 上傳": False, "📥 下載": False, "🌟 全選/全開": False})
                    
            df_edit_p = pd.DataFrame(perm_records)
            edited_p = st.data_editor(df_edit_p, hide_index=True, use_container_width=True, column_config={"模組": st.column_config.TextColumn(disabled=True)})
            
            if st.button(f"💾 儲存 {select_u} 的細部權限", type="primary"):
                with get_db() as conn:
                    cursor = conn.cursor()
                    cursor.execute("DELETE FROM user_perms WHERE username=?", (select_u,))
                    
                    for _, row in edited_p.iterrows():
                        if row['🌟 全選/全開']:
                            v, e, u, d = True, True, True, True
                        else:
                            v, e, u, d = row['👁️ 查看'], row['✏️ 編輯'], row['📤 上傳'], row['📥 下載']
                            
                        cursor.execute("INSERT INTO user_perms (username, module, can_view, can_edit, can_upload, can_download) VALUES (?, ?, ?, ?, ?, ?)", (select_u, row['模組'], v, e, u, d))
                    conn.commit()
                
                # 🌟 寫入日誌
                log_system_action("權限管理", current_operator, "修改細部權限", f"更新了帳號 {select_u} 的各模組存取權限")
                    
                st.success(f"✅ 帳號 {select_u} 的顆粒化權限已生效！(被設定者需重新整理網頁方可套用)")
                time.sleep(1.5)
                st.rerun()
                
    # === Tab C: 登入歷程牆 ===
    with t_login_log:
        st.subheader("📋 員工系統登入審計安全日誌")
        st.write("此處會即時顯示所有使用者的登入軌跡，防範帳號遭盜用或異常跨國登入。")
        
        # 👇 🌟 套用秒開智能引擎
        df_login_data = get_smart_data("admin_login_logs_v1", "SELECT username, login_time, ip, location, device FROM login_logs ORDER BY id DESC LIMIT 200").copy()
            
        if df_login_data.empty:
            st.info("✨ 目前系統尚無任何登入歷程紀錄。")
        else:
            # 🌟 1. 將 login_time 拆分為「日期」與「時間」兩欄
            df_login_data[['日期', '時間']] = df_login_data['login_time'].str.split(' ', n=1, expand=True)
            
            # 🌟 2. 自動判斷 User-Agent 轉換為易讀的「設備」與「瀏覽器環境」
            def parse_user_agent(ua):
                ua_str = str(ua).lower()
                
                # 判斷設備 OS (⚠️ 注意：順序極度重要，手機必須先判斷，否則 iPhone 會被誤判為 Mac！)
                if 'iphone' in ua_str: os_name = '📱 iPhone'
                elif 'ipad' in ua_str: os_name = '📱 iPad'
                elif 'android' in ua_str: os_name = '📱 Android 手機/平板'
                elif 'windows' in ua_str: os_name = '💻 Windows 電腦'
                elif 'mac os' in ua_str: os_name = '💻 Mac 電腦'
                elif 'linux' in ua_str: os_name = '💻 Linux'
                else: os_name = '❓ 未知設備'
                
                # 判斷瀏覽器
                if 'edg' in ua_str: browser = 'Edge'
                elif 'line' in ua_str: browser = 'LINE 內建'
                elif 'micromessenger' in ua_str: browser = '微信內建'
                # 手機版 Chrome 叫 crios，手機版 Firefox 叫 fxios
                elif 'chrome' in ua_str or 'crios' in ua_str: browser = 'Chrome'
                elif 'safari' in ua_str and 'chrome' not in ua_str and 'crios' not in ua_str: browser = 'Safari'
                elif 'firefox' in ua_str or 'fxios' in ua_str: browser = 'Firefox'
                else: browser = '其他/未知'
                
                return pd.Series([os_name, browser])
            
            # 應用解析
            df_login_data[['設備', '瀏覽器環境']] = df_login_data['device'].apply(parse_user_agent)
            
            # 🌟 3. 整理最終要顯示的 DataFrame 欄位順序與中文命名
            df_display = df_login_data[['username', '日期', '時間', 'ip', 'location', '設備', '瀏覽器環境']].copy()
            df_display = df_display.rename(columns={
                'username': '帳號',
                'ip': 'IP 位址',
                'location': '位置'
            })
            
            st.dataframe(df_display, use_container_width=True, hide_index=True)
            
            from io import BytesIO
            output_log = BytesIO()
            with pd.ExcelWriter(output_log, engine='openpyxl') as writer:
                df_display.to_excel(writer, index=False, sheet_name='Login_Logs')
            st.download_button(label="📥 下載完整登入歷程備份 (Excel 格式)", data=output_log.getvalue(), file_name=f"login_audit_logs_{time.strftime('%Y%m%d')}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    # === 🌟 全新 Tab D: 權限變更歷程 ===
    with t_audit:
        st.subheader("📜 系統權限變更日誌")
        st.write("此處會即時顯示所有關於「帳號增刪修改」與「模組權限調動」的操作歷程。")
        
        # 👇 🌟 套用秒開智能引擎
        df_perm_logs = get_smart_data("admin_perm_logs_v1", "SELECT timestamp as 操作時間, operator as 操作人員, action_type as 動作類別, details as 變動詳情說明 FROM system_logs WHERE module='權限管理' ORDER BY id DESC").copy()
            
        if df_perm_logs.empty:
            st.caption("✨ 目前尚無權限變更紀錄。")
        else:
            st.dataframe(df_perm_logs, use_container_width=True, hide_index=True)
