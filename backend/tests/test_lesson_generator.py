import asyncio
import json
from pathlib import Path

import pytest

from app.learning import lesson as lesson_module
from app.learning.lesson import LessonGenerator
from app.learning.service import SessionService
from app.llm.client import LLMError
from app.schemas.discovery import ContractResponse
from app.schemas.learning import (
    CreateSessionRequest,
    LessonContent,
)
from app.store import InMemoryStore


FIXTURE_PATH = (
    Path(__file__).resolve().parents[2]
    / "fixtures"
    / "git_session.json"
)


@pytest.fixture
def session():
    store = InMemoryStore()

    data = ContractResponse.model_validate(
        json.loads(
            FIXTURE_PATH.read_text(encoding="utf-8")
        )
    )

    store.save_contract(data)

    service = SessionService(store)

    return service.create_session(
        CreateSessionRequest(
            contract_id=data.contract.contract_id,
            goal_version=data.contract.goal_version,
        )
    )


@pytest.fixture
def generator():
    return LessonGenerator()


@pytest.fixture
def node(session):
    return session.graph.nodes[0]


@pytest.fixture
def content(node):
    return LessonContent(
        node_id=node.node_id,
        title="Test lesson",
        explanation="Test explanation",
        examples=["Test example"],
        key_takeaways=["Test takeaway"],
    )


def test_generate_lesson(
    monkeypatch, generator, session, node, content
):
    async def fake_generate(**kwargs):
        assert kwargs["response_model"] is LessonContent
        return content

    monkeypatch.setattr(
        lesson_module,
        "generate_structured",
        fake_generate,
    )

    result = asyncio.run(
        generator.generate_lesson(session, node)
    )

    assert result == content


def test_generation_does_not_mutate_session_or_cache(
    monkeypatch, generator, session, node, content
):
    before = session.model_copy(deep=True)

    async def fake_generate(**kwargs):
        return content

    monkeypatch.setattr(
        lesson_module,
        "generate_structured",
        fake_generate,
    )

    asyncio.run(
        generator.generate_lesson(session, node)
    )

    assert session == before

    assert generator.get_cached_lesson(
        session.session_id,
        session.contract.goal_version,
        node.node_id,
    ) is None


def test_prompt_contains_learning_context(
    monkeypatch, generator, session, node, content
):
    captured = {}

    async def fake_generate(**kwargs):
        captured.update(kwargs)
        return content

    monkeypatch.setattr(
        lesson_module,
        "generate_structured",
        fake_generate,
    )

    asyncio.run(
        generator.generate_lesson(session, node)
    )

    context = json.loads(
        captured["user_prompt"].split("\n", 1)[1]
    )

    assert context["node_id"] == node.node_id
    assert context["node_title"] == node.title
    assert context["contract_topic"] == session.contract.topic
    assert context["agreed_learning_goal"] == (
        session.contract.agreed_goal
    )
    assert context["estimated_learning_minutes"] == (
        node.estimated_minutes
    )
    assert context["mastery_estimate"] == (
        node.mastery_estimate
    )


def test_prompt_excludes_private_assessment_fields(
    monkeypatch, generator, session, node, content
):
    async def fake_generate(**kwargs):
        context = json.loads(
            kwargs["user_prompt"].split("\n", 1)[1]
        )

        assert set(context) == {
            "contract_topic",
            "agreed_learning_goal",
            "node_id",
            "node_title",
            "node_description",
            "estimated_learning_minutes",
            "mastery_estimate",
            "prerequisites",
        }

        for prerequisite in context["prerequisites"]:
            assert set(prerequisite) == {
                "title",
                "description",
            }

        return content

    monkeypatch.setattr(
        lesson_module,
        "generate_structured",
        fake_generate,
    )

    asyncio.run(
        generator.generate_lesson(session, node)
    )


def test_prompt_redacts_credentials(
    monkeypatch, generator, session, node, content
):
    session.contract.topic = "api_key=secret-test-value"
    node.description = "password=my-private-password"

    async def fake_generate(**kwargs):
        prompt = kwargs["user_prompt"]

        assert "secret-test-value" not in prompt
        assert "my-private-password" not in prompt
        assert "[redacted sensitive context]" in prompt

        return content

    monkeypatch.setattr(
        lesson_module,
        "generate_structured",
        fake_generate,
    )

    asyncio.run(
        generator.generate_lesson(session, node)
    )


def test_rejects_wrong_generated_node_id(
    monkeypatch, generator, session, node, content
):
    async def fake_generate(**kwargs):
        return content.model_copy(
            update={"node_id": "wrong-node"}
        )

    monkeypatch.setattr(
        lesson_module,
        "generate_structured",
        fake_generate,
    )

    with pytest.raises(LLMError) as error:
        asyncio.run(
            generator.generate_lesson(session, node)
        )

    assert error.value.code == "invalid_output"


def test_propagates_llm_failure(
    monkeypatch, generator, session, node
):
    async def fake_generate(**kwargs):
        raise LLMError(
            "provider_unavailable",
            "Provider unavailable.",
        )

    monkeypatch.setattr(
        lesson_module,
        "generate_structured",
        fake_generate,
    )

    with pytest.raises(LLMError) as error:
        asyncio.run(
            generator.generate_lesson(session, node)
        )

    assert error.value.code == "provider_unavailable"


def test_cache_miss(generator, session, node):
    assert generator.get_cached_lesson(
        session.session_id,
        session.contract.goal_version,
        node.node_id,
    ) is None


def test_cache_hit(generator, session, node, content):
    generator.cache_lesson(
        session,
        node,
        content,
    )

    cached = generator.get_cached_lesson(
        session.session_id,
        session.contract.goal_version,
        node.node_id,
    )

    assert cached == content


@pytest.mark.parametrize(
    "changed_key",
    ["session_id", "goal_version", "node_id"],
)
def test_cache_key_isolation(
    generator, session, node, content, changed_key
):
    generator.cache_lesson(
        session,
        node,
        content,
    )

    key = {
        "session_id": session.session_id,
        "goal_version": session.contract.goal_version,
        "node_id": node.node_id,
    }

    if changed_key == "goal_version":
        key[changed_key] += 1
    else:
        key[changed_key] = "different-id"

    assert generator.get_cached_lesson(**key) is None


def test_cache_defensive_write(
    generator, session, node, content
):
    generator.cache_lesson(
        session,
        node,
        content,
    )

    content.examples.append("External mutation")

    cached = generator.get_cached_lesson(
        session.session_id,
        session.contract.goal_version,
        node.node_id,
    )

    assert cached.examples == ["Test example"]


def test_cache_defensive_read(
    generator, session, node, content
):
    generator.cache_lesson(
        session,
        node,
        content,
    )

    first = generator.get_cached_lesson(
        session.session_id,
        session.contract.goal_version,
        node.node_id,
    )

    first.key_takeaways.append("External mutation")

    second = generator.get_cached_lesson(
        session.session_id,
        session.contract.goal_version,
        node.node_id,
    )

    assert second.key_takeaways == ["Test takeaway"]


def test_cache_survives_graph_version_change(
    generator, session, node, content
):
    generator.cache_lesson(
        session,
        node,
        content,
    )

    session.graph.graph_version += 1

    cached = generator.get_cached_lesson(
        session.session_id,
        session.contract.goal_version,
        node.node_id,
    )

    assert cached == content


def test_cache_rejects_wrong_node_id(
    generator, session, node, content
):
    wrong_content = content.model_copy(
        update={"node_id": "wrong-node"}
    )

    with pytest.raises(LLMError) as error:
        generator.cache_lesson(
            session,
            node,
            wrong_content,
        )

    assert error.value.code == "invalid_output"

    assert generator.get_cached_lesson(
        session.session_id,
        session.contract.goal_version,
        node.node_id,
    ) is None


def test_generator_instances_have_separate_caches(
    generator, session, node, content
):
    generator.cache_lesson(
        session,
        node,
        content,
    )

    another_generator = LessonGenerator()

    assert another_generator.get_cached_lesson(
        session.session_id,
        session.contract.goal_version,
        node.node_id,
    ) is None