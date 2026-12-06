import openpyxl
import pandas as pd
import pytest


@pytest.fixture
def names_df():
    return pd.DataFrame({"name": ["أحمد علي", "احمد على", "سارة", None], "id": [1, 2, 3, 4]})


@pytest.fixture
def load():
    """Open a written workbook and return it."""
    return openpyxl.load_workbook
