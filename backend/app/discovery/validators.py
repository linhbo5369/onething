from app.schemas.discovery import KnowledgeGraph, LearningContract


def validate_initial_graph(
    contract: LearningContract, graph: KnowledgeGraph
) -> None:
    """Validate an initial knowledge graph against its learning contract."""
    if not 4 <= len(graph.nodes) <= 8:
        raise ValueError("Initial graph must contain between 4 and 8 nodes")

    node_ids = [node.node_id for node in graph.nodes]
    node_ids_set = set(node_ids)
    if len(node_ids_set) != len(node_ids):
        raise ValueError("Graph node IDs must be unique")

    nodes_by_id = {node.node_id: node for node in graph.nodes}
    for node in graph.nodes:
        for prerequisite_id in node.prerequisite_ids:
            if prerequisite_id == node.node_id:
                raise ValueError(
                    f"Node '{node.node_id}' cannot depend on itself"
                )
            if prerequisite_id not in node_ids_set:
                raise ValueError(
                    f"Node '{node.node_id}' has unknown prerequisite "
                    f"'{prerequisite_id}'"
                )

    states: dict[str, int] = {}

    def visit(node_id: str) -> None:
        state = states.get(node_id, 0)
        if state == 1:
            raise ValueError("Knowledge graph contains a cycle")
        if state == 2:
            return

        states[node_id] = 1
        for prerequisite_id in nodes_by_id[node_id].prerequisite_ids:
            visit(prerequisite_id)
        states[node_id] = 2

    for node_id in node_ids:
        visit(node_id)

    if graph.contract_id != contract.contract_id:
        raise ValueError("Graph contract_id does not match the contract")
    if graph.goal_version != contract.goal_version:
        raise ValueError("Graph goal_version does not match the contract")

    required_ids = contract.required_node_ids
    if not required_ids:
        raise ValueError("Contract required_node_ids must not be empty")

    if contract.assessment_reserve_minutes >= contract.time_budget_minutes:
        raise ValueError(
            "Assessment reserve must be less than the time budget"
        )

    required_ids_set = set(required_ids)
    if len(required_ids_set) != len(required_ids):
        raise ValueError("Contract required_node_ids must be unique")
    missing_required_ids = required_ids_set - node_ids_set
    if missing_required_ids:
        raise ValueError(
            "Contract required_node_ids are missing from the graph: "
            + ", ".join(sorted(missing_required_ids))
        )

    flagged_required_ids = {
        node.node_id for node in graph.nodes if node.required
    }
    if required_ids_set != flagged_required_ids:
        raise ValueError(
            "Contract required_node_ids must agree with node.required flags"
        )

    required_closure = set(required_ids_set)
    pending = list(required_ids_set)
    while pending:
        node_id = pending.pop()
        for prerequisite_id in nodes_by_id[node_id].prerequisite_ids:
            if prerequisite_id not in required_closure:
                required_closure.add(prerequisite_id)
                pending.append(prerequisite_id)

    required_minutes = sum(
        nodes_by_id[node_id].estimated_minutes
        for node_id in required_closure
    )
    available_minutes = (
        contract.time_budget_minutes - contract.assessment_reserve_minutes
    )
    if required_minutes > available_minutes:
        raise ValueError(
            "Required nodes and their prerequisites exceed the learning "
            "time budget"
        )
