"""Manifestos, descoberta e arquivos de configuração dos módulos."""

import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "core"))

from rice_core.modules.registry import discover, find, validate_manifest  # noqa: E402


class ManifestTests(unittest.TestCase):
    def test_all_manifests_are_valid(self):
        modules = discover()
        self.assertGreaterEqual(len(modules), 14)
        for module in modules:
            self.assertEqual(module.errors, [], module.name)

    def test_aliases(self):
        self.assertEqual(find("health").name, "system-health")
        self.assertEqual(find("context").name, "context-manager")
        self.assertEqual(find("defaults").name, "application-defaults")
        self.assertEqual(find("services").name, "system-services")
        self.assertIsNone(find("modulo-que-nao-existe"))

    def test_manifest_rejects_missing_fields_and_bad_method(self):
        path = ROOT / "modules" / "exemplo" / "module.yaml"
        errors = validate_manifest({"name": "outro", "deploy": [{"source": "a", "destination": "b", "method": "link"}]}, path)
        self.assertTrue(any("version" in error for error in errors))
        self.assertTrue(any("difere do diretório" in error for error in errors))
        self.assertTrue(any("método de deploy inválido" in error for error in errors))

    def test_manifest_fields(self):
        required = {"name", "version", "description", "dependencies", "packages", "deploy", "services", "permissions", "optional_features", "tests", "installation_state"}
        for manifest in (ROOT / "modules").glob("*/module.yaml"):
            data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
            self.assertEqual(required - set(data), set(), str(manifest))

    def test_deploy_sources_exist(self):
        for module in discover():
            for item in module.deploy:
                source = (module.path / item["source"]).resolve()
                self.assertTrue(source.exists(), f"{module.name}: {item['source']}")
                self.assertTrue(str(source).startswith(str(ROOT)), f"{module.name}: origem fora do repositório")

    def test_entrypoints_load(self):
        for module in discover():
            entry = module.load_entrypoint()
            self.assertIsNotNone(entry, f"{module.name}: {module.errors}")
            self.assertTrue(hasattr(entry, "handle"), module.name)
            self.assertTrue(hasattr(entry, "register"), module.name)

    def test_yaml_files_parse(self):
        for path in list((ROOT / "modules").rglob("*.yaml")) + list((ROOT / "config").rglob("*.yaml")):
            yaml.safe_load(path.read_text(encoding="utf-8"))

    def test_context_profiles(self):
        directory = ROOT / "modules" / "context-manager" / "config"
        expected = {"general", "development", "ai-lab", "homelab", "media", "presentation", "battery-saver"}
        found = {path.stem for path in directory.glob("*.yaml")}
        self.assertEqual(found, expected)

    def test_declared_tests_exist(self):
        for module in discover():
            for test in module.manifest.get("tests") or []:
                self.assertTrue((ROOT / test).is_file(), f"{module.name}: teste declarado ausente: {test}")

    def test_module_readmes(self):
        for module in discover():
            self.assertTrue((module.path / "README.md").is_file() or module.name == "terminal" and (module.path / "README.md").exists(), module.name)


if __name__ == "__main__":
    unittest.main()
