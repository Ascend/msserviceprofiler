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

import pytest
import sqlite3
import pandas as pd
from unittest.mock import patch, MagicMock
from ms_service_profiler.exporters.exporter_coordinator import ExporterCoordinator


@pytest.fixture(autouse=True)
def reset_singleton():
    ExporterCoordinator.args = None


class TestExporterCoordinator:
    def test_coordinator_view_quotes_values_and_uses_safe_aliases(self):
        stats = pd.DataFrame(
            [
                {"node_type": "prefill", "address": "10.0.0.1:8000"},
                {"node_type": "prefill", "address": "10.0.0.2:8000"},
            ]
        )
        sql = ExporterCoordinator.generate_coordinator_view_sql(stats, "Coordinator_curve")

        connection = sqlite3.connect(":memory:")
        connection.execute("CREATE TABLE coordinator(time TEXT, address TEXT, node_type TEXT, add_count INTEGER)")
        connection.executemany(
            "INSERT INTO coordinator VALUES (?, ?, ?, ?)",
            [("t1", "10.0.0.1:8000", "prefill", 1), ("t1", "10.0.0.2:8000", "prefill", 5)],
        )
        connection.execute("CREATE TABLE secret(value TEXT)")
        connection.execute("INSERT INTO secret VALUES ('TOPSECRET')")
        connection.execute(sql)

        columns = [row[1] for row in connection.execute("PRAGMA table_info(Coordinator_curve)")]
        values = connection.execute("SELECT * FROM Coordinator_curve").fetchone()
        assert columns == ["time", "prefill_1", "prefill_2"]
        assert values == ("t1", 1, 5)
        assert "secret" not in sql

    def test_coordinator_view_rejects_invalid_address_and_view_name(self):
        stats = pd.DataFrame(
            [
                {"node_type": "prefill", "address": "x' OR '1'='1"},
            ]
        )

        sql = ExporterCoordinator.generate_coordinator_view_sql(stats)
        assert "x' OR '1'='1" not in sql
        assert "prefill_" not in sql
        with pytest.raises(ValueError):
            ExporterCoordinator.generate_coordinator_view_sql(stats, 'curve"; DROP TABLE coordinator;--')

    @patch("ms_service_profiler.exporters.exporter_coordinator.write_result_to_db")
    @patch("ms_service_profiler.exporters.exporter_coordinator.write_result_to_csv")
    def test_full_flow(self, mock_csv, mock_db):
        raw = pd.DataFrame(
            [
                {
                    "domain": "Coordinator",
                    "start_datetime": "2025-08-14 16:00:00:000000",
                    "message": {
                        "name": "RequestDispatch",
                        "rid": "req-1",
                        "PrefillAddress": "P-1",
                        "DecodeAddress": "D-1",
                    },
                },
                {
                    "domain": "Coordinator",
                    "start_datetime": "2025-08-14 16:00:05:000000",
                    "message": {"name": "GenerateToken", "Phase": "prefill", "rid": "req-1"},
                },
                {
                    "domain": "Coordinator",
                    "start_datetime": "2025-08-14 16:00:10:000000",
                    "message": {"name": "ReqFinish", "rid": "req-1"},
                },
            ]
        )

        args = MagicMock()
        args.format = ["db", "csv"]
        args.output_path = "/tmp"
        ExporterCoordinator.initialize(args)

        ExporterCoordinator.export({"tx_data_df": raw})

        assert mock_db.called
        assert mock_csv.called
