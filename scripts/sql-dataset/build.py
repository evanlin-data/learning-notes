"""
產生 SQL 教學用的練習資料集：虛構的連鎖咖啡店「島嶼咖啡」。

資料分成三層（分層架構 / Medallion Architecture）：
  bronze  原始資料：照系統吐出來的樣子存，有重複、空值、格式不一致
  silver  清理好的資料：前幾章都用這層
  gold    彙總好的報表表：天級表、快照表

輸出：public/data/cafe/<schema>.<table>.csv 和 manifest.json
網頁上的 SQL 執行元件會讀 manifest.json，把每個檔案載入成資料表。

重新產生：
  pip install duckdb
  python scripts/sql-dataset/build.py

亂數種子固定，所以每次產生的資料都一樣。改了這支程式之後，
記得把各章節裡寫死的範例結果也檢查一次。
"""

import json
import math
import random
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb

SEED = 20260101
START = date(2024, 1, 1)
END = date(2025, 12, 31)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "public" / "data" / "cafe"

rng = random.Random(SEED)


# ---------------------------------------------------------------------------
# silver.stores
# ---------------------------------------------------------------------------
stores = [
    # store_id, store_name, city, region, opened_on, seats, base_daily_orders
    (1, "信義店", "台北市", "北部", date(2019, 3, 15), 48, 7),
    (2, "大安店", "台北市", "北部", date(2020, 8, 1), 36, 6),
    (3, "板橋店", "新北市", "北部", date(2021, 5, 20), 40, 5),
    (4, "西屯店", "台中市", "中部", date(2022, 1, 10), 52, 5),
    (5, "中西店", "台南市", "南部", date(2023, 4, 1), 30, 4),
    (6, "苓雅店", "高雄市", "南部", date(2025, 7, 1), 44, 5),
]

# ---------------------------------------------------------------------------
# silver.products
# price 是「現在」的售價；2025-07-01 起咖啡類每杯漲 10 元，
# 所以舊訂單的 order_items.unit_price 會比 products.price 便宜。
# ---------------------------------------------------------------------------
products = [
    # id, name, category, price_now, launched_on, is_active, weight
    (1, "美式咖啡", "coffee", 90, date(2019, 3, 15), True, 14),
    (2, "拿鐵", "coffee", 120, date(2019, 3, 15), True, 16),
    (3, "卡布奇諾", "coffee", 120, date(2019, 3, 15), True, 7),
    (4, "燕麥拿鐵", "coffee", 140, date(2022, 9, 1), True, 8),
    (5, "手沖單品", "coffee", 170, date(2019, 3, 15), True, 4),
    (6, "冰滴咖啡", "coffee", 160, date(2024, 6, 1), True, 5),
    (7, "紅茶拿鐵", "tea", 100, date(2019, 3, 15), True, 6),
    (8, "抹茶拿鐵", "tea", 130, date(2020, 5, 1), True, 6),
    (9, "伯爵紅茶", "tea", 90, date(2019, 3, 15), True, 4),
    (10, "蜂蜜檸檬", "tea", 95, date(2021, 6, 1), True, 3),
    (11, "巴斯克乳酪蛋糕", "dessert", 140, date(2021, 1, 1), True, 6),
    (12, "可頌", "dessert", 75, date(2019, 3, 15), True, 7),
    (13, "肉桂捲", "dessert", 85, date(2019, 3, 15), True, 5),
    (14, "布朗尼", "dessert", 90, date(2019, 3, 15), True, 4),
    (15, "季節水果塔", "dessert", 160, date(2025, 3, 1), True, 3),
    (16, "火腿起司三明治", "food", 135, date(2019, 3, 15), True, 6),
    (17, "雞肉凱薩沙拉", "food", 180, date(2020, 1, 1), True, 3),
    (18, "鮪魚貝果", "food", 150, date(2021, 3, 1), True, 4),
    (19, "法式鹹派", "food", 145, date(2019, 3, 15), False, 3),  # 2025-05-31 停售
    (20, "黑糖燕麥拿鐵", "coffee", 150, date(2026, 1, 1), True, 0),  # 新品，還沒有任何銷售
]
PRICE_RAISE_DATE = date(2025, 7, 1)
DISCONTINUED = {19: date(2025, 5, 31)}


def unit_price(pid, d):
    p = products[pid - 1]
    price = p[3]
    if p[2] == "coffee" and d < PRICE_RAISE_DATE:
        price -= 10
    return price


# ---------------------------------------------------------------------------
# silver.customers
# ---------------------------------------------------------------------------
SURNAMES = list("陳林黃張李王吳劉蔡楊許鄭謝郭洪曾邱廖賴周徐蘇葉莊呂江何蕭羅高潘簡朱鍾彭游詹胡施沈余盧梁趙顏柯翁魏孫戴")
GIVEN = list("怡君家豪雅婷志明淑芬冠宇欣怡承恩宜蓁俊傑佩珊宗翰詩涵柏翰郁婷子晴品妤彥廷思妤育成筱涵昱廷心怡建宏佳穎哲維雨潔書瑋")
CITY_BY_STORE = {s[0]: s[2] for s in stores}

N_CUSTOMERS = 400
customers = []
signup_span = (END - date(2023, 1, 1)).days
for cid in range(1, N_CUSTOMERS + 1):
    name = rng.choice(SURNAMES) + rng.choice(GIVEN) + rng.choice(GIVEN)
    home_store = rng.choices([1, 2, 3, 4, 5, 6], weights=[24, 20, 16, 18, 12, 10])[0]
    signup = date(2023, 1, 1) + timedelta(days=int(signup_span * (rng.random() ** 0.8)))
    if home_store == 6 and signup < date(2025, 7, 1):
        signup = date(2025, 7, 1) + timedelta(days=rng.randint(0, 150))
    gender = rng.choices(["F", "M", None], weights=[56, 38, 6])[0]
    birth_year = rng.randint(1965, 2006) if rng.random() > 0.1 else None
    email = f"user{cid:04d}@example.com" if rng.random() > 0.15 else None
    referrer = None
    if cid > 30 and rng.random() < 0.18:
        referrer = rng.randint(1, cid - 1)
    customers.append(
        dict(
            customer_id=cid,
            customer_name=name,
            gender=gender,
            birth_year=birth_year,
            city=CITY_BY_STORE[home_store] if rng.random() > 0.08 else rng.choice(list(CITY_BY_STORE.values())),
            signup_date=signup,
            email=email,
            referrer_id=referrer,
            _home=home_store,
            _freq=rng.choice([0.0, 0.3, 0.6, 1.0, 1.0, 1.5, 2.0, 3.0, 5.0]),  # 相對來店頻率，0 = 註冊後沒消費過
        )
    )

# ---------------------------------------------------------------------------
# silver.orders / silver.order_items
# ---------------------------------------------------------------------------
HOURS = list(range(7, 21))
HOUR_W = [4, 10, 9, 6, 6, 7, 8, 8, 7, 6, 5, 4, 3, 2]
CHANNELS = ["dine_in", "takeaway", "delivery"]
PAYMENTS = ["cash", "credit_card", "mobile_pay"]

orders = []
items = []
oid = 100000
members_by_store = {}
for c in customers:
    members_by_store.setdefault(c["_home"], []).append(c)

d = START
while d <= END:
    weekday = d.weekday()
    season = 1 + 0.12 * math.sin((d.timetuple().tm_yday - 100) / 365 * 2 * math.pi)  # 夏天多一點
    growth = 1 + 0.10 * ((d - START).days / 365)  # 每年成長約一成
    for s in stores:
        sid, _, _, _, opened, _, base = s
        if d < opened:
            continue
        mult = (1.25 if weekday >= 5 else 1.0) * season * growth
        if sid == 6:
            mult *= min(1.0, 0.55 + (d - opened).days / 240)  # 新店慢慢爬升
        n = max(0, int(rng.gauss(base * mult, base * 0.15)))
        pool = [c for c in members_by_store.get(sid, []) if c["signup_date"] <= d and c["_freq"] > 0]
        weights = [c["_freq"] for c in pool]
        for _ in range(n):
            oid += 1
            hour = rng.choices(HOURS, weights=HOUR_W)[0]
            ts = datetime(d.year, d.month, d.day, hour, rng.randint(0, 59), rng.randint(0, 59))
            cust = None
            if pool and rng.random() < 0.5:
                cust = rng.choices(pool, weights=weights)[0]["customer_id"]
            channel = rng.choices(CHANNELS, weights=[50, 35, 15])[0]
            pay = rng.choices(PAYMENTS, weights=[20, 35, 45] if d.year == 2025 else [30, 35, 35])[0]
            status = "refunded" if rng.random() < 0.03 else "completed"
            n_items = rng.choices([1, 2, 3, 4], weights=[45, 35, 14, 6])[0]
            avail = [
                p for p in products
                if p[4] <= d and p[6] > 0 and not (p[0] in DISCONTINUED and d > DISCONTINUED[p[0]])
            ]
            picked = []
            while len(picked) < n_items:
                p = rng.choices(avail, weights=[x[6] for x in avail])[0]
                if p[0] not in [x[0] for x in picked]:
                    picked.append(p)
            subtotal = 0
            for line_no, p in enumerate(picked, start=1):
                qty = rng.choices([1, 2, 3], weights=[82, 15, 3])[0]
                up = unit_price(p[0], d)
                subtotal += qty * up
                items.append(dict(order_id=oid, line_no=line_no, product_id=p[0], quantity=qty, unit_price=up))
            discount = 0
            if cust is not None and rng.random() < 0.12:
                discount = rng.choice([10, 20, 30])
            if channel == "delivery" and rng.random() < 0.2:
                discount += 15
            discount = min(discount, subtotal)
            orders.append(
                dict(
                    order_id=oid,
                    customer_id=cust,
                    store_id=sid,
                    order_time=ts,
                    channel=channel,
                    payment_method=pay,
                    status=status,
                    discount=discount,
                    total_amount=subtotal - discount,
                )
            )
    d += timedelta(days=1)

# 依時間排序後重新編號，讓 order_id 跟時間順序一致
orders.sort(key=lambda o: (o["order_time"], o["order_id"]))
remap = {}
for i, o in enumerate(orders, start=1):
    remap[o["order_id"]] = 100000 + i
    o["order_id"] = 100000 + i
for it in items:
    it["order_id"] = remap[it["order_id"]]
items.sort(key=lambda x: (x["order_id"], x["line_no"]))

# ---------------------------------------------------------------------------
# 寫入 DuckDB，產生 silver / gold / bronze
# ---------------------------------------------------------------------------
con = duckdb.connect()
con.execute("SET TimeZone = 'UTC'")
for schema in ["bronze", "silver", "gold"]:
    con.execute(f"CREATE SCHEMA {schema}")

con.execute("""
CREATE TABLE silver.stores (
  store_id INTEGER, store_name VARCHAR, city VARCHAR, region VARCHAR, opened_on DATE, seats INTEGER
)""")
con.executemany("INSERT INTO silver.stores VALUES (?, ?, ?, ?, ?, ?)", [s[:6] for s in stores])

con.execute("""
CREATE TABLE silver.products (
  product_id INTEGER, product_name VARCHAR, category VARCHAR, price INTEGER, launched_on DATE, is_active BOOLEAN
)""")
con.executemany("INSERT INTO silver.products VALUES (?, ?, ?, ?, ?, ?)", [p[:6] for p in products])

con.execute("""
CREATE TABLE silver.customers (
  customer_id INTEGER, customer_name VARCHAR, gender VARCHAR, birth_year INTEGER,
  city VARCHAR, signup_date DATE, email VARCHAR, referrer_id INTEGER
)""")
con.executemany(
    "INSERT INTO silver.customers VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
    [
        (c["customer_id"], c["customer_name"], c["gender"], c["birth_year"], c["city"],
         c["signup_date"], c["email"], c["referrer_id"])
        for c in customers
    ],
)

con.execute("""
CREATE TABLE silver.orders (
  order_id INTEGER, customer_id INTEGER, store_id INTEGER, order_time TIMESTAMP,
  channel VARCHAR, payment_method VARCHAR, status VARCHAR, discount INTEGER, total_amount INTEGER
)""")
con.executemany(
    "INSERT INTO silver.orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
    [tuple(o.values()) for o in orders],
)

con.execute("""
CREATE TABLE silver.order_items (
  order_id INTEGER, line_no INTEGER, product_id INTEGER, quantity INTEGER, unit_price INTEGER
)""")
con.executemany(
    "INSERT INTO silver.order_items VALUES (?, ?, ?, ?, ?)",
    [tuple(x.values()) for x in items],
)

# gold.dws_store_sales_daily：門市 × 日 的天級表（只算已完成的訂單）
con.execute("""
CREATE TABLE gold.dws_store_sales_daily AS
SELECT
  CAST(order_time AS DATE)        AS sale_date,
  store_id,
  CAST(COUNT(*) AS INTEGER)                    AS order_count,
  CAST(COUNT(DISTINCT customer_id) AS INTEGER) AS member_count,
  CAST(SUM(total_amount) AS INTEGER)           AS revenue
FROM silver.orders
WHERE status = 'completed'
GROUP BY ALL
ORDER BY sale_date, store_id
""")

# gold.member_snapshot_monthly：每個月底，每位會員「當下」的等級與點數（快照表）
#   會員等級看「過去 12 個月」的消費：>= 6000 金卡、>= 2500 銀卡、其他一般
#   點數：每消費 10 元 1 點，累積減去已兌換
con.execute("""
CREATE TABLE gold.member_snapshot_monthly AS
WITH months AS (
  SELECT CAST(m AS DATE) + INTERVAL 1 MONTH - INTERVAL 1 DAY AS snapshot_date
  FROM range(DATE '2024-01-01', DATE '2026-01-01', INTERVAL 1 MONTH) t(m)
),
base AS (
  SELECT m.snapshot_date, c.customer_id
  FROM months m JOIN silver.customers c ON c.signup_date <= m.snapshot_date
),
spend AS (
  SELECT
    b.snapshot_date, b.customer_id,
    COALESCE(SUM(o.total_amount) FILTER (
      WHERE CAST(o.order_time AS DATE) > b.snapshot_date - INTERVAL 12 MONTH), 0) AS spend_12m,
    COALESCE(SUM(o.total_amount), 0) AS spend_all
  FROM base b
  LEFT JOIN silver.orders o
    ON o.customer_id = b.customer_id
   AND o.status = 'completed'
   AND CAST(o.order_time AS DATE) <= b.snapshot_date
  GROUP BY ALL
)
SELECT
  CAST(snapshot_date AS DATE) AS snapshot_date,
  customer_id,
  CASE WHEN spend_12m >= 6000 THEN 'gold'
       WHEN spend_12m >= 2500 THEN 'silver'
       ELSE 'regular' END AS member_level,
  CAST(FLOOR(spend_all / 10) - FLOOR(spend_all / 10 / 300) * 100 AS INTEGER) AS points_balance
FROM spend
ORDER BY snapshot_date, customer_id
""")

# ---------------------------------------------------------------------------
# bronze：原始資料（2025 年 Q4 的 POS 匯出），故意保留各種髒資料
# ---------------------------------------------------------------------------
store_variants = {
    1: ["信義店", "信義店", "信義店", " 信義店", "XINYI"],
    2: ["大安店", "大安店", "大安店", "大安店 ", "DAAN"],
    3: ["板橋店", "板橋店", "板橋店", "板橋"],
    4: ["西屯店", "西屯店", "西屯店", "台中西屯店"],
    5: ["中西店", "中西店", "中西店", "台南中西店"],
    6: ["苓雅店", "苓雅店", "苓雅店", "LINGYA"],
}
status_variants = {
    "completed": ["COMPLETED", "completed", "Completed", "done"],
    "refunded": ["REFUNDED", "refunded", "Refund"],
}
raw_rows = []
q4 = [o for o in orders if o["order_time"] >= datetime(2025, 10, 1)]
for o in q4:
    t = o["order_time"]
    fmt = rng.choices(["iso", "slash", "compact"], weights=[80, 15, 5])[0]
    if fmt == "iso":
        ts = t.strftime("%Y-%m-%d %H:%M:%S")
    elif fmt == "slash":
        ts = f"{t.year}/{t.month}/{t.day} {t.hour}:{t.minute:02d}"
    else:
        ts = t.strftime("%Y%m%d%H%M%S")
    member = None
    if o["customer_id"] is not None:
        member = f"C{o['customer_id']:05d}"
    elif rng.random() < 0.3:
        member = ""  # 空字串，不是 NULL
    amt = o["total_amount"]
    amount = rng.choices([str(amt), f"{amt}.0", f"NT${amt}", f"{amt:,}"], weights=[80, 8, 8, 4])[0]
    row = dict(
        order_no=f"POS-{o['order_id']}",
        member_no=member,
        store=rng.choice(store_variants[o["store_id"]]),
        order_ts=ts,
        channel=o["channel"].upper() if rng.random() < 0.1 else o["channel"],
        amount=amount,
        status=rng.choice(status_variants[o["status"]]),
        _ingest=t + timedelta(minutes=rng.randint(5, 90)),
    )
    raw_rows.append(row)
    # 約 4% 的訂單被系統重送，造成重複（內容一樣，但匯入時間較晚）
    if rng.random() < 0.04:
        dup = dict(row)
        dup["_ingest"] = row["_ingest"] + timedelta(hours=rng.randint(1, 30))
        raw_rows.append(dup)
raw_rows.sort(key=lambda r: r["_ingest"])

con.execute("""
CREATE TABLE bronze.pos_orders_raw (
  order_no VARCHAR, member_no VARCHAR, store VARCHAR, order_ts VARCHAR,
  channel VARCHAR, amount VARCHAR, status VARCHAR, ingested_at TIMESTAMP
)""")
con.executemany(
    "INSERT INTO bronze.pos_orders_raw VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
    [(r["order_no"], r["member_no"], r["store"], r["order_ts"], r["channel"], r["amount"], r["status"], r["_ingest"])
     for r in raw_rows],
)

# bronze.app_events_raw：App 事件，payload 是 JSON 字串（JSON 解析與 UNNEST 用）
EVENTS = ["open_app", "view_menu", "add_to_cart", "checkout", "redeem_coupon"]
ev_rows = []
eid = 0
app_users = [c for c in customers if c["_freq"] > 0 and c["signup_date"] < date(2025, 12, 1)]
for _ in range(1500):
    c = rng.choice(app_users)
    t = datetime(2025, 12, 1) + timedelta(seconds=rng.randint(0, 31 * 86400 - 1))
    ev = rng.choices(EVENTS, weights=[30, 30, 20, 15, 5])[0]
    payload = {"customer_id": c["customer_id"], "event": ev, "device": rng.choice(["ios", "android"])}
    if ev in ("add_to_cart", "checkout"):
        picks = rng.sample([p for p in products if p[6] > 0 and p[0] != 19], k=rng.choice([1, 1, 2, 3]))
        payload["items"] = [{"product_id": p[0], "qty": rng.choice([1, 1, 1, 2])} for p in picks]
    if ev == "redeem_coupon":
        payload["coupon"] = rng.choice(["WELCOME50", "BDAY100", "XMAS30"])
    eid += 1
    ev_rows.append((f"e{eid:06d}", t.strftime("%Y-%m-%dT%H:%M:%S+08:00"), json.dumps(payload, ensure_ascii=False)))
ev_rows.sort(key=lambda r: r[1])
con.execute("CREATE TABLE bronze.app_events_raw (event_id VARCHAR, event_time VARCHAR, payload VARCHAR)")
con.executemany("INSERT INTO bronze.app_events_raw VALUES (?, ?, ?)", ev_rows)

# ---------------------------------------------------------------------------
# 輸出 CSV + manifest
# ---------------------------------------------------------------------------
DESCRIPTIONS = {
    "silver.stores": "門市：每間店一列",
    "silver.products": "商品：每個品項一列，price 是目前售價",
    "silver.customers": "會員：每位會員一列",
    "silver.orders": "訂單：每張訂單一列（customer_id 為空代表非會員）",
    "silver.order_items": "訂單明細：每張訂單的每個品項一列",
    "gold.dws_store_sales_daily": "門市每日營收（天級表）：門市 × 日一列，只算已完成訂單",
    "gold.member_snapshot_monthly": "會員月底快照（快照表）：月底 × 會員一列",
    "bronze.pos_orders_raw": "POS 原始訂單（2025 Q4）：未清理，有重複與格式不一致",
    "bronze.app_events_raw": "App 原始事件（2025-12）：payload 是 JSON 字串",
}

COLUMN_DOCS = {
    "silver.stores": {
        "store_id": "門市編號", "store_name": "門市名稱", "city": "縣市", "region": "區域（北部／中部／南部）",
        "opened_on": "開幕日", "seats": "座位數",
    },
    "silver.products": {
        "product_id": "商品編號", "product_name": "商品名稱",
        "category": "類別：coffee 咖啡、tea 茶飲、dessert 甜點、food 輕食",
        "price": "目前售價（2025-07-01 起咖啡類漲價 10 元）", "launched_on": "上市日", "is_active": "是否還在販售",
    },
    "silver.customers": {
        "customer_id": "會員編號", "customer_name": "會員姓名（虛構）", "gender": "性別：F、M，可能是空值",
        "birth_year": "出生年，可能是空值", "city": "居住縣市", "signup_date": "加入會員的日期",
        "email": "Email，可能是空值", "referrer_id": "推薦人的會員編號，沒有推薦人是空值",
    },
    "silver.orders": {
        "order_id": "訂單編號", "customer_id": "會員編號；非會員消費是空值", "store_id": "門市編號",
        "order_time": "下單時間", "channel": "通路：dine_in 內用、takeaway 外帶、delivery 外送",
        "payment_method": "付款方式：cash 現金、credit_card 信用卡、mobile_pay 行動支付",
        "status": "狀態：completed 已完成、refunded 已退款", "discount": "折扣金額",
        "total_amount": "實付金額 = 明細小計 − 折扣",
    },
    "silver.order_items": {
        "order_id": "訂單編號", "line_no": "明細序號", "product_id": "商品編號", "quantity": "數量",
        "unit_price": "當時的單價（可能和現在的售價不同）",
    },
    "gold.dws_store_sales_daily": {
        "sale_date": "日期", "store_id": "門市編號", "order_count": "已完成訂單數",
        "member_count": "來店會員數（不重複）", "revenue": "營收",
    },
    "gold.member_snapshot_monthly": {
        "snapshot_date": "快照日（每月最後一天）", "customer_id": "會員編號",
        "member_level": "當時的等級：regular 一般、silver 銀卡、gold 金卡", "points_balance": "當時的點數餘額",
    },
    "bronze.pos_orders_raw": {
        "order_no": "POS 單號", "member_no": "會員卡號，可能是空值或空字串", "store": "門市名稱（寫法不一致）",
        "order_ts": "下單時間（文字，格式不一致）", "channel": "通路（大小寫不一致）",
        "amount": "金額（文字，可能有 NT$ 或千分位）", "status": "狀態（寫法不一致）", "ingested_at": "匯入資料庫的時間",
    },
    "bronze.app_events_raw": {
        "event_id": "事件編號", "event_time": "事件時間（ISO 8601 文字，含時區）", "payload": "事件內容（JSON 字串）",
    },
}

OUT.mkdir(parents=True, exist_ok=True)
for old in list(OUT.glob("*.parquet")) + list(OUT.glob("*.csv")):
    old.unlink()
manifest = {"name": "島嶼咖啡", "version": 2, "tables": []}
for full, desc in DESCRIPTIONS.items():
    schema, table = full.split(".")
    path = OUT / f"{full}.csv"
    # CSV：DuckDB 內建就能讀，不用額外下載擴充套件；讀者也能直接用 Excel 打開。
    # NULL 寫成空白，空字串寫成 ""，讀回來時才分得出兩者。
    con.execute(f"COPY {full} TO '{path}' (FORMAT csv, HEADER true)")
    n = con.execute(f"SELECT COUNT(*) FROM {full}").fetchone()[0]
    cols = con.execute(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = ? AND table_name = ? ORDER BY ordinal_position",
        [schema, table],
    ).fetchall()
    manifest["tables"].append(
        dict(schema=schema, table=table, file=path.name, rows=n, description=desc,
             columns=[dict(name=c, type=t, description=COLUMN_DOCS[full][c]) for c, t in cols])
    )
    print(f"{full:32s} {n:>7,d} rows  {path.stat().st_size/1024:7.1f} KB")

(OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("寫入", OUT / "manifest.json")

# ---------------------------------------------------------------------------
# Databricks 建表腳本：上傳 CSV 到 Volume 之後，在 Databricks SQL 編輯器執行
# （型別對照、CSV 選項都用 PySpark 驗證過：筆數、各欄 NULL 數和 DuckDB 一致）
# ---------------------------------------------------------------------------
SPARK_TYPE = {"INTEGER": "INT", "BIGINT": "BIGINT", "VARCHAR": "STRING", "DATE": "DATE",
              "TIMESTAMP": "TIMESTAMP", "BOOLEAN": "BOOLEAN", "DOUBLE": "DOUBLE"}
lines = [
    "-- =============================================================",
    "-- 島嶼咖啡練習資料：Databricks 建表腳本",
    "-- 產生方式：scripts/sql-dataset/build.py（請勿手動修改）",
    "--",
    "-- 使用前：",
    "--   1. 先執行：CREATE VOLUME IF NOT EXISTS workspace.default.cafe_raw;",
    "--   2. 把 9 個 CSV 檔上傳到這個 Volume（檔名不要改）",
    "--   3. 在 SQL 編輯器執行整份腳本",
    "-- 如果你的 catalog 不叫 workspace，把腳本裡所有的 workspace 換成你的 catalog 名稱。",
    "-- =============================================================",
    "",
    "USE CATALOG workspace;",
    "",
]
for sc in ["bronze", "silver", "gold", "sandbox"]:
    lines.append(f"CREATE SCHEMA IF NOT EXISTS {sc};")
lines.append("")
for t in manifest["tables"]:
    schema_ddl = ", ".join(f"{c['name']} {SPARK_TYPE[c['type']]}" for c in t["columns"])
    lines += [
        f"-- {t['description']}",
        f"CREATE OR REPLACE TABLE {t['schema']}.{t['table']} AS",
        "SELECT * FROM read_files(",
        f"  '/Volumes/workspace/default/cafe_raw/{t['file']}',",
        "  format    => 'csv',",
        "  header    => true,",
        "  escape    => '\"',        -- 文字裡的雙引號用 \"\" 表示",
        "  nullValue => '\\\\N',     -- 讓空字串 '' 和 NULL 分得開（\\N 不會出現在資料裡）",
        f"  schema    => '{schema_ddl}'",
        ");",
        "",
    ]
lines.append("-- 檢查：每張表的筆數都要和 expected 一樣")
checks = [f"SELECT '{t['schema']}.{t['table']}' AS table_name, COUNT(*) AS row_count, {t['rows']} AS expected FROM {t['schema']}.{t['table']}"
          for t in manifest["tables"]]
lines.append("\nUNION ALL\n".join(checks) + ";")
(OUT / "databricks-setup.sql").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("寫入", OUT / "databricks-setup.sql")

# 檢查：用網頁上同樣的方式讀回 CSV，內容必須和原本完全一樣
for t in manifest["tables"]:
    full = f"{t['schema']}.{t['table']}"
    types = ", ".join(f"'{c['name']}': '{c['type']}'" for c in t["columns"])
    back = f"read_csv('{OUT / t['file']}', header = true, columns = {{{types}}}, allow_quoted_nulls = false)"
    diff = con.execute(f"SELECT COUNT(*) FROM ((SELECT * FROM {full} EXCEPT ALL SELECT * FROM {back}) UNION ALL (SELECT * FROM {back} EXCEPT ALL SELECT * FROM {full}))").fetchone()[0]
    assert diff == 0, f"{full} 讀回來不一致：{diff} 列"
print("CSV 讀回檢查通過")
