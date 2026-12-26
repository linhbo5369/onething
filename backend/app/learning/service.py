from datetime import datetime, timedelta, timezone
from math import ceil
from uuid import uuid4

from app.schemas.discovery import KnowledgeGraph
from app.schemas.learning import (
    CompleteNodeRequest,
    CreateSessionRequest,
    ExtendRequest,
    LearningSession,
)
from app.store import InMemoryStore, store


class SessionError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int,
    ) -> None:
        super().__init__(message)

        self.code = code
        self.message = message
        self.status_code = status_code


class SessionService:
    def __init__(
        self,
        data_store: InMemoryStore,
    ) -> None:
        self.store = data_store

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def _find_next_node(
        graph: KnowledgeGraph,
    ) -> str | None:
        completed_ids = {
            node.node_id
            for node in graph.nodes
            if node.status == "completed"
        }

        for node in graph.nodes:
            if node.status not in ("pending", "active"):
                continue

            if all(
                prerequisite_id in completed_ids
                for prerequisite_id in node.prerequisite_ids
            ):
                return node.node_id

        return None

    def _refresh_session(
        self,
        session: LearningSession,
    ) -> LearningSession:
        remaining = (
            session.deadline_at - self._now()
        ).total_seconds()

        session.remaining_seconds = max(
            0, ceil(remaining)
        )

        if (
            session.status == "active"
            and session.remaining_seconds == 0
        ):
            session.status = "expired"

        return session

    def create_session(
        self,
        request: CreateSessionRequest,
    ) -> LearningSession:
        data = self.store.get_contract(
            request.contract_id
        )

        if data is None:
            raise SessionError(
                code="CONTRACT_NOT_FOUND",
                message="Learning contract not found.",
                status_code=404,
            )

        if (
            data.contract.goal_version
            != request.goal_version
        ):
            raise SessionError(
                code="STALE_GOAL_VERSION",
                message="The learning goal has changed.",
                status_code=409,
            )

        now = self._now()

        deadline = now + timedelta(
            minutes=data.contract.time_budget_minutes
        )

        graph = data.graph.model_copy(deep=True)

        for node in graph.nodes:
            node.status = "pending"
            node.evidence_ids = []

        current_node_id = self._find_next_node(graph)

        for node in graph.nodes:
            if node.node_id == current_node_id:
                node.status = "active"

        session = LearningSession(
            session_id=str(uuid4()),
            contract=data.contract.model_copy(deep=True),
            graph=graph,
            challenge=data.challenge.model_copy(deep=True),
            source=data.source,
            status="active",
            started_at=now,
            deadline_at=deadline,
            remaining_seconds=(
                data.contract.time_budget_minutes * 60
            ),
            current_node_id=current_node_id,
            evidence_ids=[],
        )

        self.store.save_session(session)

        self.store.initialize_practice(
            session.session_id,
            session.challenge.initial_state,
            session.challenge.challenge_id,
            session.contract.goal_version,
        )

        return session

    def get_session(
        self,
        session_id: str,
    ) -> LearningSession:
        session = self.store.get_session(session_id)

        if session is None:
            raise SessionError(
                code="SESSION_NOT_FOUND",
                message="Learning session not found.",
                status_code=404,
            )

        session = self._refresh_session(session)

        self.store.save_session(session)

        return session

    def complete_node(
        self,
        session_id: str,
        node_id: str,
        request: CompleteNodeRequest,
    ) -> LearningSession:
        session = self.get_session(session_id)

        if session.status != "active":
            raise SessionError(
                code="SESSION_NOT_ACTIVE",
                message="The learning session is not active.",
                status_code=409,
            )

        if session.contract.goal_version != request.goal_version:
            raise SessionError(
                code="STALE_GOAL_VERSION",
                message="The learning goal has changed.",
                status_code=409,
            )

        if session.graph.graph_version != request.graph_version:
            raise SessionError(
                code="STALE_GRAPH_VERSION",
                message="The learning graph has changed.",
                status_code=409,
            )

        nodes_by_id = {
            node.node_id: node
            for node in session.graph.nodes
        }

        node = nodes_by_id.get(node_id)

        if node is None:
            raise SessionError(
                code="NODE_NOT_FOUND",
                message="Learning node not found.",
                status_code=404,
            )

        if node.status == "completed":
            return session

        if node.status == "skipped":
            raise SessionError(
                code="NODE_SKIPPED",
                message="This learning node has been skipped.",
                status_code=409,
            )

        completed_ids = {
            item.node_id
            for item in session.graph.nodes
            if item.status == "completed"
        }

        if not all(
            prerequisite_id in completed_ids
            for prerequisite_id in node.prerequisite_ids
        ):
            raise SessionError(
                code="PREREQUISITES_NOT_MET",
                message="Complete the prerequisite nodes first.",
                status_code=409,
            )

        node.status = "completed"

        if request.mastery_estimate is not None:
            node.mastery_estimate = request.mastery_estimate

        for item in session.graph.nodes:
            if item.status == "active":
                item.status = "pending"

        session.current_node_id = self._find_next_node(
            session.graph
        )

        if session.current_node_id is not None:
            nodes_by_id[
                session.current_node_id
            ].status = "active"

        session.graph.graph_version += 1

        self.store.save_session(session)

        return session

    def extend_session(
        self,
        session_id: str,
        request: ExtendRequest,
    ) -> LearningSession:
        session = self.get_session(session_id)

        if session.contract.goal_version != request.goal_version:
            raise SessionError(
                code="STALE_GOAL_VERSION",
                message="The learning goal has changed.",
                status_code=409,
            )

        if session.status == "completed":
            raise SessionError(
                code="SESSION_ALREADY_COMPLETED",
                message="A completed session cannot be extended.",
                status_code=409,
            )

        now = self._now()

        base_deadline = max(
            session.deadline_at,
            now,
        )

        session.deadline_at = (
            base_deadline
            + timedelta(minutes=request.extra_minutes)
        )

        session.status = "active"

        session = self._refresh_session(session)

        self.store.save_session(session)

        return session

session_service = SessionService(store)
