# Oxford.hpappdir — 牛津词典（HP Prime / MicroPython）

把本文件夹放进计算器的 `C:\DATA\`（例如 `C:\DATA\Oxford.hpappdir`），
再把同级的 `oxford` 数据文件夹放进 `C:\DATA\`（即 `C:\DATA\oxford`）。

## 运行

在计算器的 Python 应用中打开并运行 `main.py`（或 `import main`）。

操作：

| 按键 | 功能 |
|---|---|
| 回车 | 输入英文单词查词（终端内输入后回车确认） |
| ↑ / ↓ | 词条内滚动 / 列表选择（长按连滚） |
| b | 按字母浏览词表（a–z 键直接跳字母） |
| 回车（列表内） | 查看所选词 |
| h | 最近查询历史 |
| o | 关于 / 数据说明 |
| q / Esc | 退出 |

> 输入查词时只需键入小写英文字母（含 `'` `-`），输完按回车；
> 未收录的词会列出相近词候选，也可以按 `b` 浏览找词。

## 数据

`main.py` 会自动探测数据目录：先尝试 Python 应用当前目录下的
`oxford/`，再尝试 `C:\DATA\oxford` / `C:\oxford`（后者需要打过 debug
补丁的固件，使用固件宽字符文件 API）。

数据文件格式（UTF-8，一个词条一行）：

- `oxford/c<a..z> / c0` — 十万词简明释义：`word \t 音标 \t 中文释义`
- `oxford/f<a..z>` — 牛津3000级完整双解：
  `word \t 音标 \t 中文释义 \t 英文释义 \t 例句`
- 字段内 `0x1E` 分行、`0x1F` 分段（词性|释义 / 英文|中文）
- `oxford/meta` — 词典元信息

界面与打包方式参考 nbprime-team（见项目根目录 README 的说明）。
