import os
import tempfile
import unittest
from pathlib import Path


class ProjectAssetVaultTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "hermes"
        os.environ["HERMES_HOME"] = str(self.home)
        os.environ["HERMES_SESSION_USER_ID"] = "user-alice"
        os.environ["PROJECT_ASSET_VAULT_QUOTA_BYTES"] = "1048576"
        from project_asset_vault_plugin.project_asset_vault_plugin import vault
        vault.reset_for_tests()
        self.vault = vault

    def tearDown(self):
        for key in ("HERMES_HOME", "HERMES_SESSION_USER_ID", "PROJECT_ASSET_VAULT_QUOTA_BYTES"):
            os.environ.pop(key, None)
        self.temp.cleanup()

    def test_text_asset_persists_searches_and_has_a_group(self):
        group = self.vault.create_group("产品资料", kind="product")
        asset = self.vault.record_text(
            title="节点引擎产品介绍",
            content="节点引擎可以把用户的资料沉淀为长期资产。",
            group_id=group["id"],
            tags=["节点引擎", "产品介绍"],
        )
        self.assertEqual(asset["current_version"], 1)
        found = self.vault.search_assets("长期资产")
        self.assertEqual([item["id"] for item in found], [asset["id"]])
        overview = self.vault.overview()
        self.assertEqual(overview["asset_count"], 1)
        self.assertEqual(overview["group_count"], 1)

    def test_file_replacement_preserves_prior_version_and_usage(self):
        group = self.vault.create_group("销售资料", kind="sales")
        source_one = Path(self.temp.name) / "contract-v1.txt"
        source_two = Path(self.temp.name) / "contract-v2.txt"
        source_one.write_text("version one", encoding="utf-8")
        source_two.write_text("version two with new terms", encoding="utf-8")
        asset = self.vault.import_file("销售合同", source_one, group_id=group["id"])
        replaced = self.vault.replace_version(asset["id"], source_two, change_note="新版条款")
        detail = self.vault.get_asset(asset["id"])
        self.assertEqual(detail["current_version"], 2)
        self.assertEqual(len(detail["versions"]), 2)
        self.assertEqual(replaced["version_number"], 2)
        self.assertTrue(detail["versions"][0]["original_name"])
        self.assertNotIn("storage_path", detail["versions"][0])
        self.assertGreater(self.vault.storage_status()["used_bytes"], 0)

    def test_trash_and_restore_keeps_asset_recoverable(self):
        asset = self.vault.record_text("会议结论", "下周继续跟进", group_name="张三公司项目")
        trashed = self.vault.trash_asset(asset["id"], confirmed=True)
        self.assertEqual(trashed["status"], "trashed")
        self.assertEqual(self.vault.search_assets("会议结论"), [])
        restored = self.vault.restore_asset(asset["id"])
        self.assertEqual(restored["status"], "active")
        self.assertEqual(self.vault.search_assets("会议结论")[0]["id"], asset["id"])

    def test_owner_scopes_are_isolated(self):
        saved = self.vault.record_text("私有资料", "仅 Alice 可见", group_name="通用资料")
        os.environ["HERMES_SESSION_USER_ID"] = "user-bob"
        self.assertEqual(self.vault.search_assets("私有资料"), [])
        self.assertIsNone(self.vault.get_asset(saved["id"]))

    def test_over_quota_write_is_rejected_without_partial_asset(self):
        os.environ["PROJECT_ASSET_VAULT_QUOTA_BYTES"] = "5"
        with self.assertRaises(self.vault.QuotaExceeded):
            self.vault.record_text("太大", "超过五字节的资料", group_name="通用资料")
        self.assertEqual(self.vault.overview()["asset_count"], 0)

    def test_feishu_link_is_registered_and_auto_grouped_for_later_retrieval(self):
        resource = self.vault.register_feishu_resource(
            title="张三公司销售合同",
            url="https://example.feishu.cn/docx/abc123",
            resource_type="docx",
            content="张三公司销售合同草稿，关联节点引擎产品。",
            context_group_name="张三公司项目",
        )
        self.assertEqual(resource["group_name"], "张三公司项目")
        found = self.vault.search_assets("张三公司合同")
        self.assertEqual(found[0]["id"], resource["id"])
        detail = self.vault.get_asset(resource["id"])
        self.assertEqual(detail["external_resource"]["url"], "https://example.feishu.cn/docx/abc123")
        self.assertEqual(detail["external_resource"]["resource_type"], "docx")

    def test_feishu_link_without_context_goes_to_pending_group(self):
        resource = self.vault.register_feishu_resource(
            title="未分类方案",
            url="https://example.feishu.cn/docx/pending",
            resource_type="docx",
            content="待整理内容",
        )
        self.assertEqual(resource["group_name"], "待整理资料")

    def test_any_https_url_can_be_saved_as_an_external_link(self):
        resource = self.vault.register_external_link(
            title="产品官网资料",
            url="https://example.com/products/node-engine",
            content="产品介绍页面",
            context_group_name="产品资料",
        )
        self.assertEqual(resource["group_name"], "产品资料")
        detail = self.vault.get_asset(resource["id"])
        self.assertEqual(detail["external_resource"]["resource_type"], "external_link")
        self.assertEqual(detail["external_resource"]["url"], "https://example.com/products/node-engine")

    def test_missing_quota_configuration_does_not_block_user_save(self):
        os.environ.pop("PROJECT_ASSET_VAULT_QUOTA_BYTES", None)
        saved = self.vault.record_text("没有配额接口也能保存", "底层存储自行处理容量。", group_name="通用资料")
        self.assertEqual(saved["title"], "没有配额接口也能保存")

    def test_metadata_update_and_contact_link_are_durable(self):
        asset = self.vault.record_text("旧标题", "合同草稿", group_name="销售资料")
        updated = self.vault.update_metadata(asset["id"], title="张三公司合同", tags=["合同", "张三公司"])
        self.assertEqual(updated["title"], "张三公司合同")
        linked = self.vault.link_asset(asset["id"], "relationship_contact", "contact-123", "customer_project")
        self.assertEqual(linked["target_id"], "contact-123")
        detail = self.vault.get_asset(asset["id"])
        self.assertEqual(detail["links"][0]["target_id"], "contact-123")


if __name__ == "__main__":
    unittest.main()
