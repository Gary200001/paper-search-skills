# litsearch：不用 LLM token 的學術文獻搜尋工具

`litsearch` 是 Python 命令列工具，可搜尋學術文獻、查找相關與引用文獻、查驗 DOI，並匯出結果。CLI 只使用免費的學術 API（OpenAlex、Semantic Scholar、Crossref、doi.org 的 DOI 註冊機構查詢，以及選用的 Unpaywall）。搜尋、篩選、合併重複紀錄、排序與匯出都由 Python 處理，CLI 不呼叫大型語言模型（LLM），也不消耗 LLM token。把摘要交給 AI 分析時，才會使用該模型的 token。

## 安裝

在 Linux 上使用 Python 3.10 以上版本，從專案根目錄執行以下指令。安裝時會一併安裝 `requests`。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
mkdir -p ~/.config/litsearch
cp -n config.example.ini ~/.config/litsearch/config.ini
litsearch --help
```

如要執行測試，可加裝測試相依套件。pytest 使用模擬 API 回應，可離線執行。

```bash
python -m pip install -e '.[test]'
pytest -q
```

### API 設定

- **OpenAlex** 的 API 金鑰為選填。無金鑰請求和帶 `mailto` 的請求仍可使用。CLI 未設定金鑰時會送出無金鑰請求。無金鑰用量受共用每日額度限制，可能遇到 HTTP 429，建議申請免費金鑰，透過環境變數 `OPENALEX_API_KEY` 或設定檔的 `openalex_api_key` 提供。CLI 會以 Bearer 驗證標頭傳送金鑰。[申請 OpenAlex API 金鑰](https://openalex.org/settings/api)
- **Semantic Scholar** 可匿名查詢，但有速率限制。可透過 `S2_API_KEY` 或設定檔的 `s2_api_key` 提供選用金鑰。若相關性搜尋在尚未取得結果時遇到 HTTP 429，CLI 重試後可能改用批次搜尋端點（`/paper/search/bulk`），依引用次數由高到低取得候選文獻。
- **Unpaywall** 使用設定檔的 `email` 欄位，也可用 `LITSEARCH_EMAIL` 覆寫。範例設定中的 `contact@example.invalid` 是預留值。要使用 `--oa`，請先填入你可收信的電子郵件地址，因為 CLI 會拒絕預留值。聯絡信箱也會用於 Crossref 的 `mailto` 和 HTTP User-Agent。
- 可用子指令的 `--config` 或環境變數 `LITSEARCH_CONFIG` 指定設定檔。快取目錄預設為 `~/.cache/litsearch`，可用 `LITSEARCH_CACHE_DIR` 覆寫。

## 使用範例

從 2018 年起搜尋乙二醇氧化（EGOR）相關的鎳、鈷文獻，使用兩個來源並匯出最多 50 篇。

```bash
litsearch search 'ethylene glycol oxidation' nickel cobalt \
  --from-year 2018 --sources both --limit 50 --sort relevance \
  --format all --out results/egor
```

要求標題和摘要合併後的文字包含鎳與鈷的關鍵字，排除含鉑關鍵字的文獻，並依引用次數排序。

```bash
litsearch search 'ethylene glycol oxidation' nickel cobalt \
  --from-year 2018 --include 'nickel|Ni' --include 'cobalt|Co' \
  --exclude 'platinum|Pt' --sort citations --out results/egor-filtered
```

以 DOI 查找推薦文獻及引用該 DOI 的文獻，或查驗一組 DOI 並輸出 CSV。

```bash
litsearch related 10.1038/nature12373 --limit 20 --out results/related
litsearch verify 10.1038/nature12373 10.5281/zenodo.1 --out results/doi_check.csv
```

也可以用 `python -m litsearch` 取代 `litsearch`。設定聯絡信箱後，可在 `search` 或 `related` 加上 `--oa`。Unpaywall 只會查詢最終清單中有 DOI 的文獻。查無連結時，會保留原有的開放取用連結。這個選項會補查連結，結果仍可能包含查無開放取用連結的文獻。

### 篩選與排序

- OpenAlex 預設將單一多字詞引數（例如 `'ethylene glycol oxidation'`）加上引號進行片語搜尋。可用 `--no-phrase` 關閉。Semantic Scholar 的相關性搜尋接收合併後的純文字查詢。若要強制符合文字條件，請用 `--include` 或 `--exclude`。
- 每個 `--include` 條件都必須符合，條件內的 `|` 表示任一選項符合即可。符合任一 `--exclude` 就會排除。比對使用標題與摘要、不區分大小寫，預設按完整詞比對，`oxid*` 則比對以 `oxid` 開頭的詞。缺少摘要時，標題仍可符合納入條件。加上 `--keep-no-abstract` 可讓缺少摘要的文獻略過納入條件，排除條件仍然有效。
- `--to-year` 可設定出版年份上限，`--min-citations` 可設定最低引用次數。`--type article` 和 `--type review` 依各資料來源的出版類型欄位篩選，欄位可能缺漏或分類不一致。
- `--sort relevance` 使用倒數排名融合（RRF）整合各來源的排名。`--sort citations` 使用來源回報的最高引用次數排序，`--sort date` 依出版日期由新到舊排序。
- 主要依 DOI 合併重複紀錄。沒有 DOI 的紀錄可依足夠長的正規化標題合併。預印本與正式出版版若各有不同 DOI，會各自保留。

## 節省 AI token 的工作流程

1. **先用 CLI 大量搜尋並篩選。** 使用上面的篩選範例，依研究問題調整年份和關鍵字。有設定文字篩選條件時，CLI 每個來源會嘗試抓取 `--limit` 的三倍、最多 300 筆候選，再合併、篩選、排序，最後依 `--limit` 截取。
2. **在本機挑出少量文獻。** 開啟 `results/egor-filtered.csv`，根據標題、年份和 API 提供的完整摘要，挑出最貼近研究問題的幾篇，例如 5 至 10 篇。`--format all` 同時產生精簡的 Markdown（`.md`）和 JSONL（`.jsonl`），包含題名、年份、期刊、DOI、引用次數，以及有資料時的摘要、TLDR 和開放取用連結。精簡格式預設以 360 字元為摘要截取長度，可用 `--abstract-chars` 調整。
3. **只把入選文獻的摘要交給 AI。** 從 Markdown 或 JSONL 取出入選的幾筆，附上題名和 DOI 方便回查。需要完整上下文時，再從 CSV 取出該篇的完整摘要。例如可請 AI 根據這幾篇摘要比較鎳與鈷觸媒的研究重點，並標明摘要未交代的資訊。整份搜尋結果留在本機。

## 執行結果與快取

`search` 和 `related` 在標準輸出提供 JSON 摘要，包括匯出檔案、各來源抓取筆數（`fetched`）、最終結果中的來源貢獻（`in_result`）、缺少摘要的筆數和警告（`warnings`）。`verify` 在標準輸出提供 JSON 查驗紀錄。診斷訊息會寫到標準錯誤。

SQLite 快取預設保留搜尋類回應 24 小時，一般查詢回應 7 天。`--refresh` 會略過讀取既有快取，並寫入新回應。HTTP 用戶端會限制請求速率，針對 HTTP 429 等暫時性錯誤有限度地重試，並依 `Retry-After` 或指數退避決定等待時間。

| 結束代碼 | 意義 |
| --- | --- |
| `0` | 搜尋或相關文獻查詢完成，或所有 DOI 均通過查驗。 |
| `1` | 至少一筆 DOI 無效或目前無法確認。 |
| `2` | 參數或設定有誤，或所選的資料來源全數失敗。 |
| `3` | 使用 `search --require-all-sources` 時，至少一個指定來源在最終結果中沒有貢獻。 |

`--require-all-sources` 會在合併重複紀錄、篩選與截取後檢查每個指定來源是否至少貢獻一筆。若 API 暫時無法使用，請查看 `warnings` 以確認資料來源的狀態。

## EGOR 連線驗收

執行 `python scripts/acceptance_egor.py`，相當於執行以下查詢，再檢查結束代碼與 JSON 摘要中的 `in_result`，確認 `openalex` 和 `semantic_scholar` 都有貢獻。

```bash
litsearch search 'ethylene glycol oxidation' nickel cobalt \
  --from-year 2018 --refresh --sources both --limit 30 \
  --require-all-sources --format all --out results/egor
```

這項驗收會實際連線。Semantic Scholar 匿名請求受到限流，或 OpenAlex 額度用盡時，驗收可能失敗。離線測試請執行 `pytest -q`。

## 資料限制

- 引用次數會隨資料來源與更新時間而變動。文章與綜述的分類以來源提供的書目資料為準。
- `verify` 會先查 Crossref，再向 doi.org 查詢 DOI 註冊機構。`not_in_crossref` 和 `registration_unknown` 表示目前無法確認有效性。實驗數據與論文主張仍須查閱原文。
- 部分文獻缺少摘要或 Semantic Scholar 的 TLDR。CLI 不下載或解析 PDF，也不從全文擷取 E@10 mA cm⁻²、Tafel 斜率、電解液濃度或產物法拉第效率（FE）。

## API 文件

- [OpenAlex 驗證](https://help.openalex.org/api/authentication/)與[搜尋](https://help.openalex.org/api/searching/)
- [Semantic Scholar Graph API](https://api.semanticscholar.org/api-docs/)與[推薦 API](https://api.semanticscholar.org/api-docs/recommendations)
- [Crossref REST API](https://api.crossref.org/swagger-ui/index.html)
- [DOI 解析與註冊機構查詢](https://www.doi.org/the-identifier/resources/factsheets/doi-resolution-documentation)
- [Unpaywall API](https://unpaywall.org/products/api)
