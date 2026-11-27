---
name: chatgpt-web-literature-search
description: 當需要用共用電腦瀏覽器裡已登入的網頁版 ChatGPT（不消耗 API token）替使用者搜尋、整理學術論文時使用。
---
# 用網頁版 ChatGPT 找文獻

共用電腦（box）的瀏覽器已登入使用者的 ChatGPT 帳號，所有助理都能用。對話用的是使用者的 ChatGPT 方案額度，不會消耗 API token。

## 步驟
1. 先跟使用者確認搜尋主題、關鍵字、年份範圍、需要幾篇。
2. 載入 `box-desktop` skill，然後派一個 computerUse 子代理到使用者指定的 ChatGPT 專案頁（your project；若尚未指定或專案不存在，就開 https://chatgpt.com/ 新對話）。
3. 交代子代理：在專案內開新對話，若有「搜尋網路」或「Deep research」選項就開啟，送出問題，等回覆完成（停止按鈕消失），把完整回覆文字與引用連結逐字回報，並回報對話網址。不要登入、不要改設定。
4. 可用的問法範本：「請搜尋 20XX–20XX 年關於〈主題〉的論文 N 篇，列出標題、作者、年份、期刊、DOI/連結，並說明和〈研究問題〉的關聯。」
5. 收到結果後，用 WebFetch 或 curl 抽查每個 DOI/連結是否存在，標出查不到的論文，不要把未經查證的當成確定。
6. 把整理好的清單回給使用者，附上 ChatGPT 對話連結，方便他自己接著問。

## 注意
- 如果子代理回報未登入，用 `sign-in` skill 處理（把畫面交給使用者登入 chatgpt.com），不要自己輸入密碼。
- 同一時間只能有一個 computerUse 子代理在用你自己的桌面。
- 使用者要求用「對話」而非 Codex CLI，除非他說可以，否則不要改用 `codex --search`。
