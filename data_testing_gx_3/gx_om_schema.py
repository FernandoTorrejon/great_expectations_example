# gx_om_schema.py
"""
Get table data structure from OM (columns, constrains) if it exists in OM catalog instead of reading
CSV data to infer schema.

Two steps:

    1. gx_om_schema.get_table_OM() -> Get information from OM only if entity table exists in OM or OM endpoint is available.
    2. gx_dispatcher.all_columns_dataframe() get information (columnNames, require_not_null = True) from DF (csv file)

Validation data (batch.validate(expectation_suite)) is using CSV data file emulating INGESTION DATA from source,
OM only is used as source structure (no for data)
"""

import logging
from typing import List, Any

from metadata.generated.schema.entity.data.table import Constraint, Table
from metadata.great_expectations.utils.ometa_config_handler import (
    create_jinja_environment,
    create_ometa_connection_obj,
    render_template,
)
from metadata.ingestion.ometa.ometa_api import OpenMetadata

log = logging.getLogger(__name__)


def connect_OM(config_file_path):

    """
    Connection to OpenMetadataValidationAction1xx

    :param config_file_path:  config.yml path file
    :return:
    """
    environment = create_jinja_environment(config_file_path)
    rendered_config = render_template(environment)
    return OpenMetadata(create_ometa_connection_obj(rendered_config))


def get_table_OM(ometa_conn, database_service_name, database_name, schema_name, table_name):

    """
    Return entity table from OM (if it exists), None if entity table does not exist in OM Metadata Catalog
    or any problem/issues connecting to OM service.

    :param ometa_conn: OM Metadata Host port
    :param database_service_name: Database service name
    :param database_name: Database name
    :param schema_name: Schema name
    :param table_name: Table name
    :return:
    """
    fqn = f"{database_service_name}.{database_name}.{schema_name}.{table_name}"
    try:
        table_entity = ometa_conn.get_by_name(entity=Table, fqn=fqn)
    except Exception as e:
        log.warning(f"[OM] Not possible to access '{fqn}' in OpenMetadata ({e}).")
        return None

    if table_entity is None:
        log.warning(f"[OM] Table '{fqn}' not found in OM catalog.")
    return table_entity


def get_columns_from_table_OM(table_entity):

    """
    Return all defined columns defined in OM for table_entity
    Format: Tuple[ColumnName, required_not_null]
    Used: gx_dispatcher.expectativas_estructurales

    :param table_entity:
    :return:
    """
    columns_table_OM: List[Any] = []

    for column in table_entity.columns:

        # Constrain column table in OM not always exists, by default require_not_null assigned to TRUE
        if column.constraint is None:
            require_not_null = True
        else:
            require_not_null = column.constraint in (Constraint.NOT_NULL, Constraint.PRIMARY_KEY)

        # Tuple2[<column_name>, require_not_null]
        columns_table_OM.append((column.name.root, require_not_null))
    return columns_table_OM
