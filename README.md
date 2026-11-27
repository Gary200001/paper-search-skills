# paper-search-skills

用已登入的網頁版 ChatGPT / Gemini（透過瀏覽器代理操作）搜尋、調查與精讀學術論文，不消耗 API token。

這兩個 skill 原本是給助理在共用電腦瀏覽器上使用的操作說明。每個 DOI 或文獻連結都要逐一查證，查不到的不能當成確定結果。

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

找論文的主力是 ChatGPT；Gemini 適合當第二意見和精讀工具。

## 檔案配置

```
paper-search-skills/
├── README.md
├── LICENSE
├── chatgpt-web-literature-search/
│   └── SKILL.md
└── gemini-web-research/
    └── SKILL.md
```

把對應資料夾放到助理的 skill／workflow 目錄即可使用。操作前需在瀏覽器登入自己的 ChatGPT 或 Google 帳號；遇到登入失效時，把畫面交給使用者登入，不要代填密碼。
