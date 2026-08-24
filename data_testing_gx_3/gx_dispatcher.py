# gx_dispatcher.py
"""Expectations suite:

1. Structural expectations -> Generic rules (e.g. ExpectTableColumnsToMatchSet, ExpectColumnValuesToNotBeNull)
                              no dependency on custom logic / br logic, no required JSON to define logic fields.

2. Semantic expectations -> Business rule depend on business logic defined in JSON file.
   (e.g. ExpectColumnValuesToBeInSet, ExpectColumnValuesToMatchRegex, ExpectColumnValuesToBeBetween,
    ExpectColumnValuesToBeOfType, ExpectColumnValueLengthsToEqual, ExpectColumnValueLengthsToBeBetween, ExpectCompoundColumnsToBeUnique)

   Apply rules/<table_name>.json file using ExpectationDispatcher py file.
"""
import json

import great_expectations as gx


def all_columns_dataframe(df):
    """
    Return all defined columns inside DataFrame.
    Format: Tuple[ColumnName, required_not_null]
    Used: gx_dispatcher.expectativas_estructurales

    :param df:
    :return:
    """
    return [(columna, True) for columna in df.columns]


def structural_expectations(expectation_suite, columnas):
    """
    Adding structural rules from a normalized column list.

    :param expectation_suite:
    :param columnas: List of Tuple[ColumnName, required_not_null]
        It proceed from dataFrame_columns (CSV file) or
           gx_om_schema.columnas_desde_tabla_om() if table exists in OM.
    :return:
    """

    # Get column names (from OM
    column_names = [nombre for nombre, _ in columnas]

    # Expectation suite (for structural expectations)
    expectation_suite.add_expectation(
        gx.expectations.ExpectTableColumnsToMatchSet(column_set=column_names)
    )
    expectation_rules = 1
    for nombre, require_not_null in columnas:
        if require_not_null:
            expectation_suite.add_expectation(
                gx.expectations.ExpectColumnValuesToNotBeNull(column=nombre)
            )
            expectation_rules += 1

    return expectation_rules


class ExpectationDispatcher:
    """
    Convert JSON DECLARATIVE RULES in expectations types defined in Great Expectation.
    DICT -> Key (expectation type to define), Value (expectation logic for each expectation type)
    """

    _BUILDERS = {
        "value_in_set": lambda r: gx.expectations.ExpectColumnValuesToBeInSet(
            column=r["column"], value_set=r["value_set"]),
        "match_regex": lambda r: gx.expectations.ExpectColumnValuesToMatchRegex(
            column=r["column"], regex=r["regex"]),
        "between": lambda r: gx.expectations.ExpectColumnValuesToBeBetween(
            column=r["column"], min_value=r.get("min_value"), max_value=r.get("max_value")),
        "of_type": lambda r: gx.expectations.ExpectColumnValuesToBeOfType(
            column=r["column"], type_=r["type_"]),
        "length_equal": lambda r: gx.expectations.ExpectColumnValueLengthsToEqual(
            column=r["column"], value=r["value"]),
        "length_between": lambda r: gx.expectations.ExpectColumnValueLengthsToBeBetween(
            column=r["column"], min_value=r.get("min_value"), max_value=r.get("max_value")),
        "compound_unique": lambda r: gx.expectations.ExpectCompoundColumnsToBeUnique(
            column_list=r["columns"]),
    }

    def __init__(self, rules_config):
        self.table = rules_config.get("table", "?")
        self._rules = rules_config.get("rules", [])

    @classmethod
    def from_json_file(cls, path):
        with open(path, "r", encoding="utf-8") as f:
            return cls(json.load(f))

    def apply(self, expectation_suite):
        """
        Creation of expectation suite defined in JSON file rules/AEMET_prediction.json
        (semantic expectations)

        :param expectation_suite:
        :return:
        """
        expectation_rules = 0
        for rule in self._rules:
            rule_type = rule.get("type")
            builder = self._BUILDERS.get(rule_type)

            if builder is None:
                raise ValueError(
                    f"[{self.table}] tipo de regla desconocido: '{rule_type}'. "
                    f"Tipos soportados: {sorted(self._BUILDERS)}"
                )
            expectation_suite.add_expectation(builder(rule))
            expectation_rules += 1

        return expectation_rules
