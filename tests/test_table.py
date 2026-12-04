from bobthebuilder.geometry import table as table_mod
from bobthebuilder.geometry.table import DEFAULT_TABLE, geometry_fingerprint, load_table

from .conftest import TEST_TABLE


def test_synthetic_table_loads(test_table):
    assert test_table.schema_version == 1
    beam = test_table.parts["32524"]
    assert len(beam.connectors) == 7
    assert [c.pos[0] for c in beam.connectors] == [40 * i for i in range(7)]  # 20 LDU apart
    assert test_table.parts["32270"].gear.teeth == 12


def test_use_table_restores_the_default(test_table):
    assert table_mod._default_path == TEST_TABLE
    table_mod.use_table(None)
    assert table_mod._default_path == DEFAULT_TABLE
    table_mod.use_table(TEST_TABLE)


def test_fingerprint_is_stable(test_table):
    assert geometry_fingerprint() == geometry_fingerprint(TEST_TABLE)
    assert len(geometry_fingerprint()) == 64
    assert load_table() is load_table()  # cached
