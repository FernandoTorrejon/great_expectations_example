Introduction to data testing with Great Expectations
====================================================

https://www.youtube.com/watch?v=NWNmTsZteJA&t=88s

Documentacion: https://docs.greatexpectations.io/docs/core/introduction/gx_overview

Great expectations is an open-source tool designed to help Data Engineers to validate, document
and profile their data.

Steps:
    1. Define which data you want to validate,
    2. Formulate your test as expectations
    3. Define subsequent action to take to complete these validations.

SetUp GX environment --> Connect to Data --> Define expectations --> Run validations

Configuration file
------------------

    > /config/lab/config.yaml (endpoint OpenMetadata LAB)

        hostPort: https://omd-lab.indramindplatform.com/api

    > /config/qa/config.yaml (endpoint OpenMetadata QA)

        hostPort: https://omd-qa.indramindplatform.com/api

Virtual Env
-----------

    LAB environment.

        venv dir:      .\.venv-lab\Scripts\activate.bat
        Lib:           uv pip install -r requirements-lab.txt
        Config file:   /config/lab/config.yml
        Checkpoint:    /gx/checkpoints/aemet_prediction_checkpoint-lab.json
        Requirements:  requirements.lab.txt

        Python: python gx_setup_py        (ActionList -> UpdateDataDocsAction)
                python gx_setup_om_lab.py (ActionList -> UpdateDataDocsAction and OpenMetadataValidationActionFixed)

    QA environment.

        venv dir:      .\.venv-qa\Scripts\activate.bat
        Lib:           uv pip install -r requirements-qa.txt
        Config file:   /config/qa/config.yml
        Checkpoint:    /gx/checkpoints/aemet_prediction_checkpoint-qa.json
        Requirements:  requirements.qa.txt

        Python: python gx_setup_om_qa.py (ActionList -> UpdateDataDocsAction and OpenMetadataValidationAction1xx)


 JUPYTER INTERACTIVE in IntelliJ
 -------------------------------

 ALT + SHIFT + E  =>  Ejecutar bloques de codigo en Python

 File -> Settings -> Build, Execution, Development -> Console -> Python Console -> Working directory
