// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

// GitHub 帳號名稱：換帳號時只要改這一行
const GITHUB_USER = 'evanlin-data';
const REPO = 'learning-notes';

export default defineConfig({
	site: `https://${GITHUB_USER}.github.io`,
	base: `/${REPO}`,
	// AI Agent 路線重排時改過網址，舊網址自動轉到新頁面
	redirects: {
		'/ai-agent/rag-memory': `/${REPO}/ai-agent/rag/`,
		'/ai-agent/eval-safety': `/${REPO}/ai-agent/evals/`,
	},
	integrations: [
		starlight({
			title: '學習筆記',
			description: '給新手的繁體中文圖解教學：Git、GitHub、SQL、AI Agent。每篇都有圖解、可直接複製的指令或可在網頁上執行的程式、練習清單和小測驗。',
			favicon: '/favicon.svg',
			defaultLocale: 'root',
			locales: {
				root: { label: '繁體中文', lang: 'zh-TW' },
			},
			social: [
				{ icon: 'github', label: 'GitHub', href: `https://github.com/${GITHUB_USER}/${REPO}` },
			],
			editLink: {
				baseUrl: `https://github.com/${GITHUB_USER}/${REPO}/edit/main/`,
			},
			lastUpdated: true,
			customCss: ['./src/styles/custom.css'],
			head: [
				{
					// 網址少了結尾的 / 時自動補上（例如 npm run dev 印出的 http://localhost:4321/learning-notes）。
					// 頁面裡的連結都是相對路徑，少了 / 會被瀏覽器解讀成上一層資料夾，點了就 404。
					tag: 'script',
					content:
						"if(!location.pathname.endsWith('/')&&!/\\.[a-z0-9]+$/i.test(location.pathname))location.replace(location.pathname+'/'+location.search+location.hash)",
				},
			],
			sidebar: [
				{
					label: 'Git & GitHub',
					items: [
						{ label: 'Git & GitHub 從零開始', slug: 'git/basics' },
						{ label: 'Git Guides 重點整理', slug: 'git/guides' },
					],
				},
				{
					label: 'SQL 從零到實戰',
					items: [
						{ label: '路線總覽', slug: 'sql' },
						{ label: '練習資料集：島嶼咖啡', slug: 'sql/dataset' },
						{ label: '1 開始之前', slug: 'sql/getting-started' },
						{ label: '2 基礎查詢', slug: 'sql/basic-query' },
						{ label: '3 彙總與分組', slug: 'sql/aggregation' },
						{ label: '4 多表查詢', slug: 'sql/joins' },
						{ label: '5 CTE 與視窗函數', slug: 'sql/advanced' },
						{ label: '6 認識資料倉儲', slug: 'sql/warehouse' },
						{ label: '7 取數思維', slug: 'sql/thinking' },
						{ label: '8 資料清理', slug: 'sql/cleaning' },
						{ label: '9 建立與修改資料', slug: 'sql/ddl-dml' },
						{ label: '10 效能與好的寫法', slug: 'sql/performance' },
						{ label: '11 BI 實戰', slug: 'sql/bi-cases' },
						{ label: '12 速查表與面試題', slug: 'sql/cheatsheet' },
						{ label: '延伸：在 Databricks 上練習', slug: 'sql/databricks' },
					],
				},
				{
					label: 'AI Agent 學習路線',
					items: [
						{ label: '路線總覽', slug: 'ai-agent' },
						{ label: '0 起點：Agent 是什麼', slug: 'ai-agent/what-is-agent' },
						{ label: '1 LLM 與 Prompt', slug: 'ai-agent/llm-prompt' },
						{ label: '2 用程式叫 AI', slug: 'ai-agent/api' },
						{ label: '3 結構化輸出與錯誤處理', slug: 'ai-agent/structured-output' },
						{ label: '4 Tool Use', slug: 'ai-agent/tool-use' },
						{ label: '5 Agent Loop', slug: 'ai-agent/agent-loop' },
						{ label: '6 讓 Agent 寫程式', slug: 'ai-agent/code-execution' },
						{ label: '7 Workflow 模式', slug: 'ai-agent/workflows' },
						{ label: '8 規劃 Planning', slug: 'ai-agent/planning' },
						{ label: '9 MCP', slug: 'ai-agent/mcp' },
						{ label: '10 Skills 與 Claude Code', slug: 'ai-agent/skills' },
						{ label: '11 RAG', slug: 'ai-agent/rag' },
						{ label: '12 記憶與 Context', slug: 'ai-agent/memory-context' },
						{ label: '13 評估', slug: 'ai-agent/evals' },
						{ label: '14 安全與成本', slug: 'ai-agent/safety-cost' },
						{ label: '15 上線與監控', slug: 'ai-agent/production' },
						{ label: '16 多 Agent 與 Agent SDK', slug: 'ai-agent/multi-agent' },
						{ label: '17 畢業專案', slug: 'ai-agent/capstone' },
						{ label: '18 總結與面試題', slug: 'ai-agent/wrap-up' },
					],
				},
			],
		}),
	],
});
