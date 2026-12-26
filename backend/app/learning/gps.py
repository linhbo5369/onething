from copy import deepcopy
from dataclasses import dataclass
from math import ceil, isfinite

from app.schemas.discovery import KnowledgeGraph

def prerequisite_closure(graph: KnowledgeGraph, node_ids: set[str]) -> set[str]:
    """Return the requested nodes and all transitive prerequisites."""
    nodes = {node.node_id: node for node in graph.nodes}
    closure: set[str] = set()
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node_id: str) -> None:
        if node_id not in nodes:
            raise ValueError(f"Unknown node ID: {node_id}")
        if node_id in visiting:
            raise ValueError(f"Cycle detected at node ID: {node_id}")
        if node_id in visited:
            return

        visiting.add(node_id)
        closure.add(node_id)
        for prerequisite_id in nodes[node_id].prerequisite_ids:
            if prerequisite_id not in nodes:
                raise ValueError(
                    f"Unknown prerequisite ID: {prerequisite_id} referenced by {node_id}"
                )
            visit(prerequisite_id)
        visiting.remove(node_id)
        visited.add(node_id)

    for node_id in sorted(node_ids):
        visit(node_id)

    return closure


def remaining_learning_cost(graph: KnowledgeGraph, node_ids: set[str]) -> int:
    """Sum estimated minutes for requested nodes not marked completed."""
    nodes = {node.node_id: node for node in graph.nodes}
    unknown_ids = node_ids - nodes.keys()
    if unknown_ids:
        raise ValueError(f"Unknown node ID: {min(unknown_ids)}")

    return sum(
        nodes[node_id].estimated_minutes
        for node_id in sorted(node_ids)
        if nodes[node_id].status != "completed"
    )

@dataclass
class PlanningDecision:
    feasible: bool
    retained_node_ids: set[str]
    skipped_node_ids: set[str]
    required_minutes: int
    learning_budget_minutes: float
    suggested_extra_minutes: int


def plan_learning_nodes(
    graph: KnowledgeGraph,
    required_node_ids: set[str],
    remaining_minutes: float,
    assessment_reserve_minutes: int,
) -> PlanningDecision:
    """Select learning nodes within the remaining time budget."""

    if not isfinite(remaining_minutes) or remaining_minutes < 0:
        raise ValueError("Remaining minutes must be finite and nonnegative.")

    if (
        not isfinite(assessment_reserve_minutes)
        or assessment_reserve_minutes < 0
    ):
        raise ValueError("Assessment reserve must be finite and nonnegative.")

    all_node_ids = {node.node_id for node in graph.nodes}

    if len(all_node_ids) != len(graph.nodes):
        raise ValueError("Duplicate node IDs are not allowed.")

    completed_ids = {
        node.node_id
        for node in graph.nodes
        if node.status == "completed"
    }

    protected_ids = prerequisite_closure(
        graph,
        required_node_ids,
    )

    required_minutes = remaining_learning_cost(
        graph,
        protected_ids,
    )

    learning_budget = max(
        0.0,
        remaining_minutes - assessment_reserve_minutes,
    )

    minimum_minutes = (
        required_minutes + assessment_reserve_minutes
    )

    if minimum_minutes > remaining_minutes:
        current_skipped_ids = {
            node.node_id
            for node in graph.nodes
            if node.status == "skipped"
        }

        return PlanningDecision(
            feasible=False,
            retained_node_ids=all_node_ids - current_skipped_ids,
            skipped_node_ids=current_skipped_ids,
            required_minutes=required_minutes,
            learning_budget_minutes=learning_budget,
            suggested_extra_minutes=ceil(
                minimum_minutes - remaining_minutes
            ),
        )

    selected_ids = protected_ids | completed_ids
    available_minutes = learning_budget - required_minutes

    candidates = sorted(
        (
            node
            for node in graph.nodes
            if node.node_id not in selected_ids
        ),
        key=lambda node: (
            -(
                node.importance
                * (1 - node.mastery_estimate)
                / node.estimated_minutes
            ),
            node.node_id,
        ),
    )

    for candidate in candidates:
        if candidate.node_id in selected_ids:
            continue

        bundle_ids = prerequisite_closure(
            graph,
            {candidate.node_id},
        )

        additional_ids = bundle_ids - selected_ids

        additional_cost = remaining_learning_cost(
            graph,
            additional_ids,
        )

        if additional_cost <= available_minutes:
            selected_ids.update(bundle_ids)
            available_minutes -= additional_cost

    return PlanningDecision(
        feasible=True,
        retained_node_ids=selected_ids,
        skipped_node_ids=all_node_ids - selected_ids,
        required_minutes=required_minutes,
        learning_budget_minutes=learning_budget,
        suggested_extra_minutes=0,
    )


def apply_planning_decision(
    graph: KnowledgeGraph,
    decision: PlanningDecision,
    current_node_id: str | None,
) -> tuple[KnowledgeGraph, str | None]:
    """Apply a feasible planning decision without mutating the input graph."""
    updated_graph = deepcopy(graph)
    if not decision.feasible:
        return updated_graph, current_node_id

    original_statuses = [node.status for node in updated_graph.nodes]
    original_current_node_id = current_node_id
    nodes_by_id = {node.node_id: node for node in updated_graph.nodes}

    for node in updated_graph.nodes:
        if node.status == "completed":
            continue
        if node.node_id in decision.retained_node_ids:
            if node.status == "skipped":
                node.status = "pending"
        else:
            node.status = "skipped"

    def is_eligible(node_id: str) -> bool:
        node = nodes_by_id[node_id]
        return all(
            prerequisite_id in nodes_by_id
            and nodes_by_id[prerequisite_id].status == "completed"
            for prerequisite_id in node.prerequisite_ids
        )

    active_node_id = None
    if (
        current_node_id in nodes_by_id
        and current_node_id in decision.retained_node_ids
        and nodes_by_id[current_node_id].status == "active"
        and is_eligible(current_node_id)
    ):
        active_node_id = current_node_id
    else:
        active_node_id = next(
            (
                node.node_id
                for node in updated_graph.nodes
                if node.node_id in decision.retained_node_ids
                and node.status not in {"completed", "skipped"}
                and is_eligible(node.node_id)
            ),
            None,
        )

    for node in updated_graph.nodes:
        if node.status == "active" and node.node_id != active_node_id:
            node.status = "pending"

    if active_node_id is not None:
        nodes_by_id[active_node_id].status = "active"

    updated_current_node_id = active_node_id
    final_statuses = [node.status for node in updated_graph.nodes]
    if (
        final_statuses != original_statuses
        or updated_current_node_id != original_current_node_id
    ):
        updated_graph.graph_version += 1

    return updated_graph, updated_current_node_id
