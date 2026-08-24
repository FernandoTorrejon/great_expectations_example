import great_expectations as gx
import pandas as pd
import os
from great_expectations.checkpoint import UpdateDataDocsAction
# from metadata.great_expectations.action1xx import OpenMetadataValidationAction1xx
from gx_custom_actions import OpenMetadataValidationActionTableNotFound
from gx_custom_actions import OpenMetadataValidationActionFixed

# -- Set GX constants for artifact creation
NAME_DATA_SOURCE       = "pandas_aemet-qa"
NAME_DATA_ASSET        = "aemet_prediction_data-qa"
NAME_BATCH_DEF         = "aemet_prediction_batch-qa"
NAME_EXPECTATION_SUITE = "aemet_prediction_suite-qa"
NAME_VALIDATION_DEF    = "aemet_prediction_validation-qa"
NAME_CHECKPOINT_OM     = "aemet_prediction_checkpoint-qa"

# CSV Data que mapea la estructura de la tabla
#   database_service_name="PlatformEntityDatabaseService",
#   database_name="PlatformEntityDatabase",
#   schema_name="PlatformEntityDatabaseSchema",
#   table_name="AEMET_prediction",
FILE_CONFIGURE = "data/AEMET_prediction_sample.csv"

# -- Load data for configuration
df_configure = pd.read_csv(FILE_CONFIGURE, dtype={"value": str})

#
# Creation EXPECTATIONS SUITE to run it over our TEST DATASET
#

# -- 1. Initialize GX for configuration & set up in-memory source
context = gx.get_context(mode="file")

# -- 2. Register data_sources, data_asset, batch_definition

# Data Sources
existing_data_sources = list(context.data_sources.all())

if NAME_DATA_SOURCE in existing_data_sources:
    data_source = context.data_sources.get(name=NAME_DATA_SOURCE)
else:
    data_source = context.data_sources.add_pandas(name=NAME_DATA_SOURCE)

# Data Asset
existing_data_asset_names = [asset.name for asset in data_source.assets]

if NAME_DATA_ASSET in existing_data_asset_names:
    data_asset = data_source.get_asset(NAME_DATA_ASSET)
else:
    data_asset = data_source.add_dataframe_asset(name=NAME_DATA_ASSET)

# Batch definition
existing_batch_definition = [batch.name for batch in data_asset.batch_definitions]

if NAME_BATCH_DEF in existing_batch_definition:
    batch_definition = data_asset.get_batch_definition(NAME_BATCH_DEF)
else:
    batch_definition = data_asset.add_batch_definition_whole_dataframe(NAME_BATCH_DEF)

# -- 2. Configure expectation suite to be called over runtime data later
existing_suite_names = [s.name for s in context.suites.all()]

if NAME_EXPECTATION_SUITE in existing_suite_names:
    expectation_suite = context.suites.get(name=NAME_EXPECTATION_SUITE)

    # Remove OLD existing expectations
    expectation_suite.expectations = []

    # Add new expectations to avoid conflict across different execution
    expectation_suite.save()
else:
    expectation_suite = context.suites.add(
        gx.ExpectationSuite(name=NAME_EXPECTATION_SUITE)
    )

# -- 2.1. Define table level expectations
#         Simple want to validate that it contains all columns existing in PD dataframe.
columns = list(df_configure.columns)
expectation = gx.expectations.ExpectTableColumnsToMatchSet(column_set=columns)
expectation_suite.add_expectation(expectation)

# -- 2.2. Define column level expectations

# -- 2.2.1. Ensure "type" only contains known measurement categories
expected_types = ["temperature", "precipitation", "humidity", "wind_speed", "pressure"]
expectation = gx.expectations.ExpectColumnValuesToBeInSet(
    column="type",
    value_set=expected_types,
)
expectation_suite.add_expectation(expectation)

# -- 2.2.1b. Ensure "unit" only contains known measurement units
expected_units = ["C", "mm", "%", "km/h", "hPa"]
expectation = gx.expectations.ExpectColumnValuesToBeInSet(
    column="unit",
    value_set=expected_units,
)
expectation_suite.add_expectation(expectation)

# -- 2.2.2. Validate that all columns have non-null values
for column in columns:
    expectation = gx.expectations.ExpectColumnValuesToNotBeNull(column=column)
    expectation_suite.add_expectation(expectation)

# -- 2.2.3. Validate that "date" and "timestamp" are in the correct format
DATE_ONLY_PATTERN = r"^(?:19|20)\d{2}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$"
TIMESTAMP_ISO_PATTERN = (
    r"^(?:19|20)\d{2}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])"
    r"T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d+)?$"
)

expectation = gx.expectations.ExpectColumnValuesToMatchRegex(
    column="date",
    regex=DATE_ONLY_PATTERN,
)
expectation_suite.add_expectation(expectation)

expectation = gx.expectations.ExpectColumnValuesToMatchRegex(
    column="timestamp",
    regex=TIMESTAMP_ISO_PATTERN,
)
expectation_suite.add_expectation(expectation)

# -- 2.2.4. Validate non-negative / positive numeric columns
numeric_columns = [
    "year",
    "yearMonth",
    "idLocation",
    "timestampMillis",
]
for numeric_column in numeric_columns:
    expectation = gx.expectations.ExpectColumnValuesToBeBetween(
        column=numeric_column,
        min_value=0,
    )
    expectation_suite.add_expectation(expectation)

# -- 2.2.5. Validate "year" is within a reasonable range
expectation = gx.expectations.ExpectColumnValuesToBeBetween(
    column="year",
    min_value=2000,
    max_value=2100,
)
expectation_suite.add_expectation(expectation)

# -- 2.2.6. Validate "value" is a numeric string (positive or negative decimal)
VALUE_NUMERIC_PATTERN = r"^-?\d+(\.\d+)?$"
expectation = gx.expectations.ExpectColumnValuesToMatchRegex(
    column="value",
    regex=VALUE_NUMERIC_PATTERN,
)
expectation_suite.add_expectation(expectation)

# -- 2.2.7. Validate data types per column
expected_types = {
    "date": "str",
    "year": "int64",
    "yearMonth": "int64",
    "idLocation": "int64",
    "name": "str",
    "province": "str",
    "timestampMillis": "int64",
    "timestamp": "str",
    "value": "str",
    "type": "str",
    "unit": "str",
}
for column, dtype in expected_types.items():
    expectation = gx.expectations.ExpectColumnValuesToBeOfType(
        column=column,
        type_=dtype,
    )
    expectation_suite.add_expectation(expectation)

# -- 2.2.8. Validate "date" always has the expected length (YYYY-MM-DD = 10 chars)
expectation = gx.expectations.ExpectColumnValueLengthsToEqual(
    column="date",
    value=10,
)
expectation_suite.add_expectation(expectation)

# -- 2.2.9. Ensure no duplicate measurement for the same day/location/type
expectation = gx.expectations.ExpectCompoundColumnsToBeUnique(
    column_list=["date", "idLocation", "type"],
)
expectation_suite.add_expectation(expectation)

# -- 2.2.10. Ensure "name" and "province" are never empty strings
for text_column in ["name", "province"]:
    expectation = gx.expectations.ExpectColumnValueLengthsToBeBetween(
        column=text_column,
        min_value=1,
    )
    expectation_suite.add_expectation(expectation)

# -- 2.3. Evaluate results on test dataset
batch_parameters = {"dataframe": df_configure}
batch = batch_definition.get_batch(batch_parameters=batch_parameters)
validation_results = batch.validate(expectation_suite)

# Print all expectation_config type and its results
print(f"Total Expectations: {len(validation_results.results)}\n")

for expectation_result in validation_results.results:
    print(f"Validation {expectation_result.expectation_config.type} -> {expectation_result.success}")

# -- 3. BUNDLE SUITE and batch into validation definition and checkpoint w/ bundled
# --    actions for easy execution later
# It BUNDLES up definition validations and also follow-up actions to that.

# Validation definition
existing_validation_def_names = [vd.name for vd in context.validation_definitions.all()]

if NAME_VALIDATION_DEF in existing_validation_def_names:
    validation_definition = context.validation_definitions.get(NAME_VALIDATION_DEF)
else:
    validation_definition = gx.ValidationDefinition(
        data=batch_definition,
        suite=expectation_suite,
        name=NAME_VALIDATION_DEF,
    )
    validation_definition = context.validation_definitions.add(validation_definition)

# Location config.yml
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENVIRONMENT = os.environ.get("GX_ENVIRONMENT", "qa")  # lab o qa
config_file_path = os.path.join(BASE_DIR, "..", "config", ENVIRONMENT)

# UpdateDataDocsAction ACTION LIST ->
#   Notify the site builders of all data docs sites of a Data Context that a validation result
#     should be added to the DATA DOCS
#   Updating the DataDocs is just one of the build-in actions.
#   Generate a HTML file data_testing_gx_1/gx/uncommitted/data_docs/local_site/expectations/pandas_tutorial.html

# OpenMetadataValidationAction ACTION LIST ->
#   OpenMetadata para GX 1.x
action_list = [
    # Acción nativa para actualizar Data Docs en GX 1.x
    UpdateDataDocsAction(
        name="update_all_data_docs",
    ),

    # Acción externa de OpenMetadata (GX 1.x)
    #
    # Get all fields key names for OpenMetadataValidationAction1xx
    # python -c "from metadata.great_expectations.action1xx import OpenMetadataValidationAction1xx; print(OpenMetadataValidationAction1xx.__fields__.keys())"
    # OpenMetadataValidationAction1xx(
    #    config_file_path=config_file_path,
    #    database_service_name = "PlatformEntityDatabaseService",
    #    database_name = "PlatformEntityDatabase",
    #    schema_name="PlatformEntityDatabaseSchema",
    #    table_name="AEMET_prediction",
    #)

    # Fix default behaviour if table name doesnt exists in OM, logic finished successfully (not raise any error)
    OpenMetadataValidationActionTableNotFound(
       config_file_path=config_file_path,
       database_service_name = "PlatformEntityDatabaseService",
       database_name = "PlatformEntityDatabase",
       schema_name="PlatformEntityDatabaseSchema",
       table_name="AEMET_prediction",
    ),

    # Fix error schema_name and table_name in OpenMetadataValidationAction1xx
    # https://github.com/open-metadata/OpenMetadata/issues/22929
    # OpenMetadataValidationActionFixed(   # ← antes era OpenMetadataValidationAction1xx
    #    config_file_path=config_file_path,
    #    database_service_name="PlatformEntityDatabaseService",
    #    database_name="PlatformEntityDatabase",
    #    schema_name="PlatformEntityDatabaseSchema",
    #    table_name="AEMET_prediction",
    # ),
]

# List of checkpoints linked to context
existing_checkpoint_names = [checkpoint.name for checkpoint in context.checkpoints.all()]
print("Checkpoints existentes:", existing_checkpoint_names)

if NAME_CHECKPOINT_OM in existing_checkpoint_names:
    print(f"Borrando {NAME_CHECKPOINT_OM}...")
    context.checkpoints.delete(NAME_CHECKPOINT_OM)
    print("Borrado OK")

# Creación del Checkpoint moderno en GX 1.x
checkpoint = gx.Checkpoint(
    name=NAME_CHECKPOINT_OM,
    validation_definitions=[validation_definition],
    actions=action_list,
    result_format={
        "result_format": "COMPLETE",
    },
)
_ = context.checkpoints.add_or_update(checkpoint)

# Ejecucion del Checkpoint
file_identifier = FILE_CONFIGURE.split("/")[-1]
runid = gx.RunIdentifier(run_name=f"Configuration run - {file_identifier}")
results = checkpoint.run(batch_parameters=batch_parameters, run_id=runid)