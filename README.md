# study-planner

[![CI](https://github.com/yuwenteng1030/study-planner/actions/workflows/ci.yml/badge.svg)](https://github.com/yuwenteng1030/study-planner/actions/workflows/ci.yml)

想學一樣東西，但不知道「現在最該學什麼」——這個網頁回答這件事。

使用者填下想準備的題型、每天可投入幾小時、希望幾天內完成。網站排出該做哪些項目、每天提醒要完成什麼、並說明**每一項為什麼重要**。

> 開發中。v0.1-core：評分、排程、落後重排、進度記錄、資料匯出與刪除、學習地圖（點關卡就到 HackerRank 做題）、JD 出處引用、從 JD 自動找社群面經、每日提醒（行事曆檔）、公開展示版、MCP server（讓 Claude 看今天的題目、幫你打勾）皆可運作，449 個測試通過。題庫 125 題，涵蓋知識地圖 20 / 21 個主題。

## 跟「直接問 ChatGPT」有什麼不同

| | 聊天機器人 | study-planner |
|---|---|---|
| 排序依據 | 每次回答都不一樣 | 固定的評分公式，可重現、有 pytest |
| 根據 | 模型印象 | 使用者貼上的 JD，附出處引用 |
| 時間估計 | 猜的 | 從你實際花的時間反推校正 |
| 落後了 | 要自己再問一次 | 自動重排，主動提醒 |
| 沒被選上的項目 | 不會提 | 說得出為什麼沒選（容量不足／分數較低／前置未滿足） |

## 重點題組（先練這 30 題）

題庫 125 題對「先準備上機考」來說太多。依常見的企業上機考型態（3 題、90 分鐘，以陣列／字串處理與 Medium 為主，偶有圖與 DP）挑出 30 題，分三段：

| 段 | 題數 | 內容 |
|---|---|---|
| 暖身 | 6 | Counter、旋轉與重複字串、字串交集、雜湊查表、反轉鏈結串列——把語法與輸入輸出練到不卡手 |
| Medium 主力 | 14 | 陣列（New Year Chaos、Sparse Arrays）、字串與雜湊（Sherlock 系列、Count Triplets、Frequency Queries）、排序與二分（Minimum Swaps 2、Fraudulent Activity、Pairs、Minimum Time Required）、Greedy（Max Min、Greedy Florist）、Stack |
| 進階 | 10 | 圖（Roads and Libraries、BFS）、樹（Is This a Binary Search Tree?）、DP（Max Array Sum、Coin Change、Candies、Common Child）、單調堆疊，加上 3 題 Hard（拿部分分數用） |

合計 Medium 21 題、Hard 3 題、約 1020 分鐘。首頁預設「只排重點題組」，學習地圖預設顯示「重點路線」（上方可切到「整個題庫」）；做完再關掉首頁的開關，排其餘的題目。
挑選是 `data/tasks.csv` 的 `focus` 欄（1／2／3），不動評分公式：重點題組只是縮小排程的輸入。

**2026-10-24 依社群考試心得調整 3 題**（總數、Medium 數不變）：近兩年的公開心得提到第二題考過 Tree 與 Linked list、「看起來像 DP 的背包題其實用 greedy 解」，而原本的 30 題沒有樹、沒有鏈結串列、greedy 只有 1 題。換掉的是重複度較高的 DefaultDict Tutorial（Counter 已涵蓋）、Simple Text Editor（Balanced Brackets 已涵蓋堆疊）、Journey to the Moon（Roads and Libraries 已涵蓋連通塊）；換進 Reverse a linked list、Greedy Florist、Is This a Binary Search Tree?。心得是個人經驗、每一梯不同，所以只拿來微調、不推翻原本以陣列與字串為主的配比。

## 評分公式

```
score(topic) = base_weight × jd_factor × gap_factor × goal_factor
```

| 因子 | 範圍 | 說明 |
|---|---|---|
| `base_weight` | 1–10 | 主題本身的重要性（Hash Map 10、兩指標 9、…） |
| `jd_factor` | 1–2 | `1 + (提到該主題的 JD 份數 ÷ 總份數)`；**沒有任何 JD 時固定為 1** |
| `gap_factor` | 0.3 / 1.0 / 1.5 | 已熟／普通／沒學過 |
| `goal_factor` | ×1.3 | 命中使用者目標時加權 |

排序後依百分位切三層：前 40% 必學、次 35% 建議、其餘加分。評分結果用 `data/golden_cases.yaml` 的黃金案例做迴歸測試。

## 架構

```
Streamlit (app/)  →  core/  →  db/repositories.py  →  SQLite
                       ↓
                  llm/client.py  →  Claude API（失敗則回退預存文字）
```

`core/` 是純函式：不碰資料庫、不發 HTTP、不呼叫 LLM，所以測試只需要傳字典。**換資料庫只改 `db/` 這一層。**

五頁：`app/Home.py`（填條件、排計畫）、`app/pages/1_今日任務.py`（打勾、記時間、落後重排）、`app/pages/2_我的資料.py`（匯出、刪除）、`app/pages/3_學習地圖.py`（關卡圖：一關＝一題，一條由下往上的蜿蜒小路；點關卡在新分頁打開 HackerRank 題目，回來按「我 submit 過了」就破關，小熊站在最後過關的那一關，上方面板與小卡帶你到下一關；有計畫時今天的關卡標藍圈、過期的標紅圈，點空白處關掉小卡，今日任務的每張卡都能「在地圖上看」）、`app/pages/4_回顧.py`（每週／每月完成率、最常落後的主題）。

## 設計決策

每一條都寫「決策／理由／代價」。沒有代價的決策通常是還沒想清楚。

### 1. 四個因子用乘法，不用加法

`base_weight × jd × gap × goal`，不是相加。加法會讓「完全沒提到」與「每份 JD 都提到」只差一個常數，乘法才能按比例拉開。

**代價**：任何因子為 0 都會讓整個分數歸零，所以每個因子都必須有明確下界——這也是 `gap_factor` 的「已熟」是 0.3 而不是 0 的原因。

### 2. `jd_factor` 上限是 2，不是 3

上限代表「JD 最多只能讓一個主題的分數翻倍」。設 3 的話，`base_weight=3` 的冷門主題吃滿加權（3×3=9）就會贏過 `base_weight=8` 的核心主題（8×1=8）；設 2 則是 3×2=6 < 8，JD 只能重排同級主題，不能顛覆基本盤。

**代價**：如果某個主題真的在市場上極度搶手，系統會低估它。

**目前的實作狀況（2026-10-22 查證）**：上限 2 其實是公式**本身的形狀**給的，不是常數給的。`ratio = 提到的份數 ÷ 總份數` 最大就是 1，所以 `1 + ratio` 最大就是 2；`jd_factor()` 裡的 `min(..., JD_FACTOR_MAX)` 永遠不會生效。把 `JD_FACTOR_MAX` 改成 3，計算結果一個數字都不會變。

所以 `test_jd_factor_cannot_overturn_base_weight` 守的是「現在的公式不會讓冷門主題反超」，**不是**「上限必須是 2」：常數改成 3 它照樣是綠的。改成 3 時會紅的只有 `test_jd_factor_is_capped_at_two`，但它是拿輸出值去比常數，紅的原因是「2.0 ≠ 3.0」，跟排序無關。換句話說，常數和公式要**一起**放寬才會出事：只改公式（例如 `1 + 2 × ratio`）的話，夾鉗會開始生效，上限仍是 2，理由照樣成立；公式改成 `1 + 2 × ratio` **而且** `JD_FACTOR_MAX` 改成 3，`test_jd_factor_cannot_overturn_base_weight` 才會紅。

### 3. 用百分位分級，不用固定分數門檻

不寫「score > 10 就是必學」，而是「前 40% 必學」。換領域、調權重、或使用者程度改變時，分數的絕對範圍會整個平移，寫死的門檻每次都要重調。

**代價**：主題數很少時百分位不穩，所以設了「至少 1 筆必學」的下限，否則主題少於 3 個時整張清單會全是「加分」，使用者打開網站看不到任何該做的事。

### 4. v0.1 就帶 `user_id`，但不實作登入

所有使用者資料表都帶 `user_id`、所有查詢都經過 repository 層、身分一律來自 `api/deps.py` 的 `get_current_user()`（目前固定回傳 1）。加欄位很便宜，回頭改所有查詢很貴。

**代價**：現在看起來像沒用的抽象。開放登入時只需要改那一支函式加一個登入頁。

**驗證過一次**（2026-10-24）：公開展示版要讓每位訪客各自一個帳號，改的就是 `get_current_user()`——身分改從 `st.session_state` 讀，頁面與查詢一行都沒動。見設計決策 13。

### 5. LLM 掛掉，功能不能減

Claude API 只負責把已知的重點改寫成一句話。沒有 API key、額度用完、呼叫失敗，都回退到 `tasks.static_note` 預存的句子。使用者看到的差別只是文字從客製變罐頭——計畫照排、進度照記。完成一題時的鼓勵訊息也是同一條規則：Claude 寫不出來就用 `core/encouragement.py` 的範本。

**代價**：`static_note` 成了題庫的必填欄位，每加一題都要多寫一句話。
這也是為什麼目標用**下拉選單**而不是自由文字框：自由文字必須先經 LLM 解析才能變成主題清單，LLM 一掛整個表單就送不出去。

### 6. 每日時間上限優先於結束日

重排時如果連「必學」項目都排不完，計畫會**往後延**並明確告知，而不是把多出來的時數塞進最後一天。

每日上限是物理限制——使用者一天就只有那麼多時間；結束日只是期望。曾經寫成相反的優先序，結果 60 分鐘的一天被排了 340 分鐘：測試是綠的、畫面也好看，但照著做不可能完成。

**代價**：使用者會看到「你的計畫需要再 3 天」這種不想看到的訊息。但那是真話，而且是他可以處理的資訊（延長期限、調高每日時間、或接受做不完）。

### 7. 選 SQLite，不是 PostgreSQL

單人、單機、資料量以千筆計，SQLite 是零設定的檔案。連線字串集中在 `db/session.py`，查詢集中在 `db/repositories.py`，換 PostgreSQL 只改這兩個檔案。

**代價**：SQLite 預設不檢查外鍵，必須每條連線各自 `PRAGMA foreign_keys=ON`，否則 `plan_items.task_id` 指到不存在的題目也不會報錯。

### 8. v0.1 切成 core 與 1.5 兩層

原定範圍估約 68 小時，可用工時只有 42.5 小時，是 1.6 倍超載。切割判準只有一條：**砍掉之後，「這跟直接問 ChatGPT 有什麼不同」的答案會不會變弱？** 會就留（評分公式、排程、重排、pytest、黃金案例），不會就延（互動糖衣、LLM 快取、成本記錄、估時校正、排行榜）。

**代價**：第一版 Demo 的功能較少——沒有排行榜、沒有鼓勵動畫、目標是下拉選單而非自由文字。

### 9. 刪除資料的順序寫在 repository 層，不靠 ORM cascade

刪一位使用者的資料要按 `progress_events` → `plan_items` → `plans` → `task_completions` → `users` 的順序，由裡往外，而且用 bulk delete 而不是逐列 `session.delete()`。

理由是現在的 schema 根本沒辦法只刪 `users` 那一列：`User.plans` 沒有 cascade、`plans.user_id` 是 NOT NULL，而 `progress_events` 的 `plan_id` 與 `item_id` 完全沒有被任何 cascade 覆蓋到。加上 SQLite 的外鍵檢查是開著的（設計決策 7 的代價），順序錯了會直接撞 `IntegrityError`。

不用 ORM cascade 是刻意的：cascade 寫在 model 上，哪天有人為了別的需求加一條，刪除行為就會跟著悄悄改變；順序寫在函式裡，改動看得見。

**代價**：加新的使用者資料表時，必須記得同時改這支函式——schema 不會自己提醒。所以 `test_user_data.py` 的刪除測試是在**外鍵檢查開著**的資料庫上跑的：漏掉一張表時它會紅，而不是靜靜留下指向空氣的孤兒列。這條順序是用「把順序反過來、測試要變紅」驗證過的，不是只有註解說它重要。

### 10. 不可還原的動作，把關要在後端

刪除鍵原本寫成 `disabled=not ready`（沒輸入確認字串就按不動）。拿掉了——因為那樣後端那段檢查就永遠跑不到：瀏覽器使用者按不動一顆 disabled 的按鈕，`AppTest` 也直接拒絕點擊。真正的防線會變成只長在前端，而後端那段變成**測不到的死碼**。

現在只留一道關卡，寫在真正執行刪除的地方，所以它跑得到、也測得到（`test_delete_without_typing_the_confirm_word_does_nothing`）。

**代價**：按鈕永遠可以按，看起來不如 disabled 乾淨。但按下去會得到一句明確的「請先輸入…，沒有刪除任何資料」，而不是靜靜地什麼都沒發生。

### 11. 破關靠「我 submit 過了」，不自動同步 HackerRank

點關卡會在新分頁打開 HackerRank 的題目，submit 之後回到地圖按一下才算完成。

能讀到「最近解了哪些題」的網址確實存在（`/rest/hackers/<帳號>/recent_challenges`），但它不是公開 API，而且 HackerRank 的 `robots.txt` 寫的是 `Disallow: /rest/`。對方明說不希望程式去讀的路徑，不因為「只讀自己的資料」就變成可以讀——這跟「不爬求職網站」是同一條線。

完成紀錄分兩處存：題目在進行中的計畫裡而且還沒勾，就勾那個計畫項目（今日任務頁同步打勾）；其餘的寫一筆 `task_completions`。每次按鈕只寫一個地方，否則「計畫完成率」會被地圖上自己跑去做的題目灌水；「取消完成」則把每一個說它做完的地方都清掉，否則那一關還是金色。

**代價**：系統相信使用者——按了就算，不知道是不是真的 AC。對一個自己用的學習工具，這個代價可以接受；要拿來排名或發證書就不行。

### 12. 前置借用後置的分數（有效分數取最大值）

排主題順序時，每一輪只能從「前置都排完」的主題裡挑。舊規則按自己的分數挑，結果高分但有前置的主題常常輪不到：`graphs` 的前置是 `trees` 與 `stacks_queues`，只要其中一個排得太晚，`graphs` 就進不了計畫。實測把基礎主題標成「已經熟」、目標選進階演算法，14 天 × 120 分鐘的計畫一題 `graphs` 都沒有——卡住它的是 `stacks_queues`（7 分，本身不是目標），它一直輸給別的候選，目標權重拉不動它。

現在每個主題用「自己與所有後置的最大分數」來競爭，前置會跟著最想學的後置一起提前。前置順序照舊遵守，只改誰先被挑。同樣的情境，`graphs` 從 0 題變成 6 題（`test_familiar_basics_let_advanced_topics_into_a_short_plan`）。

取最大值，不取加總或平均：加總會讓後置很多的基礎主題（`arrays` 有六個後置）重複得分，那件事 `base_weight` 已經算過了；平均會被低分後置稀釋，拉不動前置。

**代價**：前置會跟高分後置同分，可能排在本身更高分、但沒有高分後置的主題前面。同一個情境裡，換到 `graphs` 的代價是 `dp_1d`、`dp_2d`（也是目標主題）從計畫裡消失，`math_number_theory`、`hashmaps`、`strings` 的題數也變少——容量是固定的，提前一條鏈就有別的被擠掉。同分時用自己的分數決勝，所以高分後置一解鎖就緊接著排。另外，這條規則不會讓「沒標熟」的初學者計畫跳過基礎：目標權重只有 ×1.3，推不過 `base_weight` 8 以上的基礎主題，這是刻意的（同設計決策 2：權重只重排同級，不顛覆基本盤）。

### 13. 公開展示版：每個分頁一個訪客帳號，不呼叫 Claude

部署成公開網址後，單人模式的 `user_id=1` 會變成所有人共用一份資料：甲排的計畫乙看得到，乙按「刪除帳號」會刪掉甲的進度。所以 `STUDY_PLANNER_DEMO=1` 時，每個瀏覽器分頁拿到一個訪客帳號（`db/demo.py`），一打開就有一份進行到第 4 天的範例計畫：前幾天做完、昨天漏了一題，所以「今日任務」第一眼就看得到落後重排，地圖、回顧頁、估時校正也都有資料。

- **訪客身分只放在伺服器端的 `session_state`，不放網址**：放網址的話，把網址貼給別人就等於把帳號交出去。代價是重新整理頁面會換一個新訪客。
- **認人用帶 128 位元隨機碼的信箱，不用 `user_id`**：SQLite 會把刪掉的最大 id 再發給下一個新帳號。第一版只記 id，安全審查實測出「甲刪掉帳號、乙進來拿到同一個 id、甲的舊分頁一點就進到乙的帳號」（`test_a_deleted_visitors_tab_never_lands_in_the_next_visitors_account`）。展示版裡 `ensure_user` 也不再自動補建帳號，補建的帳號不在訪客網域、永遠不會被清掉。
- **訪客最多同時 300 個**，超過從最舊的刪：有人寫程式一直開新分頁，資料庫也不會無限長大。
- **訪客帳號 12 小時後刪掉**，在有新訪客進來時順手清，資料庫不會一直長大。信箱用 RFC 2606 保留的 `.invalid` 網域，清理只認這個網域，單人模式的帳號再舊也不會被刪。
- **展示版預設不呼叫 Claude**，就算部署時設了 `ANTHROPIC_API_KEY`：訪客重新整理就換帳號，每人每日額度擋不住，帳單算在部署者頭上。要開得另外設 `STUDY_PLANNER_DEMO_LLM=1`。
- **範例計畫是 14 天 × 每天 90 分鐘**：排得下全部 30 題重點題組，還留了餘裕。10 天 × 60 分鐘會排滿，漏掉的那一題一挪就超出期限，訪客第一眼看到的會是紅色的「時間不夠」。

**代價**：訪客帳號與正式資料放在同一個資料庫、靠 `user_id` 隔開，隔離的強度就是 repository 層每一句查詢都有帶 `user_id`，這件事由 `tests/test_demo.py` 與 `tests/test_user_data.py` 守著。

### 14. JD 出處用關鍵字比對，不用 Claude

貼上職缺描述後，「職缺JD」頁列出每個主題出現在幾份 JD、引用哪一句原文，排計畫時用 `jd_factor = 1 + 提到的份數 ÷ 總份數` 加權（設計決策 2）。比對在 `core/jd_parser.py`：

- **出處一定是原文**。這個功能的賣點是「每個主題附出處」；讓模型挑句子，它可能改寫、合併或編一句出來，還得另外驗證。關鍵字比對引用的就是原文那一句（`test_quote_is_the_original_sentence_and_points_at_the_keyword`）。
- **只認明確的詞，寧可漏抓**。`jd_factor` 會改變排序，誤判比漏抓傷害大：`tech stack`、`message queue`、`Main Street` 都不能算成資料結構。「資料結構」「演算法」這種泛稱不替任何主題加分（全部加分等於沒加），另外列出來。SQL、Linux、Docker 這類題庫練不到的技能也另外列，讓使用者知道刷題之外還要準備什麼。
- **一份 JD 提到同一主題十次也只算一份**：量的是「多少比例的職缺要這個」，不是誰寫得囉嗦。
- **只存原文，分析每次重算**。關鍵字清單改了，舊 JD 馬上套用新規則，不會有一份過期的分析結果跟原文對不上。
- **JD 不是學習紀錄**：「清除學習紀錄」保留 JD，刪帳號才一起刪；匯出檔（格式版本 4）包含 JD 原文。

誤判的例子都寫成了測試：`tech-stack`、`ELK stack`、`Kafka queue systems`、`a wide array of tools`、`decision trees` 都不算；`React`、`Spring`、`AI` 這類專有名詞分大小寫，「react quickly」不算前端。

**代價**：漏抓。JD 寫「處理大量交易資料」不會被算成 arrays，英文以外只認繁簡中文的固定詞。v0.3 的 RAG 可以補這塊，但出處仍然要能對回原文。

### 15. 每日提醒用行事曆檔，不寄信

「今日任務」頁可以下載 `.ics`，匯入 Google／Apple／Outlook 行事曆後，每天在使用者選的時間有一個「今天 n 題」的事件，開始前 10 分鐘提醒，裡面列著題目與連結（`core/calendar_export.py`）。

不寄信：寄信要寄件服務、要存使用者信箱、要排程器每天跑，公開展示版也不該替陌生人寄信。提醒交給使用者自己的行事曆，手機會跳通知，不想要了自己刪掉就好。

**代價**：重排後行事曆不會自己更新，要重新下載匯入一次。每個事件的 UID 固定是「計畫＋日期」、SEQUENCE 是下載時間，重新匯入時會更新同一天的事件，不會多出一份；重排後整天被清空的日子，舊事件要自己刪。

### 16. 社群面經只列出來參考，不進排序；也不自動去抓

「職缺與面經」頁除了 JD，也可以貼 PTT、Dcard、Threads 上的考試心得（`jds.kind = 'post'`，可附原文網址）。面經用同一套關鍵字比對、一樣附原文引用，今日任務卡會多一行「💬 面經提到」。

- **不進 `jd_factor`**：`jd_factor` 的定義是「多少比例的**職缺**要這個」。面經是個人經驗、每一梯不同，而且一個人可能連貼好幾篇，混進去會讓少數人的運氣改變排序。面經的用途是讓人調整**重點題組**（例如上面那次換題），那是有人看過、判斷過的決定。
- **不自動抓社群網站**：Dcard 會擋機器人、IG 與 Threads 要登入，爬取也違反多數社群的使用條款。使用者自己讀過、覺得可信的那幾篇，比爬來一大堆更有參考價值。
- **原文網址只收 http(s)**，而且擋掉會截斷 markdown 連結的字元：網址會做成可以點的連結，`javascript:` 不能進來（`test_bad_source_urls_are_rejected`）。
- 面經的寫法跟 JD 不一樣，所以多認了幾個詞：`DP`、`背包`、`雙指標`、`二分法`，以及大寫開頭的 `String`（「(E) String」；小寫的 connection string 不算）。

**代價**：面經裡的資訊要靠人判斷才會進到計畫裡，網站不會自動「學」到最新的考法。

### 17. 從 JD 自動找社群面經：交給 Claude 的網路搜尋，只收對得回原文的結論

「職缺與面經」頁存好 JD 之後，按「🔎 搜尋社群面經」：Claude 從 JD 判斷公司與職缺，用 web search 工具在 Dcard、PTT、Threads、GoodJob、HackMD、Medium 搜尋考試與面試心得，整理出考了哪些題型（`llm/community.py`）。找到的每個網址存成一篇面經（`jds.origin = 'search'`），之後跟手動貼的面經一樣顯示在頁面與任務卡上。

- **不自己寫爬蟲**：Dcard 會擋機器人、Threads 要登入，自己爬就得繞過這些。web search 查的是搜尋引擎已經公開收錄的內容，由 Anthropic 那邊去查。
- **只收對得回原文的結論**：Claude 的每一句都要附 `web_search_result_location` 引用。程式只留下「引用的網址真的出現在這次搜尋結果裡、而且網域在白名單內」的句子，模型自己編的網址會被丟掉（`test_only_citations_backed_by_this_searchs_results_are_kept`）。
- **原文與整理分開存**：`body` 只放引用的原文片段（每段最多 150 字），關鍵字比對與「面經說考了什麼」用的是原文；Claude 的整理存在 `summary`，畫面上標「✨ Claude 依原文整理（不是原文）」。
- **用 Opus**：要判斷「這篇講的是不是同一間公司、同類職缺的考試」，需要推理能力；每次最多搜尋 5 次。
- **要錢，所以有上限**：每次搜尋 US$0.01 加上讀結果的 token，每人每天最多 3 次，失敗不算次數。公開展示版不開放（同設計決策 13）。

**代價**：搜尋引擎沒收錄的貼文找不到（IG、要登入的 Threads）；結果跟搜尋引擎當下的排序有關，同一份 JD 隔天找可能不一樣。**這個功能在開發時沒有實際打過 API**（開發環境沒有 key），只用照 API 文件形狀做的假回應測過；第一次真的使用時要看一下結果與花費。

## 排程規則

1. **前置先排**：某主題的題目不得排在它的前置主題的題目之前。
2. **高分先排**：前置都滿足的主題之間，按**有效分數**由高到低。有效分數＝自己與所有後置主題分數的最大值，見設計決策 12。
3. **簡單先排**：同主題內按 Easy → Medium → Hard。
4. **塞不下就丟**：每天總分鐘數不得超過上限，並說得出每一題被淘汰的原因。

第 4 點是刻意的：題庫 125 題共 3790 分鐘，而 10 天 × 60 分鐘 = 600 分鐘，**必須淘汰八成以上**（第一批題庫 44 題 1215 分鐘時是淘汰約一半）。如果題庫總時數小於容量，排程就只是把所有題目原封不動排進去，評分與分級完全不影響結果，核心邏輯會空轉而測試仍然全綠。

兩個相關的設計決策：

- **沒有題目的主題視為透明**：`time_complexity` 刻意維持零題目。如果要求「前置主題必須有題目且已完成」，`sorting`（前置是 `time_complexity`）就永遠排不出來。所以前置關係約束的是**順序**，不是**資格**；而且零成本的節點會優先排掉，以免它壓住後面的高分主題——這一條是**有方向性的**：給 `time_complexity` 加題目會讓 `sorting`、`greedy`（base_weight 都是 8）掉到 `stacks_queues`（7）後面而排不進計畫，所以那個限制寫成了測試 `test_time_complexity_stays_task_free`。
- **自評程度逐主題記錄**：`score` 是連乘式，所有主題乘上同一個 `gap_factor` 等於等比放大，排序完全不變。所以程度必須逐主題存（在 `plans.parsed_goal` 裡），單一的整體程度等於讓 `gap_factor` 失效。

## 估時校正

題庫每題的 `est_minutes` 決定一天排得進幾題，但那是人估的。今日任務頁每題都有「實際花了幾分鐘」，打勾時一起存下；回顧頁的「預估時間準不準」拿它跟預估比，依難度給出「實際 ÷ 預估」的中位數與結論（0.8–1.25 倍算準，每個難度至少 5 筆才下結論）。

**只看不改**：預估值不會因此自動調整。要不要照數據改預估、改多少，是排程的輸入，會直接改變排得進幾題，留給人決定（自動校正的 estimator 排在 v0.2）。

三個會讓數字說謊的地方，算的時候排除掉：

- **沒填的**：輸入框預設是空白，沒填就打勾存的是「沒有數字」，不算。（原本預設是預估值，沒填就會存下一筆假的「剛好準時」，只好把所有等於預估的都丟掉，連真的準時也一起丟。改成空白後不必猜。）
- **同一題重做**：只算第一次。第二次通常快很多，算進來會把預估拉成高估。
- **0 分鐘**：照存（使用者刻意填的），但比例沒有意義，不算。

**目前的數據（2026-10-23）**：還沒有真的練習紀錄（開發時點出來的 3 筆測試打勾已清掉）。結論等累積到每個難度 5 筆以上再寫回這裡。

## 技術

Python 3.14、Streamlit、SQLAlchemy 2.x、SQLite（之後 PostgreSQL）、Claude API、pytest

## 開發

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt   # 執行只需要 requirements.txt；這份多了 pytest 與 ruff

python -m scripts.import_data      # 建表（Alembic migration）並匯入 data/topics.yaml 與 data/tasks.csv
pytest -q                          # 449 個測試
ruff check .                       # lint（CI 也跑這兩行）
streamlit run app/Home.py
```

剛 clone 下來可以跳過 `import_data`：資料庫是空的時，網站第一次開交易會自動建表並匯入題庫。

沒有 `ANTHROPIC_API_KEY` 也能完整執行，說明文字會使用預存版本。有 key 時，排出計畫會替每一題生成一句說明，任務卡會標出這句是「Claude 即時生成」還是「預存說明」。

## MCP：在 Claude 裡看今天的題目、打勾

`mcp_server/server.py` 是一個 MCP server，Claude Desktop／Claude Code 接上之後，可以直接說「今天要做哪幾題？」「我做完 Two Sum 了，花 25 分鐘」。讀寫的是網頁同一份 `study.db`、同一個 `db/repositories.py`，在 Claude 裡打勾，今日任務頁與學習地圖會跟著變（已經開著的分頁要重新整理）。

| 工具 | 做什麼 |
|---|---|
| `get_today` | 只讀：今天的題目、過期沒做的、進度、正在計時的題目。**不重排**（重排是寫入，打開今日任務頁時照舊會做） |
| `mark_done` | 寫入：給題號或題名（不分大小寫、可只給一部分）把一題標成完成，可附實際分鐘數。跟地圖的「我 submit 過了」同一支函式，做兩次不會記兩筆。題名對到好幾題時不猜，列出候選讓 Claude 回頭問你 |

沒說花多久就不記分鐘數（有在網頁計時就用計時的），不拿預估時間頂替，否則估時校正會把它當成真的。

接到 Claude Code（`--scope user` 表示在任何資料夾都能用；路徑換成你自己的）：

```bash
claude mcp add --scope user study-planner -- /絕對路徑/study-planner/.venv/bin/python /絕對路徑/study-planner/mcp_server/server.py
```

Claude Desktop：在 `~/Library/Application Support/Claude/claude_desktop_config.json` 的 `mcpServers` 加一筆同樣的 `command`（`.venv/bin/python` 的絕對路徑）與 `args`（`server.py` 的絕對路徑），重開 Claude Desktop。

只給單人模式用：`STUDY_PLANNER_DEMO=1` 時拒絕啟動（展示版的訪客身分在瀏覽器分頁裡，MCP 拿不到）。搬動專案資料夾後，上面的路徑要跟著改。

## 公開展示版（部署）

用 [Streamlit Community Cloud](https://share.streamlit.io)，免費、直接從 GitHub 部署：

1. 用 GitHub 帳號登入 share.streamlit.io，按 **Create app** → **Deploy a public app from GitHub**。
2. Repository 選這個 repo、Branch `main`、Main file path 填 `app/Home.py`。
3. **Advanced settings**：Python 選 **3.14**（跟 CI 一樣）；Secrets 貼上下面這行，然後按 Deploy。

```toml
STUDY_PLANNER_DEMO = "1"
```

> ⚠️ **部署完一定要確認側邊欄有「🎈 公開展示版」**。沒有的話代表 `STUDY_PLANNER_DEMO` 沒生效（例如寫在 secrets 的某個 `[段落]` 底下，要放最上層），所有訪客會共用同一個帳號、互相看得到也刪得掉彼此的資料。

不需要設資料庫，也不需要先匯入題庫：第一次開網頁時會自動建表、匯入題庫。雲端主機的檔案系統不保證永久保存，SQLite 檔案在主機重開時可能被清掉，對展示版沒有影響（訪客資料本來就只留 12 小時）。本機要試展示版：

```bash
STUDY_PLANNER_DEMO=1 DATABASE_URL=sqlite:///demo.db streamlit run app/Home.py
```

## 資料庫與時間

- **schema 變更走 Alembic**（`db/migrations/versions/`）。網站第一次開交易時自動 `upgrade head`；改了 `db/models.py` 就要寫一支 migration，`tests/test_migrations.py` 會比對兩邊，對不上就紅。
- **時間戳一律存 UTC，「今天」照使用者的時區**（`users.tz`，預設 Asia/Taipei），只在 `core/clock.py` 換算。不能用 `date.today()`：部署在 UTC 的伺服器上，台灣早上 8 點前會拿到昨天。
- **重排每份計畫每天最多一次**，用條件式 UPDATE 搶 `plans.last_replanned_on`；兩個分頁同時打開也只有一個會寫入。
- **同時只有一份進行中的計畫**由資料庫保證（partial unique index），不只靠程式。
- **Claude 的每日額度存在 `api_usage` 表**，重開伺服器不會歸零。

## 測試

| 檔案 | 測什麼 |
|---|---|
| `tests/test_scoring.py` | 評分與分級，含 `data/golden_cases.yaml` 黃金案例 |
| `tests/test_planner.py` | 排程：前置順序、每日上限、容量利用率、可重現性、有效分數讓前置跟著高分後置提前 |
| `tests/test_replanner.py` | 落後重排：不亂動、砍項目順序、必學不砍 |
| `tests/test_integration.py` | 資料庫 → 排程 → 存檔 → 重排 → 打勾的完整路徑 |
| `tests/test_user_data.py` | 匯出含所有計畫、刪除的跨表順序、刪完帳號還能繼續用 |
| `tests/test_game_map.py` | 學習地圖：分區取最長前置鏈、題數不重不漏、換計畫進度不歸零、不算別人的 |
| `tests/test_map_art.py` | 地圖插畫：每題一個連結、後面的區畫在上方、一排只屬一個主題、S 形折返、區名不壓在小路上、小熊不蓋住關卡、只放行 HackerRank 網址、文字跳脫 |
| `tests/test_map_completion.py` | 地圖上的「我 submit 過了」：計畫內勾計畫項目、計畫外另存一筆、按兩次只記一次、取消要連舊計畫一起清、不存在的題目擋下 |
| `tests/test_review.py` | 回顧：照原本的日子分期、還沒到的日子不算、砍掉的題目留在分母、四種落後訊號分開數、只有過期後被挪才算落後（用真的排程器測）、舊計畫沒輪到的題不進分母 |
| `tests/test_calibration.py` | 估時校正：沒填、0 分鐘、重做的題不算（剛好等於預估的算），中位數不被一題拖走，筆數不夠不下結論，只撈自己打勾的項目 |
| `tests/test_map_plan_link.py` | 地圖與每日計畫連動：今天的關卡藍圈、過期的紅圈、被移出計畫的不標、小熊在今天的題目裡照路線順序走（照今日任務頁一題一題做，編號只往前）、地圖同主題的順序跟排程器一樣、今天做完回到路線 |
| `tests/test_stars.py` | 星等：一星看 Easy 3 題、二星 Medium 過半、三星 Hard 全做、不能跳級、觀念關沒有星 |
| `tests/test_task_data.py` | 題庫說明沒有被 CSV 逗號截斷、每列欄位數正確 |
| `tests/test_key_points.py` | 主題重點必須是字串：YAML 沒加引號的冒號會變成 dict、匯入時擋下、舊資料照樣顯示得出來 |
| `tests/test_encouragement.py` | 鼓勵訊息：範本照情境挑（今天做完優先、0/0 不算做完）、Claude 只有乾淨回答才採用（拒答、截斷、例外都退回範本）、每日額度與同題不重複、逾時與不重試、輸出去掉連結、送出的模型與參數 |
| `tests/test_explanations.py` | 計畫說明：沒 key 全是預存、單題失敗只退回那一題、來源標記寫進資料庫、輸出去掉連結、重用以前生成的說明不重複呼叫、每日額度、既有資料庫自動補欄位 |
| `tests/test_migrations.py` | Alembic：從零建表與 models 一致、舊資料庫接軌（補欄位、多的進行中計畫收起來、完成時間換成 UTC）、資料庫擋下第二份進行中計畫 |
| `tests/test_clock.py` | 時區：台灣早上 7 點已經是今天（UTC 還是昨天）、UTC 時間戳換成使用者的日期、壞掉的時區不會讓網站打不開 |
| `tests/test_daily_replan.py` | 每天只重排一次：同一天第二次不寫入、隔天會再檢查、另一個分頁先搶到就不重排 |
| `tests/test_quota_db.py` | 額度存資料庫：重開不歸零、退回沒用到的次數、不同用途分開算 |
| `tests/test_game_map.py`（續） | 重點路線依階段分區、經驗值（Easy 10／Medium 25／Hard 50）、重點題組 30 題且 Medium 過半 |
| `tests/test_adventure.py` | 冒險計時：分鐘無條件進位且有上限、同一題重按不重新計時、換題重新計時、打勾自動記分鐘（自己填的優先）、地圖計畫外完成也記分鐘並算進估時校正、刪帳號一併刪除 |
| `tests/test_community.py` | 自動找社群面經：只收搜尋結果裡真的有、而且在白名單內的引用、請求限定社群網域、暫停後原封不動接著跑、每日次數、失敗退回次數、找不到時說明、原文與整理分開存、同網址不重複存、沒 key 時頁面說明原因 |
| `tests/test_jd.py` | JD 與面經：面經不進排序、原文網址只收 http(s)、面經的寫法（DP、背包、雙指標）認得出來、引用一定是原文並指到關鍵字、長得像的詞不算（tech stack、Main Street）、泛稱不加分、題庫外技能另列、一份只算一次、markdown 不能注入、只刪得到自己的、清紀錄保留 JD、貼了 JD 的主題真的排得比較前面、頁面存檔與展示版範例 JD |
| `tests/test_calendar_export.py` | 每日提醒：一天一個事件、昨天的不匯出、台北時間換成 UTC、長度是當天總分鐘數、逗號分號跳脫、75 位元組折行不切壞中文、今日任務頁有下載 |
| `tests/test_demo.py` | 公開展示版：每個分頁一個訪客、範例計畫只留昨天一題沒做而且重排不會超時、過期只清訪客、展示版不呼叫 Claude、空資料庫自動匯入題庫、五個頁面對新訪客都畫得出來 |
| `tests/test_mcp_server.py` | MCP server：今天的題目與過期的題目、讀取不重排、題名不分大小寫且完全一樣的優先、對到好幾題不猜也不寫、自己說的分鐘數優先、沒說就用計時不拿預估頂替、按兩次只記一次、計畫外另存、分鐘數超出範圍或給 true 擋下、取消後再勾不把舊分鐘數報成新的、怪字元與超大題號給看得懂的錯誤、真的 MCP client 看得到兩個工具與唯讀標記、錯誤變成 Claude 讀得到的訊息、對到好幾題整條路都不寫入 |
| `tests/test_ui_smoke.py` | 真的送出表單、真的打勾、真的刪資料，確認頁面不會炸 |

UI 冒煙測試不是裝飾：`pytest` 全綠、伺服器回 200、log 乾淨的情況下，打勾功能曾經是一個無窮迴圈——`st.rerun()` 用拋例外實作，而那個例外會讓外層的交易 rollback，於是每次重跑都再標記一次。只有真的去點那個 checkbox 才會發現。

## 資料來源聲明

本專案所有資料均為**自行整理的公開題庫資訊與自行生成的模擬資料**，不包含任何前雇主的真實資料或程式碼。

JD 一律由使用者自行貼上，不爬取任何求職網站。
