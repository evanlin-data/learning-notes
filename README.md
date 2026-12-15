# 學習筆記｜從零開始的圖解教學

給新手的繁體中文圖解教學，我每學一個新主題就整理一篇放上來。用 [Astro Starlight](https://starlight.astro.build/) 建置，部署在 GitHub Pages。

🌐 網站：https://evanlin-data.github.io/learning-notes/

## 目前的教學

| 主題 | 教學 | 程度 |
|---|---|---|
| Git & GitHub | Git & GitHub 從零開始 | 入門 |
| Git & GitHub | GitHub Git Guides 重點整理 | 複習 |
| SQL | SQL 從零到實戰（12 章＋練習資料集＋Databricks 延伸） | 入門到實務 |
| AI 與 Agent | AI Agent 學習路線（19 站，14 週） | 進階 |

每篇都有圖解、可一鍵複製的指令、進度清單和小測驗；SQL 教學還能直接在網頁上執行 SQL。進度只存在讀者自己的瀏覽器裡，不會上傳。

## 資料夾結構

```
learning-notes/
├── astro.config.mjs          網站設定：標題、側邊欄（新增頁面要在這裡登記）
├── src/
│   ├── content/docs/         ⭐ 所有文章都在這裡，一個 .mdx 檔就是一頁
│   │   ├── index.mdx         首頁
│   │   ├── git/
│   │   ├── sql/
│   │   └── ai-agent/
│   ├── components/           可重用元件：Quiz、Checklist、Diagram、SqlPlayground
│   ├── diagrams/             SVG 圖解
│   └── styles/custom.css     顏色和字體
├── public/                   原封不動複製到網站的檔案（favicon、SQL 練習資料 data/cafe/）
├── scripts/sql-dataset/      產生 SQL 練習資料的程式
└── .github/workflows/        push 之後自動部署的設定
```

## 在自己電腦上預覽

第一次需要安裝 Node.js（Mac：`brew install node`）。

```bash
npm install        # 只有第一次需要
npm run dev        # 打開 http://localhost:4321/learning-notes/ ，存檔就會自動更新
```

## 新增一篇教學

1. 在 `src/content/docs/` 底下建一個 `.mdx` 檔，例如 `sql/basics.mdx`。檔案路徑就是網址：`/sql/basics/`。
2. 檔案開頭寫標題和說明：
   ```mdx
   ---
   title: SQL 從零開始
   description: 一句話說明這篇在教什麼
   ---
   ```
3. 在 `astro.config.mjs` 的 `sidebar` 加上這一頁（新主題就新增一個群組）。
4. 在首頁 `src/content/docs/index.mdx` 加一張 `LinkCard`。
5. 本機 `npm run dev` 看過沒問題，就 commit、push，大約 1–2 分鐘後網站會自動更新。

### 可以用的元件

在 `.mdx` 檔案開頭 import 之後就能用（路徑依檔案位置調整 `../` 的數量）：

```mdx
import Quiz from '../../../components/Quiz.astro';
import Checklist from '../../../components/Checklist.astro';
import Diagram from '../../../components/Diagram.astro';

<Checklist id="sql-basics" items={['安裝好資料庫', '跑出第一個 <code>SELECT</code>']} />

<Quiz id="sql-basics" questions={[
  { q: '題目', options: ['選項 A', '選項 B'], answer: 1, explain: '解釋（answer 從 0 開始算）' },
]} />

<Diagram name="檔名不含-svg" caption="圖說" />
```

### SQL 教學專用元件

```mdx
import SqlPlayground from '../../../components/SqlPlayground.astro';
import SqlSchema from '../../../components/SqlSchema.astro';

{/* 可以執行的範例：多行 SQL 先寫成 export const（見下方說明） */}
export const q1 = `SELECT store_name, city
FROM stores
WHERE region = '北部';`;

<SqlPlayground sql={q1} />

{/* 練習題：有 solution 就會出現「檢查答案」；題目有要求排序時加 ordered */}
export const ex1 = `SELECT ... ORDER BY ...;`;

<SqlPlayground id="sql-ch3-ex1" ordered solution={ex1}>
題目文字，可以用 **Markdown**
</SqlPlayground>

{/* 列出練習資料集的所有表和欄位 */}
<SqlSchema />
```

- SQL 引擎是 [DuckDB-WASM](https://duckdb.org/docs/api/wasm/overview)，第一次按「執行」才從 jsDelivr 下載，在讀者的瀏覽器裡執行。
- 練習資料在 `public/data/cafe/`（CSV，另有給 Databricks 用的 `databricks-setup.sql`），用 `python scripts/sql-dataset/build.py` 產生（需要 `pip install duckdb`）。資料是固定亂數種子產生的，改了程式要重新檢查文章裡寫死的數字。
- **多行 SQL 一定要寫成 `export const`**，不要直接寫在 `sql={`...`}` 裡。Astro 7 的 Markdown 引擎會吃掉多行 JSX 屬性每行開頭的 2 個空白，縮排會亂掉；`export const` 是一般的 JavaScript，會原封不動保留。SQL 裡不要用反引號。
- 網頁上的資料庫預設先找 `silver` 這層，所以 `FROM orders` 等於 `FROM silver.orders`。

提示框用 Starlight 內建的語法：

```md
:::tip[標題]
內容
:::
```

可用的種類有 `note`、`tip`、`caution`、`danger`。

> `Checklist` 和 `Quiz` 的 `id` 必須全站唯一，改了 id 讀者的舊進度就會不見。

## 授權

- 文字與圖解：[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.zh-hant)，歡迎分享與改作，請註明出處。
- 程式碼範例：MIT License。
- 《GitHub Git Guides 重點整理》整理自 [GitHub Git Guides](https://github.com/git-guides)，原文版權屬於 GitHub。
