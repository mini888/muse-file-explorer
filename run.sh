#!/bin/bash
# 啟動本機檔案總管，瀏覽器開啟 http://127.0.0.1:8765
cd "$(dirname "$0")"
python3 server.py "$@"
