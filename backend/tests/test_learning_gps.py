import json
from pathlib import Path

import pytest

from app.learning.gps import (
    PlanningDecision,
    apply_planning_decision,
    plan_learning_nodes,
    prerequisite_closure,
    remaining_learning_cost,
)
from app.schemas.discovery import KnowledgeGraph, KnowledgeNode


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "fixtures" / "git_session.json"


@pytest.fixture
def git_graph():
    data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    return KnowledgeGraph.model_validate(data["graph"])


def make_node(
    node_id: str,
    *,
    minutes: int = 2,
    prerequisites: list[str] | None = None,
    status: str = "pending",
    importance: float = 0.5,
    mastery: float = 0.0,
) -> KnowledgeNode:
    return KnowledgeNode(
        node_id=node_id,
        title=node_id,
        description=f"Learn {node_id}",
        estimated_minutes=minutes,
        prerequisite_ids=prerequisites or [],
        importance=importance,
        mastery_estimate=mastery,
        status=status,
    )


def make_graph(nodes: list[KnowledgeNode]) -> KnowledgeGraph:
    return KnowledgeGraph(contract_id="contract-test", nodes=nodes)


def test_prerequisite_closure_includes_transitive_and_shared_prerequisites(git_graph):
    assert prerequisite_closure(git_graph, {"commit", "branch"}) == {
        "repo",
        "branch",
        "staging",
        "commit",
    }


def test_prerequisite_closure_of_empty_set_is_empty(git_graph):
    assert prerequisite_closure(git_graph, set()) == set()


@pytest.mark.parametrize(
    ("graph", "node_ids", "message"),
    [
        (make_graph([make_node("a")]), {"missing"}, "Unknown node ID: missing"),
        (
            make_graph([make_node("a", prerequisites=["missing"])]),
            {"a"},
            "Unknown prerequisite ID: missing referenced by a",
        ),
        (
            make_graph(
                [
                    make_node("a", prerequisites=["b"]),
                    make_node("b", prerequisites=["a"]),
                ]
            ),
            {"a"},
            "Cycle detected at node ID",
        ),
    ],
)
def test_prerequisite_closure_rejects_unknown_nodes_and_cycles(
    graph, node_ids, message
):
    with pytest.raises(ValueError, match=message):
        prerequisite_closure(graph, node_ids)


def test_remaining_learning_cost_counts_only_incomplete_nodes(git_graph):
    git_graph.nodes[0].status = "completed"

    assert remaining_learning_cost(git_graph, {"repo", "branch", "commit"}) == 7


def test_remaining_learning_cost_of_empty_set_is_zero(git_graph):
    assert remaining_learning_cost(git_graph, set()) == 0


def test_remaining_learning_cost_rejects_unknown_node_id(git_graph):
    with pytest.raises(ValueError, match="Unknown node ID: unknown"):
        remaining_learning_cost(git_graph, {"unknown"})


def test_plan_learning_nodes_selects_best_affordable_prerequisite_bundle(git_graph):
    original = git_graph.model_copy(deep=True)

    decision = plan_learning_nodes(
        git_graph,
        {"repo", "branch", "staging", "commit"},
        remaining_minutes=25,
        assessment_reserve_minutes=8,
    )

    assert decision == PlanningDecision(
        feasible=True,
        retained_node_ids={"repo", "branch", "staging", "commit", "remote"},
        skipped_node_ids={"pr"},
        required_minutes=13,
        learning_budget_minutes=17,
        suggested_extra_minutes=0,
    )
    assert git_graph == original


def test_plan_learning_nodes_accepts_exact_required_time_boundary(git_graph):
    decision = plan_learning_nodes(
        git_graph,
        {"repo", "branch", "staging", "commit"},
        remaining_minutes=21,
        assessment_reserve_minutes=8,
    )

    assert decision.feasible is True
    assert decision.required_minutes == 13
    assert decision.learning_budget_minutes == 13
    assert decision.retained_node_ids == {"repo", "branch", "staging", "commit"}
    assert decision.skipped_node_ids == {"remote", "pr"}
    assert decision.suggested_extra_minutes == 0


def test_plan_learning_nodes_reports_minimum_extra_time_when_infeasible(git_graph):
    decision = plan_learning_nodes(
        git_graph,
        {"repo", "branch", "staging", "commit"},
        remaining_minutes=20,
        assessment_reserve_minutes=8,
    )

    assert decision.feasible is False
    assert decision.required_minutes == 13
    assert decision.learning_budget_minutes == 12
    assert decision.retained_node_ids == {"repo", "branch", "staging", "commit", "remote", "pr"}
    assert decision.skipped_node_ids == set()
    assert decision.suggested_extra_minutes == 1


def test_plan_learning_nodes_handles_negative_effective_budget(git_graph):
    decision = plan_learning_nodes(git_graph, set(), 3, 5)

    assert decision.feasible is False
    assert decision.required_minutes == 0
    assert decision.learning_budget_minutes == 0.0
    assert decision.retained_node_ids == {"repo", "branch", "staging", "commit", "remote", "pr"}
    assert decision.skipped_node_ids == set()
    assert decision.suggested_extra_minutes == 2


@pytest.mark.parametrize("remaining_minutes", [-1, float("nan"), float("inf"), -float("inf")])
def test_plan_learning_nodes_rejects_invalid_remaining_time(git_graph, remaining_minutes):
    with pytest.raises(ValueError, match="Remaining minutes must be finite and nonnegative"):
        plan_learning_nodes(git_graph, set(), remaining_minutes, 0)


@pytest.mark.parametrize("reserve_minutes", [-1, float("nan"), float("inf"), -float("inf")])
def test_plan_learning_nodes_rejects_invalid_assessment_reserve(git_graph, reserve_minutes):
    with pytest.raises(ValueError, match="Assessment reserve must be finite and nonnegative"):
        plan_learning_nodes(git_graph, set(), 30, reserve_minutes)


def test_plan_learning_nodes_rejects_unknown_required_id(git_graph):
    with pytest.raises(ValueError, match="Unknown node ID: missing"):
        plan_learning_nodes(git_graph, {"missing"}, 30, 5)


def test_plan_learning_nodes_rejects_duplicate_node_ids():
    graph = make_graph([make_node("same"), make_node("same")])

    with pytest.raises(ValueError, match="Duplicate node IDs are not allowed"):
        plan_learning_nodes(graph, set(), 10, 1)


def test_plan_learning_nodes_obeys_prerequisite_bundles_and_tie_breaks_by_id():
    graph = make_graph(
        [
            make_node("z", minutes=2, importance=1.0),
            make_node("a", minutes=2, importance=1.0),
            make_node("dependent", minutes=2, prerequisites=["expensive"], importance=1.0),
            make_node("expensive", minutes=5, importance=0.1),
        ]
    )

    decision = plan_learning_nodes(graph, set(), 4, 0)

    assert decision.retained_node_ids == {"a", "z"}
    assert decision.skipped_node_ids == {"dependent", "expensive"}
    assert decision.required_minutes == 0
    assert decision.suggested_extra_minutes == 0


def test_apply_planning_decision_updates_statuses_selects_eligible_node_and_versions(git_graph):
    git_graph.nodes[0].status = "completed"
    git_graph.nodes[1].status = "pending"
    git_graph.nodes[2].status = "pending"
    git_graph.nodes[3].status = "active"
    git_graph.nodes[4].status = "pending"
    git_graph.nodes[5].status = "pending"
    original = git_graph.model_copy(deep=True)
    initial_version = git_graph.graph_version
    decision = PlanningDecision(
        feasible=True,
        retained_node_ids={"repo", "branch", "staging", "commit"},
        skipped_node_ids={"remote", "pr"},
        required_minutes=13,
        learning_budget_minutes=13,
        suggested_extra_minutes=0,
    )

    updated, current = apply_planning_decision(git_graph, decision, "commit")

    assert current == "branch"
    assert [node.status for node in updated.nodes] == [
        "completed", "active", "pending", "pending", "skipped", "skipped"
    ]
    assert updated.graph_version == initial_version + 1
    assert git_graph == original


def test_apply_planning_decision_preserves_active_eligible_node_without_version_change(git_graph):
    git_graph.nodes[0].status = "completed"
    git_graph.nodes[1].status = "active"
    retained = {node.node_id for node in git_graph.nodes}
    decision = PlanningDecision(True, retained, set(), 0, 30, 0)
    original = git_graph.model_copy(deep=True)

    updated, current = apply_planning_decision(git_graph, decision, "branch")

    assert current == "branch"
    assert updated == original
    assert updated.graph_version == original.graph_version
    assert git_graph == original


def test_apply_planning_decision_activates_first_eligible_when_current_is_missing(git_graph):
    decision = PlanningDecision(
        feasible=True,
        retained_node_ids={"repo", "branch"},
        skipped_node_ids={"staging", "commit", "remote", "pr"},
        required_minutes=5,
        learning_budget_minutes=5,
        suggested_extra_minutes=0,
    )

    updated, current = apply_planning_decision(git_graph, decision, "not-in-graph")

    assert current == "repo"
    assert [node.status for node in updated.nodes] == [
        "active", "pending", "skipped", "skipped", "skipped", "skipped"
    ]
    assert updated.graph_version == git_graph.graph_version + 1


def test_apply_infeasible_decision_returns_unchanged_copy_and_current_node(git_graph):
    git_graph.nodes[0].status = "active"
    original = git_graph.model_copy(deep=True)
    decision = PlanningDecision(False, set(), set(), 13, 0, 13)

    updated, current = apply_planning_decision(git_graph, decision, "repo")

    assert updated == original
    assert updated is not git_graph
    assert updated.nodes[0] is not git_graph.nodes[0]
    assert updated.graph_version == original.graph_version
    assert current == "repo"
    assert git_graph == original

@pytest.mark.parametrize(
    ("minutes", "feasible", "extra"),
    [
        (30, True, 0),
        (15, False, 6),
        (5, False, 16),
    ],
)
def test_plan_learning_nodes_additional_budget_boundaries(
    git_graph, minutes, feasible, extra
):
    decision = plan_learning_nodes(
        git_graph,
        {"repo", "branch", "staging", "commit"},
        minutes,
        8,
    )

    assert decision.feasible is feasible
    assert decision.required_minutes == 13
    assert decision.suggested_extra_minutes == extra

    assert decision.retained_node_ids == {
        node.node_id for node in git_graph.nodes
    }
    assert decision.skipped_node_ids == set()


def test_remaining_learning_cost_includes_selected_skipped_nodes():
    graph = make_graph([
        make_node("a", minutes=3, status="skipped"),
        make_node("b", minutes=2, status="completed"),
    ])

    assert remaining_learning_cost(graph, {"a", "b"}) == 3


def test_plan_preserves_required_transitive_dependencies(git_graph):
    decision = plan_learning_nodes(
        git_graph,
        {"commit"},
        21,
        8,
    )

    assert decision.feasible is True
    assert decision.required_minutes == 13
    assert decision.retained_node_ids == {
        "repo", "branch", "staging", "commit"
    }


def test_plan_reserves_assessment_time_after_required_completion():
    graph = make_graph([
        make_node("a", status="completed"),
    ])

    decision = plan_learning_nodes(
        graph,
        {"a"},
        4,
        5,
    )

    assert decision.feasible is False
    assert decision.required_minutes == 0
    assert decision.suggested_extra_minutes == 1


def test_plan_breaks_equal_priority_ties_by_node_id():
    graph = make_graph([
        make_node("z", minutes=2, importance=1.0),
        make_node("a", minutes=2, importance=1.0),
    ])

    decision = plan_learning_nodes(
        graph,
        set(),
        2,
        0,
    )

    assert decision.retained_node_ids == {"a"}
    assert decision.skipped_node_ids == {"z"}


def test_plan_prioritizes_lower_mastery_at_equal_cost():
    graph = make_graph([
        make_node("a", mastery=0.8),
        make_node("z", mastery=0.1),
    ])

    decision = plan_learning_nodes(
        graph,
        set(),
        2,
        0,
    )

    assert decision.retained_node_ids == {"z"}
    assert decision.skipped_node_ids == {"a"}


def test_plan_counts_shared_optional_prerequisite_once():
    graph = make_graph([
        make_node("root", minutes=2, importance=0.1),
        make_node(
            "a",
            minutes=2,
            prerequisites=["root"],
            importance=1.0,
        ),
        make_node(
            "b",
            minutes=2,
            prerequisites=["root"],
            importance=1.0,
        ),
    ])

    decision = plan_learning_nodes(
        graph,
        set(),
        6,
        0,
    )

    assert decision.feasible is True
    assert decision.retained_node_ids == {"root", "a", "b"}
    assert decision.skipped_node_ids == set()


def test_apply_restores_skipped_nodes_and_preserves_metadata():
    graph = make_graph([
        make_node("a", status="completed", mastery=0.9),
        make_node(
            "b",
            status="skipped",
            prerequisites=["a"],
            mastery=0.4,
        ),
    ])

    graph.nodes[0].evidence_ids = ["evidence-001"]
    graph.goal_version = 3
    graph.graph_version = 5

    original = graph.model_copy(deep=True)

    decision = PlanningDecision(
        True, {"a", "b"}, set(), 2, 2, 0
    )

    updated, current = apply_planning_decision(
        graph,
        decision,
        None,
    )

    assert current == "b"
    assert updated.nodes[0] == original.nodes[0]
    assert updated.nodes[1].status == "active"
    assert updated.nodes[1].mastery_estimate == 0.4
    assert updated.nodes[0].evidence_ids == ["evidence-001"]
    assert updated.goal_version == 3
    assert updated.graph_version == 6
    assert graph == original

    assert updated is not graph
    assert updated.nodes[0] is not graph.nodes[0]

    updated.nodes[0].evidence_ids.append("new-evidence")

    assert graph.nodes[0].evidence_ids == ["evidence-001"]


def test_apply_normalizes_multiple_active_nodes():
    graph = make_graph([
        make_node("a", status="active"),
        make_node("b", status="active"),
    ])

    decision = PlanningDecision(
        True, {"a", "b"}, set(), 0, 4, 0
    )

    updated, current = apply_planning_decision(
        graph,
        decision,
        "b",
    )

    assert current == "b"
    assert [node.status for node in updated.nodes] == [
        "pending", "active"
    ]
    assert updated.graph_version == graph.graph_version + 1


def test_apply_replaces_excluded_active_node():
    graph = make_graph([
        make_node("a", status="active"),
        make_node("b"),
    ])

    decision = PlanningDecision(
        True, {"b"}, {"a"}, 0, 2, 0
    )

    updated, current = apply_planning_decision(
        graph,
        decision,
        "a",
    )

    assert current == "b"
    assert updated.nodes[0].status == "skipped"
    assert updated.nodes[1].status == "active"


def test_apply_returns_none_when_all_nodes_completed():
    graph = make_graph([
        make_node("a", status="completed"),
    ])

    decision = PlanningDecision(
        True, {"a"}, set(), 0, 0, 0
    )

    updated, current = apply_planning_decision(
        graph,
        decision,
        None,
    )

    assert current is None
    assert updated == graph
    assert updated.graph_version == graph.graph_version


def test_apply_repeated_decision_is_idempotent():
    graph = make_graph([
        make_node("a", status="active"),
        make_node("b"),
    ])

    decision = PlanningDecision(
        True, {"a"}, {"b"}, 0, 2, 0
    )

    first, first_current = apply_planning_decision(
        graph,
        decision,
        "a",
    )

    second, second_current = apply_planning_decision(
        first,
        decision,
        first_current,
    )

    assert first.graph_version == graph.graph_version + 1
    assert second.graph_version == first.graph_version
    assert second_current == first_current == "a"
    assert second == first