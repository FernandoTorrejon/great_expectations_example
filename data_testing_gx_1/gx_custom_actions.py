# gx_custom_actions.py
from typing import Literal
from metadata.great_expectations.action1xx import OpenMetadataValidationAction1xx


class OpenMetadataValidationActionFixed(OpenMetadataValidationAction1xx):
    type: Literal["open_metadata_validation_action_fixed"] = "open_metadata_validation_action_fixed"

    def run(self, checkpoint_result, action_context):
        self.ometa_conn = self._create_ometa_connection()
        for _, v in checkpoint_result.run_results.items():
            table_entity = self._get_table_entity(
                self.database_name,
                self.schema_name,
                self.table_name,
            )
            if table_entity:
                for result in v.results:
                    self._handle_test_case(result, table_entity)