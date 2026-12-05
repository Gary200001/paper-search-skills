# paper-search-skills

可追溯、節省模型額度的文獻搜尋與鈣鈦礦示意圖配色流程。

| Skill | 用途 |
| --- | --- |
| [gemini-web-research](gemini-web-research/SKILL.md) | Gemini 批次回傳候選，主控核對出版社來源；全文精讀按需執行 |
| [litsearch-openalex-semantic-scholar](litsearch-openalex-semantic-scholar/SKILL.md) | 免費學術 API 檢索、去重、related 與 DOI verify |
| [chatgpt-web-literature-search](chatgpt-web-literature-search/SKILL.md) | 指定的網頁搜尋，以及選用的跨文獻綜合分析 |
| [perovskite-figure-color](perovskite-figure-color/SKILL.md) | 六圖批次挑選、來源索引、精確取樣、材料色與3D渲染驗收 |
| [候選原圖索引](perovskite-figure-color/references/candidates.md) | 已核對圖說/連結、尚未選定的公開來源 |
| [litsearch 工具](litsearch/README.md) | Python 安裝與命令說明 |

## 預設流程
廣泛搜尋（不限制 OA）→ DOI 去重 → Gemini 按需讀文獻/整理 → 出版社來源核對與 litsearch verify。只有寫作、實驗規劃或跨文獻比較才加入主控綜合分析。尊重使用者既有機構授權，不將登入與存取紀錄公開。

圖像任務：先批次選圖，再取得原圖、精確取色及渲染測試。IF 範圍按任務設定，以官方來源和明確年份核對；不能只憑知名度，也不能以期刊指標取代圖片品質。

## 已測範圍
- Gemini 網頁簡化為只找六篇題名/DOI/連結後可回傳候選。
- 候選可在出版社正式頁核對題名、圖說和原圖網址。
- 未驗收：CLI 授權、完整 PDF 多模態閱讀、當前環境 litsearch API、精確取色和最終3D材質。不得把這些寫成已成功。
- 公開範例未包含論文原圖、個人選圖偏好、帳號或登入紀錄。

每篇引用附 DOI，提醒 `python3 -m litsearch verify <DOI...>`。網頁模型回覆只作候選，圖像未看到就標明，未取樣就不填精確 HEX。
