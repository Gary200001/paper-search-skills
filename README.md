# paper-search-skills

學術文獻搜尋相關的技能與工具：可用已登入的網頁版 ChatGPT／Gemini（透過瀏覽器代理操作），或用免費的 OpenAlex／Semantic Scholar 命令列工具 `litsearch`。瀏覽器方法和 `litsearch` 都不消耗 LLM API token。每個 DOI 或文獻連結都要逐一查證，查不到的不能當成確定結果。

## 包含的 skills

### chatgpt-web-literature-search

用網頁版 ChatGPT 搜尋、整理學術論文。

- 在指定的 ChatGPT 專案（your project）或新對話中提問
- 建議開啟「搜尋網路」或「Deep research」
- 整理標題、作者、年份、期刊、DOI／連結，並說明與研究問題的關聯
- 用 WebFetch 或 curl 抽查每個 DOI／連結是否存在

### gemini-web-research

用網頁版 Gemini 做大範圍文獻調查，或精讀、比對多篇論文 PDF。

- **Deep Research**：摸索新題目、建立文獻地圖（gemini.google.com）
- **Gemini Notebook**（原 NotebookLM）：把 PDF 放進筆記本後精讀、比對方法與結果，並附出處
- Deep Research 的結果同樣需要逐篇驗證 DOI 或標題

找論文時，網頁版 ChatGPT 適合需要模型整理的搜尋；Gemini 適合當第二意見和精讀工具；要免費、可重現、不耗 LLM token 的大量檢索，改用 `litsearch`。

### litsearch-openalex-semantic-scholar

用本機命令列工具 `litsearch` 查 OpenAlex 與 Semantic Scholar（另支援 Crossref、doi.org 查驗 DOI，以及選用的 Unpaywall）。

- 需要 Python 3.10 以上；在 `litsearch/` 目錄執行 `python -m pip install -e .`
- 聯絡信箱用環境變數 `LITSEARCH_EMAIL` 或設定檔，不要把真實信箱寫進公開檔案
- OpenAlex 與 Semantic Scholar 的 API 金鑰均為選用
- 內建 `verify` 子指令查驗 DOI；詳見該 skill 與 `litsearch/README.md`

## 檔案配置

```
paper-search-skills/
├── README.md
├── LICENSE
├── chatgpt-web-literature-search/
│   └── SKILL.md
├── gemini-web-research/
│   └── SKILL.md
├── litsearch-openalex-semantic-scholar/
│   └── SKILL.md
└── litsearch/
    ├── README.md
    ├── config.example.ini
    ├── pyproject.toml
    ├── litsearch/
    ├── scripts/
    └── tests/
```

瀏覽器類 skill：把對應資料夾放到助理的 skill／workflow 目錄即可使用。操作前需在瀏覽器登入自己的 ChatGPT 或 Google 帳號；遇到登入失效時，把畫面交給使用者登入，不要代填密碼。

`litsearch`：依 `litsearch-openalex-semantic-scholar/SKILL.md` 安裝後使用。
