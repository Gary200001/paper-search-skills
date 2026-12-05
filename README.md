# paper-search-skills

學術文獻搜尋與精讀工具。預設採 **學校授權/VPN → 學校資料庫與 litsearch 廣搜 → 去重篩選 → Gemini 精讀並整理表格 → DOI 驗證**。只有寫論文、規劃實驗或跨文獻比較才加入 Codex/ChatGPT 綜合分析。

## 分工
| 工具/skill | 用途 |
| --- | --- |
| [litsearch-openalex-semantic-scholar](litsearch-openalex-semantic-scholar/SKILL.md) | OpenAlex/Semantic Scholar 候選、去重、相關文獻與 DOI 驗證；工具本身不呼叫 LLM |
| [gemini-web-research](gemini-web-research/SKILL.md) | 統一協作流程、Gemini/Antigravity 入口檢查、全文與示意圖精讀 |
| [chatgpt-web-literature-search](chatgpt-web-literature-search/SKILL.md) | 指定使用網頁搜尋時執行，或選用的查漏與證據綜合分析 |
| [litsearch 工具](litsearch/README.md) | Python 3.10+ 安裝、命令與設定說明 |

## 搜尋與學校授權
- 廣泛檢索包含訂閱期刊與 OA，不因付費牆排除候選；學校實際可用資料庫需現場確認。
- 優先沿用 Ivanti VPN、固定瀏覽器設定檔與既有工作階段。每批先測目標出版社的授權，僅在失效時要求使用者驗證；無法保證一天只登入一次。
- 搜尋 metadata 與全文取得分開記錄。CLI 不一定共用瀏覽器授權，也不能假設 VPN 會路由每個程序。
- 不保存或公開密碼、cookie、token、個人連絡資料與授權 PDF。
- 模型額度與計費以實際入口及方案為準；不將付費網頁訂閱視為免費 API 或無限 CLI。
- 遇到執行環境憑證權限錯誤，不將其直接解讀為使用者未登入。

## 命令
無法直接執行時，把命令交給具備 litsearch 的助理或使用者；讀取回傳 .md 後只依真實題名、摘要、DOI 分析。

```bash
python3 -m litsearch search 'perovskite solar cells' inverted interface --from-year 2021 --sources both --limit 30 --sort relevance --format all --out results/pin_interface
```

相關文獻用 `python3 -m litsearch related <DOI>`；每份交付提醒以 `python3 -m litsearch verify <DOI...>` 驗證，並比對題名/作者/年份。查不到、網路失敗與未驗證需分開。未要求補免費全文連結時不加 --oa；該選項用於 Unpaywall 連結補充，不是學校授權。

## 閱讀與交付
每篇列題名、作者、年份、期刊、DOI/出版社連結、相關性、閱讀範圍（metadata/摘要/全文）、全文狀態、驗證狀態、頁碼/圖號。沒看到圖片標「未看到圖」。DOI 存在不代表模型轉述已正確。

先重用既有 PDF 與閱讀結果，相關全文分批精讀。Gemini 直接產出一般搜尋表格；不例行請第二模型重做。若要論文論述或實驗規劃，再加入來源可追溯的綜合分析。

## 當前示意圖參考設定
- 2021–2026，倒置 p–i–n 鈣鈦礦元件堆疊及界面優先，涵蓋 SAM、PEDOT:PSS、C60、BCP。
- 優先 Nature/Science、Nature Energy、Nature Materials、Nature Nanotechnology；再看 Nature Communications、Science Advances、Joule、Energy & Environmental Science；補充 Advanced Materials、Advanced Energy Materials、ACS Energy Letters。
- 先廣搜再排序，不編造影響因子；科學表達與視覺品質決定是否採用。
- 實際看過圖後選 8–12 篇，記錄 DOI、圖號、造型、層厚、配色、材質與光影。配色規範須由實際圖像與渲染測試建立，目前不是已完成色票。
- 風格方向：3ds Max 簡潔立體主體 + 向量機制、文字與箭頭。優先順序為元件堆疊/界面 → 晶格/機制 → PEC。

## 驗證狀態
本次更新為流程文件，不修改 litsearch 程式。VPN 授權、CLI 登入、特定模型可用性及 PDF 讀圖能力皆須在實際執行環境逐項驗證，不宣稱已通過。
