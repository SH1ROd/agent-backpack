# 新机环境配置攻略

这里归档新电脑（Ubuntu / Windows）恢复 AI 编程环境的长篇攻略、快速清单与配置模板。

## Ubuntu

- [Ubuntu 新电脑快速配置清单](ubuntu/quick-start.md) — 新机复装时按顺序执行的命令与验收清单（建议从这里开始）
- [Ubuntu AI 编程环境配置攻略](ubuntu/claude-code-deepseek.md) — Node.js + Claude Code + CC Switch + DeepSeek 完整图文教程与踩坑记录
- [Ubuntu Git & GitHub 首次配置教程](ubuntu/git-github.md) — Git 用户信息、SSH 密钥、GitHub 首次连接与日常流程
- [Ubuntu / Linux 下的 Gitea 认证](ubuntu/gitea-auth.md) — 私人 Gitea 的 SSH / HTTPS 认证与只读验证（替代 Windows PowerShell 脚本的 Linux 步骤）
- [Ubuntu fcitx5 + Rime（雾凇拼音）配置](ubuntu/fcitx5-rime.md) — 从搜狗 fcitx4 迁移、rime-ice 部署、`Alt+Shift`/`Shift` 切换与 `rq`/`sj` 定制
- [Ubuntu Clash Verge / TUN 使用与排障](ubuntu/clash-verge-tun.md) — Rule/Global 与 DNS/fake-ip、TUN 残留规则、service 模式与清理脚本

## Windows

- [Windows AI 编程环境配置攻略](windows/claude-code-deepseek.md) — Node.js + Claude Code + CC Switch + DeepSeek 完整教程

## 共享资源

- [DeepSeek settings.json 模板](settings/deepseek-settings.example.json) — 仅含占位密钥，不包含真实凭据
- `assets/` — 攻略引用的操作示意图（非真实软件截图）

## 维护说明

- 文中版本号为当次实测记录（修订日期 2026-12-19），后续版本变化时以官方文档为准。
- 不在此目录写入真实 API Key、Token、SSH 私钥或个人敏感路径。
- 修改图文结构时同步检查 Markdown 中的相对链接与图片路径。
