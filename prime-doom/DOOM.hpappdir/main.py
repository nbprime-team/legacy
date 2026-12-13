try:
    import ustruct as struct
    import uio
    import hpprime
except ImportError:
    import struct
    import io as uio
class PrimeDebug:
    def __init__(self, filename="debug"):
        try:
            self.f = uio.FileIO("debug")
        except:
            self.f = open(filename, "rb")
        print("[+] Debug interface opened.")

    def close(self):
        if self.f: self.f.close()

    def write_mem(self, addr, val):
        self.f.write(struct.pack("<III", 1, addr, val))

    def read_mem(self, addr, size):
        self.f.write(struct.pack("<III", 0, addr, 0))
        return self.f.read(size)

    def call(self, func_addr, *args):
        arg_count = len(args)
        fmt = "<III" + "I" * arg_count
        buf = bytearray(struct.calcsize(fmt))
        struct.pack_into(fmt, buf, 0, 2, func_addr, arg_count, *args)
        self.f.write(buf)
        return struct.unpack_from("<I", buf, 0)[0]
        
    def write_mem_bytes(self, addr, data):
        pad_len = (4 - (len(data) % 4)) % 4
        data += b'\x00' * pad_len
        
        for i in range(0, len(data), 4):
            val = struct.unpack("<I", data[i:i+4])[0]
            self.write_mem(addr + i, val)

BASE = 0x307FBCAC
def get_addr(int_id):
    return BASE + 0xC * (int_id - 0x10000)

# 定义地址常量 (根据你的固件版本)
ADDR_MALLOC = get_addr(0x10037) # 请替换为你实际的地址
ADDR_FREE   = get_addr(0x1003A)
# === ELF 常量 ===
class ElfTools:
    """处理 HP Prime 特殊限制的工具集"""
    
    @staticmethod
    def str_to_utf16le_bytes(s):
        """
        手动将字符串转换为 UTF-16LE 字节流 (无 BOM，结尾双NULL)
        解决 MicroPython encode 只有 UTF-8 的问题
        """
        res = bytearray()
        for char in s:
            val = ord(char)
            res.append(val & 0xFF)
            res.append((val >> 8) & 0xFF)
        res.append(0)
        res.append(0)
        return bytes(res)

    @staticmethod
    def get_elf_memory_size(filename):
        """只读取 ELF 头部，计算需要的内存总大小 (MemSize)"""
        required_size = 0
        try:
            with uio.FileIO(filename, "rb") as f:
                ehdr = f.read(52)
                if len(ehdr) < 52 or ehdr[0:4] != b'\x7fELF':
                    print("[-] Invalid ELF header")
                    return 0
                
                e_phoff = struct.unpack_from("<I", ehdr, 28)[0]
                e_phentsize = struct.unpack_from("<H", ehdr, 42)[0]
                e_phnum = struct.unpack_from("<H", ehdr, 44)[0]
                
                f.seek(e_phoff)
                PT_LOAD = 1
                for i in range(e_phnum):
                    ph_data = f.read(e_phentsize)
                    p_type = struct.unpack_from("<I", ph_data, 0)[0]
                    p_vaddr = struct.unpack_from("<I", ph_data, 8)[0]
                    p_memsz = struct.unpack_from("<I", ph_data, 20)[0]
                    
                    if p_type == PT_LOAD:
                        end_addr = p_vaddr + p_memsz
                        if end_addr > required_size:
                            required_size = end_addr
                            
        except Exception as e:
            print("[-] Error parsing ELF: " + str(e))
            return 0
        
        return (required_size + 3) & ~3
class ShellcodeElfLoader:
    def __init__(self, dbg):
        self.dbg = dbg
        self.loader_addr = 0
        self.loaded_elf_base = 0
        self.entry_point = 0
        # 这里填入编译好的 loader.bin 的字节码
        self.loader_code = b'\x0b\x00\x00\xea\x04\x00-\xe5\x04\xe0-\xe5o\x02\x01\xef\x04\x00-\xe5\x04\xe0-\xe5\xca\x00\x01\xef\x04\x00-\xe5\x04\xe0-\xe5\xd4\x00\x01\xef\x04\x00-\xe5\x04\xe0-\xe5\xcf\x00\x01\xefh2\x9f\xe5\xf0O-\xe9\x030\x8f\xe0\x00 \xa0\xe1\x01`\xa0\xe1\x03\x00\x93\xe8d\xd0M\xe2\x04\x00\x8d\xe5\xb8\x10\xcd\xe1\x02\x00\xa0\xe1\x04\x10\x8d\xe2\xe7\xff\xff\xeb\x00@P\xe2s\x00\x00\n\x040\xa0\xe1\x01 \xa0\xe34\x10\xa0\xe3,\x00\x8d\xe2\xe6\xff\xff\xeb\x01\x00P\xe3j\x00\x00\x1a\xbc"\xdd\xe1\x142\x9f\xe5\x03\x00R\xe1f\x00\x00\x1aH\x10\x9d\xe5\x00 \xa0\xe3\x04\x00\xa0\xe1\xdf\xff\xff\xeb\xb85\xdd\xe1\x00\x00S\xe3x\x00\x00\n\x00P\xa0\xe3\x05p\xa0\xe1\x0c\xa0\x8d\xe2\x04\x00\x00\xea\xb85\xdd\xe1\x02\x00[\xe3\x14p\x9d\x05\x05\x00S\xe1\x19\x00\x00\xda\x040\xa0\xe1\x01 \xa0\xe3 \x10\xa0\xe3\n\x00\xa0\xe1\xcb\xff\xff\xeb\x0c\xb0\x9d\xe5\x01P\x85\xe2\x01\x00[\xe3\xf1\xff\xff\x1a\x1c0\x9d\xe5\x14\x80\x9d\xe5H\x90\x9d\xe5\x00\x00S\xe3\x08\x80\x86\xe0\x85\x92\x89\xe0K\x00\x00\x1a  \x9d\xe5\x03\x00R\xe1U\x00\x00\x8a\t\x10\xa0\xe1\x00 \xa0\xe3\x04\x00\xa0\xe1\xbc\xff\xff\xeb\xb85\xdd\xe1\x05\x00S\xe1\xe5\xff\xff\xca\x04\x00\xa0\xe1\xb1\xff\xff\xeb\x00\x00W\xe3/\x00\x00\n\x070\x96\xe7\x07p\x86\xe0\x00\x00S\xe3+\x00\x00\n\x00 \xa0\xe3\x08\xc0\xa0\xe3\x02\x00\xa0\xe1\x02\xe0\xa0\xe1\x11\x00S\xe3\x04\xe0\x97\x05\x04\x00\x00\n\x12\x00S\xe3\x04\x00\x97\x05\x01\x00\x00\n\x13\x00S\xe3\x04\xc0\x97\x05\x080\xb7\xe5\x01 \x82\xe2\x00\x00S\xe3d\x00R\x13\x01\x10\xa0\x13\x00\x10\xa0\x03\xf0\xff\xff\x1a\x00\x00^\xe3\x00\x00P\x13\x15\x00\x00\n\x00\x00\\\xe3\x08\xc0\xa0\x03\x0c\x00P\xe1\x11\x00\x00:\x0c\x00@\xe0\x00\x00\\\xe1\x01\x10\x81\xe2\xfb\xff\xff\x9a\x00\x00Q\xe3\x0b\x00\x00\n\x81\x11\x86\xe0\x0e0\x86\xe0\x0e\x10\x81\xe0\x04 \xd3\xe5\x080\x83\xe2\x17\x00R\xe3\x08\x00\x13\x05\x00 \x96\x07\x02 \x86\x00\x00 \x86\x07\x01\x00S\xe1\xf6\xff\xff\x1a\x000\xa0\xe3~\xff\x17\xee\xfd\xff\xff\x1a\x9a?\x07\xee\x15?\x07\xeeD0\x9d\xe5\x03\x00\x86\xe0d\xd0\x8d\xe2\xf0\x8f\xbd\xe8\x04\x00\xa0\xe1t\xff\xff\xeb\x00\x00\xa0\xe3d\xd0\x8d\xe2\xf0\x8f\xbd\xe8\x10\x10\x9d\xe5\x00 \xa0\xe3\x04\x00\xa0\xe1s\xff\xff\xeb\x1c \x9d\xe5\x040\xa0\xe1\x0b\x10\xa0\xe1\x08\x00\xa0\xe1k\xff\xff\xeb\x1c0\x9d\xe5  \x9d\xe5\x03\x00R\xe1\xa9\xff\xff\x9a\x030\x88\xe0\x02\x80\x88\xe0\x00 \xa0\xe3\x01 \xc3\xe4\x08\x00S\xe1\xfc\xff\xff\x1a\xa2\xff\xff\xea\x04\x00\xa0\xe1[\xff\xff\xeb\xda\xff\xff\xeah\x02\x00\x00\x7fE\x00\x00r\x00b\x00\x00\x00'
        
    def upload_loader(self):
        """上传 Shellcode 加载器"""
        size = len(self.loader_code)
        if size == 0: 
            print("[!] Warning: loader_code is empty!")
            return False
        
        print("[*] Allocating loader shellcode ({} bytes)...".format(size))
        self.loader_addr = self.dbg.call(ADDR_MALLOC, (size + 3) & ~3)
        
        if self.loader_addr == 0:
            print("[-] Malloc failed for loader")
            return False
            
        print("[*] Uploading loader to 0x{:08X}".format(self.loader_addr))
        self.dbg.write_mem_bytes(self.loader_addr, self.loader_code)
        return True

    def load_elf(self, filename):
        """使用shellcode加载ELF文件"""
        print("[*] Loading ELF using shellcode: {}".format(filename))
        
        # 1. 计算 ELF 所需内存
        mem_size = ElfTools.get_elf_memory_size(filename)
        print("[*] ELF requires memory: {} bytes".format(mem_size))
        
        if mem_size == 0: 
            return None
        
        # 2. 分配目标内存
        self.loaded_elf_base = self.dbg.call(ADDR_MALLOC, mem_size)
        print("[*] Allocated Target Memory at: 0x{:08X}".format(self.loaded_elf_base))
        
        if self.loaded_elf_base == 0:
            print("[-] Target malloc failed")
            return None
        
        # 3. 准备文件名参数
        path_bytes = ElfTools.str_to_utf16le_bytes("C:\\DATA\\DOOM.hpappdir\\" + filename)
        path_addr = self.dbg.call(ADDR_MALLOC, len(path_bytes))
        self.dbg.write_mem_bytes(path_addr, path_bytes)
        
        try:
            # 4. 调用shellcode加载器
            print("[*] Calling shellcode loader...")
            self.entry_point = self.dbg.call(self.loader_addr, path_addr, self.loaded_elf_base)
            
            print("[+] Shellcode returned Entry Point: 0x{:08X}".format(self.entry_point))
            
            if self.entry_point == 0 or self.entry_point < 0x30000000:
                print("[-] Loading failed (Entry point suspicious)")
                return None
                
            return self.entry_point
            
        finally:
            # 清理路径内存
            if path_addr: 
                self.dbg.call(ADDR_FREE, path_addr)
    
    def unload(self):
        """卸载ELF和shellcode"""
        if self.loaded_elf_base:
            self.dbg.call(ADDR_FREE, self.loaded_elf_base)
            print("[+] ELF Memory Freed")
            self.loaded_elf_base = 0
            self.entry_point = 0
        
        if self.loader_addr:
            self.dbg.call(ADDR_FREE, self.loader_addr)
            print("[+] Shellcode Memory Freed")
            self.loader_addr = 0

            
class LogReader:
    def __init__(self, debug_interface, log_struct_addr):
        self.dbg = debug_interface
        self.addr = log_struct_addr
        self.local_head = 0
        self.log_size = 4096 # 必须与 C 代码中的 LOG_BUFFER_SIZE 一致

    def process(self):
        # 1. 读取当前的 head 指针 (struct 里的第一个成员, 4字节)
        # 假设 C 编译器没有 padding，head 在偏移 0 处
        try:
            head_bytes = self.dbg.read_mem(self.addr, 4)
            remote_head = struct.unpack("<I", head_bytes)[0]
        except Exception as e:
            print("[Log] Read Error:", e)
            return

        if remote_head > self.local_head:
            # 有新数据
            diff = remote_head - self.local_head
            
            # 简单起见，这里假设单次读取不会超过 Buffer 大小
            # 如果环形回绕了，分两次读或者直接读一段
            # 为了效率，我们计算出要在环形缓冲区读取的范围
            
            start_idx = self.local_head % self.log_size
            end_idx = remote_head % self.log_size
            
            new_data = b""
            
            if end_idx > start_idx:
                # 没回绕，直接读一段
                # buffer 起始地址 = self.addr + 4
                data_addr = self.addr + 4 + start_idx
                new_data = self.dbg.read_mem(data_addr, end_idx - start_idx)
            else:
                # 回绕了，分两段读：尾部 + 头部
                # 1. 读到 buffer 尾部
                len1 = self.log_size - start_idx
                if len1 > 0:
                    new_data += self.dbg.read_mem(self.addr + 4 + start_idx, len1)
                # 2. 读头部剩余
                if end_idx > 0:
                    new_data += self.dbg.read_mem(self.addr + 4, end_idx)
            
            # 打印日志 (替换换行符以适应终端)
            try:
                # MicroPython 的 print 可能不支持 end=''，视情况而定
                print(new_data.decode('utf-8', 'ignore'), end='')
            except Exception as e:
                print("error decoding")
                print(new_data)
                
            self.local_head = remote_head
class DOOM_KEY:
    """
    Mirrors the doom_key_t enum from PureDOOM.h.
    These are the values the C code expects for game actions.
    """
    # System Keys
    UNKNOWN = -1
    TAB = 9
    ENTER = 13
    ESCAPE = 27
    SPACE = 32
    BACKSPACE = 127
    PAUSE = 0xff

    # Modifiers
    CTRL = 0x9D      # 0x80 + 0x1d
    SHIFT = 0xB6     # 0x80 + 0x36
    ALT = 0xB8       # 0x80 + 0x38

    # Arrow Keys
    LEFT_ARROW = 0xac
    UP_ARROW = 0xad
    RIGHT_ARROW = 0xae
    DOWN_ARROW = 0xaf

    # Function Keys
    F1 = 0xBB        # 0x80 + 0x3b
    F2 = 0xBC
    F3 = 0xBD
    F4 = 0xBE
    F5 = 0xBF
    F6 = 0xC0
    F7 = 0xC1
    F8 = 0xC2
    F9 = 0xC3
    F10 = 0xC4
    F11 = 0xD7       # 0x80 + 0x57
    F12 = 0xD8       # 0x80 + 0x58
    
    # Alphanumeric & Symbols
    APOSTROPHE = 39
    COMMA = 44
    MINUS = 45
    PERIOD = 46
    SLASH = 47
    NUM_0 = 48
    NUM_1 = 49
    NUM_2 = 50
    NUM_3 = 51
    NUM_4 = 52
    NUM_5 = 53
    NUM_6 = 54
    NUM_7 = 55
    NUM_8 = 56
    NUM_9 = 57
    SEMICOLON = 59
    EQUALS = 61
    LEFT_BRACKET = 91
    RIGHT_BRACKET = 93
    A = 97
    B = 98
    C = 99
    D = 100
    E = 101
    F = 102
    G = 103
    H = 104
    I = 105
    J = 106
    K = 107
    L = 108
    M = 109
    N = 110
    O = 111
    P = 112
    Q = 113
    R = 114
    S = 115
    T = 116
    U = 117
    V = 118
    W = 119
    X = 120
    Y = 121
    Z = 122

class HP_KEY:
    """
    Represents the physical key scan codes on the HP Prime G1.
    These are the values received from the OS.
    """
    # --- Top Row ---
    ESC = 0x01
    HELP = 0x95
    APPS = 0xB1
    
    # --- Soft Keys (F1-F6) ---
    F1_SYMB = 0x91
    F2_PLOT = 0x93
    F3_NUM = 0xB2
    # F4 missing from your list, assuming it's 0xB3 based on sequence
    F4_VIEWS = 0xB3
    F5_CAS = 0xB4
    F6_VIEW_COPY = 0xB5

    # --- Arrow Keys ---
    UP = 0x03
    DOWN = 0x05
    LEFT = 0x02
    RIGHT = 0x04

    # --- Core Action Keys ---
    ENTER = 0x0D
    ON_CANCEL = 0x83 # Usually for exiting, good for ESC
    BACKSPACE = 0x0C
    SPACE = 0x20
    
    # --- Modifiers ---
    SHIFT = 0x8B
    ALPHA = 0xB6

    # --- Central Keypad ---
    VARS = 0x41      # A
    TOOLBOX = 0x42   # B
    MATH_TPL = 0x43  # C
    FRAC = 0x45      # E (a b/c)
    POW = 0x46       # ^
    SIN = 0x47
    COS = 0x48
    TAN = 0x49
    LN = 0x4A        # J
    LOG = 0x4B       # K
    X_SQUARED = 0x4C # L
    PLUS_MINUS = 0x4D # M
    PARENTHESIS = 0x4E # N
    EEX = 0x50       # P
    
    # --- Numpad Area ---
    NUM_7 = 0x51
    NUM_8 = 0x52
    NUM_9 = 0x53
    NUM_4 = 0x55
    NUM_5 = 0x56
    NUM_6 = 0x57
    NUM_1 = 0x59
    NUM_2 = 0x5A
    NUM_3 = 0x33
    NUM_0 = 0x30
    PERIOD = 0xB8
    
    # --- Numpad Operators ---
    DIVIDE = 0x54
    MULTIPLY = 0x58
    SUBTRACT = 0xB7
    ADD = 0xB9
class DoomConfigBuilder:
    def __init__(self, dbg):
        self.dbg = dbg
        self.allocations = [] # Track to free later if needed
        
        # 默认配置
        self.args = ["doom", "-iwad", "C:\\DATA\\DOOM.hpappdir\\doom1.wad"]
        self.envs = {
            "HOME": "C:\\DATA\\DOOM.hpappdir",
            "DOOMWADDIR": "C:\\DATA\\DOOM.hpappdir"
        }
        # 默认键位 (HP Scan Code -> Doom Key ID)
        # 0x4B: UP, 0x4A: DOWN, 0x4C: LEFT, 0x4D: RIGHT (JKLM)
        # 0x0D: CTRL(Fire), 0x20: SPACE(Use), 0x8B: SHIFT(Run)
        # 0x01: ESC, 0xB9: ENTER
        self.keys = [
            # --- 1. Movement ---
            # Using physical arrow keys
            (HP_KEY.UP,         DOOM_KEY.UP_ARROW),
            (HP_KEY.DOWN,       DOOM_KEY.DOWN_ARROW),
            (HP_KEY.LEFT,       DOOM_KEY.LEFT_ARROW),
            (HP_KEY.RIGHT,      DOOM_KEY.RIGHT_ARROW),
            
            # --- 2. Core Actions ---
            (HP_KEY.ENTER,      DOOM_KEY.CTRL),      # Fire / Confirm Menu
            (HP_KEY.SPACE,      DOOM_KEY.SPACE),     # Use / Open Doors
            (HP_KEY.SHIFT,      DOOM_KEY.SHIFT),     # Run
            (HP_KEY.ALPHA,      DOOM_KEY.ALT),       # Strafe Modifier
            
            # --- 3. System & Menus ---
            (HP_KEY.ESC,        DOOM_KEY.ESCAPE),    # Main Menu
            (HP_KEY.BACKSPACE,  DOOM_KEY.BACKSPACE), # Back in Menus
            (HP_KEY.APPS,       DOOM_KEY.TAB),       # Toggle Automap
            (HP_KEY.ADD,        DOOM_KEY.ENTER),     # The '+' key as alternative menu confirm
            
            # --- 4. Menu Responses (Y/N) ---
            (HP_KEY.F1_SYMB,    DOOM_KEY.Y),         # 'Y' for "Yes, quit" etc.
            (HP_KEY.F2_PLOT,    DOOM_KEY.N),         # 'N' for "No"

            # --- 5. Weapon Selection (Numpad) ---
            (HP_KEY.NUM_1,      DOOM_KEY.NUM_1),     # Fist / Chainsaw
            (HP_KEY.NUM_2,      DOOM_KEY.NUM_2),     # Pistol
            (HP_KEY.NUM_3,      DOOM_KEY.NUM_3),     # Shotgun
            (HP_KEY.NUM_4,      DOOM_KEY.NUM_4),     # Chaingun
            (HP_KEY.NUM_5,      DOOM_KEY.NUM_5),     # Rocket Launcher
            (HP_KEY.NUM_6,      DOOM_KEY.NUM_6),     # Plasma Gun
            (HP_KEY.NUM_7,      DOOM_KEY.NUM_7),     # BFG 9000
        ]

    def _alloc_str(self, s):
        """分配字符串并返回地址"""
        # C 代码需要以 null 结尾的 ASCII/UTF-8
        b = s.encode('utf-8') + b'\x00'
        # 对齐
        size = (len(b) + 3) & ~3
        addr = self.dbg.call(ADDR_MALLOC, size)
        self.dbg.write_mem_bytes(addr, b)
        self.allocations.append(addr)
        return addr

    def _alloc_ptr_array(self, pointers):
        """分配指针数组"""
        size = len(pointers) * 4
        if size == 0: return 0
        addr = self.dbg.call(ADDR_MALLOC, size)
        data = b''
        for p in pointers:
            data += struct.pack("<I", p)
        self.dbg.write_mem_bytes(addr, data)
        self.allocations.append(addr)
        return addr

    def build(self):
        print("[*] Building configuration structure...")
        
        # 1. 构建 ARGV
        arg_ptrs = [self._alloc_str(x) for x in self.args]
        argv_addr = self._alloc_ptr_array(arg_ptrs)
        
        # 2. 构建 ENV
        env_struct_size = 8 # char* name, char* val
        env_array_addr = 0
        if self.envs:
            env_array_addr = self.dbg.call(ADDR_MALLOC, len(self.envs) * env_struct_size)
            self.allocations.append(env_array_addr)
            
            i = 0
            for k, v in self.envs.items():
                k_addr = self._alloc_str(k)
                v_addr = self._alloc_str(v)
                # 写入 ConfigEnv 结构体: {ptr_name, ptr_val}
                self.dbg.write_mem(env_array_addr + i * 8, k_addr)
                self.dbg.write_mem(env_array_addr + i * 8 + 4, v_addr)
                i += 1

        # 3. 构建 KEYMAP
        key_struct_size = 4 # uint16 hp, uint16 doom
        key_array_addr = 0
        if self.keys:
            key_array_addr = self.dbg.call(ADDR_MALLOC, len(self.keys) * key_struct_size)
            self.allocations.append(key_array_addr)
            
            data = b''
            for hp_code, doom_code in self.keys:
                data += struct.pack("<HH", hp_code, doom_code)
            self.dbg.write_mem_bytes(key_array_addr, data)

        # 4. 构建主 Config 结构体
        # struct BootConfig { magic, argc, argv, env_count, envs, key_count, keys }
        config_size = 28 # 7 * 4 bytes
        config_addr = self.dbg.call(ADDR_MALLOC, config_size)
        

        # 注意: 0xDOOMCNFG 在 Python 3.x 语法中不合法，上面应该写整数值
        # DOOMCNFG = 0x444F4F4D (DOOM) + CNFG... 让我们简化一下，用硬编码
        # 0x47464E43 是 'CNFG' (LE), 0x4D4F4F44 是 'DOOM'.
        # 简单点用 0xD00BC760 (Doom Config近似)
        MAGIC = 0xD00BC760 
        payload = struct.pack("<IIIIIII", MAGIC, len(self.args), argv_addr, len(self.envs), env_array_addr, len(self.keys), key_array_addr)
        
        self.dbg.write_mem_bytes(config_addr, payload)
        self.allocations.append(config_addr)
        
        print("[+] Config built at: 0x{:08X}".format(config_addr))
        return config_addr, MAGIC

    def free_all(self):
        # 逆序释放
        for addr in reversed(self.allocations):
            self.dbg.call(ADDR_FREE, addr)
        self.allocations = []
# === 修改使用示例 ===
def run_doom():
    print("--- HP Prime Doom Loader (Shellcode Accelerated) ---")
    dbg = None
    loader = None
    config_builder = None
    try:
        dbg = PrimeDebug()
        loader = ShellcodeElfLoader(dbg)
        
        # 上传shellcode加载器
        if not loader.upload_loader():
            print("[-] Failed to upload shellcode loader")
            return
        
        # 使用shellcode加载ELF
        entry_point = loader.load_elf("puredoom.elf")

        if entry_point:
            print("[*] Calling entry point (Expect Log Addr return)...")
            config_builder = DoomConfigBuilder(dbg)
            config_addr, _ = config_builder.build()
            
            print("[*] Calling entry point with Config...")
            input("Press Enter to Launch...") # 给你时间准备看日志
            
            # 传入 config_addr 作为第一个参数 (R0)
            log_addr = dbg.call(entry_point, config_addr, 0)
            
            print("[+] C Init returned. Log Structure at: 0x{:08X}".format(log_addr))
            
            if log_addr == 0 or log_addr < 0x30000000:
                 print("[!] Invalid log address returned. Did C code crash early?")
                 return

            logger = LogReader(dbg, log_addr)
            
            print("--- Streaming Logs (Press Ctrl+C to stop) ---")
            
            while True:
                logger.process()
                t = hpprime.ticks()
                while hpprime.ticks() < t + 100:
                    pass

    except KeyboardInterrupt:
        print("\n[!] Interrupted by user.")
    except Exception as e:
        print("[!!] An error occurred: " + str(e))
    finally:
        if config_builder:
            config_builder.free_all()
        if loader is not None:
            loader.unload()
        if dbg is not None:
            dbg.close()

        print("--- Loader has shut down. ---")
        

run_doom()
