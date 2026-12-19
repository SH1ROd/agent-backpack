# VS Code 自定义快捷键

> 新机恢复个人 VS Code 按键习惯的参考模板。2026-12-19 从本机 `%APPDATA%\Code\User\keybindings.json` 读取。

## 说明

- VS Code 的 User 层快捷键保存在 `%APPDATA%\Code\User\keybindings.json`；VS Code 快捷键界面里的 **Default** 层来自内置命令和扩展，不会写进这个文件。
- 下面列出的 12 条就是本机全部与默认不同的用户配置；其中 4 条以 `-` 开头的是取消默认绑定的负向规则。
- 本机 `settings.json` 与 `profiles` 中没有其他键盘快捷键相关覆盖。

## 快捷键一览

| 快捷键 | 命令 | 生效条件 | 作用 |
| --- | --- | --- | --- |
| `Shift+Alt+N` | `explorer.newFile` | 全局 | 资源管理器中新建文件 |
| `Ctrl+Shift+Alt+N` | `explorer.newFolder` | 全局 | 资源管理器中新建文件夹 |
| `Alt+I` | `workbench.view.extension.claude-dev-ActivityBar` | Cline 活动栏视图启用时 | 打开/聚焦 Cline（`saoudrizwan.claude-dev`）侧边栏 |
| `Ctrl+Alt+=`（`ctrl+alt+oem_plus`） | `editor.action.fontZoomIn` | 全局 | 增大编辑器字体 |
| `Ctrl+Alt+-`（`ctrl+alt+oem_minus`） | `editor.action.fontZoomOut` | 全局 | 减小编辑器字体 |
| `Ctrl+Alt+W` | `workbench.files.action.showActiveFileInExplorer` | 全局 | 在资源管理器中定位当前文件 |
| `Shift+Alt+R` | `revealFileInOS` | 仅编辑器获得焦点时 | 在系统文件资源管理器中显示当前文件 |
| `Shift+Alt+R`（负向） | `-revealFileInOS` | `!editorFocus` | 取消编辑器失焦时的默认/正向绑定 |
| `Ctrl+Shift+Alt+C` | `copyRelativeFilePath` | 编辑器失焦时 | 复制相对路径 |
| `Ctrl+K Ctrl+Shift+C`（负向） | `-copyRelativeFilePath` | 编辑器失焦时 | 移除默认的相对路径复制快捷键 |
| `Ctrl+Shift+Alt+C` | `copyRelativeFilePath` | 编辑器聚焦时 | 复制相对路径 |
| `Ctrl+K Ctrl+Shift+C`（负向） | `-copyRelativeFilePath` | 编辑器聚焦时 | 移除默认的相对路径复制快捷键 |

等价效果说明：

- `revealFileInOS` 通过“正向 + 负向”组合，最终只在编辑器聚焦时响应 `Shift+Alt+R`。
- `copyRelativeFilePath` 从默认的 `Ctrl+K Ctrl+Shift+C` 改为全场景使用 `Ctrl+Shift+Alt+C`，并移除旧快捷键。
- `Alt+I` 依赖 Cline 扩展；未安装或禁用时该快捷键不会产生效果。

## 模板内容

以下为本机 `%APPDATA%\Code\User\keybindings.json` 原文：

```jsonc
// Place your key bindings in this file to override the defaults
[
    {
        "key": "shift+alt+n",
        "command": "explorer.newFile"
    },
    {
        "key": "ctrl+shift+alt+n",
        "command": "explorer.newFolder"
    },
    {
        "key": "alt+i",
        "command": "workbench.view.extension.claude-dev-ActivityBar",
        "when": "viewContainer.workbench.view.extension.claude-dev-ActivityBar.enabled"
    },
    {
        "key": "ctrl+alt+oem_plus",
        "command": "editor.action.fontZoomIn"
    },
    {
        "key": "ctrl+alt+oem_minus",
        "command": "editor.action.fontZoomOut"
    },
    {
        "key": "ctrl+alt+w",
        "command": "workbench.files.action.showActiveFileInExplorer"
    },
    {
        "key": "shift+alt+r",
        "command": "revealFileInOS"
    },
    {
        "key": "shift+alt+r",
        "command": "-revealFileInOS",
        "when": "!editorFocus"
    },
    {
        "key": "ctrl+shift+alt+c",
        "command": "copyRelativeFilePath",
        "when": "!editorFocus"
    },
    {
        "key": "ctrl+k ctrl+shift+c",
        "command": "-copyRelativeFilePath",
        "when": "!editorFocus"
    },
    {
        "key": "ctrl+shift+alt+c",
        "command": "copyRelativeFilePath",
        "when": "editorFocus"
    },
    {
        "key": "ctrl+k ctrl+shift+c",
        "command": "-copyRelativeFilePath",
        "when": "editorFocus"
    }
]
```

## 恢复与验证

1. 先备份现有的 `%APPDATA%\Code\User\keybindings.json`：

   ```powershell
   $kb = "$env:APPDATA\Code\User\keybindings.json"
   Copy-Item $kb "$kb.bak" -ErrorAction SilentlyContinue
   ```

2. 把上面的 JSON 内容写入 `%APPDATA%\Code\User\keybindings.json`（如使用 VS Code Settings Sync，注意不要与云端同步覆盖冲突）。
3. 执行 `Developer: Reload Window` 或重启 VS Code。
4. 在“键盘快捷方式”界面搜索对应命令，确认显示的是自定义按键；逐项测试：
   - 资源管理器内 `Shift+Alt+N` / `Ctrl+Shift+Alt+N`；
   - 编辑器内 `Ctrl+Shift+Alt+C` 复制相对路径，`Ctrl+K Ctrl+Shift+C` 不再触发；
   - 编辑器聚焦时 `Shift+Alt+R` 打开系统资源管理器，失焦时无效；
   - `Alt+I` 打开 Cline 侧边栏（需安装 Cline 扩展）；
   - `Ctrl+Alt+=` / `Ctrl+Alt+-` 调整编辑器字体大小。

回退：用备份的 `keybindings.json.bak` 覆盖回去或直接删除 `keybindings.json` 中的自定义条目。
