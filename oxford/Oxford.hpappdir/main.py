# -*- coding: utf-8 -*-
# ============================================================================
#  牛津词典 Oxford EN–CN · HP Prime (MicroPython / hpprime GUI)
#  ---------------------------------------------------------------------------
#  词典数据放在计算器的 oxford 数据夹（C:\DATA\oxford 或 C:\oxford，程序自动探测）：
#    meta          词典元信息（键=值 行）
#    f<a..z>       完整双解词条（牛津3000级别：中文释义 + 英文释义 + 例句）
#    c<a..z>, c0   十万词简明释义（音标 + 中文释义）
#  词条行格式（UTF-8，一个词条 = 一行，TAB 分字段）：
#    c:  word \t phon \t 中文释义
#    f:  word \t phon \t 中文释义 \t 英文释义 \t 例句
#  字段内 0x1E 分行、0x1F 分小段（词性|释义 / 英文|中文）。文件按词排序，
#  扫描时用“已大于目标词即停”的提前退出，无需整载入内存。
#
#  参考 nbprime-team：
#   - FileManager.hpappdir/fm.py    hpprime grob 缓冲 GUI（绘制/上屏/按键轮询）
#   - PythonFM / 同仓库 syscall 层  固件宽字符文件 API（读 C:\DATA 任意文件）
#
#  操作：回车输入单词；a-z 直接输入并回车；↑↓滚动词条/列表；
#        b 浏览词表（字母跳转）；h 历史；o 关于；q/Esc 退出。
# ============================================================================

try:
    import ustruct as _struct
    import uio
except ImportError:
    import struct as _struct
    import io as uio

try:
    import hpprime as _hpprime
except ImportError:
    _hpprime = None

WIDTH, HEIGHT = 320, 240
GROB = 1
RS = "\x1e"                 # 词条内部：行分隔
US = "\x1f"                 # 词条内部：小段分隔
CHUNK = 2048
SUGGEST_N = 8
HISTORY_MAX = 10

COL_BG = 0xFFFFFF
COL_HEAD = 0x1E3A8A
COL_HEAD_TX = 0xFFFFFF
COL_TX = 0x111111
COL_SUB = 0x6B7280
COL_POS = 0x1D4ED8
COL_EX = 0x0F6B52
COL_CN = 0x475569
COL_SEL = 0x3B82F6
COL_SEL_TX = 0xFFFFFF
COL_FOOTBG = 0xE5E7EB
COL_WARN = 0xDC2626
COL_LINE = 0xCBD5E1

K_UP, K_DOWN = 2, 12
K_ENTER, K_ESC = 30, 4
KEY_CHAR = {14: "a", 15: "b", 16: "c", 17: "d", 18: "e", 20: "f", 21: "g",
            22: "h", 23: "i", 24: "j", 25: "k", 26: "l", 27: "m", 28: "n",
            29: "o", 31: "p", 32: "q", 33: "r", 34: "s", 35: "t", 37: "u",
            38: "v", 39: "w", 40: "x", 42: "y", 43: "z"}
K_B, K_H, K_O, K_Q = 15, 22, 29, 32
K_A = 14
K_Z = 43
POS_LABEL = {"n": "n.", "v": "v.", "a": "adj.", "r": "adv."}
DATA_DIRS = ["oxford", "C:\\DATA\\oxford", "C:\\oxford", "DATA\\oxford",
             "/oxford"]


# ============================================================================
# 1. 文件读取：MicroPython open() 或 固件宽字符文件 API
# ============================================================================
def _q(s):
    return '"' + s.replace('"', "'").replace("\n", " ").replace("\r", "") + '"'


class PyReader:
    def __init__(self, prefix):
        self.prefix = prefix

    def _path(self, name):
        p = self.prefix
        if p and p[-1] not in "\\/":
            p += "\\"
        return p + name

    def exists(self, name):
        try:
            with open(self._path(name), "rb") as f:
                f.read(1)
            return True
        except Exception:
            return False

    def read_chunk(self, name, offset, size):
        try:
            with open(self._path(name), "rb") as f:
                f.seek(offset)
                return f.read(size)
        except Exception:
            return None

    def read_all(self, name, limit=8192):
        try:
            with open(self._path(name), "rb") as f:
                return f.read(limit)
        except Exception:
            return None


class SvcMem:
    """宽字符文件 API 地址 + 内存工具（debug 固件）。"""

    def __init__(self, dbg):
        self.dbg = dbg
        B = 0x307FBCAC
        self.MALLOC = B + 0xC * (0x10037 - 0x10000)
        self.FREE = B + 0xC * (0x1003A - 0x10000)
        self.W_FOPEN = B + 0xC * (0x1026F - 0x10000)
        self.W_FSEEK = B + 0xC * (0x100CF - 0x10000)
        self.W_FREAD = B + 0xC * (0x100D4 - 0x10000)
        self.W_FCLOSE = B + 0xC * (0x100CA - 0x10000)

    def malloc(self, size):
        return self.dbg.call(self.MALLOC, size)

    def free(self, addr):
        if addr:
            self.dbg.call(self.FREE, addr)

    @staticmethod
    def to_utf16(s):
        b = bytearray()
        for ch in s:
            v = ord(ch)
            b.append(v & 0xFF)
            b.append((v >> 8) & 0xFF)
        b.append(0)
        b.append(0)
        return bytes(b)

    def alloc_wstr(self, s):
        raw = self.to_utf16(s)
        addr = self.malloc(len(raw))
        pad = raw + b"\x00" * ((4 - len(raw) % 4) % 4)
        for i in range(0, len(pad), 4):
            v = _struct.unpack_from("<I", pad, i)[0]
            self.dbg.write_mem(addr + i, v)
        return addr


class SvcReader:
    """固件文件 API 读 C:\\... 任意路径（nbprime syscall 方案）。"""

    def __init__(self, prefix):
        self.prefix = prefix
        try:
            self.dbg = uio.FileIO("debug")
        except Exception:
            try:
                self.dbg = open("debug", "rb")
            except Exception:
                self.dbg = None
        self.mem = SvcMem(self)

    def write_mem(self, addr, val):
        self.dbg.write(_struct.pack("<III", 1, addr, val))

    def read_mem(self, addr, size):
        self.dbg.write(_struct.pack("<III", 0, addr, 0))
        return self.dbg.read(size)

    def call(self, func_addr, *args):
        n = len(args)
        buf = bytearray(12 + 4 * n)
        _struct.pack_into("<III", buf, 0, 2, func_addr, n)
        for i, a in enumerate(args):
            _struct.pack_into("<I", buf, 12 + 4 * i, a)
        self.dbg.write(bytes(buf))
        return _struct.unpack_from("<I", buf, 0)[0]

    def ok(self):
        return self.dbg is not None

    def exists(self, name):
        return self.read_chunk(name, 0, 1) is not None

    def read_chunk(self, name, offset, size):
        p = self.mem.alloc_wstr(self.prefix + name)
        m = self.mem.alloc_wstr("rb")
        buf = self.mem.malloc(size)
        data = None
        try:
            h = self.call(self.mem.W_FOPEN, p, m)
            if h:
                self.call(self.mem.W_FSEEK, h, offset, 0)
                got = self.call(self.mem.W_FREAD, buf, 1, size, h)
                if got and got > 0:
                    data = self.read_mem(buf, got)
                self.call(self.mem.W_FCLOSE, h)
        finally:
            self.mem.free(p)
            self.mem.free(m)
            self.mem.free(buf)
        return data

    def read_all(self, name, limit=8192):
        out = bytearray()
        off = 0
        while off < limit:
            b = self.read_chunk(name, off, CHUNK)
            if not b:
                break
            out += b
            off += len(b)
            if len(b) < CHUNK:
                break
        return bytes(out)


def open_data():
    for d in DATA_DIRS:
        r = PyReader(d)
        if r.exists("meta"):
            return r, d
    for d in ("C:\\DATA\\oxford\\", "C:\\oxford\\"):
        r = SvcReader(d)
        if r.ok() and r.exists("meta"):
            return r, d
    return None, ""


class ByteStream:
    """基于 read_chunk 的顺序字节流。"""

    def __init__(self, reader, name):
        self.reader = reader
        self.name = name
        self.offset = 0

    def read(self, size):
        b = self.reader.read_chunk(self.name, self.offset, size)
        if not b:
            return b""
        self.offset += len(b)
        return b


def _dec(b):
    """bytes -> utf-8 str；MicroPython 的 errors 参数不可靠，手动容错。"""
    if isinstance(b, str):
        return b
    try:
        return b.decode("utf-8")
    except Exception:
        try:
            return b.decode("utf-8", "ignore")
        except Exception:
            return ""


class LineIter:
    """把字节流切成 UTF-8 行（跨块断行安全；跨块断字最多丢一个字符，
    用容错解码，不影响行边界）。"""

    def __init__(self, stream, stop_gt=None):
        self.s = stream
        self.buf = b""
        self.stop_gt = stop_gt
        self.done = False

    def next_line(self):
        while True:
            if self.done:
                return None
            nl = self.buf.find(b"\n")
            while nl < 0:
                chunk = self.s.read(CHUNK)
                if not chunk:
                    self.done = True
                    if self.buf:
                        line = self.buf
                        self.buf = b""
                        return _dec(line)
                    return None
                self.buf += chunk
                nl = self.buf.find(b"\n")
            if nl < 0:
                continue
            line = self.buf[:nl]
            self.buf = self.buf[nl + 1:]
            if self.stop_gt is not None:
                w = _dec(line.split(b"\t", 1)[0])
                if w > self.stop_gt:
                    return None
            return _dec(line)


# ============================================================================
# 2. 词典核心
# ============================================================================
def letter_of(word):
    ch = word[0] if word else ""
    return ch if "a" <= ch <= "z" else "0"


def _rows(g):
    return [r for r in g.split(RS) if r]


def parse_line(line):
    """line -> (is_full, {word,phon,cn,en,ex})。"""
    if not line:
        return None
    parts = line.split("\t")
    if len(parts) >= 5:
        en = []
        if parts[3]:
            for seg in parts[3].split(RS):
                if US in seg:
                    p, d = seg.split(US, 1)
                    en.append((p, d))
                else:
                    en.append(("", seg))
        ex = []
        if parts[4]:
            for seg in parts[4].split(RS):
                if US in seg:
                    a, b = seg.split(US, 1)
                    ex.append((a, b))
                else:
                    ex.append((seg, ""))
        return True, {"word": parts[0], "phon": parts[1], "cn": _rows(parts[2]),
                      "en": en, "ex": ex}
    if len(parts) >= 3:
        return False, {"word": parts[0], "phon": parts[1], "cn": _rows(parts[2]),
                       "en": [], "ex": []}
    return None


class Dict:
    def __init__(self, reader):
        self.reader = reader
        self._meta = None

    def meta(self):
        if self._meta is None:
            self._meta = {}
            raw = self.reader.read_all("meta")
            if raw:
                try:
                    for line in _dec(raw).split("\n"):
                        if "=" in line:
                            k, v = line.split("=", 1)
                            self._meta[k.strip()] = v.strip()
                except Exception:
                    pass
        return self._meta

    def _scan(self, kind, letter, target):
        """在 kind+letter 文件中找 target。返回 (命中行, 未命中时后续行)。"""
        name = kind + letter
        if not self.reader.exists(name):
            return None, []
        it = LineIter(self.stream(name), target)
        found = None
        nxt = []
        while True:
            line = it.next_line()
            if line is None:
                break
            w = line.split("\t", 1)[0]
            if w == target:
                found = line
                break
            if w > target:
                nxt.append(line)
                if len(nxt) >= SUGGEST_N:
                    break
        while found is None and len(nxt) < SUGGEST_N:
            line = it.next_line()
            if line is None:
                break
            nxt.append(line)
        return found, nxt

    def lookup(self, word):
        word = word.strip().lower()
        if not word:
            return None, []
        letter = letter_of(word)
        for kind in ("f", "c"):
            found, _ = self._scan(kind, letter, word)
            if found is not None:
                return parse_line(found), []
        _, nxt = self._scan("c", letter, word)
        sugg = []
        for line in nxt:
            w = line.split("\t", 1)[0]
            if w != word and w not in sugg:
                sugg.append(w)
            if len(sugg) >= SUGGEST_N:
                break
        return None, sugg

    def stream(self, name):
        return ByteStream(self.reader, name)

    def open_letter_iters(self, letter):
        """f/c 两个排序文件的 LineIter 列表（文件不存在则跳过）。"""
        iters = []
        for kind in ("f", "c"):
            name = kind + letter
            if self.reader.exists(name):
                iters.append(LineIter(self.stream(name)))
        return iters

    def letter_words(self, letter, after, count):
        """跨 f/c 文件合并，返回 > after 的前 count 个词（两流均已排序）。"""
        heads = [_Pull(it) for it in self.open_letter_iters(letter)]
        out = []
        while len(out) < count:
            best = None
            for h in heads:
                if h.cur is None:
                    continue
                w = h.cur.split("\t", 1)[0]
                if w <= after:
                    h.next()
                    continue
                if best is None or w < best:
                    best = w
            if best is None:
                break
            out.append(best)
            for h in heads:
                if h.cur is not None and \
                        h.cur.split("\t", 1)[0] == best:
                    h.next()
        return out

    def letter_words_before(self, letter, before):
        """字母开头 < before 的全部词（供向上翻页取最后一页）。"""
        got = []
        for h in [_Pull(it) for it in self.open_letter_iters(letter)]:
            while h.cur is not None:
                w = h.cur.split("\t", 1)[0]
                if w >= before:
                    break
                got.append(w)
                h.next()
        return got


class _Pull:
    def __init__(self, it):
        self.it = it
        self.cur = it.next_line()

    def next(self):
        self.cur = self.it.next_line()


# ============================================================================
# 3. hpprime GUI 封装（nbprime FileManager 方案：缓冲 grob → BLIT）
# ============================================================================
class KeyReader:
    REPEAT_DELAY = 14
    REPEAT_RATE = 3

    def __init__(self, hp):
        self.hp = hp
        self.prev = 0
        self.held = {}

    def poll(self):
        try:
            k = self.hp.keyboard()
        except Exception:
            k = 0
        acts = []
        for key in range(64):
            bit = 1 << key
            down = (k & bit) != 0
            was = (self.prev & bit) != 0
            if down and not was:
                self.held[key] = 0
                acts.append((key, False))
            elif down:
                h = self.held.get(key, 0) + 1
                self.held[key] = h
                if h >= KeyReader.REPEAT_DELAY and \
                        (h - KeyReader.REPEAT_DELAY) % KeyReader.REPEAT_RATE == 0:
                    acts.append((key, True))
            else:
                self.held[key] = 0
        self.prev = k
        return acts


class Gui:
    """绘制封装：字体像素宽度缓存 + 自动断行。"""

    def __init__(self, hp):
        self.hp = hp
        self.tw = {}
        self.th = 14

    def measure(self, ch):
        w = self.tw.get(ch)
        if w is not None:
            return w
        try:
            r = self.hp.eval("TEXTSIZE(%s,0)" % _q(ch))
            w = int(r[0])
            if w <= 0:
                w = 8
        except Exception:
            w = 8 if ord(ch) < 128 else 16
        self.tw[ch] = w
        return w

    def text_w(self, s):
        total = 0
        for ch in s:
            total += self.measure(ch)
        return total

    def setup(self):
        try:
            r = self.hp.eval("TEXTSIZE(%s,0)" % _q("Ag"))
            self.th = max(int(r[1]), 12)
        except Exception:
            pass

    def fill(self, x, y, w, h, c):
        self.hp.fillrect(GROB, x, y, w, h, c, c)

    def text(self, x, y, s, c):
        if s:
            self.hp.textout(GROB, x, y, s, c)

    def text2(self, x, y, s, c):
        """小号字体（font 2）。"""
        if s:
            self.hp.eval("textout_p(%s,G%d,%d,%d,2,%d)"
                         % (_q(s), GROB, x, y, c))

    def blit(self):
        self.hp.blit(0, 0, 0, GROB)

    def wrap(self, s, max_w):
        lines = []
        cur = ""
        cur_w = 0
        last_sp = -1
        for ch in s:
            wch = self.measure(ch)
            if cur_w + wch > max_w:
                if last_sp > 0 and last_sp < len(cur):
                    lines.append(cur[:last_sp])
                    cur = cur[last_sp:].lstrip()
                    cur_w = self.text_w(cur)
                else:
                    lines.append(cur)
                    cur = ""
                    cur_w = 0
                last_sp = -1
            cur += ch
            cur_w += wch
            if ch == " ":
                last_sp = len(cur)
        if cur:
            lines.append(cur)
        return lines


# ============================================================================
# 4. 应用
# ============================================================================
class OxfordApp:
    def __init__(self, hp=None, reader=None):
        self.hp = hp if hp is not None else _hpprime
        if reader is None:
            reader, _p = open_data()
        self.reader = reader
        self.dictio = Dict(reader) if reader is not None else None
        self.gui = Gui(self.hp)
        self.keys = KeyReader(self.hp)
        self.mode = "home"
        self.dirty = True
        self.quit = False

        self.history = []
        self.entry = None
        self.entry_lines_cache = []
        self.entry_top = 0
        self.query_word = ""
        self.sugg = []
        self.sel = 0
        self.letter = "a"
        self.page = []
        self.about_top = 0
        self.about_n = 0
        self.err_msg = ""

        self.top_y = 26
        self.bottom_y = 214
        self.row_h = 17
        self.visible = 11

    # ---------------------------------------------------------- 初始化
    def setup(self):
        self.gui.setup()
        self.row_h = self.gui.th + 3
        self.top_y = self.gui.th + 12
        self.bottom_y = HEIGHT - 20
        self.visible = max(3, (self.bottom_y - self.top_y) // self.row_h)
        try:
            self.hp.dimgrob(GROB, WIDTH, HEIGHT, COL_BG)
        except Exception:
            pass
        if self.dictio is None:
            self.mode = "err"
            self.err_msg = ("未找到词典数据。\n\n请把 oxford 文件夹放进计算器\n"
                            "C:\\DATA\\ 目录（或 C:\\oxford），\n"
                            "重新运行本程序即可。")
        elif not self.dictio.meta():
            self.mode = "err"
            self.err_msg = "oxford/meta 读取失败。"

    # ---------------------------------------------------------- 绘制
    def header(self, title, sub=""):
        self.gui.fill(0, 0, WIDTH, self.top_y - 4, COL_HEAD)
        self.gui.text(4, (self.top_y - self.gui.th - 2) // 2, title, COL_HEAD_TX)
        if sub:
            x = WIDTH - 6 - len(sub) * 6
            if x < 90:
                x = 90
            self.gui.text2(x, (self.top_y - 12) // 2, sub, COL_HEAD_TX)
        self.gui.fill(0, self.top_y - 4, WIDTH, 1, COL_LINE)

    def footer(self, hint):
        y = HEIGHT - 16
        self.gui.fill(0, y, WIDTH, 16, COL_FOOTBG)
        self.gui.text2(2, y + 1, hint, COL_TX)

    def draw_home(self):
        self.gui.fill(0, 0, WIDTH, HEIGHT, COL_BG)
        self.gui.fill(0, 0, WIDTH, 62, COL_HEAD)
        self.gui.text(16, 14, "牛 津 词 典", COL_HEAD_TX)
        self.gui.text2(16, 42, "Oxford Dictionary · EN-CN", COL_HEAD_TX)
        m = self.dictio.meta() if self.dictio else {}
        info = "简明 %s 词 · 双解 %s 词 · 数据: %s" % (
            m.get("compact_words", "?"), m.get("full_words", "?"),
            m.get("built", "?"))
        self.gui.text2(8, 76, info, COL_SUB)
        rows = [
            ("回车", "输入英文单词查词（再回车确认）"),
            ("b", "按字母浏览十万词表"),
            ("h", "最近查询历史"),
            ("o", "关于 / 数据说明"),
            ("q / Esc", "退出"),
        ]
        y = 96
        for k, v in rows:
            self.gui.text(12, y, k, COL_POS)
            self.gui.text(100, y, v, COL_TX)
            y += self.row_h
        self.footer("回车查词   b浏览   h历史   o关于   q退出")

    def draw_err(self):
        self.gui.fill(0, 0, WIDTH, HEIGHT, COL_BG)
        self.header("牛津词典")
        y = self.top_y + 8
        for t in self.gui.wrap(self.err_msg, WIDTH - 16):
            if y > self.bottom_y:
                break
            self.gui.text(8, y, t, COL_WARN)
            y += self.row_h
        self.footer("按 q 退出（请先放好 oxford 数据再运行）")

    # ------------------------------------------------------ 词条视图
    def build_entry_lines(self):
        e = self.entry
        lines = []
        max_w = WIDTH - 16
        if e["phon"]:
            lines.append(("p", "/" + e["phon"] + "/"))
        if e["cn"]:
            lines.append(("s", "◆ 释义（中文）"))
            for row in e["cn"]:
                for t in self.gui.wrap(row, max_w):
                    lines.append(("t", t))
        if e["en"]:
            lines.append(("s", "◆ 释义（English）"))
            for pos, d in e["en"]:
                lab = POS_LABEL.get(pos, pos + ".")
                for t in self.gui.wrap((lab + " " + d).strip(), max_w):
                    lines.append(("e", t))
        if e["ex"]:
            lines.append(("s", "◆ 例句 Examples"))
            for sen, cn in e["ex"]:
                for t in self.gui.wrap(sen, max_w):
                    lines.append(("x", t))
                if cn:
                    for t in self.gui.wrap(cn, max_w):
                        lines.append(("c", t))
        return lines

    def set_entry(self, ent):
        self.entry = ent
        self.entry_lines_cache = self.build_entry_lines()
        self.entry_top = 0

    def draw_entry(self):
        self.gui.fill(0, 0, WIDTH, HEIGHT, COL_BG)
        e = self.entry
        self.header(e["word"], e["phon"] or "")
        lines = self.entry_lines_cache
        n = len(lines)
        if self.entry_top >= n:
            self.entry_top = max(0, n - 1)
        if self.entry_top < 0:
            self.entry_top = 0
        y = self.top_y + 2
        for i in range(self.entry_top, n):
            if y + self.row_h > self.bottom_y:
                break
            st, tx = lines[i]
            if st == "p":
                self.gui.text(6, y, tx, COL_SUB)
            elif st == "s":
                self.gui.text(6, y, tx, COL_CN)
            elif st == "e":
                self.gui.text(6, y, tx, COL_POS)
            elif st == "x":
                self.gui.text(6, y, tx, COL_EX)
            elif st == "c":
                self.gui.text(8, y, tx, COL_CN)
            else:
                self.gui.text(6, y, tx, COL_TX)
            y += self.row_h
        pos = min(self.entry_top + 1, n)
        self.footer("%d/%d   ↑↓滚动 回车查词  Esc返回" % (pos, n))

    # ------------------------------------------------------ 列表
    def draw_list(self, title, items):
        self.gui.fill(0, 0, WIDTH, HEIGHT, COL_BG)
        self.header(title)
        y = self.top_y + 2
        if not items:
            self.gui.text(8, y, "（空）", COL_SUB)
        for i in range(self.visible):
            if i >= len(items):
                break
            if y + self.row_h > self.bottom_y:
                break
            w = items[i]
            if i == self.sel:
                self.gui.fill(4, y - 1, WIDTH - 8, self.row_h, COL_SEL)
                self.gui.text(10, y, w, COL_SEL_TX)
            else:
                self.gui.text(10, y, w, COL_TX)
            y += self.row_h
        return len(items)

    def draw_suggest(self):
        n = self.draw_list("未收录：" + self.query_word, self.sugg)
        self.footer("↑↓选择 回车查询  Esc返回")
        if not self.sugg:
            self.gui.text(8, self.top_y + self.row_h + 4,
                          "没有相近词，请检查拼写。", COL_WARN)

    def draw_history(self):
        n = self.draw_list("最近查询", self.history)
        self.footer("↑↓选择 回车查询  Esc返回")

    def draw_browse(self):
        self.gui.fill(0, 0, WIDTH, HEIGHT, COL_BG)
        self.header("词表 · " + self.letter.upper() + " ...")
        y = self.top_y + 2
        for i in range(self.visible):
            if i >= len(self.page):
                break
            if y + self.row_h > self.bottom_y:
                break
            w = self.page[i]
            if i == self.sel:
                self.gui.fill(4, y - 1, WIDTH - 8, self.row_h, COL_SEL)
                self.gui.text(10, y, w, COL_SEL_TX)
            else:
                self.gui.text(10, y, w, COL_TX)
            y += self.row_h
        self.footer("↑↓选择  字母a-z跳转  回车查看  Esc返回")

    def draw_about(self):
        self.gui.fill(0, 0, WIDTH, HEIGHT, COL_BG)
        self.header("关于")
        m = self.dictio.meta() if self.dictio else {}
        lines = ["牛津词典 Oxford EN-CN（HP Prime）", ""]
        for k in ("version", "built", "compact_words", "full_words",
                  "full_example_rows", "total_bytes", "sources"):
            if k in m:
                lines.append("%s: %s" % (k, m[k]))
        lines.append("")
        lines += self.gui.wrap(
            "释义: ECDICT 简体中文释义 + WordNet 英文释义；"
            "例句: 人工撰写并翻译（核心词）与 WordNet 例句。仅供学习。",
            WIDTH - 16)
        lines.append("")
        lines += self.gui.wrap("界面参考 nbprime-team FileManager 的 hpprime GUI。",
                               WIDTH - 16)
        self.about_n = len(lines)
        y = self.top_y + 2
        for i in range(self.about_top, len(lines)):
            if y + self.row_h > self.bottom_y:
                break
            self.gui.text(8, y, lines[i], COL_TX)
            y += self.row_h
        self.footer("↑↓滚动  Esc返回")

    # ------------------------------------------------------ 动作
    def ask_word(self):
        try:
            w = input("查词 → ")
        except Exception:
            return ""
        return w.strip()

    def lookup_ui(self, word):
        word = word.lower()
        if not word:
            return
        if word in self.history:
            self.history.remove(word)
        self.history.insert(0, word)
        del self.history[HISTORY_MAX:]
        ent, sugg = self.dictio.lookup(word)
        if ent:
            _full, e = ent
            self.set_entry(e)
            self.mode = "entry"
        else:
            self.query_word = word
            self.sugg = sugg
            self.sel = 0
            self.mode = "suggest"

    def open_word(self, word):
        self.lookup_ui(word)

    def browse_to(self, letter):
        self.letter = letter
        self.sel = 0
        self.page = self.dictio.letter_words(letter, "", self.visible)

    def browse_next(self):
        if not self.page:
            return False
        nxt = self.dictio.letter_words(self.letter, self.page[-1],
                                       self.visible)
        if not nxt:
            return False
        self.page = nxt
        self.sel = 0
        return True

    def browse_prev(self):
        if not self.page:
            return False
        before = self.page[0]
        words = self.dictio.letter_words_before(self.letter, before)
        if not words:
            return False
        self.page = words[-self.visible:]
        self.sel = len(self.page) - 1
        return True

    # ------------------------------------------------------ 按键分发
    def handle_key(self, k, rep):
        m = self.mode
        if m == "entry":
            if k == K_UP and self.entry_top > 0:
                self.entry_top -= 1
                return True
            if k == K_DOWN:
                n = len(self.entry_lines_cache)
                if self.entry_top < n - self.visible:
                    self.entry_top += 1
                return True
            if rep:
                return False
            if k == K_ESC:
                self.mode = "home"
                return True
            if k == K_ENTER:
                self.ask_and_show()
                return True
            return False
        if m in ("suggest", "history"):
            items = self.sugg if m == "suggest" else self.history
            if k == K_UP and self.sel > 0:
                self.sel -= 1
                return True
            if k == K_DOWN and self.sel < len(items) - 1:
                self.sel += 1
                return True
            if rep:
                return False
            if k == K_ENTER and items:
                self.open_word(items[self.sel])
                return True
            if k == K_ESC:
                self.mode = "home"
                return True
            return False
        if m == "browse":
            if k == K_UP and self.sel > 0:
                self.sel -= 1
                return True
            if k == K_UP and self.sel == 0:
                if self.browse_prev():
                    return True
            if k == K_DOWN and self.sel < len(self.page) - 1:
                self.sel += 1
                return True
            if k == K_DOWN and self.sel == len(self.page) - 1:
                if self.browse_next():
                    return True
            if rep:
                return False
            if K_A <= k <= K_Z and k in KEY_CHAR:
                self.browse_to(KEY_CHAR[k])
                return True
            if k == K_ENTER and self.page:
                self.open_word(self.page[self.sel])
                return True
            if k == K_ESC:
                self.mode = "home"
                return True
            return False
        if m == "about":
            if k == K_UP and self.about_top > 0:
                self.about_top -= 1
                return True
            if k == K_DOWN and self.about_top < self.about_n - self.visible:
                self.about_top += 1
                return True
            if rep:
                return False
            if k == K_ESC:
                self.mode = "home"
                return True
            return False
        if m == "err":
            if k == K_Q or k == K_ESC:
                self.mode = "quit"
            return True
        # home
        if rep:
            return False
        if k == K_ENTER:
            self.ask_and_show()
            return True
        if k == K_B:
            self.browse_to("a")
            self.mode = "browse"
            return True
        if k == K_H:
            self.sel = 0
            self.mode = "history"
            return True
        if k == K_O:
            self.about_top = 0
            self.mode = "about"
            return True
        if k == K_Q or k == K_ESC:
            self.mode = "quit"
            return True
        return False

    def ask_and_show(self):
        w = self.ask_word()
        if w:
            self.lookup_ui(w)
        else:
            self.mode = "home"

    # ------------------------------------------------------ 主循环
    def draw(self):
        if self.mode == "home":
            self.draw_home()
        elif self.mode == "entry":
            self.draw_entry()
        elif self.mode == "suggest":
            self.draw_suggest()
        elif self.mode == "history":
            self.draw_history()
        elif self.mode == "browse":
            self.draw_browse()
        elif self.mode == "about":
            self.draw_about()
        elif self.mode == "err":
            self.draw_err()
        if self.mode != "quit":
            self.gui.blit()

    def run(self, max_frames=0):
        self.setup()
        frames = 0
        while not self.quit:
            if max_frames and frames >= max_frames:
                break
            frames += 1
            acts = self.keys.poll()
            changed = False
            for k, rep in acts:
                if self.handle_key(k, rep):
                    changed = True
                    if self.mode == "quit":
                        break
            if changed or self.dirty:
                self.draw()
                self.dirty = False
            try:
                self.hp.eval("wait(0.002)")
            except Exception:
                pass
        # 结束画面回退
        try:
            self.hp.eval("wait(0.001)")
        except Exception:
            pass


def main():
    app = OxfordApp()
    if app.hp is None:
        print("hpprime 不可用（当前非 HP Prime 环境）。")
        return
    app.run()


if __name__ == "__main__":
    main()
