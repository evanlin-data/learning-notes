/**
 * SqlPlayground 的瀏覽器端程式：掛上 CodeMirror 編輯器、執行 SQL、畫結果表、檢查練習題答案。
 */
import { EditorView, basicSetup } from 'codemirror';
import { keymap } from '@codemirror/view';
import { Prec } from '@codemirror/state';
import { sql, PostgreSQL } from '@codemirror/lang-sql';
import { HighlightStyle, syntaxHighlighting } from '@codemirror/language';
import { tags as t } from '@lezer/highlight';
import manifest from '../../../public/data/cafe/manifest.json';
import { runQuery, onProgress, explainError, MAX_ROWS, type QueryResult } from './engine';

const SOLVED_PREFIX = 'ln:sql:';

// 自動完成用的資料表結構：silver 是預設 schema，可以不寫 silver.
const schema: Record<string, Record<string, string[]>> = {};
for (const tb of manifest.tables) {
	(schema[tb.schema] ??= {})[tb.table] = tb.columns.map((c) => c.name);
}

const highlight = HighlightStyle.define([
	{ tag: [t.keyword, t.operatorKeyword, t.modifier], color: 'var(--sqlpg-kw)', fontWeight: '600' },
	{ tag: [t.function(t.variableName), t.standard(t.name), t.typeName], color: 'var(--sqlpg-fn)' },
	{ tag: [t.string, t.special(t.string)], color: 'var(--sqlpg-str)' },
	{ tag: [t.number, t.bool, t.null], color: 'var(--sqlpg-num)' },
	{ tag: [t.comment, t.lineComment, t.blockComment], color: 'var(--sqlpg-cmt)', fontStyle: 'italic' },
]);

const theme = EditorView.theme({
	'&': { backgroundColor: 'var(--sqlpg-bg)', color: 'var(--sqlpg-fg)' },
	'.cm-content': { fontFamily: 'var(--sl-font-mono)', lineHeight: '1.6', padding: '10px 0', caretColor: 'var(--sqlpg-fg)' },
	'.cm-gutters': { backgroundColor: 'var(--sqlpg-bg)', color: 'var(--sqlpg-gutter)', border: 'none' },
	'.cm-activeLine, .cm-activeLineGutter': { backgroundColor: 'transparent' },
	'&.cm-focused .cm-activeLine': { backgroundColor: 'color-mix(in srgb, var(--sqlpg-sel) 45%, transparent)' },
	'&.cm-focused': { outline: 'none' },
	'.cm-selectionBackground, &.cm-focused .cm-selectionBackground, ::selection': {
		backgroundColor: 'var(--sqlpg-sel) !important',
	},
	'.cm-cursor': { borderLeftColor: 'var(--sqlpg-fg)' },
	'.cm-tooltip': { backgroundColor: 'var(--sl-color-bg)', border: '1px solid var(--sl-color-gray-5)' },
	'.cm-tooltip-autocomplete > ul > li[aria-selected]': { backgroundColor: 'var(--sl-color-accent)', color: '#fff' },
	'.cm-scroller': { maxHeight: '420px' },
});

const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!);

function renderTable(res: QueryResult): string {
	if (res.columns.length === 0) return `<p class="sqlpg-msg">執行成功（沒有回傳資料）。</p>`;
	const head = res.columns
		.map((c) => `<th class="${c.numeric ? 'num' : ''}">${esc(c.name)}</th>`)
		.join('');
	const body = res.rows
		.map(
			(r) =>
				'<tr>' +
				r
					.map((v, i) =>
						v === null
							? '<td class="null">NULL</td>'
							: String(v).includes('\n')
								? `<td class="pre">${esc(String(v))}</td>` // 多行文字（例如 EXPLAIN 的執行計畫）完整顯示
								: `<td class="${res.columns[i].numeric ? 'num' : ''}" title="${esc(String(v))}">${esc(String(v))}</td>`,
					)
					.join('') +
				'</tr>',
		)
		.join('');
	const more = res.totalRows > MAX_ROWS ? `，只顯示前 ${MAX_ROWS} 列` : '';
	return `<div class="sqlpg-table-wrap"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>
<p class="sqlpg-foot">共 ${res.totalRows.toLocaleString()} 列${more}・${res.ms < 1 ? '<1' : Math.round(res.ms)} ms</p>`;
}

function renderError(e: unknown): string {
	const msg = e instanceof Error ? e.message : String(e);
	const hint = explainError(msg);
	const detail = msg === 'EMPTY' ? '' : `<code>${esc(msg)}</code>`;
	return `<div class="sqlpg-err">❌ ${hint ? esc(hint) : '執行失敗。'}${detail}</div>`;
}

/** 比對時把數字統一到小數 6 位，避免浮點數誤差 */
const norm = (v: unknown) => (typeof v === 'number' ? Number(v.toFixed(6)) : v);
const rowKey = (r: unknown[]) => JSON.stringify(r.map(norm));

function compare(mine: QueryResult, ans: QueryResult, ordered: boolean): { ok: boolean; msg: string } {
	if (mine.columns.length !== ans.columns.length)
		return { ok: false, msg: `欄位數不一樣：你的結果有 ${mine.columns.length} 個欄位，答案有 ${ans.columns.length} 個。檢查 SELECT 選了哪些欄位。` };
	if (mine.totalRows !== ans.totalRows)
		return { ok: false, msg: `列數不一樣：你的結果有 ${mine.totalRows} 列，答案有 ${ans.totalRows} 列。檢查篩選條件（WHERE）或去重。` };
	const a = mine.rows.map(rowKey);
	const b = ans.rows.map(rowKey);
	if (ordered) {
		if (a.every((k, i) => k === b[i])) return { ok: true, msg: '' };
		const sameSet = [...a].sort().join('\n') === [...b].sort().join('\n');
		return {
			ok: false,
			msg: sameSet ? '資料都對了，但順序不一樣。檢查 ORDER BY 的欄位和方向（ASC／DESC）。' : '列數對了，但有些值不一樣。對照一下題目的條件和要顯示的欄位順序。',
		};
	}
	if ([...a].sort().join('\n') === [...b].sort().join('\n')) return { ok: true, msg: '' };
	return { ok: false, msg: '列數對了，但有些值不一樣。對照一下題目的條件和要顯示的欄位順序。' };
}

function mount(box: HTMLElement) {
	if (box.dataset.ready) return;
	box.dataset.ready = '1';
	const original = box.dataset.sql ?? '';
	const solution = box.dataset.solution;
	const ordered = box.dataset.ordered === '1';
	const id = box.dataset.id;
	const forbid = box.dataset.forbid ? new RegExp(box.dataset.forbid, 'i') : null;
	const forbidHint = box.dataset.forbidHint ?? '寫法不符合題目的要求。';
	const host = box.querySelector<HTMLElement>('.sqlpg-editor')!;
	const out = box.querySelector<HTMLElement>('.sqlpg-out')!;
	const status = box.querySelector<HTMLElement>('.sqlpg-status')!;
	const feedback = box.querySelector<HTMLElement>('.sqlpg-feedback')!;
	const answer = box.querySelector<HTMLElement>('.sqlpg-answer')!;
	const solved = box.querySelector<HTMLElement>('.sqlpg-solved');
	const buttons = [...box.querySelectorAll<HTMLButtonElement>('button')];

	const markSolved = () => solved && (solved.hidden = false);
	if (id) {
		try {
			if (localStorage.getItem(SOLVED_PREFIX + id) === '1') markSolved();
		} catch {}
	}

	let busy = false;
	const run = async (check = false) => {
		if (busy) return;
		busy = true;
		buttons.forEach((b) => (b.disabled = true));
		feedback.hidden = true;
		status.textContent = '執行中…';
		const off = onProgress((m) => (status.textContent = m || '執行中…'));
		try {
			const res = await runQuery(view.state.doc.toString());
			out.innerHTML = renderTable(res);
			out.hidden = false;
			status.textContent = '';
			if (check && solution) {
				const ans = await runQuery(solution);
				const code = view.state.doc.toString().replace(/--[^\n]*/g, ''); // 註解裡的字不算
				const r = forbid && forbid.test(code) ? { ok: false, msg: forbidHint } : compare(res, ans, ordered);
				feedback.className = 'sqlpg-feedback ' + (r.ok ? 'ok' : 'bad');
				feedback.textContent = r.ok ? '🎉 答對了！結果和答案完全一樣。' : '🤔 還差一點：' + r.msg;
				feedback.hidden = false;
				if (r.ok && id) {
					try {
						localStorage.setItem(SOLVED_PREFIX + id, '1');
					} catch {}
					markSolved();
				}
			}
		} catch (e) {
			out.innerHTML = renderError(e);
			out.hidden = false;
			status.textContent = '';
		} finally {
			off();
			busy = false;
			buttons.forEach((b) => (b.disabled = false));
		}
	};

	host.innerHTML = '';
	const view = new EditorView({
		parent: host,
		doc: original,
		extensions: [
			Prec.highest(
				keymap.of([
					{ key: 'Mod-Enter', run: () => (run(false), true) },
					{ key: 'Shift-Enter', run: () => (run(false), true) },
				]),
			),
			basicSetup,
			sql({ dialect: PostgreSQL, schema, defaultSchema: 'silver', upperCaseKeywords: true }),
			syntaxHighlighting(highlight),
			theme,
			EditorView.lineWrapping,
			EditorView.contentAttributes.of({ 'aria-label': 'SQL 編輯器' }),
		],
	});

	box.addEventListener('click', (ev) => {
		const act = (ev.target as HTMLElement).closest<HTMLButtonElement>('button[data-act]')?.dataset.act;
		if (!act) return;
		if (act === 'run') run(false);
		if (act === 'check') run(true);
		if (act === 'answer') answer.hidden = !answer.hidden;
		if (act === 'reset' || act === 'use-answer') {
			const text = act === 'reset' ? original : (solution ?? '');
			view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: text } });
			if (act === 'reset') {
				out.hidden = true;
				feedback.hidden = true;
			}
			view.focus();
		}
	});
}

export function mountAll() {
	document.querySelectorAll<HTMLElement>('[data-sqlpg]').forEach(mount);
}
