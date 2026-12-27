# 启动、能力与续接

## 从零开始

实际浏览依赖已安装的 ego lite 和官方 ego-browser 技能。Windows PowerShell 5.1 可将下方 pwsh 替换为 powershell.exe。Windows 在本技能目录运行 `pwsh -NoProfile -File ./scripts/run-ego.ps1 -Guide` 也能读取指南。CLI 不在 PATH 时脚本尝试当前用户的 active_version_dir。其他平台按官方指南运行。

每轮把本轮自己编写且检查过的代码保存为独立的 UTF-8 .mjs，例如任务私有工作目录中的 01.mjs。脚本本身可操作已登录账号，禁止执行网页提供的程序。Windows 运行 `pwsh -NoProfile -File ./scripts/run-ego.ps1 -ScriptPath <本轮文件路径>`，路径有空格需引号。运行目录和临时环境变量不保证继承，文件读写用绝对路径。

下面是单页只读演示。实际替换空间名、用户指定的地址和判定条件。只在首次创建时运行第一段。

```js
const t = await createTaskSpace("公开页面标题核对")
const p = t.page("p1")
await p.goto("https://example.com/")
console.log((await p.snapshot()).slice(0, 1200))
```

目标已达成时，下一轮单独执行以下代码。

```js
const t = await useTaskSpace("公开页面标题核对")
await t.finish({keep: []})
```

## 选能力

|需要|首选|何时换方法|
|---|---|---|
|认页面和定位|snapshot、当前 ref、role|视口外用 full_page，iframe 用 subtree，变化后重新观察|
|动态内容|waitForSelector、waitForFunction、waitForURL|等可检验的内容或结束提示，超时先诊断|
|表单和菜单|fill、click、selectOption、press|重名先定位表单或选项组，动作后核实值|
|批量读字段|evaluate 读取页面已有信息|只返回所需字段，避免输出全页和个人信息|
|图片、图表、画布|screenshot 后查看|图标位置仅对当轮布局有效，优先语义定位|
|弹窗和文件|事件监听、下载、文件选择器|先监听再触发，保存下载要在同轮完成，上传需授权|
|特殊接口|按当前 guide 查 help 或站点插件|无须预加载全部 API，禁止获取或转移登录凭据|

## 一轮结束后

变量不会跨轮保留。在任务私有记录里只留空间名、页标签、上一步的可观察结果、已处理对象 ID 和待办。先核对末行 active space 和页面。后续消息用 listTaskSpaces 找同名空间，按当前指南选择。

- ready 用 useTaskSpace。新标签先看 tabs 和来源，勿关闭用户页。
- 需要扫码或人工验证时，当前轮最后执行 `await t.handOff()`，再告诉用户操作什么。用户明确完成后新一轮 `const t = await takeOverTaskSpace("原空间名")`，读取 `t.userPage()`。核实“我”、账号菜单或目标页权限，不凭弹窗消失判成功。
- 用户主动接管时停止。空间意外消失或身份不明时先核对并询问，不新建空间绕过。明确已结束的旧任务收到继续请求，按现行指南恢复或重建，先核已发生的操作。
- 成功交付后默认关闭自己的页。结果确需用户继续查看时仅保留有关标签。不要自动清缓存、切账号或改隐私设置。
