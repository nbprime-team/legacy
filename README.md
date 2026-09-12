# legacy

> ⚠️ **AI 生成 / 辅助创作：DeepSeek V4.1 Flash**

该目录用于存放 Prime 平台上其他语言编写（PPL 和/或 MicroPython）的程序。主要目的是**为开发者减轻工作量**，他们可以选择移植这些程序至二进制平台而不是从头开始写。

入选标准：有实际价值、制作精良完善，且**实际使用中表现出明显的性能缺陷**。

该目录不提供**任何形式的稳定性保证**：内容可能被任意添加、修改或删除，**目录本身也可能被移除**。因此任何时候不要依赖其中的源码或其他资源。

## 目录

入口目录统一为 `prime-<name>`（小写连字符）；各子项目自带说明文件。

| 目录 | 内容 | 状态 | 说明文件 |
|---|---|---|---|
| `prime-c/` | 自托管 C 编译器（机上编辑 → 本地编译 → ELF 加载运行） | 完整 | `README.md` |
| `prime-code/` | PrimeCode 机上编辑器 | v1（0.9.1c）完整；**v2 仅有说明、未收录源码** | `README.md`、`src/v1/readme.md`、`src/v2/readme.md` |
| `prime-mc/` | MC KMAT 3D 示例（`KM3D` 自制渲染，v1.1） | 完整 | `README.md` |
| `prime-oxford/` | Oxford 词典（`oxford/` 为词典数据） | 完整 | `Oxford.hpappdir/README.md` |

## 命名与保留约定

- 目录名统一小写连字符（`prime-<name>`）；说明文件统一为 `README.md`；
- `*.hpappdir/`、`*.hpapp*` 是计算器侧**应用标识**，保留原名（改名会破坏导入）；
- `prime-code/src/v2/readme.md` 保留，以记录版本脉络。
