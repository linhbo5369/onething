from datetime import datetime, timedelta, timezone
from math import ceil
from uuid import uuid4

from app.learning.gps import (
    apply_planning_decision,
    plan_learning_nodes,
)
from app.schemas.discovery import KnowledgeGraph, KnowledgeNode
from app.schemas.learning import (
    CompleteNodeRequest,
    CreateSessionRequest,
    ExtendRequest,
    LearningSession,
    LessonContent,
    ReplanRequest,
    ReplanResponse,
)
from app.store import InMemoryStore, store

from app.learning.lesson import LessonGenerator
from app.llm.client import LLMError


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
        self.lesson_generator = LessonGenerator()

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

    @staticmethod
    def _validate_lesson_node(
        session: LearningSession,
        node_id: str,
    ) -> KnowledgeNode:
        if session.status != "active":
            raise SessionError(
                code="SESSION_NOT_ACTIVE",
                message="The learning session is not active.",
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

        if node.status != "completed" and not all(
            prerequisite_id in completed_ids
            for prerequisite_id in node.prerequisite_ids
        ):
            raise SessionError(
                code="PREREQUISITES_NOT_MET",
                message="Complete the prerequisite nodes first.",
                status_code=409,
            )

        return node

    async def get_lesson(
        self,
        session_id: str,
        node_id: str,
    ) -> LessonContent:
        session = self.get_session(session_id)

        node = self._validate_lesson_node(
            session,
            node_id,
        )

        goal_version = session.contract.goal_version
        graph_version = session.graph.graph_version

        cached = self.lesson_generator.get_cached_lesson(
            session_id,
            goal_version,
            node_id,
        )

        if cached is not None:
            return cached

        try:
            lesson = await self.lesson_generator.generate_lesson(
                session,
                node,
            )

        except LLMError as error:
            raise SessionError(
                code="LESSON_GENERATION_FAILED",
                message="Unable to generate the lesson. Please try again.",
                status_code=503,
            ) from error

        latest_session = self.get_session(session_id)

        if latest_session.contract.goal_version != goal_version:
            raise SessionError(
                code="STALE_GOAL_VERSION",
                message="The learning goal has changed.",
                status_code=409,
            )

        latest_node = self._validate_lesson_node(
            latest_session,
            node_id,
        )

        if latest_session.graph.graph_version != graph_version:
            raise SessionError(
                code="STALE_GRAPH_VERSION",
                message="The learning graph has changed.",
                status_code=409,
            )

        cached = self.lesson_generator.get_cached_lesson(
            session_id,
            goal_version,
            node_id,
        )

        if cached is not None:
            return cached

        self.lesson_generator.cache_lesson(
            latest_session,
            latest_node,
            lesson,
        )

        return lesson

    def replan_session(
        self,
        session_id: str,
        request: ReplanRequest,
    ) -> ReplanResponse:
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
        if request.node_id is not None and request.node_id not in nodes_by_id:
            raise SessionError(
                code="NODE_NOT_FOUND",
                message="Learning node not found.",
                status_code=404,
            )

        if (
            request.mastery_estimate is not None
            and request.node_id is None
        ):
            raise SessionError(
                code="NODE_ID_REQUIRED",
                message="A learning node is required for a mastery update.",
                status_code=422,
            )

        working_graph = session.graph.model_copy(deep=True)
        mastery_changed = False
        if request.mastery_estimate is not None:
            working_node = next(
                node
                for node in working_graph.nodes
                if node.node_id == request.node_id
            )
            mastery_changed = (
                working_node.mastery_estimate
                != request.mastery_estimate
            )
            working_node.mastery_estimate = request.mastery_estimate

        remaining_minutes = session.remaining_seconds / 60
        if request.remaining_minutes is not None:
            remaining_minutes = min(
                remaining_minutes,
                request.remaining_minutes,
            )

        decision = plan_learning_nodes(
            graph=working_graph,
            required_node_ids=set(
                session.contract.required_node_ids
            ),
            remaining_minutes=remaining_minutes,
            assessment_reserve_minutes=(
                session.contract.assessment_reserve_minutes
            ),
        )

        if not decision.feasible:
            extension_unit = (
                "minute" if decision.suggested_extra_minutes == 1 else "minutes"
            )
            reason = (
                "The required learning and assessment cannot fit in the "
                f"remaining time. Add {decision.suggested_extra_minutes} "
                f"{extension_unit} to continue."
                if request.trigger == "difficulty"
                else (
                    "The remaining time is insufficient for the required "
                    "learning and assessment."
                )
            )
            return ReplanResponse(
                session=session,
                outcome="needs_negotiation",
                reason=reason,
                skipped_node_ids=[
                    node.node_id
                    for node in session.graph.nodes
                    if node.node_id in decision.skipped_node_ids
                ],
                suggested_extra_minutes=(
                    decision.suggested_extra_minutes
                ),
            )

        original_statuses = [
            node.status for node in working_graph.nodes
        ]
        original_current_node_id = session.current_node_id
        updated_graph, updated_current_node_id = apply_planning_decision(
            working_graph,
            decision,
            session.current_node_id,
        )
        statuses_changed = [
            node.status for node in updated_graph.nodes
        ] != original_statuses
        current_node_changed = (
            updated_current_node_id != original_current_node_id
        )
        changed = (
            mastery_changed or statuses_changed or current_node_changed
        )

        updated_graph.graph_version = session.graph.graph_version + int(changed)
        session.graph = updated_graph
        session.current_node_id = updated_current_node_id

        self.store.save_session(session)

        if request.trigger == "difficulty":
            path_changed = statuses_changed or current_node_changed
            if mastery_changed and path_changed:
                reason = (
                    "Your difficulty feedback updated the mastery estimate "
                    "and adjusted the learning path."
                )
            elif mastery_changed:
                reason = (
                    "Your difficulty feedback updated the mastery estimate; "
                    "the existing learning path remains suitable."
                )
            elif path_changed:
                reason = (
                    "The learning path was adjusted under the current "
                    "priorities and time budget."
                )
            else:
                reason = (
                    "The existing learning path remains suitable under the "
                    "current priorities and time budget."
                )
        else:
            reason = (
                "The learning plan was updated."
                if changed
                else "The learning plan is unchanged."
            )

        return ReplanResponse(
            session=session,
            outcome="replanned" if changed else "unchanged",
            reason=reason,
            skipped_node_ids=[
                node.node_id
                for node in session.graph.nodes
                if node.status == "skipped"
            ],
        )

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
