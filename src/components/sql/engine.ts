/**
 * 在瀏覽器裡跑 SQL 的引擎（DuckDB-WASM）。
 *
 * - 整個頁面共用一個資料庫，第一次按「執行」時才載入，不會拖慢頁面。
 * - DuckDB 的 wasm 檔從 jsDelivr CDN 下載（約 7 MB，瀏覽器會快取）。
 * - 練習資料在 public/data/cafe/（CSV），由 scripts/sql-dataset/build.py 產生。
 *   用 CSV 而不用 Parquet，是因為 DuckDB-WASM 讀 Parquet 要另外下載擴充套件。
 * - 預設搜尋路徑是 silver，所以 `FROM orders` 等於 `FROM silver.orders`。
 * - 另外有一個空的 sandbox schema，第 9 章讓讀者在裡面建表、改資料；重新整理頁面就會恢復原狀。
 */
import type { AsyncDuckDB, AsyncDuckDBConnection } from '@duckdb/duckdb-wasm';

export interface QueryResult {
	columns: { name: string; type: string; numeric: boolean }[];
	rows: unknown[][];
	totalRows: number;
	ms: number;
}

interface Manifest {
	tables: { schema: string; table: string; file: string; columns: { name: string; type: string }[] }[];
}

const DATA_URL = `${import.meta.env.BASE_URL.replace(/\/$/, '')}/data/cafe/`;
export const MAX_ROWS = 500;

let ready: Promise<AsyncDuckDBConnection> | null = null;
const listeners = new Set<(msg: string) => void>();

/** 訂閱載入進度（顯示在每個執行框裡） */
export function onProgress(fn: (msg: string) => void) {
	listeners.add(fn);
	return () => listeners.delete(fn);
}
const progress = (msg: string) => listeners.forEach((fn) => fn(msg));

async function boot(): Promise<AsyncDuckDBConnection> {
	progress('載入 SQL 引擎中…（第一次約需幾秒）');
	const duckdb = await import('@duckdb/duckdb-wasm');
	const bundle = await duckdb.selectBundle(duckdb.getJsDelivrBundles());
	// Worker 不能直接跨網域載入，包一層 Blob 再 importScripts
	const workerUrl = URL.createObjectURL(
		new Blob([`importScripts("${bundle.mainWorker}");`], { type: 'text/javascript' }),
	);
	const worker = new Worker(workerUrl);
	const db: AsyncDuckDB = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), worker);
	await db.instantiate(bundle.mainModule, bundle.pthreadWorker);
	URL.revokeObjectURL(workerUrl);
	await db.open({
		query: { castBigIntToDouble: true, castDecimalToDouble: true },
	});
	const conn = await db.connect();

	progress('載入練習資料中…');
	const manifest: Manifest = await fetch(DATA_URL + 'manifest.json').then((r) => {
		if (!r.ok) throw new Error(`讀不到資料集（HTTP ${r.status}）`);
		return r.json();
	});
	await conn.query(`ATTACH ':memory:' AS cafe; USE cafe;`);
	const schemas = [...new Set(manifest.tables.map((t) => t.schema))];
	for (const s of [...schemas, 'sandbox']) await conn.query(`CREATE SCHEMA IF NOT EXISTS ${s}`); // sandbox：讓讀者自由建表、改資料
	await Promise.all(
		manifest.tables.map(async (t) => {
			const buf = new Uint8Array(await (await fetch(DATA_URL + t.file)).arrayBuffer());
			await db.registerFileBuffer(t.file, buf);
		}),
	);
	for (const t of manifest.tables) {
		// 欄位型別照 manifest 指定，不讓 DuckDB 自己猜；allow_quoted_nulls = false 才分得出空字串和 NULL
		const types = t.columns.map((c) => `'${c.name}': '${c.type}'`).join(', ');
		await conn.query(
			`CREATE OR REPLACE TABLE ${t.schema}.${t.table} AS SELECT * FROM read_csv('${t.file}', header = true, columns = {${types}}, allow_quoted_nulls = false)`,
		);
	}
	await conn.query(`SET search_path = 'cafe.silver,cafe.gold,cafe.bronze,cafe.main'`);
	progress('');
	return conn;
}

export function getConnection() {
	if (!ready) {
		ready = boot().catch((e) => {
			ready = null; // 失敗了下次按執行可以重試
			throw e;
		});
	}
	return ready;
}

/** 把 Arrow 的值轉成適合顯示在表格裡的值 */
function convert(v: unknown, typeName: string): unknown {
	if (v === null || v === undefined) return null;
	if (typeof v === 'bigint') return Number(v);
	if (typeName.startsWith('Date') || typeName.startsWith('Timestamp')) {
		const d = new Date(Number(v));
		const iso = d.toISOString(); // DuckDB 的 TIMESTAMP 沒有時區，用 UTC 顯示才不會被瀏覽器時區偏移
		if (typeName.startsWith('Date')) return iso.slice(0, 10);
		return iso.slice(0, 19).replace('T', ' ');
	}
	if (v instanceof Uint8Array) return `<${v.length} bytes>`;
	if (typeof v === 'object') {
		const j = (v as { toJSON?: () => unknown }).toJSON?.() ?? v;
		return JSON.stringify(j, (_k, x) => (typeof x === 'bigint' ? Number(x) : x));
	}
	return v;
}

/** 依分號切開多句 SQL（略過字串、識別字和註解裡的分號） */
export function splitStatements(sql: string): string[] {
	const out: string[] = [];
	let cur = '';
	let i = 0;
	while (i < sql.length) {
		const c = sql[i];
		const two = sql.slice(i, i + 2);
		if (two === '--') {
			const end = sql.indexOf('\n', i);
			const stop = end === -1 ? sql.length : end;
			cur += sql.slice(i, stop);
			i = stop;
		} else if (two === '/*') {
			const end = sql.indexOf('*/', i + 2);
			const stop = end === -1 ? sql.length : end + 2;
			cur += sql.slice(i, stop);
			i = stop;
		} else if (c === "'" || c === '"') {
			let j = i + 1;
			while (j < sql.length) {
				if (sql[j] === c && sql[j + 1] === c) j += 2;
				else if (sql[j] === c) break;
				else j++;
			}
			cur += sql.slice(i, j + 1);
			i = j + 1;
		} else if (c === ';') {
			out.push(cur);
			cur = '';
			i++;
		} else {
			cur += c;
			i++;
		}
	}
	out.push(cur);
	// 只剩註解或空白的片段不用執行
	return out.filter((x) => x.replace(/--[^\n]*|\/\*[\s\S]*?\*\//g, '').trim() !== '');
}

export async function runQuery(sql: string): Promise<QueryResult> {
	const conn = await getConnection();
	const statements = splitStatements(sql);
	if (statements.length === 0) throw new Error('EMPTY');
	const t0 = performance.now();
	let table = await conn.query(statements[0]);
	for (const st of statements.slice(1)) table = await conn.query(st);
	// 時間間隔、時間、清單、結構這些型別，Arrow 轉出來很難讀，改請 DuckDB 自己轉成文字再顯示一次
	const last = statements[statements.length - 1].trim();
	const awkward = table.schema.fields
		.filter((f) => /^(Interval|Time|Duration|List|Struct|Map|FixedSizeList|Union)|Timestamp<\w+, /.test(String(f.type)))
		.map((f) => f.name);
	const names = table.schema.fields.map((f) => f.name);
	if (awkward.length && new Set(names).size === names.length && /^(\(|select|with|from|values|table)\b/i.test(last)) {
		const repl = awkward.map((n) => `CAST("${n.replace(/"/g, '""')}" AS VARCHAR) AS "${n.replace(/"/g, '""')}"`).join(', ');
		try {
			table = await conn.query(`SELECT * REPLACE (${repl}) FROM (${last.replace(/;\s*$/, '')}) AS _q`);
		} catch {
			/* 包不起來就用原本的結果 */
		}
	}
	const ms = performance.now() - t0;
	const fields = table.schema.fields;
	const columns = fields.map((f) => {
		const type = String(f.type);
		return { name: f.name, type, numeric: /^(Int|Uint|Float|Decimal)/.test(type) };
	});
	const n = Math.min(table.numRows, MAX_ROWS);
	const vectors = fields.map((_f, i) => table.getChildAt(i)!);
	const rows: unknown[][] = [];
	for (let r = 0; r < n; r++) rows.push(vectors.map((vec, i) => convert(vec.get(r), columns[i].type)));
	return { columns, rows, totalRows: table.numRows, ms };
}

/** 把 DuckDB 的英文錯誤翻成新手看得懂的提示 */
export function explainError(message: string): string | null {
	const m = message;
	if (m === 'EMPTY') return '編輯器裡還沒有 SQL，寫一句再按執行。';
	let x: RegExpMatchArray | null;
	if ((x = m.match(/Table with name (\S+) does not exist/i)))
		return `找不到資料表 ${x[1]}。檢查表名的拼字，可以用的表請看「練習資料集」那一頁。`;
	if ((x = m.match(/Referenced column "?([^"\s]+)"? not found/i)))
		return `找不到欄位 ${x[1]}。檢查欄位名稱的拼字，或確認它真的在你 FROM 的那張表裡。`;
	if (/must appear in the GROUP BY clause|must be part of an aggregate/i.test(m))
		return '用了 GROUP BY 時，SELECT 裡的欄位要嘛出現在 GROUP BY，要嘛包在彙總函數（SUM、COUNT…）裡。';
	if (/syntax error at or near "(\S+)"/i.test(m))
		return `語法錯誤，問題出在 ${m.match(/syntax error at or near "(\S+)"/i)![1]} 附近。常見原因：少了逗號、多了逗號、關鍵字拼錯、引號沒有成對。`;
	if (/syntax error at end of input/i.test(m)) return '語法錯誤：SQL 好像沒寫完，檢查括號和引號是不是都有成對。';
	if (/Could not convert string/i.test(m)) return '型別轉換失敗：有文字沒辦法轉成數字或日期。';
	if (/Ambiguous reference to column name/i.test(m))
		return '欄位名稱不明確：好幾張表都有這個欄位，要在前面加上表名或別名，例如 o.store_id。';
	if (/Cannot compare values of type/i.test(m)) return '型別不一致，不能直接比較。例如拿文字和數字比，要先用 CAST 轉型。';
	if (/WHERE clause cannot contain aggregates|aggregate functions are not allowed in WHERE/i.test(m))
		return 'WHERE 裡不能用彙總函數。要篩選彙總後的結果，請用 HAVING。';
	if (/signature mismatch|table index is out of bounds|extension|Failed to fetch|NetworkError/i.test(m))
		return '這段 SQL 需要瀏覽器另外下載 DuckDB 的擴充套件（例如 JSON），但下載失敗了，可能是網路擋住了 duckdb.org。換個網路再試，或在自己電腦上安裝 DuckDB 執行。';
	if (/Duplicate key .* violates primary key constraint/i.test(m))
		return '違反主鍵限制：這個 key 已經存在了，主鍵不能重複。';
	if (/NOT NULL constraint failed/i.test(m)) return '違反 NOT NULL 限制：這個欄位不能是空值。';
	if (/CHECK constraint failed/i.test(m)) return '違反 CHECK 限制：資料不符合建表時設定的條件。';
	if (/already exists/i.test(m)) return '這個名字已經存在了。要覆蓋的話用 CREATE OR REPLACE，或先 DROP。';
	return null;
}
