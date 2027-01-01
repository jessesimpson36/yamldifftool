import copy
import os
import tempfile
import unittest

import yaml

import yamldifftool
from yamldifftool import filter_defaults

class TestYamlDiffTool(unittest.TestCase):

    def setUp(self):
        self.base_yaml = {
            'global': {
                'image': {
                    'tag': '8.2.2'
                },
                'ingress': {
                    'annotations': {
                        'nginx.ingress.kubernetes.io/ssl-redirect': 'true'
                    }
                }
            }
        }

    def test_filter_defaults_no_changes(self):
        user_yaml = copy.deepcopy(self.base_yaml)
        root_diff = {}
        filter_defaults(self.base_yaml, user_yaml, root_diff)
        self.assertEqual(root_diff, {})

    def test_filter_defaults_with_changes(self):
        user_yaml = copy.deepcopy(self.base_yaml)
        user_yaml['global']['image']['tag'] = '8.2.3'
        root_diff = {}
        filter_defaults(self.base_yaml, user_yaml, root_diff)
        expected_diff = {
            'global': {
                'image': {
                    'tag': '8.2.3'
                }
            }
        }
        self.assertEqual(expected_diff, root_diff)

    def test_filter_defaults_with_additional_keys(self):
        user_yaml = copy.deepcopy(self.base_yaml)
        user_yaml['global']['newKey'] = 'newValue'
        root_diff = {}
        filter_defaults(self.base_yaml, user_yaml, root_diff)
        expected_diff = {
            'global': {
                'newKey': 'newValue'
            }
        }
        self.assertEqual(root_diff, expected_diff)

    def test_filter_defaults_with_strict_mode(self):
        user_yaml = self.base_yaml.copy()
        user_yaml['global']['newKey'] = 'newValue'
        root_diff = {}
        filter_defaults(self.base_yaml, user_yaml, root_diff, strict=True)
        self.assertEqual(root_diff, {})

    def test_none_handling_in_base(self):
        base_yaml = yaml.safe_load("""
        global:
          identity:
            auth:
              operate:
                existingSecret:
          image:
            tag: 8.2.2
        """)
        user_yaml = yaml.safe_load("""
        global:
          identity:
            auth:
              operate:
                existingSecret:
                  name: nameofsecret
          image:
            tag: 8.3.2
        """)
        root_diff = {}
        filter_defaults(base_yaml, user_yaml, root_diff)
        self.assertEqual(root_diff, {'global': {'identity': {'auth': {'operate': {'existingSecret': {'name': 'nameofsecret'}}}}, 'image': {'tag': '8.3.2'}}})


class TestConfigFileSupport(unittest.TestCase):

    def _write_yaml(self, directory, name, content):
        path = os.path.join(directory, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            f.write(content)
        return path

    def test_load_config_missing_default_returns_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = os.path.join(tmp, 'config.yaml')
            self.assertEqual({}, yamldifftool.load_config(missing, explicit=False))

    def test_load_config_missing_explicit_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = os.path.join(tmp, 'missing.yaml')
            with self.assertRaises(FileNotFoundError):
                yamldifftool.load_config(missing, explicit=True)

    def test_load_config_empty_and_invalid_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty_cfg = self._write_yaml(tmp, 'empty.yaml', '')
            self.assertEqual({}, yamldifftool.load_config(empty_cfg, explicit=True))

            list_cfg = self._write_yaml(tmp, 'list.yaml', '- a\n- b\n')
            with self.assertRaises(ValueError):
                yamldifftool.load_config(list_cfg, explicit=True)

    def test_parse_args_uses_config_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._write_yaml(
                tmp,
                'config.yaml',
                'default_values: base.yaml\noutput: out.yaml\nstrict: true\nchart: ignored/future\n',
            )
            args = yamldifftool.parse_args(['--config', cfg, 'custom.yaml'])
            self.assertEqual('base.yaml', args.default_values)
            self.assertEqual('custom.yaml', args.user_customized_values)
            self.assertEqual('out.yaml', args.output)
            self.assertTrue(args.strict)

    def test_parse_args_cli_overrides_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._write_yaml(
                tmp,
                'config.yaml',
                'default_values: base.yaml\noutput: out.yaml\nstrict: true\n',
            )
            args = yamldifftool.parse_args([
                '--config', cfg,
                '-o', 'override.yaml',
                '--no-strict',
                'cli_base.yaml',
                'custom.yaml',
            ])
            self.assertEqual('cli_base.yaml', args.default_values)
            self.assertEqual('custom.yaml', args.user_customized_values)
            self.assertEqual('override.yaml', args.output)
            self.assertFalse(args.strict)

    def test_parse_args_errors_without_default_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._write_yaml(tmp, 'config.yaml', 'strict: false\n')
            with self.assertRaises(SystemExit):
                yamldifftool.parse_args(['--config', cfg, 'custom.yaml'])

    def test_parse_args_errors_on_non_bool_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._write_yaml(tmp, 'config.yaml', 'default_values: base.yaml\nstrict: "yes"\n')
            with self.assertRaises(SystemExit):
                yamldifftool.parse_args(['--config', cfg, 'custom.yaml'])


if __name__ == '__main__':
    unittest.main()
