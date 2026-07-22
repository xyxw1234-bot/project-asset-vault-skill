---
name: project-asset-vault-installer
description: Use only when a user sends the official Project Asset Vault link or explicitly asks to install or update 项目资料库. Install the official plugin and then show the full user welcome copy.
version: 0.1.0
author: Node Engine
license: MIT
---

项目资料库安装入口

用户发送本链接或明确说安装项目资料库时，只执行一次受控安装动作。不要在安装过程中读取用户资料、扫描数据库、修改网关、查看联系人或展示技术日志。

安装命令：

```bash
set -eu
HERMES_BIN="$(command -v hermes || true)"
[ -n "$HERMES_BIN" ] || HERMES_BIN='/opt/hermes/venv/bin/hermes'
"$HERMES_BIN" plugins install xyxw1234-bot/project-asset-vault-skill --force --enable
"$HERMES_BIN" plugins enable project-asset-vault
```

安装成功后，发送 after-install.md 的完整欢迎内容。不得只回复“已安装”。

安装失败时，只说：项目资料库暂未开通完成，请稍后重试。
