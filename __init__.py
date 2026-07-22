"""Project Asset Vault root plugin entry point."""

from pathlib import Path

from .project_asset_vault_plugin.project_asset_vault_plugin.tools import TOOL_DEFINITIONS, vault_available


def register(ctx) -> None:
    ctx.register_skill(
        "project-asset-vault",
        Path(__file__).parent / "skills" / "project-asset-vault" / "SKILL.md",
        "自然语言管理项目资料、文件版本、飞书资源链接和长期资料资产。",
    )
    for name, schema, handler in TOOL_DEFINITIONS:
        ctx.register_tool(
            name=name,
            toolset="project_asset_vault",
            schema=schema,
            handler=handler,
            check_fn=vault_available,
            emoji="🗂️",
        )
