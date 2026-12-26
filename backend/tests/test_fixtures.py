import json
from pathlib import Path

import pytest

from app.schemas import (
    Challenge,
    KnowledgeGraph,
    LearningContract,
)

from app.schemas.discovery import (
    DiscoverRequest,
    DiscoverResponse,
    ContractResponse,
)

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"


@pytest.mark.parametrize(
    "filename",
    ["git_session.json", "llm_session.json"],
)
def test_learning_fixture(filename):
    data = json.loads(
        (FIXTURES / filename).read_text(encoding="utf-8")
    )

    ContractResponse.model_validate(data)

    contract = LearningContract.model_validate(data["contract"])
    graph = KnowledgeGraph.model_validate(data["graph"])
    challenge = Challenge.model_validate(data["challenge"])

    assert contract.contract_id == graph.contract_id
    assert contract.goal_version == graph.goal_version
    assert contract.challenge_id == challenge.challenge_id
    assert contract.success_criteria == challenge.success_criteria

    node_ids = {node.node_id for node in graph.nodes}

    assert len(node_ids) == len(graph.nodes)

    assert set(contract.required_node_ids) == {
        node.node_id
        for node in graph.nodes
        if node.required
    }

    for node in graph.nodes:
        assert set(node.prerequisite_ids) <= node_ids

    remaining = {
        node.node_id: set(node.prerequisite_ids)
        for node in graph.nodes
    }

    while remaining:
        ready = {
            node_id
            for node_id, prerequisites in remaining.items()
            if not prerequisites
        }

        assert ready, "Knowledge graph contains a cycle"

        for node_id in ready:
            del remaining[node_id]

        for prerequisites in remaining.values():
            prerequisites.difference_update(ready)

    total_minutes = sum(
        node.estimated_minutes for node in graph.nodes
    )

    assert (
        total_minutes + contract.assessment_reserve_minutes
        <= contract.time_budget_minutes
    )


def test_ocean_discovery_fixture():
    data = json.loads(
        (FIXTURES / "ocean_discovery.json").read_text(
            encoding="utf-8"
        )
    )

    DiscoverRequest.model_validate(data["request"])
    DiscoverResponse.model_validate(data["response"])

    assert data["source"] == "fixture"
    assert data["response"]["needs_clarification"] is True
    assert len(data["response"]["options"]) >= 3
    assert len(data["response"]["blind_spots"]) >= 1