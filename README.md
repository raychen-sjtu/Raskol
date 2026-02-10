# raskol

陀思妥耶夫斯基作品人名统一：上传 TXT，选书名与风格，输出统一人名后的 TXT。

---

## 运行

```bash
pip install -r requirements.txt
streamlit run app.py
```

侧边栏选书名、风格（短称 / 经典名），主区上传文件后点「净化」，下载 TXT。

---

## 书目数据

`data/books.json`：单文件多书，每书 `mapping`（变体→标准）、`short`、`classic`。预置：罪与罚、卡拉马佐夫兄弟、白痴、群魔、少年、赌徒、被侮辱与被损害的、穷人、双重人格、死屋手记等。

---

## 命令行

```bash
python3 main.py   # 按 config.BOOK_ID 与 INPUT_BOOK 生成 data/book_clean_short.txt、book_clean_classic.txt
```

可选：`python3 align_classic_names.py` 用 Ollama/OpenAI 更新某书的经典名并写回 `books.json`。

---

## 结构

```
├── app.py           # Streamlit：上传 TXT，净化，下载 TXT
├── main.py          # 命令行批量
├── align_classic_names.py
├── config.py
├── data/books.json
└── modules/
```
