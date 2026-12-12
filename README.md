# 給 muse 的檔案總管（本機工具）

這是給muse安裝的檔案總管

可瀏覽muse 主機內的所有檔案
可執行一些 linux 命令

![截圖](001.jpg)

## 怎麼安裝

```bash
跟muse講：


直接把 https://github.com/mini888/muse-file-explorer 用 git clone 下載下來，放到本機的 file-explorer 資料夾，裡面有 server.py、run.sh、README.md、folder.png 四個檔案，原封不動。

請不要做成 Space，也不要重新設計、不要改寫成雲端版。

然後在本機執行 bash run.sh，用瀏覽器開 http://127.0.0.1:8765，畫面上方要有深色終端機的「執行程式」面板，可以跑 ps aux，左邊要有「快速位置」側欄。

如果下載下來的檔案跟上面不一樣，或跑起來畫面不一樣，先跟我說哪裡不一樣，不要自己重做一個。

要放到左方的 Space
```


## 注意

如果是這樣跟muse講，muse會仿照這個 repo 重寫一個類似的程式：
```base
幫我安裝 https://github.com/mini888/muse-file-explorer
並放到左方工具列的 Space 中
```

## 如果覺得這 repo 不可靠，可叫你的 muse 寫一個新的檔案總管：
```
做一個檔案總管，能用在沙箱外面使用

範圍：能瀏覽所有目錄，包含系統目錄

功能：
點資料夾進入、上一層、麵包屑跳轉、輸入路徑前往
顯示名稱、大小、修改時間，搜尋檔名、顯示隱藏檔
點檔案開內容：文字檔、程式碼直接顯示；Markdown 可切預覽和原始碼；HTML 可切原始碼和網頁預覽；圖片直接顯示
畫面上方放「執行程式」面板，輸入命令顯示結果，例如 ls、pwd、echo、df -h

介面繁體中文、台灣用詞，只看不改，只有我能用。
```


- 這個工具只綁定 127.0.0.1，也就是只有這台主機自己能連，不對外開放。
- 預設可以瀏覽整台主機 `/`，包含系統目錄。只看、不改：它不會刪除或修改任何檔案。
- 不要把這個服務對外公開，也不要用 `--root /` 以外的方式繞過限制。


Document icons created by Magnific - Flaticon:
https://www.flaticon.com/free-icon/folder_14703469?related_id=14703469
