import great_expectations as gx
import pandas as pd
from metadata.great_expectations.action1xx import OpenMetadataValidationAction1xx
from gx_custom_actions import OpenMetadataValidationActionFixed

# -- Set GX constants for artifact creation
NAME_DATA_SOURCE       = "pandas_taxi"
NAME_DATA_ASSET        = "taxi_tutorial_data"
NAME_BATCH_DEF         = "taxi_tutorial_batch"
NAME_EXPECTATION_SUITE = "taxi_tutorial_suite"
NAME_VALIDATION_DEF    = "taxi_tutorial_validation"
NAME_CHECKPOINT        = "taxi_tutorial_checkpoint"

FILE_CONFIGURE = "data/yellow_tripdata_2021-11.csv"

# -- Load data for configuration
df_configure = pd.read_csv(FILE_CONFIGURE)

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
else:
    expectation_suite = context.suites.add(gx.ExpectationSuite(name=NAME_EXPECTATION_SUITE))

# -- 2.1. Define table level expectations
#         Simple want to validate that it contains all columns existing in PD dataframe.
columns = list(df_configure.columns)
expectation = gx.expectations.ExpectTableColumnsToMatchSet(column_set=columns)
expectation_suite.add_expectation(expectation)

# -- 2.2. Define column level expectations
# -- 2.2.1. Ensure vendor ID is either 1 or 2
expected_values = [1, 2]
expectation = gx.expectations.ExpectColumnValuesToBeInSet(
    column="VendorID",
    value_set=expected_values,
)
expectation_suite.add_expectation(expectation)

# -- 2.2.2. Validate that all columns have non-null values
for column in columns:
    expectation = gx.expectations.ExpectColumnValuesToNotBeNull(column=column)
    expectation_suite.add_expectation(expectation)

# -- 2.2.3. Validate that pickup and dropoff datetimes are in the correct format
date_columns = ["tpep_pickup_datetime", "tpep_dropoff_datetime"]
DATE_PATTERN = (
    r"^(?:19|20)\d{2}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01]) "
    r"(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d$"
)
for date_column in date_columns:
    expectation = gx.expectations.ExpectColumnValuesToMatchRegex(
        column=date_column,
        regex=DATE_PATTERN,
    )
    expectation_suite.add_expectation(expectation)

# -- 2.2.4. Validate non-zero columns (not negative column value)
numeric_columns = [
    "passenger_count",
    "trip_distance",
    "tip_amount",
]
for numeric_column in numeric_columns:
    expectation = gx.expectations.ExpectColumnValuesToBeBetween(
        column=numeric_column,
        min_value=0,
    )
    expectation_suite.add_expectation(expectation)

# -- 2.3. Evaluate results on test dataset
batch_parameters = {"dataframe": df_configure}
batch = batch_definition.get_batch(batch_parameters=batch_parameters)
validation_results = batch.validate(expectation_suite)

# -- 3. BUNDLE SUITE and batch into validation definition and checkpoint w/ bundled
# --    actions for easy execution later
# It BUNDLES up definition validations and also follow-up actions to that.

# Validation Definition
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

# Based on the outcome of those validations do something
# Notify the site builders of all data docs sites of a Data Context that a validation result
# should be added to the DATA DOCS

# UpdateDataDocsAction ACTION LIST ->
#   Updating the DataDocs is just one of the build-in actions.
#   Generate a HTML file data_testing_gx_1/gx/uncommitted/data_docs/local_site/expectations/pandas_tutorial.html
action_list = [
    gx.checkpoint.UpdateDataDocsAction(
        name="update_all_data_docs",
    ),
]

# List of checkpoints linked to context
existing_checkpoint_names = [checkpoint.name for checkpoint in context.checkpoints.all()]

# Checkpoints Definition
if NAME_CHECKPOINT in existing_checkpoint_names:
    context.checkpoints.delete(NAME_CHECKPOINT)

# Creación del Checkpoint moderno en GX 1.x
checkpoint = gx.Checkpoint(
    name=NAME_CHECKPOINT,
    validation_definitions=[validation_definition],
    actions=action_list,
    result_format={
        "result_format": "COMPLETE",
    },
)
_ = context.checkpoints.add(checkpoint)

# -- 4. Run checkpoint to validate if everything works properly
file_identifier = FILE_CONFIGURE.split("/")[-1]
runid = gx.RunIdentifier(run_name=f"Configuration run - {file_identifier}")
results = checkpoint.run(batch_parameters=batch_parameters, run_id=runid)
