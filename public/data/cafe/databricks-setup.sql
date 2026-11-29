-- =============================================================
-- 島嶼咖啡練習資料：Databricks 建表腳本
-- 產生方式：scripts/sql-dataset/build.py（請勿手動修改）
--
-- 使用前：
--   1. 先執行：CREATE VOLUME IF NOT EXISTS workspace.default.cafe_raw;
--   2. 把 9 個 CSV 檔上傳到這個 Volume（檔名不要改）
--   3. 在 SQL 編輯器執行整份腳本
-- 如果你的 catalog 不叫 workspace，把腳本裡所有的 workspace 換成你的 catalog 名稱。
-- =============================================================

USE CATALOG workspace;

CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
CREATE SCHEMA IF NOT EXISTS sandbox;

-- 門市：每間店一列
CREATE OR REPLACE TABLE silver.stores AS
SELECT * FROM read_files(
  '/Volumes/workspace/default/cafe_raw/silver.stores.csv',
  format    => 'csv',
  header    => true,
  escape    => '"',        -- 文字裡的雙引號用 "" 表示
  nullValue => '\\N',     -- 讓空字串 '' 和 NULL 分得開（\N 不會出現在資料裡）
  schema    => 'store_id INT, store_name STRING, city STRING, region STRING, opened_on DATE, seats INT'
);

-- 商品：每個品項一列，price 是目前售價
CREATE OR REPLACE TABLE silver.products AS
SELECT * FROM read_files(
  '/Volumes/workspace/default/cafe_raw/silver.products.csv',
  format    => 'csv',
  header    => true,
  escape    => '"',        -- 文字裡的雙引號用 "" 表示
  nullValue => '\\N',     -- 讓空字串 '' 和 NULL 分得開（\N 不會出現在資料裡）
  schema    => 'product_id INT, product_name STRING, category STRING, price INT, launched_on DATE, is_active BOOLEAN'
);

-- 會員：每位會員一列
CREATE OR REPLACE TABLE silver.customers AS
SELECT * FROM read_files(
  '/Volumes/workspace/default/cafe_raw/silver.customers.csv',
  format    => 'csv',
  header    => true,
  escape    => '"',        -- 文字裡的雙引號用 "" 表示
  nullValue => '\\N',     -- 讓空字串 '' 和 NULL 分得開（\N 不會出現在資料裡）
  schema    => 'customer_id INT, customer_name STRING, gender STRING, birth_year INT, city STRING, signup_date DATE, email STRING, referrer_id INT'
);

-- 訂單：每張訂單一列（customer_id 為空代表非會員）
CREATE OR REPLACE TABLE silver.orders AS
SELECT * FROM read_files(
  '/Volumes/workspace/default/cafe_raw/silver.orders.csv',
  format    => 'csv',
  header    => true,
  escape    => '"',        -- 文字裡的雙引號用 "" 表示
  nullValue => '\\N',     -- 讓空字串 '' 和 NULL 分得開（\N 不會出現在資料裡）
  schema    => 'order_id INT, customer_id INT, store_id INT, order_time TIMESTAMP, channel STRING, payment_method STRING, status STRING, discount INT, total_amount INT'
);

-- 訂單明細：每張訂單的每個品項一列
CREATE OR REPLACE TABLE silver.order_items AS
SELECT * FROM read_files(
  '/Volumes/workspace/default/cafe_raw/silver.order_items.csv',
  format    => 'csv',
  header    => true,
  escape    => '"',        -- 文字裡的雙引號用 "" 表示
  nullValue => '\\N',     -- 讓空字串 '' 和 NULL 分得開（\N 不會出現在資料裡）
  schema    => 'order_id INT, line_no INT, product_id INT, quantity INT, unit_price INT'
);

-- 門市每日營收（天級表）：門市 × 日一列，只算已完成訂單
CREATE OR REPLACE TABLE gold.dws_store_sales_daily AS
SELECT * FROM read_files(
  '/Volumes/workspace/default/cafe_raw/gold.dws_store_sales_daily.csv',
  format    => 'csv',
  header    => true,
  escape    => '"',        -- 文字裡的雙引號用 "" 表示
  nullValue => '\\N',     -- 讓空字串 '' 和 NULL 分得開（\N 不會出現在資料裡）
  schema    => 'sale_date DATE, store_id INT, order_count INT, member_count INT, revenue INT'
);

-- 會員月底快照（快照表）：月底 × 會員一列
CREATE OR REPLACE TABLE gold.member_snapshot_monthly AS
SELECT * FROM read_files(
  '/Volumes/workspace/default/cafe_raw/gold.member_snapshot_monthly.csv',
  format    => 'csv',
  header    => true,
  escape    => '"',        -- 文字裡的雙引號用 "" 表示
  nullValue => '\\N',     -- 讓空字串 '' 和 NULL 分得開（\N 不會出現在資料裡）
  schema    => 'snapshot_date DATE, customer_id INT, member_level STRING, points_balance INT'
);

-- POS 原始訂單（2025 Q4）：未清理，有重複與格式不一致
CREATE OR REPLACE TABLE bronze.pos_orders_raw AS
SELECT * FROM read_files(
  '/Volumes/workspace/default/cafe_raw/bronze.pos_orders_raw.csv',
  format    => 'csv',
  header    => true,
  escape    => '"',        -- 文字裡的雙引號用 "" 表示
  nullValue => '\\N',     -- 讓空字串 '' 和 NULL 分得開（\N 不會出現在資料裡）
  schema    => 'order_no STRING, member_no STRING, store STRING, order_ts STRING, channel STRING, amount STRING, status STRING, ingested_at TIMESTAMP'
);

-- App 原始事件（2025-12）：payload 是 JSON 字串
CREATE OR REPLACE TABLE bronze.app_events_raw AS
SELECT * FROM read_files(
  '/Volumes/workspace/default/cafe_raw/bronze.app_events_raw.csv',
  format    => 'csv',
  header    => true,
  escape    => '"',        -- 文字裡的雙引號用 "" 表示
  nullValue => '\\N',     -- 讓空字串 '' 和 NULL 分得開（\N 不會出現在資料裡）
  schema    => 'event_id STRING, event_time STRING, payload STRING'
);

-- 檢查：每張表的筆數都要和 expected 一樣
SELECT 'silver.stores' AS table_name, COUNT(*) AS row_count, 6 AS expected FROM silver.stores
UNION ALL
SELECT 'silver.products' AS table_name, COUNT(*) AS row_count, 20 AS expected FROM silver.products
UNION ALL
SELECT 'silver.customers' AS table_name, COUNT(*) AS row_count, 400 AS expected FROM silver.customers
UNION ALL
SELECT 'silver.orders' AS table_name, COUNT(*) AS row_count, 22207 AS expected FROM silver.orders
UNION ALL
SELECT 'silver.order_items' AS table_name, COUNT(*) AS row_count, 40275 AS expected FROM silver.order_items
UNION ALL
SELECT 'gold.dws_store_sales_daily' AS table_name, COUNT(*) AS row_count, 3839 AS expected FROM gold.dws_store_sales_daily
UNION ALL
SELECT 'gold.member_snapshot_monthly' AS table_name, COUNT(*) AS row_count, 5409 AS expected FROM gold.member_snapshot_monthly
UNION ALL
SELECT 'bronze.pos_orders_raw' AS table_name, COUNT(*) AS row_count, 3307 AS expected FROM bronze.pos_orders_raw
UNION ALL
SELECT 'bronze.app_events_raw' AS table_name, COUNT(*) AS row_count, 1500 AS expected FROM bronze.app_events_raw;
