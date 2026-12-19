# 搜狗输入法自定义短语：时间戳快捷输入

> 新机恢复个人输入习惯的参考模板。2026-12-19 记录，内容不含账号、设备标识或隐私信息。

## 用途

在任意文本输入框输入英文触发词，快速输出当前日期/时间，便于会话命名、日志和笔记加时间戳。

| 触发词 | 表达式 | 输出示例 |
| --- | --- | --- |
| `rq` | `#$year-$month_mm-$day_dd` | `2026-12-19` |
| `sj` | `#$year-$month_mm-$day_dd_$fullhour_hh$minute$second` | `2026-12-19_162209` |
| `ss`（默认注释中的示例，未启用） | `#$year年$month月$day_dd日 $fullhour:$minute:$second` | `2026年12月19日 16:22:09` |

说明：

- `sj` 中的下划线用于分隔日期与时间，输出格式与 `YYYY-MM-DD_HHMMSS-主题` 的会话命名一致。
- 使用 `$fullhour_hh`（而不是 `$fullhour`）确保小时固定两位：`$fullhour` 的说明示例是 `2、8、13、23`，`$fullhour_hh` 是 `02、08、13、23`（需输入法 3.1 版及以上）。

## 本机文件位置

```text
%USERPROFILE%\AppData\LocalLow\SogouPY\PhraseEdit.txt
```

- 本机实测该文件为 **UTF-16 LE（带 BOM）**；直接用编辑器另存为其他编码可能导致搜狗无法识别。
- 推荐通过搜狗输入法“属性设置 → 高级 → 自定义短语”（以当前版本界面为准）维护；若直接替换文件，建议先退出/重启搜狗输入法，避免运行中的进程回写覆盖。
- 修改前先备份：

```powershell
$phrase = "$env:USERPROFILE\AppData\LocalLow\SogouPY\PhraseEdit.txt"
Copy-Item $phrase "$phrase.bak" -ErrorAction SilentlyContinue
```

### Ubuntu / Linux（搜狗输入法 Linux 版）

> 历史方案说明：本机已于 2026-12-19 迁移到 fcitx5 + Rime（雾凇拼音），详见 [Ubuntu fcitx5 + Rime 配置](../guides/ubuntu/fcitx5-rime.md)。以下 Sogou Linux 说明仅适用于仍保留搜狗 fcitx4 的机器。

在 Ubuntu 24.04 + 搜狗输入法 4.2.1.145 实测，Linux 版的真实路径与生效方式与 Windows 不同：

```text
~/.config/sogoupinyin/dict/PCPYDict/phrase/PhraseEdit.txt
~/.config/sogoupinyin/dict/PCPYDict/sgim_phrases.bin
```

**推荐方式：通过搜狗设置界面添加**（会同时更新 `sgim_phrases.bin` 并重载，最可靠）：

1. 打开“搜狗输入法个人版 → 属性设置 → 常用 → 自定义短语设置”。
2. 点击“添加新定义”，分别添加：
   - 缩写 `rq`，位置 `1`，自定义短语 `#$year-$month_mm-$day_dd`
   - 缩写 `sj`，位置 `1`，自定义短语 `#$year-$month_mm-$day_dd_$fullhour_hh$minute$second`
3. 点击“确定”保存；主设置窗口再点击“确定”。
4. 验收：输入 `rq` 时候选第 1 项应为 `YYYY-MM-DD`；输入 `sj` 时第 1 项应为 `YYYY-MM-DD_HHMMSS`（不带空格和冒号）。
   - 搜狗自带短语也会提供 `rq` / `sj` 的日期时间候选（格式含中文或空格/冒号），自定义短语放在位置 1 时会优先显示。

**关于直接编辑 `PhraseEdit.txt`**（实测注意事项）：

- 搜狗配置工具只在“自定义短语设置”窗口打开时监视该目录；直接改文件后需要保持设置窗口打开并触发保存，或重启相关界面。
- 配置工具会先用 `file -b` 检查文本类型，只接受旧版 `file` 输出 `UTF-8 Unicode text` / `ASCII text` / `UTF-16 Unicode text`。新版 Ubuntu 的 `file` 对 UTF-16 文件会输出 `Unicode text, UTF-16, little-endian text`，直接写入 Windows 模板可能被判为异常；建议使用上面的界面方式。
- 修改前同时备份二进制短语库：

```bash
phrase="$HOME/.config/sogoupinyin/dict/PCPYDict/phrase/PhraseEdit.txt"
dict="$HOME/.config/sogoupinyin/dict/PCPYDict/sgim_phrases.bin"
cp -p "$phrase" "$phrase.bak"
cp -p "$dict" "$dict.bak"
```

- 回退：关闭搜狗设置窗口，用备份覆盖 `sgim_phrases.bin`（必要时覆盖 `PhraseEdit.txt`），重启输入法或重新登录。

## 模板内容

以下为 `PhraseEdit.txt` 的实际内容（包含搜狗自带的注释说明；真正生效的是末尾三条中的 `rq`、`sj`，`ss` 为注释示例）：

```text
;  搜狗输入法--自定义短语配置文件

;  自定义短语说明：
;  1、自定义短语支持多行、空格、指定位置。
;  2、每条自定义短语最多支持30000个汉字，总共支持100000条自定义短语。
;  3、自定义短语的格式如下：

;  单行的格式：
;  字符串+英文逗号+数字（指定排序位置）=短语

;  多行的格式：
;  字符串+英文逗号+数字（指定排序位置）=
;  多行短语

;  具体格式可以参考下面的实例。
;  4、最多支持100000行自定义短语。
;  5、自定义短语的用途有：快捷输入手机号、邮箱、诗词、小短文等，大家可以自由发挥。
;  6、时间函数功能。具体定义格式如下：;  字符串+英文逗号+数字（指定排序位置）=#表达式
;  注意：表达式以英文#开头，后面的表达式中的每一个函数的前面都包含有英文$。
;  函数表如下：
;  函数        含义        举例
;  $year        年(4位)     2006、2008
;  $year_yy    年(2位)     06、08
;  $month         月          12、8、3
;  $month_mm      月          12、08、03        //此函数在输入法3.1版之后（含）有效
;  $day         日          3、13、22
;  $day_dd    日           03、13、22    //此函数在输入法3.1版之后（含）有效
;  $weekday     星期        0、1、2、5、6
;  $fullhour    时(24小时制)      2、8、13、23
;  $fullhour_hh    时(24小时制)      02、08、13、23        //此函数在输入法3.1版之后（含）有效
;  $halfhour    时(12小时制)    2、8、10、11
;  $halfhour_hh    时(12小时制)    02、08、10、11        //此函数在输入法3.1版之后（含）有效
;  $ampm        AM、PM(英)    AM、PM（大写）
;  $minute      分          02、08、15、28
;  $second      秒          02、08、15、28
;  $year_cn     年(中文4位)    二〇〇六
;  $year_yy_cn    年(中文2位)    〇六
;  $month_cn    月(中文)    十二、八、三
;  $day_cn      日(中文)    三、十三、二十二
;  $weekday_cn     星期(中文)    日、一、二、五、六
;  $fullhour_cn    时(中文24时制)    二、八、十三、二十三
;  $halfhour_cn    时(中文12时制)    二、八、一、十一
;  $ampm_cn     上午下午(中文)    上午、下午
;  $minute_cn    分(中文)    零二、零八、十五、二十八
;  $second_cn    秒(中文)    零二、零八、十五、二十八
;  具体你可以参考这个文件最下面的例子，实际体验一下就明白了。
;  你可以用自定义短语来做一个带动态时间的多行回信落款。
;  ss,1=#$year年$month月$day_dd日 $fullhour:$minute:$second

rq,1=#$year-$month_mm-$day_dd
sj,1=#$year-$month_mm-$day_dd_$fullhour_hh$minute$second
```

## 恢复与验证

1. 备份现有 `PhraseEdit.txt`（见上）。
2. 通过搜狗输入法自定义短语界面导入/维护，或替换文件后重启输入法。
3. 在记事本或任意输入框中输入 `rq`，应出现当前日期；输入 `sj`，应出现 `日期_时分秒`。
4. 若输出异常，检查文件编码是否为 UTF-16 LE（带 BOM）以及是否被输入法回写覆盖。

回退：把备份的 `PhraseEdit.txt.bak` 覆盖回 `PhraseEdit.txt` 并重启输入法。

## 注意

- 模板只包含时间戳短语，可安全放在公开仓库。
- 若以后添加手机号、邮箱、地址等个人短语，不要提交到公开仓库，应放到私有资产目录。
