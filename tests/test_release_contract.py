import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ReleaseContractTests(unittest.TestCase):
    def test_manifest_tools_equal_registered_contract(self):
        from project_asset_vault_plugin.project_asset_vault_plugin.tools import TOOL_DEFINITIONS
        manifest = (ROOT / "plugin.yaml").read_text(encoding="utf-8")
        lines = manifest.splitlines()
        start = lines.index("provides_tools:") + 1
        listed = [line.strip()[2:] for line in lines[start:] if line.startswith("  - ")]
        self.assertEqual(listed, [name for name, _, _ in TOOL_DEFINITIONS])
        self.assertEqual(15, len(listed))

    def test_runtime_skill_requires_link_registration_and_user_confirmation(self):
        skill = (ROOT / "skills" / "project-asset-vault" / "SKILL.md").read_text(encoding="utf-8")
        for sentence in (
            "飞书链接登记为资料资产",
            "用户明确提出",
            "不得自动申请权限",
            "不得声称已保存",
            "用户可自定义",
            "移入回收站",
        ):
            self.assertIn(sentence, skill)


if __name__ == "__main__":
    unittest.main()
