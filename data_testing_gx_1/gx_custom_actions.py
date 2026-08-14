# gx_custom_actions.py
from typing import Literal
from metadata.great_expectations.action1xx import OpenMetadataValidationAction1xx

class OpenMetadataValidationActionTableNotFound(OpenMetadataValidationAction1xx):
    """
    Same behaviour as OpenMetadataValidationAction1xx class except if table name doesnt exist in OpenMetadata,
    instead of finishing successfully (silent mode), raise an exception to be capture upstream in gx classes.
    """
    type: Literal["open_metadata_validation_action_strict"] = "open_metadata_validation_action_strict"

    def run(self, checkpoint_result, action_context):
        self.ometa_conn = self._create_ometa_connection()
        for _, v in checkpoint_result.run_results.items():
            table_entity = self._get_table_entity(
                self.database_name,
                self.schema_name,
                self.table_name,
            )

            # Fix table name NOT FOUND
            if not table_entity:
                fqn = f"{self.database_service_name}.{self.database_name}.{self.schema_name}.{self.table_name}"
                raise ValueError(
                    f"Not found Table Name '{fqn}' in OpenMetadata. "
                    "Verify table name exists in OpenMetadata catalog before register validations metrics in Observability - Data quality section."
                )

            for result in v.results:
                self._handle_test_case(result, table_entity)

class OpenMetadataValidationActionFixed(OpenMetadataValidationAction1xx):
    """
    Same behaviour as OpenMetadataValidationAction1xx class except always use self.table_name/schema_name
    instead of batch_spec (OM version not include FIX changes Tag 1.12.0-release)
    """
    type: Literal["open_metadata_validation_action_fixed"] = "open_metadata_validation_action_fixed"

    def run(self, checkpoint_result, action_context):
        self.ometa_conn = self._create_ometa_connection()
        for _, v in checkpoint_result.run_results.items():
            table_entity = self._get_table_entity(
                self.database_name,
                self.schema_name,
                self.table_name,
            )

            # Fix table name NOT FOUND
            if not table_entity:
                fqn = f"{self.database_service_name}.{self.database_name}.{self.schema_name}.{self.table_name}"
                raise ValueError(
                    f"No se encontró la tabla '{fqn}' en OpenMetadata. "
                    "Verifica que la tabla existe en ese catálogo antes de registrar resultados de validación."
                )

            if table_entity:
                for result in v.results:
                    self._handle_test_case(result, table_entity)