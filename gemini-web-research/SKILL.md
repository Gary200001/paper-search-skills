---
name: gemini-web-research
description: >-
  當要用共用電腦瀏覽器裡已登入的網頁版 Gemini（會員額度、不耗 API token）做文獻調查（Deep Research）或精讀、比對多篇論文
  PDF（Gemini Notebook）時使用。
---
# 用網頁版 Gemini 做文獻調查與精讀

共用電腦（box）的瀏覽器已經用使用者的 Google 帳號登入 gemini.google.com（Plus 會員）。這個方法不消耗 API token，但 Plus 有用量上限：每 5 小時恢復一次，另有每週上限，Deep Research 和長檔案特別吃額度，所以要省著用。

## 什麼時候用哪一個
- **Deep Research**：摸索一個新題目、需要廣泛的文獻地圖時用，一個題目跑一次就好。
- **Gemini Notebook（原 NotebookLM，notebooklm.google.com）**：已經有一批論文 PDF，要精讀、比對方法和結果、找出限制時用。回答只根據你放進去的來源，而且會附出處。
- 一般對話一次只能讀約 12.8 萬 token，很多篇或很長的 PDF 一律放進 Notebook，不要塞進一般對話。
- 找論文的主力仍是網頁版 ChatGPT（見 chatgpt-web-literature-search），Gemini 是第二意見和精讀工具。

## 步驟（由 computerUse 子代理在共用瀏覽器操作）
1. **Deep Research**：打開 https://gemini.google.com/app，選 Deep Research 工具，輸入一段精簡的研究問題，包含材料或主題、關鍵指標、年份範圍，並要求它附 DOI 或連結。研究計畫出現時按開始，等報告完成，把報告內容和引用清單抄回來。
2. **核對**：Deep Research 有時會給出不存在或標錯的文獻。每一篇都要用 DOI 或標題在 Google Scholar、出版社頁面確認存在，沒驗證到的要標「未驗證」，不能當真。
3. **Notebook 精讀**：在 Gemini Notebook 為這個題目開一本筆記本，名字用「主題_日期」。加入來源，可以上傳 PDF、從 Google Drive 匯入，或貼連結，再問具體的問題，例如「比較各篇的鈍化策略、PCE、穩定性測試條件，做成表格並附出處」。
4. **回報**：給使用者精簡的重點、比較表、已驗證的文獻清單（含連結），同時附上筆記本名稱，方便之後回去追問。

## 注意
- 不要在 Gemini 裡改帳號設定，也不要升級方案或購買任何東西。
- 遇到登入失效時停下來，用 `sign-in` skill 處理（把畫面交給使用者登入），不要自己輸入密碼。
- 用量用完會自動降到較弱的模型，回報時要註明當時是不是在降級狀態。
