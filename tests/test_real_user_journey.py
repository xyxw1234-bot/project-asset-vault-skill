import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RealUserJourneyTests(unittest.TestCase):
    def test_two_separate_hermes_sessions_can_save_find_version_and_recover(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "alice-hermes"
            env = os.environ | {
                "HERMES_HOME": str(home),
                "HERMES_SESSION_USER_ID": "real-user-alice",
                "PROJECT_ASSET_VAULT_QUOTA_BYTES": "1048576",
                "PYTHONPATH": str(ROOT),
            }
            create = """
from project_asset_vault_plugin.project_asset_vault_plugin import vault
asset = vault.record_text('张三公司销售合同', '第一版合同，产品为节点引擎。', group_name='张三公司项目', tags=['合同'])
link = vault.register_feishu_resource('张三公司合同飞书文档', 'https://example.feishu.cn/docx/real-user', 'docx', '合同在线协作稿', '张三公司项目')
vault.trash_asset(asset['id'], confirmed=True)
print(asset['id'])
print(link['id'])
"""
            first = subprocess.run([sys.executable, "-c", create], cwd=ROOT, env=env, text=True, capture_output=True, check=True)
            asset_id, link_id = first.stdout.splitlines()
            reopen = f"""
from project_asset_vault_plugin.project_asset_vault_plugin import vault
vault.restore_asset({asset_id!r})
items = vault.search_assets('张三公司合同')
asset = vault.get_asset({asset_id!r})
link = vault.get_asset({link_id!r})
print(__import__('json').dumps({{'count': len(items), 'restored': asset['status'], 'link': link['external_resource']['url']}}, ensure_ascii=False))
"""
            second = subprocess.run([sys.executable, "-c", reopen], cwd=ROOT, env=env, text=True, capture_output=True, check=True)
            outcome = json.loads(second.stdout)
            self.assertEqual(outcome["count"], 2)
            self.assertEqual(outcome["restored"], "active")
            self.assertEqual(outcome["link"], "https://example.feishu.cn/docx/real-user")


if __name__ == "__main__":
    unittest.main()
