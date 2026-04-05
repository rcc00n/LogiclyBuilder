from shared.parser import parse_expression
from shared.truth_table import compare_ast_and_netlist, generate_truth_table
from shared.synthesize import synthesize_assignment


def test_truth_table_generation():
    assignment = parse_expression("OUT=(A&B)|!C")
    rows = generate_truth_table(assignment)
    assert len(rows) == 8
    assert rows[0]["OUT"] in {0, 1}


def test_ast_matches_synthesized_netlist():
    assignment = parse_expression("OUT=((A&B)|!C)^D")
    netlist = synthesize_assignment(assignment)
    rows = compare_ast_and_netlist(assignment, netlist)
    for row in rows:
        assert row["OUT_ast"] == row["OUT_netlist"]

