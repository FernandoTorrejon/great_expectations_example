# gx_setup_om_dynamic.py
"""Register and execute expectation suite

    1. Structural expectations -> Generic rules (e.g. ExpectTableColumnsToMatchSet, ExpectColumnValuesToNotBeNull)
                                    not dependency on custom logic / br logic, not required JSON to define logic fields.
                                  Function: gx_dispatcher.structural_expectations

    2. Semantic expectations -> Business rule depend on business logic defined in JSON file (rules/<table_name>.json)
        (e.g. ExpectColumnValuesToBeInSet, ExpectColumnValuesToMatchRegex, ExpectColumnValuesToBeBetween,
              ExpectColumnValuesToBeOfType, ExpectColumnValueLengthsToEqual, ExpectColumnValueLengthsToBeBetween, ExpectCompoundColumnsToBeUnique)
        Apply rules/<table_name>.json file using ExpectationDispatcher py file.
"""

import os
import great_expectations as gx
import pandas as pd
from great_expectations.checkpoint import UpdateDataDocsAction

from gx_custom_actions import OpenMetadataValidationActionFixed
#from metadata.great_expectations.action1xx import OpenMetadataValidationAction1xx
from gx_dispatcher import ExpectationDispatcher, all_columns_dataframe, structural_expectations
from gx_om_schema import connect_OM, get_columns_from_table_OM, get_table_OM
from metadata.ingestion.ometa.client import APIError

# Base Directory
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def configuration_gx(table_name, environment):
    base = table_name.lower()
    return {
        "data_source": f"pandas_{base}-{environment}",
        "data_asset": f"{base}_data-{environment}",
        "batch_def": f"{base}_batch-{environment}",
        "expectation_suite": f"{base}_suite-{environment}",
        "validation_def": f"{base}_validation-{environment}",
        "checkpoint": f"{base}_checkpoint-{environment}",
    }

def setup_and_run(table_name, data_file, database_service_name, database_name,
                   schema_name, environment=None, csv_dtype=None):

    # Environment
    environment = environment or os.environ.get("GX_ENVIRONMENT", "lab")
    names = configuration_gx(table_name, environment)

    # config_file_path -> config.yml file (usado tanto para leer la estructura
    # desde OM como para la accion OpenMetadataValidationActionFixed de mas abajo).
    # config/ vive en la raiz de great-expectations-examples, compartido entre
    # proyectos (data_testing_gx_1, data_testing_gx_3, ...) -no dentro de ninguno.
    config_file_path = os.environ.get(
        "GX_CONFIG_PATH",
        os.path.join(BASE_DIR, "..", "config", environment))

    # Read CSV data
    df_configure = pd.read_csv(data_file, dtype=csv_dtype)

    # -- 1. Initialize GX
    context = gx.get_context(mode="file")

    # -- 2. Data source / data asset / batch definition
    existing_data_sources = list(context.data_sources.all())
    if names["data_source"] in existing_data_sources:
        data_source = context.data_sources.get(name=names["data_source"])
    else:
        data_source = context.data_sources.add_pandas(name=names["data_source"])

    existing_asset_names = [a.name for a in data_source.assets]
    if names["data_asset"] in existing_asset_names:
        data_asset = data_source.get_asset(names["data_asset"])
    else:
        data_asset = data_source.add_dataframe_asset(name=names["data_asset"])

    existing_batch_names = [b.name for b in data_asset.batch_definitions]
    if names["batch_def"] in existing_batch_names:
        batch_definition = data_asset.get_batch_definition(names["batch_def"])
    else:
        batch_definition = data_asset.add_batch_definition_whole_dataframe(names["batch_def"])

    # -- 3. Expectation suite: Structural + Semantic rules (JSON + dispatcher)
    existing_suite_names = [s.name for s in context.suites.all()]
    if names["expectation_suite"] in existing_suite_names:

        # If there are expectations inside expectation_suites will be remove
        expectation_suite = context.suites.get(name=names["expectation_suite"])
        expectation_suite.expectations = []
        expectation_suite.save()
    else:
        expectation_suite = context.suites.add(gx.ExpectationSuite(name=names["expectation_suite"]))

    # Structural expectation suite:
    #   Get columns from OM (if OM is available / table exists in OM), else read columns from DF CSV data
    columns = None
    try:
        ometa_conn = connect_OM(config_file_path)
        table_entity = get_table_OM(ometa_conn, database_service_name, database_name, schema_name, table_name)
        if table_entity is not None:
            columns = get_columns_from_table_OM(table_entity)
            print(f"[{table_name}] structure reading from OpenMetadata: {len(columns)} columns.")
    except Exception as e:
        print(f"[{table_name}] not available in OpenMetadata to access ({e}). ")

    if columns is None:
        columns = all_columns_dataframe(df_configure)
        print(f"[{table_name}] structure reading from CSV file: {len(columns)} columns "
              f"(table not found in OM / OM service not available).")

    # Adding structural expectations based on columns from either OM or CSV file
    structural_expectation_suite = structural_expectations(expectation_suite, columns)

    # Semantic expectations suite
    rules_path = os.path.join(BASE_DIR, "rules", f"{table_name}.json")
    dispatcher = ExpectationDispatcher.from_json_file(rules_path)

    # Adding semantic expectations defined in JSON file (rules/AEMET_prediction.json) for each table
    semantic_expectation_suite = dispatcher.apply(expectation_suite)

    print(f"[{table_name}] expectativas estructurales: {structural_expectation_suite}, "
          f"semanticas: {semantic_expectation_suite}, total: {structural_expectation_suite + semantic_expectation_suite}")

    # -- 4. Evaluate expectations over Dataset
    batch_parameters = {"dataframe": df_configure}
    batch = batch_definition.get_batch(batch_parameters=batch_parameters)
    validation_results = batch.validate(expectation_suite)

    print(f"Total Expectations: {len(validation_results.results)}\n")
    for expectation_result in validation_results.results:
        print(f"Validation {expectation_result.expectation_config.type} -> {expectation_result.success}")

    # -- 5. BUNDLE: validation definition + checkpoint ACTION_LIST
    existing_validation_definition_names = [vd.name for vd in context.validation_definitions.all()]
    if names["validation_def"] in existing_validation_definition_names:
        validation_definition = context.validation_definitions.get(names["validation_def"])
    else:
        validation_definition = gx.ValidationDefinition(
            data=batch_definition, suite=expectation_suite, name=names["validation_def"])
        validation_definition = context.validation_definitions.add(validation_definition)

    # ActionList definition list
    action_list = [

        # Update Data Docs en GX 1.x
        UpdateDataDocsAction(
            name="update_all_data_docs",
        ),

        # Fix error schema_name and table_name in OpenMetadataValidationAction1xx
        # https://github.com/open-metadata/OpenMetadata/issues/22929
        OpenMetadataValidationActionFixed(   # replace OpenMetadataValidationAction1xx
            config_file_path=config_file_path,
            database_service_name=database_service_name,
            database_name=database_name,
            schema_name=schema_name,
            table_name=table_name,
        ),
    ]

    # List of checkpoints linked to context
    existing_checkpoints_names = [c.name for c in context.checkpoints.all()]
    if names["checkpoint"] in existing_checkpoints_names:
        context.checkpoints.delete(names["checkpoint"])

    checkpoint = gx.Checkpoint(
        name=names["checkpoint"],
        validation_definitions=[validation_definition],
        actions=action_list,
        result_format={"result_format": "COMPLETE"},
    )
    context.checkpoints.add_or_update(checkpoint)

    # Execute checkpoint (running action_list (Data Docs + OpenMetadata observability - data quality)
    runid = gx.RunIdentifier(run_name=f"cfg-{table_name}")

    try:
        checkpoint.run(batch_parameters=batch_parameters, run_id=runid)
    except APIError as e:
        if e.status_code == 401:
            print("Error: Open Metadata JDK token has expired or is invalid. Try to generate a new one and update config.yml file.")
        else:
            print(f"Error: Open Metadata API Error (status {e.status_code}): {e}")

    return validation_results


if __name__ == "__main__":
    setup_and_run(
        table_name="AEMET_prediction",
        data_file=os.path.join(BASE_DIR, "data", "AEMET_prediction_sample.csv"),
        database_service_name="PlatformEntityDatabaseService",
        database_name="PlatformEntityDatabase",
        schema_name="PlatformEntityDatabaseSchema",
        csv_dtype={"value": str},
    )
