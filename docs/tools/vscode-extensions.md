# VS Code 必装扩展

> 新机恢复 VS Code 工作环境时的扩展清单。2026-12-19 记录，版本号为当时本机实测版本。

## 必装扩展

| 扩展 ID | 显示名 | 版本基线 | 用途 |
| --- | --- | --- | --- |
| `rjwang.vscode-office-enhanced` | Office Viewer Enhanced | `3.7.4` | 在 VS Code 中预览 Word、Excel、PDF、Markdown 等，支持导出内嵌图片的 HTML 与 Mermaid v11 图表 |
| `MS-CEINTL.vscode-language-pack-zh-hans` | Chinese (Simplified) (简体中文) Language Pack | `1.148.2026121910` | VS Code 简体中文界面语言包 |

### rjwang.vscode-office-enhanced（Office Viewer Enhanced）

- **发布者**：`rjwang`
- **当前版本**：`3.7.4`（本机实测）
- **市场页**：<https://marketplace.visualstudio.com/items?itemName=rjwang.vscode-office-enhanced>
- **源码仓库**：<https://github.com/rjwang1982/vscode-office>
- **定位**：`cweijan.vscode-office` 的增强分支，提供 Office 文档/PDF/Markdown 预览及相关导出能力。

#### 安装

```powershell
# 安装当前最新版
code --install-extension rjwang.vscode-office-enhanced

# 或固定到已验证版本
code --install-extension rjwang.vscode-office-enhanced@3.7.4
```

如迁移过扩展目录，请使用当前窗口实际使用的扩展目录（参考 [vscode-claude-session-restore README](../../tools/vscode-claude-session-restore/README.md) 中的 `VSCODE_EXTENSIONS` 说明）：

```powershell
code --extensions-dir "$env:VSCODE_EXTENSIONS" --install-extension rjwang.vscode-office-enhanced@3.7.4
```

安装后执行 `Developer: Reload Window` 或重开窗口。VS Code 1.97+ 如未激活，检查扩展视图的发布者信任状态。

#### 个人设置

本机在 `%APPDATA%\Code\User\settings.json` 中保存了以下设置：

```json
{
  "vscode-office.editorTheme": "Dracula",
  "vscode-office.editorLanguage": "zh_CN",
  "vscode-office.openOutline": false
}
```

#### 验证

- `code --list-extensions --show-versions` 应包含 `rjwang.vscode-office-enhanced@3.7.4`。
- 在 VS Code 中打开一个 `.docx` / `.xlsx` / `.pdf` 文件，应显示 Office 预览而不是二进制/提示安装扩展。
- 打开 Markdown 预览确认主题与语言设置生效。

#### 注意

- 本机曾同时安装原版 `cweijan.vscode-office@4.1.8`；2026-12-19 已卸载原版，仅保留 `rjwang.vscode-office-enhanced`，避免两个 Office 预览扩展重复注册。
- 卸载：`code --uninstall-extension rjwang.vscode-office-enhanced`。

### MS-CEINTL.vscode-language-pack-zh-hans（简体中文语言包）

- **发布者**：`MS-CEINTL`
- **当前版本**：`1.148.2026121910`（本机实测；语言包版本随 VS Code 版本和更新节奏变化，一般直接装最新版）
- **市场页**：<https://marketplace.visualstudio.com/items?itemName=MS-CEINTL.vscode-language-pack-zh-hans>
- **源码仓库**：<https://github.com/Microsoft/vscode-loc>
- **定位**：微软官方简体中文界面语言包。

#### 安装与启用

```powershell
code --install-extension MS-CEINTL.vscode-language-pack-zh-hans
```

安装后执行命令面板 **Configure Display Language**，选择“中文(简体)”，按提示重载窗口。

#### 验证

- `code --list-extensions --show-versions` 应包含 `ms-ceintl.vscode-language-pack-zh-hans`。
- 重载后 VS Code 菜单、命令面板和设置页显示为简体中文。

#### 卸载

```powershell
code --uninstall-extension MS-CEINTL.vscode-language-pack-zh-hans
```
