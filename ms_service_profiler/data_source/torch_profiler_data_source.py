# -------------------------------------------------------------------------
# This file is part of the MindStudio project.
# Copyright (c) 2025 Huawei Technologies Co.,Ltd.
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

from pathlib import Path

from ms_service_profiler.data_source.base_data_source import BaseDataSource, Task
from ms_service_profiler.utils.log import logger


@Task.register("data_source:torch_profiler")
class TorchProfilerDataSource(BaseDataSource):
    @classmethod
    def outputs(cls):
        return ["data_source:torch_profiler"]

    @classmethod
    def get_prof_paths(cls, input_path: str):
        prof_paths = set()
        root = Path(input_path)
        candidates = {path for pattern in ("PROF_*", "*_ascend_pt") for path in root.rglob(pattern)}
        candidates.update(trace_path.parent for trace_path in root.rglob("trace_view.json"))
        for prof_path in candidates:
            if not prof_path.is_dir():
                continue

            # Older torch_npu versions append ``_ascend_pt`` to the profile
            # directory. Newer versions use the plain PROF_* name and keep
            # device data in device_* subdirectories.
            has_ascend_pt_suffix = prof_path.name.endswith("_ascend_pt")
            has_torch_output = (prof_path / "ASCEND_PROFILER_OUTPUT").is_dir()
            has_trace_view = any(prof_path.rglob("trace_view.json"))
            try:
                has_device_data = any(
                    child.is_dir() and child.name.startswith("device_") for child in prof_path.iterdir()
                )
            except OSError:
                has_device_data = False
            if has_ascend_pt_suffix or has_torch_output or has_trace_view or has_device_data:
                prof_paths.add(prof_path)

        return sorted(prof_paths)

    @classmethod
    def is_need_torchprofiler(cls, full_path):
        return not any(Path(full_path).rglob("trace_view.json"))

    @classmethod
    def run_torch_profiler_parse(cls, full_path):
        try:
            from torch_npu.profiler.profiler import analyse
        except ImportError as e:
            logger.warning("Required module not available: %s", str(e))
            return None

        try:
            result = analyse(profiler_path=full_path)
            logger.info("Successfully parsed msprof data from: %s", full_path)
            return result

        except Exception as e:
            logger.error("Failed to parse msprof data: %s", str(e))
            return None

    def load(self, prof_path):
        file_filter = {
            "torch_profiler": "trace_view.json",
        }
        cur_path = str(prof_path)
        if self.is_need_torchprofiler(cur_path):
            self.run_torch_profiler_parse(cur_path)
        filepaths = self.get_filepaths(prof_path, file_filter)
        filepaths['tx_data_df'] = None
        return filepaths
