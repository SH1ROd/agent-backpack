# Ubuntu fcitx5 + Rime 配置模板

完整迁移与验收步骤见 [docs/guides/ubuntu/fcitx5-rime.md](../../docs/guides/ubuntu/fcitx5-rime.md)。

- `fcitx5-config.example` → `~/.config/fcitx5/config`
  - 默认启用输入法（`ActiveByDefault=True`）
  - `Alt+Shift` 在 Rime / 英文键盘间切换
  - 清空 `AltTriggerKeys`，禁止单按 Shift 切到英文键盘（Shift 交给 Rime 内部中英切换）
- `fcitx5-profile.example` → `~/.config/fcitx5/profile`
  - 默认组包含 `keyboard-us` 与 `rime`，默认输入法 `rime`
- `rime-ice-sj-date.patch`
  - 针对 rime-ice `lua/date_translator.lua` 的 `sj` 补丁，使第一候选为 `YYYY-MM-DD_HHMMSS`
  - rime-ice 更新/重装后会被覆盖，需要重新应用并重新部署

注意：这些是模板文件，不包含任何密钥、订阅或私人配置。
