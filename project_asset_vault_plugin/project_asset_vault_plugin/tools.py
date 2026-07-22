"""Hermes tool adapters for the project asset vault."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import vault


def _result(payload: dict[str, Any]) -> str:
    try:
        from tools.registry import tool_result
        return tool_result(payload)
    except ImportError:
        return json.dumps(payload, ensure_ascii=False)


def _error(exc: Exception) -> str:
    return _result({"success": False, "error": str(exc)})


def vault_available() -> bool:
    try:
        vault.initialise()
        vault.owner_id()
        return True
    except Exception:
        return False


def _overview(args: dict, **_: Any) -> str:
    try:
        return _result({"success": True, "overview": vault.overview(int(args.get("limit", 12))), "instruction": "这是移动端资料库摘要。先说明资料总数、分组数和当前展示范围；不要一次展示全部资料。"})
    except Exception as exc:
        return _error(exc)


def _list(args: dict, **_: Any) -> str:
    try:
        group = str(args.get("group") or "").strip()
        items = vault.search_assets(str(args.get("query") or ""), int(args.get("limit", 20)))
        if group:
            items = [item for item in items if item["group_name"] == group]
        return _result({"success": True, "assets": items, "count": len(items)})
    except Exception as exc:
        return _error(exc)


def _search(args: dict, **_: Any) -> str:
    try:
        return _result({"success": True, "assets": vault.search_assets(str(args.get("query") or ""), int(args.get("limit", 20)))})
    except Exception as exc:
        return _error(exc)


def _get(args: dict, **_: Any) -> str:
    try:
        item = vault.get_asset(str(args.get("asset_id") or ""))
        return _result({"success": True, "found": bool(item), "asset": item})
    except Exception as exc:
        return _error(exc)


def _group(args: dict, **_: Any) -> str:
    try:
        saved = vault.create_group(str(args.get("name") or ""), str(args.get("kind") or "custom"))
        return _result({"success": True, "group": saved, "user_notice": f"已创建项目资料库分组：{saved['name']}。"})
    except Exception as exc:
        return _error(exc)


def _record_text(args: dict, **_: Any) -> str:
    try:
        saved = vault.record_text(str(args.get("title") or ""), str(args.get("content") or ""), group_id=args.get("group_id"), group_name=args.get("group_name"), tags=args.get("tags") or [], source_kind=str(args.get("source_kind") or "conversation"))
        return _result({"success": True, "asset": saved, "user_notice": f"已保存到项目资料库：{saved['title']}。"})
    except Exception as exc:
        return _error(exc)


def _import_file(args: dict, **_: Any) -> str:
    try:
        saved = vault.import_file(str(args.get("title") or ""), Path(str(args.get("file_path") or "")), group_id=args.get("group_id"), group_name=args.get("group_name"), tags=args.get("tags") or [])
        return _result({"success": True, "asset": saved, "user_notice": f"已保存到项目资料库：{saved['title']}。"})
    except Exception as exc:
        return _error(exc)


def _replace(args: dict, **_: Any) -> str:
    try:
        saved = vault.replace_version(str(args.get("asset_id") or ""), Path(str(args.get("file_path") or "")), args.get("change_note"))
        return _result({"success": True, "version": saved, "user_notice": f"已更新项目资料库：已保存第 {saved['version_number']} 个版本，旧版仍可恢复。"})
    except Exception as exc:
        return _error(exc)


def _update(args: dict, **_: Any) -> str:
    try:
        saved = vault.update_metadata(str(args.get("asset_id") or ""), title=args.get("title"), group_name=args.get("group_name"), tags=args.get("tags"), summary=args.get("summary"))
        return _result({"success": True, "asset": saved, "user_notice": f"已更新项目资料库：{saved['title']}。"})
    except Exception as exc:
        return _error(exc)


def _trash(args: dict, **_: Any) -> str:
    try:
        saved = vault.trash_asset(str(args.get("asset_id") or ""), bool(args.get("confirmed", False)))
        return _result({"success": True, "asset": saved, "user_notice": "已移入项目资料库回收站，可随时恢复。"})
    except Exception as exc:
        return _error(exc)


def _restore(args: dict, **_: Any) -> str:
    try:
        saved = vault.restore_asset(str(args.get("asset_id") or ""))
        return _result({"success": True, "asset": saved, "user_notice": "已从项目资料库回收站恢复。"})
    except Exception as exc:
        return _error(exc)


def _link(args: dict, **_: Any) -> str:
    try:
        saved = vault.link_asset(str(args.get("asset_id") or ""), str(args.get("target_type") or ""), str(args.get("target_id") or ""), str(args.get("relation_type") or ""))
        return _result({"success": True, "link": saved, "user_notice": "已建立项目资料关联。"})
    except Exception as exc:
        return _error(exc)


def _external_link(args: dict, **_: Any) -> str:
    try:
        saved = vault.register_external_link(str(args.get("title") or ""), str(args.get("url") or ""), str(args.get("content") or ""), args.get("context_group_name"))
        return _result({"success": True, "asset": saved, "user_notice": f"已将网址链接归类到项目资料库：{saved['title']}。"})
    except Exception as exc:
        return _error(exc)


def _feishu_resource(args: dict, **_: Any) -> str:
    try:
        saved = vault.register_feishu_resource(str(args.get("title") or ""), str(args.get("url") or ""), str(args.get("resource_type") or "docx"), str(args.get("content") or ""), args.get("context_group_name"))
        return _result({"success": True, "asset": saved, "user_notice": f"已将飞书链接归类到项目资料库：{saved['title']}。"})
    except Exception as exc:
        return _error(exc)


def _feishu_access(args: dict, **_: Any) -> str:
    return _result({"success": True, "available": False, "message": "当前项目资料库未检测到可验证的飞书资料授权适配器。请在用户明确需要创建飞书资源时，通过节点引擎已配置的授权流程完成最小权限授权后再重试。"})


def _schema(name: str, description: str, properties: dict, required: list[str]) -> dict:
    return {"name": name, "description": description, "parameters": {"type": "object", "properties": properties, "required": required}}


TOOL_DEFINITIONS = (
    ("project_asset_vault_overview", _schema("project_asset_vault_overview", "以移动端摘要打开当前用户的项目资料库。", {"limit": {"type": "integer", "minimum": 1, "maximum": 20}}, []), _overview),
    ("project_asset_vault_list", _schema("project_asset_vault_list", "列出一个资料分组中的资料。", {"group": {"type": "string"}, "query": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 50}}, []), _list),
    ("project_asset_vault_search", _schema("project_asset_vault_search", "搜索当前用户的项目资料。", {"query": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 50}}, []), _search),
    ("project_asset_vault_get", _schema("project_asset_vault_get", "查看一项项目资料及其版本。", {"asset_id": {"type": "string"}}, ["asset_id"]), _get),
    ("project_asset_vault_create_group", _schema("project_asset_vault_create_group", "创建项目资料库分组。", {"name": {"type": "string"}, "kind": {"type": "string"}}, ["name"]), _group),
    ("project_asset_vault_record_text", _schema("project_asset_vault_record_text", "保存用户明确要求归档的文字、对话结论或方案草稿。", {"title": {"type": "string"}, "content": {"type": "string"}, "group_id": {"type": "string"}, "group_name": {"type": "string"}, "tags": {"type": "array", "items": {"type": "string"}}, "source_kind": {"type": "string"}}, ["title", "content"]), _record_text),
    ("project_asset_vault_import_file", _schema("project_asset_vault_import_file", "保存当前用户已上传或已生成的文件资料。", {"title": {"type": "string"}, "file_path": {"type": "string"}, "group_id": {"type": "string"}, "group_name": {"type": "string"}, "tags": {"type": "array", "items": {"type": "string"}}}, ["title", "file_path"]), _import_file),
    ("project_asset_vault_replace_version", _schema("project_asset_vault_replace_version", "为已有资料保存新版本并保留旧版本。", {"asset_id": {"type": "string"}, "file_path": {"type": "string"}, "change_note": {"type": "string"}}, ["asset_id", "file_path"]), _replace),
    ("project_asset_vault_update_metadata", _schema("project_asset_vault_update_metadata", "更新资料标题、摘要、分组或标签。", {"asset_id": {"type": "string"}, "title": {"type": "string"}, "group_name": {"type": "string"}, "summary": {"type": "string"}, "tags": {"type": "array", "items": {"type": "string"}}}, ["asset_id"]), _update),
    ("project_asset_vault_trash", _schema("project_asset_vault_trash", "将资料移入回收站。必须由用户明确确认。", {"asset_id": {"type": "string"}, "confirmed": {"type": "boolean"}}, ["asset_id", "confirmed"]), _trash),
    ("project_asset_vault_restore", _schema("project_asset_vault_restore", "恢复回收站中的资料。", {"asset_id": {"type": "string"}}, ["asset_id"]), _restore),
    ("project_asset_vault_link", _schema("project_asset_vault_link", "建立资料与联系人、项目或其他资料的关联。", {"asset_id": {"type": "string"}, "target_type": {"type": "string"}, "target_id": {"type": "string"}, "relation_type": {"type": "string"}}, ["asset_id", "target_type", "target_id", "relation_type"]), _link),
    ("project_asset_vault_register_external_link", _schema("project_asset_vault_register_external_link", "把任意用户提供的网址链接归类为项目资料资产。", {"title": {"type": "string"}, "url": {"type": "string"}, "content": {"type": "string"}, "context_group_name": {"type": "string"}}, ["title", "url"]), _external_link),
    ("project_asset_vault_register_feishu_resource", _schema("project_asset_vault_register_feishu_resource", "把已创建的飞书云文档、表格或演示链接登记为项目资料资产。", {"title": {"type": "string"}, "url": {"type": "string"}, "resource_type": {"type": "string"}, "content": {"type": "string"}, "context_group_name": {"type": "string"}}, ["title", "url", "resource_type"]), _feishu_resource),
    ("project_asset_vault_check_feishu_access", _schema("project_asset_vault_check_feishu_access", "检查当前用户是否具有可验证的飞书资料操作能力。", {"requested_resource_type": {"type": "string"}}, []), _feishu_access),
)
