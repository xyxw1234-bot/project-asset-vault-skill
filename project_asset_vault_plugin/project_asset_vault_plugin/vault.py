"""Durable project assets scoped to one trusted Hermes runtime user."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import threading
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator
from uuid import uuid4
from urllib.parse import urlparse


class QuotaExceeded(RuntimeError):
    pass


class HostQuotaUnavailable(RuntimeError):
    pass


class VaultBusyError(RuntimeError):
    """A retryable, user-safe database contention error."""


_initialise_lock = threading.RLock()


def _stable_database_error(exc: sqlite3.Error) -> VaultBusyError:
    """Never expose SQLite implementation errors through save operations."""
    return VaultBusyError("资料库当前正忙，未保存本次操作，请稍后重试。")


@contextmanager
def write_connection() -> Iterator[sqlite3.Connection]:
    """Acquire SQLite's write lock before reading state used for a write."""
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        yield db


def now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def owner_id() -> str:
    value = os.environ.get("HERMES_SESSION_USER_ID", "").strip()
    if not value:
        raise RuntimeError("缺少可信的当前用户身份，无法访问项目资料库。")
    return value


def root() -> Path:
    home = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
    path = home / "data" / "project-asset-vault"
    path.mkdir(parents=True, exist_ok=True)
    return path


def tenant_root() -> Path:
    """Physical root is tenant-specific even if a host shares HERMES_HOME."""
    digest = hashlib.sha256(owner_id().encode("utf-8")).hexdigest()
    path = root() / "tenants" / digest
    for child in (path, path / "objects", path / "trash", path / "staging", path / "backups"):
        child.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    configured = os.environ.get("PROJECT_ASSET_VAULT_DATABASE_PATH", "").strip()
    if configured:
        path = Path(configured).expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        return path
    return tenant_root() / "project-asset-vault.db"


def quota_limit() -> int | None:
    """Optional host hint only; the underlying Node Engine enforces capacity."""
    raw = os.environ.get("PROJECT_ASSET_VAULT_QUOTA_BYTES", "").strip()
    if not raw:
        return None
    try:
        value = int(raw)
    except ValueError:
        return None
    return value if value >= 0 else None


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    db = sqlite3.connect(db_path())
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA busy_timeout = 5000")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def initialise() -> None:
    # Repeated schema setup is part of every public call; serialize it in-process
    # so two concurrent first writes do not contend on CREATE/PRAGMA statements.
    with _initialise_lock:
        with connection() as db:
            db.executescript(
            """
            CREATE TABLE IF NOT EXISTS groups (
              id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, name TEXT NOT NULL,
              kind TEXT NOT NULL DEFAULT 'custom', status TEXT NOT NULL DEFAULT 'active',
              created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
              UNIQUE(owner_id, name)
            );
            CREATE TABLE IF NOT EXISTS assets (
              id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, group_id TEXT NOT NULL REFERENCES groups(id),
              title TEXT NOT NULL, asset_kind TEXT NOT NULL, source_kind TEXT NOT NULL,
              status TEXT NOT NULL DEFAULT 'active', summary TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS versions (
              id TEXT PRIMARY KEY, asset_id TEXT NOT NULL REFERENCES assets(id), version_number INTEGER NOT NULL,
              storage_path TEXT, original_name TEXT, mime_type TEXT, size_bytes INTEGER NOT NULL,
              sha256 TEXT, text_content TEXT, change_note TEXT, created_at TEXT NOT NULL,
              is_current INTEGER NOT NULL DEFAULT 1, UNIQUE(asset_id, version_number)
            );
            CREATE TABLE IF NOT EXISTS tags (
              asset_id TEXT NOT NULL REFERENCES assets(id), tag TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'user',
              PRIMARY KEY(asset_id, tag)
            );
            CREATE TABLE IF NOT EXISTS external_resources (
              asset_id TEXT PRIMARY KEY REFERENCES assets(id), resource_type TEXT NOT NULL, url TEXT NOT NULL,
              resource_id TEXT, representation TEXT NOT NULL DEFAULT 'link_reference', last_synced_at TEXT
            );
            CREATE TABLE IF NOT EXISTS audit_events (
              id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, action TEXT NOT NULL, entity_id TEXT NOT NULL,
              details_json TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS asset_links (
              id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, asset_id TEXT NOT NULL REFERENCES assets(id),
              target_type TEXT NOT NULL, target_id TEXT NOT NULL, relation_type TEXT NOT NULL, created_at TEXT NOT NULL,
              UNIQUE(owner_id, asset_id, target_type, target_id, relation_type)
            );
            CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);
            INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (1, CURRENT_TIMESTAMP);
            CREATE VIRTUAL TABLE IF NOT EXISTS asset_fts USING fts5(asset_id UNINDEXED, owner_id UNINDEXED, title, content, tags);
            """
        )


def reset_for_tests() -> None:
    path = db_path()
    if path.exists():
        path.unlink()
    for sibling in (Path(str(path) + "-wal"), Path(str(path) + "-shm")):
        sibling.unlink(missing_ok=True)
    objects = tenant_root() / "objects"
    if objects.exists():
        shutil.rmtree(objects)
    (tenant_root() / "objects").mkdir(parents=True, exist_ok=True)


def _audit(db: sqlite3.Connection, action: str, entity_id: str, details: dict[str, Any]) -> None:
    db.execute(
        "INSERT INTO audit_events VALUES (?, ?, ?, ?, ?, ?)",
        (str(uuid4()), owner_id(), action, entity_id, json.dumps(details, ensure_ascii=False, sort_keys=True), now()),
    )


def _group_by_name(db: sqlite3.Connection, name: str, kind: str = "custom") -> sqlite3.Row:
    current_owner = owner_id()
    row = db.execute("SELECT * FROM groups WHERE owner_id=? AND name=?", (current_owner, name)).fetchone()
    if row:
        return row
    ident = str(uuid4())
    stamp = now()
    inserted = db.execute(
        "INSERT OR IGNORE INTO groups VALUES (?, ?, ?, ?, 'active', ?, ?)",
        (ident, current_owner, name, kind, stamp, stamp),
    ).rowcount
    if inserted:
        _audit(db, "create_group", ident, {"name": name, "kind": kind})
    return db.execute("SELECT * FROM groups WHERE owner_id=? AND name=?", (current_owner, name)).fetchone()


def create_group(name: str, kind: str = "custom") -> dict[str, Any]:
    name = str(name).strip()
    if not name:
        raise ValueError("资料分组名称不能为空。")
    try:
        initialise()
        with write_connection() as db:
            row = _group_by_name(db, name, kind)
            db.commit()
            return {"id": row["id"], "name": row["name"], "kind": row["kind"]}
    except sqlite3.Error as exc:
        raise _stable_database_error(exc) from exc


def _group_for(db: sqlite3.Connection, group_id: str | None, group_name: str | None) -> sqlite3.Row:
    if group_id:
        row = db.execute("SELECT * FROM groups WHERE id=? AND owner_id=?", (group_id, owner_id())).fetchone()
        if not row:
            raise ValueError("未找到当前用户的目标资料分组。")
        return row
    return _group_by_name(db, str(group_name or "待整理资料").strip() or "待整理资料")


def _used_bytes(db: sqlite3.Connection) -> int:
    row = db.execute(
        "SELECT COALESCE(SUM(v.size_bytes), 0) AS total FROM versions v JOIN assets a ON a.id=v.asset_id WHERE a.owner_id=?",
        (owner_id(),),
    ).fetchone()
    return int(row["total"])


def _check_quota(db: sqlite3.Connection, additional: int) -> None:
    """Kept for compatibility; Node Engine, not this Skill, enforces capacity."""
    return None


def storage_status() -> dict[str, int | None]:
    initialise()
    with connection() as db:
        used = _used_bytes(db)
        limit = quota_limit()
        return {"quota_bytes": limit, "used_bytes": used, "available_bytes": max(0, limit - used) if limit is not None else None}


def _insert_asset(db: sqlite3.Connection, title: str, asset_kind: str, source_kind: str, group: sqlite3.Row, summary: str | None = None) -> str:
    title = str(title).strip()
    if not title:
        raise ValueError("资料名称不能为空。")
    ident = str(uuid4())
    stamp = now()
    db.execute(
        "INSERT INTO assets VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?, ?)",
        (ident, owner_id(), group["id"], title, asset_kind, source_kind, summary, stamp, stamp),
    )
    return ident


def _index(db: sqlite3.Connection, asset_id: str, title: str, content: str, tags: list[str]) -> None:
    db.execute("DELETE FROM asset_fts WHERE asset_id=? AND owner_id=?", (asset_id, owner_id()))
    db.execute("INSERT INTO asset_fts(asset_id, owner_id, title, content, tags) VALUES (?, ?, ?, ?, ?)", (asset_id, owner_id(), title, content, " ".join(tags)))


def _set_tags(db: sqlite3.Connection, asset_id: str, tags: list[str]) -> list[str]:
    cleaned = sorted({str(tag).strip() for tag in tags if str(tag).strip()})
    for tag in cleaned:
        db.execute("INSERT OR IGNORE INTO tags(asset_id, tag, source) VALUES (?, ?, 'user')", (asset_id, tag))
    return cleaned


def _insert_version(db: sqlite3.Connection, asset_id: str, *, storage_path: str | None, original_name: str | None, size_bytes: int, sha256: str | None, text_content: str, change_note: str | None = None) -> dict[str, Any]:
    previous = db.execute("SELECT COALESCE(MAX(version_number), 0) AS number FROM versions WHERE asset_id=?", (asset_id,)).fetchone()
    number = int(previous["number"]) + 1
    db.execute("UPDATE versions SET is_current=0 WHERE asset_id=?", (asset_id,))
    version_id = str(uuid4())
    stamp = now()
    db.execute(
        "INSERT INTO versions VALUES (?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, 1)",
        (version_id, asset_id, number, storage_path, original_name, size_bytes, sha256, text_content, change_note, stamp),
    )
    db.execute("UPDATE assets SET updated_at=? WHERE id=?", (stamp, asset_id))
    return {"version_id": version_id, "version_number": number}


def _asset_row(db: sqlite3.Connection, asset_id: str) -> sqlite3.Row | None:
    return db.execute("SELECT a.*, g.name AS group_name FROM assets a JOIN groups g ON g.id=a.group_id WHERE a.id=? AND a.owner_id=?", (asset_id, owner_id())).fetchone()


def _brief(db: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    current = db.execute("SELECT * FROM versions WHERE asset_id=? AND is_current=1", (row["id"],)).fetchone()
    return {"id": row["id"], "title": row["title"], "asset_kind": row["asset_kind"], "group_name": row["group_name"], "status": row["status"], "current_version": current["version_number"] if current else 0, "updated_at": row["updated_at"], "size_bytes": current["size_bytes"] if current else 0, "summary": row["summary"]}


def record_text(title: str, content: str, group_id: str | None = None, group_name: str | None = None, tags: list[str] | None = None, source_kind: str = "conversation") -> dict[str, Any]:
    content = str(content).strip()
    if not content:
        raise ValueError("要保存的文字内容不能为空。")
    payload = content.encode("utf-8")
    initialise()
    with connection() as db:
        _check_quota(db, len(payload))
        group = _group_for(db, group_id, group_name)
        asset_id = _insert_asset(db, title, "text", source_kind, group, content[:280])
        clean_tags = _set_tags(db, asset_id, tags or [])
        version = _insert_version(db, asset_id, storage_path=None, original_name=None, size_bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest(), text_content=content)
        _index(db, asset_id, title, content, clean_tags)
        _audit(db, "record_text", asset_id, {"group_id": group["id"], "version": version["version_number"]})
        return {"id": asset_id, "title": title, "group_name": group["name"], "current_version": version["version_number"], **version}


def _authorized_source(file_path: str | Path) -> Path:
    raw = Path(file_path).expanduser()
    if raw.is_symlink():
        raise ValueError("资料文件不能是快捷方式或符号链接。")
    try:
        source = raw.resolve(strict=True)
    except FileNotFoundError as exc:
        raise ValueError("未找到需要保存的资料文件。") from exc
    roots_raw = os.environ.get("PROJECT_ASSET_VAULT_IMPORT_ROOTS", str(Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")) / "uploads"))
    roots = [Path(item).expanduser().resolve() for item in roots_raw.split(os.pathsep) if item]
    if not any(source.is_relative_to(root) for root in roots):
        raise ValueError("只能保存当前用户已上传或当前会话生成的资料文件。")
    if not source.is_file():
        raise ValueError("未找到需要保存的资料文件。")
    return source


def _copy_object(source: Path, asset_id: str, version_number: int) -> tuple[str, int, str]:
    if not source.is_file():
        raise ValueError("未找到需要保存的资料文件。")
    data = source.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    target = tenant_root() / "objects" / asset_id / f"v{version_number}-{digest[:16]}-{source.name}"
    target.parent.mkdir(parents=True, exist_ok=True)
    stage = tenant_root() / "staging" / f"{uuid4()}.part"
    try:
        stage.write_bytes(data)
        stage.replace(target)
    except Exception:
        stage.unlink(missing_ok=True)
        raise
    return str(target), len(data), digest


def _remove_copied_object(storage_path: str | None) -> None:
    """Best-effort compensation for a copied object whose DB transaction failed."""
    if not storage_path:
        return
    target = Path(storage_path)
    target.unlink(missing_ok=True)
    # Import creates a unique asset directory; remove it when it is now empty.
    try:
        target.parent.rmdir()
    except OSError:
        pass


def import_file(title: str, file_path: str | Path, group_id: str | None = None, group_name: str | None = None, tags: list[str] | None = None) -> dict[str, Any]:
    source = _authorized_source(file_path)
    if not source.is_file():
        raise ValueError("未找到需要保存的资料文件。")
    size = source.stat().st_size
    storage_path: str | None = None
    try:
        initialise()
        with write_connection() as db:
            _check_quota(db, size)
            group = _group_for(db, group_id, group_name)
            asset_id = _insert_asset(db, title, "file", "user_upload", group)
            clean_tags = _set_tags(db, asset_id, tags or [])
            storage_path, copied_size, digest = _copy_object(source, asset_id, 1)
            version = _insert_version(db, asset_id, storage_path=storage_path, original_name=source.name, size_bytes=copied_size, sha256=digest, text_content="")
            _index(db, asset_id, title, "", clean_tags)
            _audit(db, "import_file", asset_id, {"source_name": source.name, "version": version["version_number"]})
            db.commit()
            return {"id": asset_id, "title": title, "group_name": group["name"], "current_version": version["version_number"], **version}
    except sqlite3.Error as exc:
        _remove_copied_object(storage_path)
        raise _stable_database_error(exc) from exc
    except Exception:
        _remove_copied_object(storage_path)
        raise


def replace_version(asset_id: str, file_path: str | Path, change_note: str | None = None) -> dict[str, Any]:
    source = _authorized_source(file_path)
    if not source.is_file():
        raise ValueError("未找到替换资料文件。")
    storage_path: str | None = None
    try:
        initialise()
        # Lock before calculating the next number, and keep that lock through
        # the copy and commit so versions cannot race on (asset_id, number).
        with write_connection() as db:
            row = _asset_row(db, asset_id)
            if not row or row["status"] != "active":
                raise ValueError("未找到可替换的当前用户资料。")
            _check_quota(db, source.stat().st_size)
            next_number = int(db.execute("SELECT COALESCE(MAX(version_number), 0)+1 AS next FROM versions WHERE asset_id=?", (asset_id,)).fetchone()["next"])
            storage_path, copied_size, digest = _copy_object(source, asset_id, next_number)
            version = _insert_version(db, asset_id, storage_path=storage_path, original_name=source.name, size_bytes=copied_size, sha256=digest, text_content="", change_note=change_note)
            _audit(db, "replace_version", asset_id, {"version": version["version_number"], "change_note": change_note})
            db.commit()
            return {"asset_id": asset_id, **version}
    except sqlite3.Error as exc:
        _remove_copied_object(storage_path)
        raise _stable_database_error(exc) from exc
    except Exception:
        _remove_copied_object(storage_path)
        raise


def search_assets(query: str, limit: int = 20) -> list[dict[str, Any]]:
    initialise()
    term = str(query or "").strip()
    limit = max(1, min(int(limit), 100))
    with connection() as db:
        if term:
            fuzzy = "%" + "%".join(term) + "%"
            rows = db.execute(
                "SELECT DISTINCT a.*, g.name AS group_name FROM assets a JOIN groups g ON g.id=a.group_id LEFT JOIN asset_fts f ON f.asset_id=a.id AND f.owner_id=a.owner_id WHERE a.owner_id=? AND a.status='active' AND (a.title LIKE ? OR a.title LIKE ? OR f.content LIKE ? OR f.content LIKE ? OR f.tags LIKE ?) ORDER BY a.updated_at DESC LIMIT ?",
                (owner_id(), f"%{term}%", fuzzy, f"%{term}%", fuzzy, f"%{term}%", limit),
            ).fetchall()
        else:
            rows = db.execute("SELECT a.*, g.name AS group_name FROM assets a JOIN groups g ON g.id=a.group_id WHERE a.owner_id=? AND a.status='active' ORDER BY a.updated_at DESC LIMIT ?", (owner_id(), limit)).fetchall()
        return [_brief(db, row) for row in rows]


def overview(limit: int = 12) -> dict[str, Any]:
    initialise()
    with connection() as db:
        group_count = db.execute("SELECT COUNT(*) AS total FROM groups WHERE owner_id=? AND status='active'", (owner_id(),)).fetchone()["total"]
        asset_count = db.execute("SELECT COUNT(*) AS total FROM assets WHERE owner_id=? AND status='active'", (owner_id(),)).fetchone()["total"]
        groups = db.execute("SELECT id, name, kind, updated_at FROM groups WHERE owner_id=? AND status='active' ORDER BY updated_at DESC LIMIT 8", (owner_id(),)).fetchall()
        return {"group_count": group_count, "asset_count": asset_count, "storage": storage_status(), "groups": [dict(row) for row in groups], "recent_assets": search_assets("", limit)}


def get_asset(asset_id: str) -> dict[str, Any] | None:
    initialise()
    with connection() as db:
        row = _asset_row(db, asset_id)
        if not row:
            return None
        versions = [
            {"version_number": item["version_number"], "original_name": item["original_name"], "size_bytes": item["size_bytes"], "change_note": item["change_note"], "created_at": item["created_at"], "is_current": bool(item["is_current"])}
            for item in db.execute("SELECT version_number, original_name, size_bytes, change_note, created_at, is_current FROM versions WHERE asset_id=? ORDER BY version_number DESC", (asset_id,))
        ]
        tags = [item["tag"] for item in db.execute("SELECT tag FROM tags WHERE asset_id=? ORDER BY tag", (asset_id,))]
        external = db.execute("SELECT resource_type, url, resource_id, representation, last_synced_at FROM external_resources WHERE asset_id=?", (asset_id,)).fetchone()
        links = [dict(item) for item in db.execute("SELECT target_type, target_id, relation_type, created_at FROM asset_links WHERE asset_id=? AND owner_id=? ORDER BY created_at", (asset_id, owner_id()))] if db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='asset_links'").fetchone() else []
        result = _brief(db, row)
        current_text = db.execute("SELECT text_content FROM versions WHERE asset_id=? AND is_current=1", (asset_id,)).fetchone()
        result.update({"tags": tags, "versions": versions, "external_resource": dict(external) if external else None, "links": links, "text_content": current_text["text_content"] if row["asset_kind"] == "text" and current_text else None})
        return result


def trash_asset(asset_id: str, confirmed: bool = False) -> dict[str, Any]:
    if not confirmed:
        raise ValueError("移入回收站需要用户明确确认。")
    initialise()
    with connection() as db:
        row = _asset_row(db, asset_id)
        if not row:
            raise ValueError("未找到当前用户资料。")
        db.execute("UPDATE assets SET status='trashed', updated_at=? WHERE id=?", (now(), asset_id))
        _audit(db, "trash_asset", asset_id, {})
        return {"id": asset_id, "status": "trashed"}


def restore_asset(asset_id: str) -> dict[str, Any]:
    initialise()
    with connection() as db:
        row = _asset_row(db, asset_id)
        if not row or row["status"] != "trashed":
            raise ValueError("未找到可恢复的当前用户资料。")
        db.execute("UPDATE assets SET status='active', updated_at=? WHERE id=?", (now(), asset_id))
        _audit(db, "restore_asset", asset_id, {})
        return {"id": asset_id, "status": "active"}


def register_feishu_resource(title: str, url: str, resource_type: str, content: str = "", context_group_name: str | None = None) -> dict[str, Any]:
    parsed = urlparse(str(url))
    host = (parsed.hostname or "").lower()
    supported_hosts = ("feishu.cn", "larksuite.com")
    if parsed.scheme != "https" or not host or not any(host == domain or host.endswith("." + domain) for domain in supported_hosts):
        raise ValueError("这不是可识别的飞书 HTTPS 资料链接。")
    if resource_type not in {"docx", "sheet", "slides"}:
        raise ValueError("不支持的飞书资源类型。")
    initialise()
    with connection() as db:
        payload_size = len(str(content).encode("utf-8"))
        _check_quota(db, payload_size)
        group = _group_for(db, None, context_group_name or "待整理资料")
        asset_id = _insert_asset(db, title, "link", "feishu_resource", group, str(content)[:280] or None)
        version = _insert_version(db, asset_id, storage_path=None, original_name=None, size_bytes=len(str(content).encode("utf-8")), sha256=None, text_content=str(content))
        db.execute("INSERT INTO external_resources VALUES (?, ?, ?, NULL, 'link_reference', ?)", (asset_id, resource_type, url, now()))
        _index(db, asset_id, title, str(content), ["飞书", resource_type])
        _audit(db, "register_feishu_resource", asset_id, {"resource_type": resource_type, "url": url, "group_id": group["id"]})
        return {"id": asset_id, "title": title, "group_name": group["name"], **version, "url": url}


def register_external_link(title: str, url: str, content: str = "", context_group_name: str | None = None) -> dict[str, Any]:
    parsed = urlparse(str(url))
    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        raise ValueError("网址链接无效。")
    initialise()
    with connection() as db:
        group = _group_for(db, None, context_group_name or "待整理资料")
        asset_id = _insert_asset(db, title, "link", "external_link", group, str(content)[:280] or None)
        version = _insert_version(db, asset_id, storage_path=None, original_name=None, size_bytes=len(str(content).encode("utf-8")), sha256=None, text_content=str(content))
        db.execute("INSERT INTO external_resources VALUES (?, 'external_link', ?, NULL, 'link_reference', ?)", (asset_id, str(url), now()))
        _index(db, asset_id, title, str(content), ["网址链接"])
        _audit(db, "register_external_link", asset_id, {"url": url, "group_id": group["id"]})
        return {"id": asset_id, "title": title, "group_name": group["name"], **version, "url": url}

def update_metadata(asset_id: str, title: str | None = None, group_name: str | None = None, tags: list[str] | None = None, summary: str | None = None) -> dict[str, Any]:
    initialise()
    with connection() as db:
        row = _asset_row(db, asset_id)
        if not row or row["status"] != "active":
            raise ValueError("未找到可更新的当前用户资料。")
        group = _group_for(db, None, group_name) if group_name else None
        updated_title = str(title).strip() if title is not None else row["title"]
        if not updated_title:
            raise ValueError("资料名称不能为空。")
        db.execute("UPDATE assets SET title=?, group_id=?, summary=?, updated_at=? WHERE id=?", (updated_title, group["id"] if group else row["group_id"], summary if summary is not None else row["summary"], now(), asset_id))
        if tags is not None:
            db.execute("DELETE FROM tags WHERE asset_id=?", (asset_id,))
            clean_tags = _set_tags(db, asset_id, tags)
        else:
            clean_tags = [item["tag"] for item in db.execute("SELECT tag FROM tags WHERE asset_id=?", (asset_id,))]
        current = db.execute("SELECT text_content FROM versions WHERE asset_id=? AND is_current=1", (asset_id,)).fetchone()
        _index(db, asset_id, updated_title, current["text_content"] if current else "", clean_tags)
        _audit(db, "update_metadata", asset_id, {"title": updated_title, "group_name": group_name, "tags": clean_tags})
        return {"id": asset_id, "title": updated_title, "group_name": group["name"] if group else row["group_name"], "tags": clean_tags}


def link_asset(asset_id: str, target_type: str, target_id: str, relation_type: str) -> dict[str, Any]:
    if not str(target_type).strip() or not str(target_id).strip() or not str(relation_type).strip():
        raise ValueError("关联目标和关联类型不能为空。")
    initialise()
    with connection() as db:
        if not _asset_row(db, asset_id):
            raise ValueError("未找到可关联的当前用户资料。")
        db.execute("CREATE TABLE IF NOT EXISTS asset_links (id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, asset_id TEXT NOT NULL REFERENCES assets(id), target_type TEXT NOT NULL, target_id TEXT NOT NULL, relation_type TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(owner_id, asset_id, target_type, target_id, relation_type))")
        ident = str(uuid4())
        db.execute("INSERT OR IGNORE INTO asset_links VALUES (?, ?, ?, ?, ?, ?, ?)", (ident, owner_id(), asset_id, target_type, target_id, relation_type, now()))
        _audit(db, "link_asset", asset_id, {"target_type": target_type, "target_id": target_id, "relation_type": relation_type})
        return {"asset_id": asset_id, "target_type": target_type, "target_id": target_id, "relation_type": relation_type}
