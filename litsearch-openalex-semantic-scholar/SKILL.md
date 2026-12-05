---
name: litsearch-openalex-semantic-scholar
description: 當要用免費的 OpenAlex 與 Semantic Scholar API（不消耗 LLM token）搜尋學術文獻、查找相關與引用文獻，或查驗 DOI 時使用。
---
# 用 litsearch 查 OpenAlex 與 Semantic Scholar

`litsearch` 是本機 Python 命令列工具，透過免費學術 API 搜尋文獻、查找相關與引用文獻、查驗 DOI，並匯出 CSV／Markdown／JSONL。搜尋、篩選、合併重複與匯出都在本機完成，不呼叫大型語言模型，也不消耗 LLM token。之後若要把精簡摘要交給 AI 分析，才會用到該模型的額度。

程式碼在同一個公開 repo 的 `litsearch/` 目錄。

## 安裝

需要 Python 3.10 以上。相依套件只有 `requests`。

```bash
git clone https://github.com/Gary200001/paper-search-skills.git
cd paper-search-skills/litsearch
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
litsearch --help
```

在 Windows PowerShell 啟用虛擬環境時，改用 `.venv\Scripts\Activate.ps1`。也可用 `python -m litsearch` 取代 `litsearch`。

跑測試（pytest 使用模擬 API 回應，可離線執行）：

```bash
python -m pip install -e '.[test]'
pytest -q
```

## 選用的環境變數與設定檔

可複製範例設定：

```bash
mkdir -p ~/.config/litsearch
cp -n config.example.ini ~/.config/litsearch/config.ini
```

也可用 `--config` 或 `LITSEARCH_CONFIG` 指定設定檔。不要把填好信箱或金鑰的 `config.ini` 提交到 git（已列在 `.gitignore`）。

| 變數／欄位 | 用途 |
| --- | --- |
| `LITSEARCH_EMAIL` 或設定檔 `email` | 聯絡信箱。用於 Crossref 的禮貌池（`mailto`）、HTTP User-Agent，以及 Unpaywall（加 `--oa` 時必填）。範例裡的 `contact@example.invalid` 是預留值，CLI 會拒絕，必須改成你可收信的地址。 |
| `OPENALEX_API_KEY` 或 `openalex_api_key` | 選用。無金鑰仍可查詢，但共用每日額度有限，可能遇到 HTTP 429。建議申請免費金鑰，CLI 會以 `Authorization: Bearer` 傳送。[申請 OpenAlex API 金鑰](https://openalex.org/settings/api) |
| `S2_API_KEY` 或 `s2_api_key` | 選用。Semantic Scholar 可匿名查詢，但容易被限流。 |
| `LITSEARCH_CACHE_DIR` | 快取目錄，預設 `~/.cache/litsearch`。 |

## 使用範例

從某一年起搜尋主題，同時使用兩個來源，匯出最多 50 篇：

```bash
litsearch search 'ethylene glycol oxidation' nickel cobalt \
  --from-year 2018 --sources both --limit 50 --sort relevance \
  --format all --out results/egor
```

要求標題和摘要同時符合關鍵字，排除另一組詞，並依引用次數排序：

```bash
litsearch search 'ethylene glycol oxidation' nickel cobalt \
  --from-year 2018 --include 'nickel|Ni' --include 'cobalt|Co' \
  --exclude 'platinum|Pt' --sort citations --out results/egor-filtered
```

依 DOI 查找推薦文獻與引用該篇的文獻：

```bash
litsearch related 10.1038/nature12373 --limit 20 --out results/related
```

設定聯絡信箱後，可在 `search` 或 `related` 加上 `--oa`，向 Unpaywall 補免費全文連結。

常用選項：`--from-year`／`--to-year`、`--min-citations`、`--type article|review|all`、`--sort relevance|citations|date`、`--sources both|openalex|s2`、`--no-phrase`（關閉 OpenAlex 片語搜尋）、`--keep-no-abstract`、`--require-all-sources`、`--refresh`（略過讀取快取）、`--format csv|md|jsonl|all`。`--include` 可重複（AND），條件內 `|` 為 OR，`oxid*` 為前綴。標準輸出是 JSON 摘要，診斷訊息在標準錯誤。

## 查驗 DOI

`verify` 會先查 Crossref，再向 doi.org 查詢 DOI 註冊機構。查不到或無法確認的不要當成確定文獻。

```bash
litsearch verify 10.1038/nature12373 10.5281/zenodo.1 --out results/doi_check.csv
```

結束代碼：`0` 表示全部通過；`1` 表示至少一筆無效或目前無法確認（`not_in_crossref`、`registration_unknown` 等）；`2` 表示參數／設定錯誤或所選來源全數失敗；`3` 表示使用 `--require-all-sources` 時，至少一個指定來源在最終結果中沒有貢獻。

## 速率限制與快取

- OpenAlex：無金鑰有共用每日額度，可能遇到 HTTP 429；建議設定免費金鑰。
- Semantic Scholar：匿名請求有速率限制。預設每次請求至少間隔 1 秒（`s2_min_interval_seconds`）。相關性搜尋若在尚未取得結果時因 HTTP 429 重試耗盡，會改走批次搜尋端點（`/paper/search/bulk`），依引用次數排序。
- HTTP 用戶端會對 429 與 5xx 有限度重試（預設最多 3 次），並遵守 `Retry-After`；等待超過 `retry_max_seconds`（預設 20 秒）會直接失敗。
- SQLite 快取預設保留搜尋類回應 24 小時、一般查詢 7 天。`--refresh` 會略過讀取既有快取並寫入新回應。

連線驗收可執行 `python scripts/acceptance_egor.py`（會實際打 API）。若來源被限流，驗收可能失敗；離線請用 `pytest -q`。

## 團隊協作預設
- 先廣搜，不限制 OA；不要因沒有免費 PDF 就刪除候選。學校授權資料庫與 VPN 取得全文的流程，見同 repo 的 gemini-web-research/SKILL.md。
- 使用者要求由另一台助理執行時，直接產生命令，不反覆嘗試在無法執行的環境安裝。接收 .md 後僅根據題名、摘要與 DOI 分析；取得全文後才加入全文結論。
- 搜尋命令預設形態：`python3 -m litsearch search '片語' 關鍵字 --from-year 年份 --sources both --limit 30 --sort relevance --format all --out results/名稱`。依需求才加 include/exclude，相關文獻用 related，驗證用 verify。
- 未要求免費全文連結時省略 --oa；本工具的 --oa 是補 Unpaywall 連結，不應把它描述成訂閱資料庫授權，也不宣稱它會擴充學校訂閱範圍。
- DOI 去重後交 Gemini 精讀與直接整理表格；Codex 綜合分析為選用，僅在寫作、實驗規劃或跨文獻比較時使用。
- 每篇提及的文獻附 DOI，提醒 litsearch verify；驗證需另比對題名等 metadata，不能只以 HTTP 成功判定內容可靠。
- 高影響力期刊優先屬閱讀排序，不是唯一檢索門檻。不填未查證的當年度影響因子。
- 保存查詢、時間、來源失敗狀態與既有結果；來源限流不等於沒有文獻。
