import pytest

from app.discovery.validators import validate_initial_graph
from app.schemas.discovery import (
    KnowledgeGraph,
    KnowledgeNode,
    LearningContract,
)


def make_node(
    node_id: str,
    *,
    minutes: int = 2,
    prerequisites: list[str] | None = None,
    required: bool = False,
) -> KnowledgeNode:
    return KnowledgeNode(
        node_id=node_id,
        title=node_id,
        description=f"Learn {node_id}",
        estimated_minutes=minutes,
        prerequisite_ids=prerequisites or [],
        importance=0.5,
        mastery_estimate=0.0,
        required=required,
    )


def make_contract(
    *,
    required_ids: list[str] | None = None,
    time_budget: int = 30,
    assessment_reserve: int = 5,
    contract_id: str = "contract-1",
    goal_version: int = 1,
) -> LearningContract:
    return LearningContract(
        contract_id=contract_id,
        goal_version=goal_version,
        topic="Testing",
        agreed_goal="Understand validation",
        time_budget_minutes=time_budget,
        assessment_reserve_minutes=assessment_reserve,
        required_node_ids=required_ids or [],
        challenge_id="challenge-1",
        success_criteria=[],
    )


def make_graph(nodes: list[KnowledgeNode], **overrides) -> KnowledgeGraph:
    return KnowledgeGraph(
        contract_id=overrides.get("contract_id", "contract-1"),
        goal_version=overrides.get("goal_version", 1),
        nodes=nodes,
    )


def base_nodes() -> list[KnowledgeNode]:
    return [
        make_node("a", required=True),
        make_node("b", prerequisites=["a"], required=True),
        make_node("c"),
        make_node("d"),
    ]


def test_valid_graph_returns_none_and_preserves_input_order():
    contract = make_contract(required_ids=["a", "b"])
    graph = make_graph(base_nodes())
    original_node_ids = [node.node_id for node in graph.nodes]
    original_prerequisites = [
        list(node.prerequisite_ids) for node in graph.nodes
    ]

    assert validate_initial_graph(contract, graph) is None
    assert [node.node_id for node in graph.nodes] == original_node_ids
    assert [node.prerequisite_ids for node in graph.nodes] == original_prerequisites


@pytest.mark.parametrize("node_count", [3, 9])
def test_rejects_graph_outside_node_count_range(node_count):
    nodes = [make_node(str(index)) for index in range(node_count)]

    with pytest.raises(ValueError, match="between 4 and 8"):
        validate_initial_graph(make_contract(), make_graph(nodes))


def test_accepts_eight_nodes():
    nodes = [make_node("0", required=True)] + [
        make_node(str(index)) for index in range(1, 8)
    ]
    contract = make_contract(required_ids=["0"])

    assert validate_initial_graph(contract, make_graph(nodes)) is None


def test_rejects_duplicate_node_ids():
    nodes = [make_node("a"), make_node("a"), make_node("c"), make_node("d")]

    with pytest.raises(ValueError, match="unique"):
        validate_initial_graph(make_contract(), make_graph(nodes))


@pytest.mark.parametrize(
    ("prerequisites", "message"),
    [(["missing"], "unknown prerequisite"), (["a"], "depend on itself")],
)
def test_rejects_invalid_prerequisites(prerequisites, message):
    nodes = [
        make_node("a", prerequisites=prerequisites),
        make_node("b"),
        make_node("c"),
        make_node("d"),
    ]

    with pytest.raises(ValueError, match=message):
        validate_initial_graph(make_contract(), make_graph(nodes))


def test_rejects_cycles():
    nodes = [
        make_node("a", prerequisites=["b"]),
        make_node("b", prerequisites=["a"]),
        make_node("c"),
        make_node("d"),
    ]

    with pytest.raises(ValueError, match="cycle"):
        validate_initial_graph(make_contract(), make_graph(nodes))


@pytest.mark.parametrize(
    ("contract", "graph", "message"),
    [
        (make_contract(), make_graph(base_nodes(), contract_id="other"), "contract_id"),
        (
            make_contract(goal_version=2),
            make_graph(base_nodes(), goal_version=1),
            "goal_version",
        ),
    ],
)
def test_rejects_contract_identity_mismatch(contract, graph, message):
    with pytest.raises(ValueError, match=message):
        validate_initial_graph(contract, graph)


def test_rejects_missing_required_node():
    contract = make_contract(required_ids=["not-in-graph"])

    with pytest.raises(ValueError, match="missing from the graph"):
        validate_initial_graph(contract, make_graph(base_nodes()))


def test_rejects_required_flags_that_disagree_with_contract():
    contract = make_contract(required_ids=["a"])

    with pytest.raises(ValueError, match="agree with node.required"):
        validate_initial_graph(contract, make_graph(base_nodes()))


def test_rejects_required_learning_that_exceeds_available_time():
    nodes = [
        make_node("a", minutes=6, required=True),
        make_node("b", minutes=5, prerequisites=["a"], required=True),
        make_node("c"),
        make_node("d"),
    ]
    contract = make_contract(
        required_ids=["a", "b"], time_budget=15, assessment_reserve=5
    )

    with pytest.raises(ValueError, match="exceed the learning time budget"):
        validate_initial_graph(contract, make_graph(nodes))


def test_counts_shared_prerequisite_once_for_required_time():
    nodes = [
        make_node("shared", minutes=6),
        make_node("first", minutes=4, prerequisites=["shared"], required=True),
        make_node("second", minutes=4, prerequisites=["shared"], required=True),
        make_node("optional"),
    ]
    contract = make_contract(
        required_ids=["first", "second"], time_budget=19, assessment_reserve=5
    )

    assert validate_initial_graph(contract, make_graph(nodes)) is None


def test_optional_nodes_can_exceed_available_time():
    nodes = [
        make_node("required", minutes=5, required=True),
        make_node("optional-a", minutes=20),
        make_node("optional-b", minutes=20),
        make_node("optional-c", minutes=20),
    ]
    contract = make_contract(
        required_ids=["required"], time_budget=10, assessment_reserve=5
    )

    assert validate_initial_graph(contract, make_graph(nodes)) is None


def test_rejects_empty_required_node_ids():
    contract = make_contract(required_ids=[])

    with pytest.raises(ValueError, match="must not be empty"):
        validate_initial_graph(contract, make_graph(base_nodes()))


@pytest.mark.parametrize("assessment_reserve", [10, 11])
def test_rejects_assessment_reserve_at_or_above_time_budget(
    assessment_reserve,
):
    nodes = [
        make_node("a", minutes=1, required=True),
        make_node("b"),
        make_node("c"),
        make_node("d"),
    ]
    contract = make_contract(
        required_ids=["a"], time_budget=10,
        assessment_reserve=assessment_reserve,
    )

    with pytest.raises(ValueError, match="must be less than the time budget"):
        validate_initial_graph(contract, make_graph(nodes))
