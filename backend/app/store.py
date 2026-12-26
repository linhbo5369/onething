
from copy import deepcopy
from typing import Any

from app.schemas.discovery import ContractResponse
from app.schemas.learning import LearningSession
from app.schemas.evidence import ProofOfLearning


class InMemoryStore:
    def __init__(self) -> None:
        self.contracts: dict[str, ContractResponse] = {}

        self.sessions: dict[str, LearningSession] = {}

        self.practice_states: dict[str, dict[str, Any]] = {}
        self.practice_state_versions: dict[str, tuple[str, int]] = {}

        self.records: dict[str, ProofOfLearning] = {}

        self.hint_history: dict[
            str, list[dict[str, Any]]
        ] = {}

    # =========================
    # Contracts
    # =========================

    def save_contract(
        self, data: ContractResponse
    ) -> None:
        contract_id = data.contract.contract_id

        self.contracts[contract_id] = data.model_copy(
            deep=True
        )

    def get_contract(
        self, contract_id: str
    ) -> ContractResponse | None:
        data = self.contracts.get(contract_id)

        if data is None:
            return None

        return data.model_copy(deep=True)

    # =========================
    # Learning sessions
    # =========================

    def save_session(
        self, session: LearningSession
    ) -> None:
        self.sessions[session.session_id] = (
            session.model_copy(deep=True)
        )

    def get_session(
        self, session_id: str
    ) -> LearningSession | None:
        session = self.sessions.get(session_id)

        if session is None:
            return None

        return session.model_copy(deep=True)

    # =========================
    # Practice state
    # =========================

    def initialize_practice(
        self,
        session_id: str,
        initial_state: dict[str, Any],
        challenge_id: str | None = None,
        goal_version: int | None = None,
    ) -> None:
        if session_id not in self.sessions:
            raise KeyError("Session not found")

        version = (challenge_id, goal_version)
        if (
            session_id not in self.practice_states
            or (
                challenge_id is not None
                and goal_version is not None
                and self.practice_state_versions.get(session_id) != version
            )
        ):
            self.practice_states[session_id] = deepcopy(initial_state)
            if challenge_id is not None and goal_version is not None:
                self.practice_state_versions[session_id] = version

    def get_practice_state(
        self, session_id: str
    ) -> dict[str, Any] | None:
        state = self.practice_states.get(session_id)

        if state is None:
            return None

        return deepcopy(state)

    def get_practice_state_for_version(
        self,
        session_id: str,
        initial_state: dict[str, Any],
        challenge_id: str,
        goal_version: int,
    ) -> dict[str, Any]:
        version = (challenge_id, goal_version)
        if self.practice_state_versions.get(session_id) != version:
            return deepcopy(initial_state)
        return deepcopy(self.practice_states[session_id])

    def save_practice_state(
        self,
        session_id: str,
        state: dict[str, Any],
        challenge_id: str | None = None,
        goal_version: int | None = None,
    ) -> None:
        if session_id not in self.sessions:
            raise KeyError("Session not found")

        self.practice_states[session_id] = deepcopy(state)
        if challenge_id is not None and goal_version is not None:
            self.practice_state_versions[session_id] = (challenge_id, goal_version)

    # =========================
    # Proof of Learning
    # =========================

    def save_record(
        self, record: ProofOfLearning
    ) -> None:
        if record.session_id not in self.sessions:
            raise KeyError("Session not found")

        self.records[record.record_id] = (
            record.model_copy(deep=True)
        )

    def get_record(
        self, record_id: str
    ) -> ProofOfLearning | None:
        record = self.records.get(record_id)

        if record is None:
            return None

        return record.model_copy(deep=True)

    # =========================
    # Hint history
    # =========================

    def add_hint(
        self,
        session_id: str,
        hint: dict[str, Any],
    ) -> None:
        if session_id not in self.sessions:
            raise KeyError("Session not found")

        self.hint_history.setdefault(
            session_id, []
        ).append(deepcopy(hint))

    def get_hints(
        self, session_id: str
    ) -> list[dict[str, Any]]:
        return deepcopy(
            self.hint_history.get(session_id, [])
        )

    # =========================
    # Testing utilities
    # =========================

    def clear(self) -> None:
        self.contracts.clear()
        self.sessions.clear()
        self.practice_states.clear()
        self.practice_state_versions.clear()
        self.records.clear()
        self.hint_history.clear()


store = InMemoryStore()
