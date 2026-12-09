# -------------------------------------------------------------------------
# This file is part of the MindStudio project.
# Copyright (c) 2026 Huawei Technologies Co.,Ltd.
#
# MindStudio is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#
#          http://license.coscl.org.cn/MulanPSL2
#
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.
# -------------------------------------------------------------------------

import unittest
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch
from ms_service_profiler.data_source.torch_profiler_data_source import TorchProfilerDataSource


class TestTorchProfilerDataSource(unittest.TestCase):
    """测试 TorchProfilerDataSource 类的功能"""

    def setUp(self):
        """设置测试环境"""
        self.data_source = TorchProfilerDataSource(None)

    def test_outputs(self):
        """测试 outputs 方法"""
        self.assertEqual(TorchProfilerDataSource.outputs(), ["data_source:torch_profiler"])

    def test_get_prof_paths(self):
        """Discovers current PROF_* and legacy *_ascend_pt torch profiler output."""
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            new_profile = root / "PROF_000001_20261115042336510_00015883LEQLELLJ"
            (new_profile / "device_0").mkdir(parents=True)
            legacy_profile = root / "PROF_000002_legacy_ascend_pt"
            legacy_profile.mkdir()
            legacy_worker_profile = root / "worker_0_ascend_pt"
            legacy_worker_profile.mkdir()
            trace_only_profile = root / "custom_trace_dir"
            trace_only_profile.mkdir()
            (trace_only_profile / "trace_view.json").write_text("[]", encoding="utf-8")
            msprof_only = root / "PROF_000003_msprof"
            (msprof_only / "mindstudio_profiler_output").mkdir(parents=True)

            result = TorchProfilerDataSource.get_prof_paths(temp_dir)

        self.assertEqual(set(result), {new_profile, legacy_profile, legacy_worker_profile, trace_only_profile})

    def test_is_need_torchprofiler_without_trace_view(self):
        """An output directory alone does not mean torch profiler analysis completed."""
        with tempfile.TemporaryDirectory() as temp_dir:
            (Path(temp_dir) / "ASCEND_PROFILER_OUTPUT").mkdir()
            self.assertTrue(TorchProfilerDataSource.is_need_torchprofiler(temp_dir))

    def test_is_need_torchprofiler_with_nested_trace_view(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            trace_dir = Path(temp_dir) / "ASCEND_PROFILER_OUTPUT"
            trace_dir.mkdir()
            (trace_dir / "trace_view.json").write_text("[]", encoding="utf-8")
            self.assertFalse(TorchProfilerDataSource.is_need_torchprofiler(temp_dir))

    @patch('ms_service_profiler.data_source.torch_profiler_data_source.logger')
    @patch.dict('sys.modules', {'torch': None, 'torch_npu': None})
    def test_run_torch_profiler_parse_import_error(self, mock_logger):
        """测试 run_torch_profiler_parse 方法（导入错误）"""
        result = TorchProfilerDataSource.run_torch_profiler_parse("test_path")
        self.assertIsNone(result)
        mock_logger.warning.assert_called_once()

    @patch('ms_service_profiler.data_source.torch_profiler_data_source.logger')
    def test_run_torch_profiler_parse_success(self, mock_logger):
        """测试 run_torch_profiler_parse 方法（成功）"""
        # 模拟导入成功
        mock_torch = MagicMock()
        mock_torch_npu = MagicMock()
        mock_analyse = MagicMock(return_value="test_result")
        mock_torch_npu.profiler.profiler.analyse = mock_analyse
        mock_modules = {
            'torch': mock_torch,
            'torch_npu': mock_torch_npu,
            'torch_npu.profiler': mock_torch_npu.profiler,
            'torch_npu.profiler.profiler': mock_torch_npu.profiler.profiler,
        }

        with patch.dict('sys.modules', mock_modules):
            # 临时修改模块的导入逻辑
            original_import = __builtins__['__import__']

            def mock_import(name, *args, **kwargs):
                if name in mock_modules:
                    return mock_modules[name]
                return original_import(name, *args, **kwargs)

            __builtins__['__import__'] = mock_import

            try:
                result = TorchProfilerDataSource.run_torch_profiler_parse("test_path")
            finally:
                __builtins__['__import__'] = original_import

        self.assertEqual(result, "test_result")
        mock_analyse.assert_called_once_with(profiler_path="test_path")
        mock_logger.info.assert_called_once()

    @patch('ms_service_profiler.data_source.torch_profiler_data_source.logger')
    def test_run_torch_profiler_parse_exception(self, mock_logger):
        """测试 run_torch_profiler_parse 方法（异常）"""
        # 模拟导入成功但分析失败
        mock_torch = MagicMock()
        mock_torch_npu = MagicMock()
        mock_analyse = MagicMock(side_effect=Exception("Test error"))
        mock_torch_npu.profiler.profiler.analyse = mock_analyse
        mock_modules = {
            'torch': mock_torch,
            'torch_npu': mock_torch_npu,
            'torch_npu.profiler': mock_torch_npu.profiler,
            'torch_npu.profiler.profiler': mock_torch_npu.profiler.profiler,
        }

        with patch.dict('sys.modules', mock_modules):
            # 临时修改模块的导入逻辑
            original_import = __builtins__['__import__']

            def mock_import(name, *args, **kwargs):
                if name in mock_modules:
                    return mock_modules[name]
                return original_import(name, *args, **kwargs)

            __builtins__['__import__'] = mock_import

            try:
                result = TorchProfilerDataSource.run_torch_profiler_parse("test_path")
            finally:
                __builtins__['__import__'] = original_import

        self.assertIsNone(result)
        mock_analyse.assert_called_once_with(profiler_path="test_path")
        mock_logger.error.assert_called_once()

    @patch('ms_service_profiler.data_source.torch_profiler_data_source.TorchProfilerDataSource.is_need_torchprofiler')
    @patch(
        'ms_service_profiler.data_source.torch_profiler_data_source.TorchProfilerDataSource.run_torch_profiler_parse'
    )
    @patch('ms_service_profiler.data_source.torch_profiler_data_source.BaseDataSource.get_filepaths')
    def test_load_with_torchprofiler(
        self, mock_get_filepaths, mock_run_torch_profiler_parse, mock_is_need_torchprofiler
    ):
        """测试 load 方法（需要 torch profiler）"""
        mock_is_need_torchprofiler.return_value = True
        mock_run_torch_profiler_parse.return_value = "test_result"
        mock_get_filepaths.return_value = {"test": "path"}

        result = self.data_source.load("test_path")

        self.assertEqual(result["test"], "path")
        self.assertIsNone(result["tx_data_df"])
        mock_is_need_torchprofiler.assert_called_once_with("test_path")
        mock_run_torch_profiler_parse.assert_called_once_with("test_path")
        mock_get_filepaths.assert_called_once()

    @patch('ms_service_profiler.data_source.torch_profiler_data_source.TorchProfilerDataSource.is_need_torchprofiler')
    @patch(
        'ms_service_profiler.data_source.torch_profiler_data_source.TorchProfilerDataSource.run_torch_profiler_parse'
    )
    @patch('ms_service_profiler.data_source.torch_profiler_data_source.BaseDataSource.get_filepaths')
    def test_load_without_torchprofiler(
        self, mock_get_filepaths, mock_run_torch_profiler_parse, mock_is_need_torchprofiler
    ):
        """测试 load 方法（不需要 torch profiler）"""
        mock_is_need_torchprofiler.return_value = False
        mock_get_filepaths.return_value = {"test": "path"}

        result = self.data_source.load("test_path")

        self.assertEqual(result["test"], "path")
        self.assertIsNone(result["tx_data_df"])
        mock_is_need_torchprofiler.assert_called_once_with("test_path")
        mock_run_torch_profiler_parse.assert_not_called()
        mock_get_filepaths.assert_called_once()

    def test_class_inheritance(self):
        """测试类继承关系"""
        from ms_service_profiler.data_source.base_data_source import BaseDataSource

        self.assertTrue(issubclass(TorchProfilerDataSource, BaseDataSource))

    def test_task_registration(self):
        """测试任务注册"""
        import inspect

        source_code = inspect.getsource(TorchProfilerDataSource)
        self.assertIn('@Task.register("data_source:torch_profiler")', source_code)


if __name__ == '__main__':
    unittest.main()
