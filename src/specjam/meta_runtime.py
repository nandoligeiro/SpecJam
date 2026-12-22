"""Planning layer that turns graph increments into isolated harness sessions."""

from __future__ import annotations

from dataclasses import dataclass, replace
import json
from pathlib import Path

from .diagnosis import DiagnosisEngine, DiagnosisReport
from .execution import ExecutionOutcome, ExecutionStatus
from .evolution import (
    EvolutionDecision,
    EvolutionGate,
    HarnessCandidate,
    HarnessMetrics,
)
from .harness import HarnessConfig, HarnessPlanner, MemoryRouting
from .learning import (
    Evaluation,
    EvaluationVerdict,
    Experience,
    LearningLoop,
    LearningResult,
    ReflectionCandidate,
)
from .memory import EmbeddingProvider, MemoryMatch, MemoryPolicy, MemoryQuery, MemoryStore
from .model import FlowGraph
from .sessions import (
    SessionContextItem,
    SessionManager,
    SessionPolicy,
    SessionRecord,
    SessionRequest,
    SessionStatus,
    SessionStrategy,
)
from .semantic import SemanticRuntime
from .skills import ResolvedSkill, SkillReference, SkillResolver


@dataclass(frozen=True)
class IncrementPlan:
    graph_id: str
    stage: str
    increment_id: str
    implementation: SessionRecord
    reviewers: tuple[SessionRecord, ...]
    skills: tuple[ResolvedSkill, ...]
    memories: tuple[MemoryMatch, ...] = ()
    harness: HarnessConfig | None = None


@dataclass(frozen=True)
class IncrementCompletion:
    session: SessionRecord
    learning: LearningResult | None


@dataclass(frozen=True)
class IncrementExecution:
    session: SessionRecord
    outcome: ExecutionOutcome
    diagnosis: DiagnosisReport


class MetaHarnessRuntime:
    """Coordinates graph policy; concrete harness adapters remain outside the core."""

    def __init__(
        self,
        sessions: SessionManager,
        skills: SkillResolver,
        memory: MemoryStore | None = None,
        embedder: EmbeddingProvider | None = None,
        memory_policy: MemoryPolicy | None = None,
        learning: LearningLoop | None = None,
        planner: HarnessPlanner | None = None,
        evolution_gate: EvolutionGate | None = None,
        diagnosis: DiagnosisEngine | None = None,
    ):
        if (memory is None) != (embedder is None):
            raise ValueError("memory and embedder must be configured together")
        self.sessions = sessions
        self.skills = skills
        self.memory = memory
        self.embedder = embedder
        self.memory_policy = memory_policy or MemoryPolicy()
        self.learning = learning
        self.planner = planner or HarnessPlanner()
        self.evolution_gate = evolution_gate or EvolutionGate()
        self.diagnosis = diagnosis or DiagnosisEngine()
        self.workspace_repository: str | None = None

    @classmethod
    def from_workspace(
        cls,
        sessions: SessionManager,
        config_path: str | Path = ".specjam/config.json",
        *,
        skills: SkillResolver | None = None,
        semantic: SemanticRuntime | None = None,
    ) -> "MetaHarnessRuntime":
        """Build a local-first runtime from installed workspace configuration."""

        path = Path(config_path)
        config = json.loads(path.read_text(encoding="utf-8"))
        memory_config = config.get("memory", {})
        if not isinstance(memory_config, dict):
            raise ValueError("memory configuration must be an object")
        policy = MemoryPolicy(
            enabled=bool(memory_config.get("enabled", True)),
            top_k=int(memory_config.get("top_k", 3)),
            min_score=float(memory_config.get("min_score", 0.55)),
            max_context_characters=int(memory_config.get("max_context_characters", 12_000)),
        )
        semantic_runtime = semantic or SemanticRuntime(path)
        status = semantic_runtime.status()
        store = semantic_runtime.connect() if status.operational else None
        embedder = semantic_runtime.embedder() if status.operational else None
        resolver = skills or SkillResolver.from_config(path, offline=True)
        runtime = cls(
            sessions,
            resolver,
            memory=store,
            embedder=embedder,
            memory_policy=policy,
            learning=LearningLoop(store, embedder) if store is not None else None,
        )
        runtime.workspace_repository = semantic_runtime.workspace_scope
        return runtime

    def plan_increment(
        self,
        graph: FlowGraph,
        stage: str,
        run_id: str,
        increment_id: str,
        objective: str,
        *,
        project: str | None = None,
        repository: str | None = None,
        tools: tuple[str, ...] = (),
        parent_harness_version: str | None = None,
        feature_dir: str | None = None,
        design_required: bool | None = None,
    ) -> IncrementPlan:
        repository = repository or self.workspace_repository
        node = graph.nodes[stage]
        delivery_metadata = {"feature_dir": feature_dir} if feature_dir is not None else {}
        if graph.id == "delivery" and stage == "build" and feature_dir is not None:
            from .baseline import baseline
            root = self.sessions.repository_root
            delivery_metadata = {
                "feature_dir": feature_dir,
                "design_required": design_required,
                "specification_sha256": baseline(root, root / feature_dir),
            }
        policy = SessionPolicy.from_dict(node.session_policy)
        if (graph.id, stage) != ("delivery", "build"):
            policy = replace(policy, read_only=True)
        references = tuple(SkillReference.parse(value) for value in node.skills)
        skill_policy = node.metadata.get("skill_policy", {})
        if isinstance(skill_policy, dict) and skill_policy.get("mode") == "task-aware":
            candidates = tuple(
                SkillReference.parse(str(value))
                for value in skill_policy.get("candidates", ())
            )
            fallback = tuple(
                SkillReference.parse(str(value))
                for value in skill_policy.get("fallback", ())
            )
            selected = self.skills.select(
                objective,
                candidates,
                max_skills=int(skill_policy.get("max_skills", 3)),
                fallback=fallback,
            )
            references = tuple(dict.fromkeys((*references, *selected)))
        resolved = self.skills.resolve(references)
        effective_memory_policy = (
            self.memory_policy
            if self.memory is not None
            else replace(self.memory_policy, enabled=False)
        )
        classification = self.planner.classify(objective, graph)
        memory_routing = self.planner.route_memory(classification, effective_memory_policy)
        memories = self._recall(
            graph.id, run_id, objective, project, repository, memory_routing,
        )
        harness = self.planner.compose(
            graph=graph,
            node=node,
            objective=objective,
            skills=tuple(skill.reference.canonical for skill in resolved),
            memories=memories,
            tools=tools,
            base_memory_policy=effective_memory_policy,
            parent_version=parent_harness_version,
            metadata={
                **({"project": project} if project else {}),
                **({"repository": repository} if repository else {}),
            },
        )
        skill_context = tuple(SessionContextItem(
            kind="skill",
            content=skill.content,
            source_ref=skill.source,
            score=1.0,
            metadata={
                "reference": skill.reference.canonical,
                "resolved_version": skill.resolved_version,
                "revision": skill.revision or "",
                "content_hash": skill.content_hash,
            },
        ) for skill in resolved)
        memory_context = tuple(SessionContextItem(
            kind=match.record.kind.value,
            content=match.record.content,
            source_ref=match.record.source_ref,
            score=match.score,
            metadata={
                "memory_id": match.record.id,
                "memory_state": match.record.state.value,
                "retrieval_event_id": match.retrieval_event_id,
                "retrieval_signals": match.explanation(),
                **match.record.metadata,
            },
        ) for match in memories)
        # Preserve retrieval ordering for consumers that treat the first items as
        # the bounded memory pack; resolved skills follow as separately cited context.
        context = memory_context + skill_context
        skill_provenance = [skill.to_dict() for skill in resolved]
        implementation = self.sessions.plan(SessionRequest(
            run_id=run_id,
            increment_id=increment_id,
            role="implementation",
            objective=objective,
            agent=node.agent,
            policy=policy,
            skills=tuple(skill.reference.canonical for skill in resolved),
            input_artifacts=node.required_artifacts,
            context_items=context,
            metadata={
                "graph": graph.id, "stage": stage,
                **delivery_metadata,
                "harness_version": harness.version,
                "harness_config": harness.to_dict(),
                "resolved_skills": skill_provenance,
                **({"project": project} if project else {}),
                **({"repository": repository} if repository else {}),
            },
        ))
        reviewers = tuple(self.sessions.plan(SessionRequest(
            run_id=run_id,
            increment_id=increment_id,
            role=f"review:{subagent.role}",
            objective=f"Independently review increment {increment_id} as {subagent.role}.",
            agent=subagent.agent,
            policy=SessionPolicy(strategy=SessionStrategy.ISOLATED, harness=policy.harness, read_only=True),
            skills=tuple(skill.reference.canonical for skill in resolved),
            input_artifacts=node.required_artifacts,
            context_items=skill_context,
            metadata={
                "graph": graph.id,
                "stage": stage,
                "reviewer": subagent.role,
                "parent_harness_version": harness.version,
                "resolved_skills": skill_provenance,
            },
        )) for subagent in node.subagents)
        return IncrementPlan(
            graph.id, stage, increment_id, implementation, reviewers, resolved, memories, harness,
        )

    def complete_increment(
        self,
        session_id: str,
        evaluation: Evaluation,
        candidates: tuple[ReflectionCandidate, ...] = (),
        *,
        used_memory_ids: tuple[str, ...] = (),
    ) -> IncrementCompletion:
        """Close one execution through evaluation, reflection and governed learning."""

        session = self.sessions.get(session_id)
        if session.status not in {SessionStatus.RUNNING, SessionStatus.WAITING}:
            raise ValueError(f"session must be running or waiting, got {session.status.value}")
        if evaluation.verdict is EvaluationVerdict.ACCEPTED and self.learning is None:
            raise ValueError("accepted completion requires a configured learning loop")
        self._feedback_retrieval(session, evaluation.verdict, used_memory_ids)
        session = self.sessions.transition(
            session_id,
            SessionStatus.EVALUATING,
            {"verdict": evaluation.verdict.value, "evidence_refs": list(evaluation.evidence_refs)},
        )
        if evaluation.verdict is EvaluationVerdict.REJECTED:
            session = self.sessions.transition(session_id, SessionStatus.BLOCKED, {"reason": evaluation.summary})
            return IncrementCompletion(session, None)
        if evaluation.verdict is EvaluationVerdict.INCONCLUSIVE:
            session = self.sessions.transition(session_id, SessionStatus.WAITING, {"reason": evaluation.summary})
            return IncrementCompletion(session, None)
        session = self.sessions.transition(session_id, SessionStatus.REFLECTING, {"candidate_count": len(candidates)})
        request = session.request
        experience = Experience(
            run_id=request.run_id,
            increment_id=request.increment_id,
            graph_id=str(request.metadata.get("graph", "")),
            stage=str(request.metadata.get("stage", "")),
            objective=request.objective,
            outcome_ref=str(request.metadata.get(
                "outcome_ref",
                f"trail://{request.run_id}/{request.increment_id}/outcome",
            )),
            project=str(request.metadata["project"]) if request.metadata.get("project") else None,
            repository=str(request.metadata["repository"]) if request.metadata.get("repository") else None,
        )
        result = self.learning.learn(experience, evaluation, candidates)
        session = self.sessions.transition(session_id, SessionStatus.ACCEPTED)
        session = self.sessions.transition(
            session_id,
            SessionStatus.LEARNED,
            {"promoted": [record.id for record in result.promoted], "rejected_count": len(result.rejected)},
        )
        session = self.sessions.transition(session_id, SessionStatus.CLOSED)
        return IncrementCompletion(session, result)

    def execute_increment(
        self,
        session_id: str,
        *,
        timeout_seconds: float = 3600,
        poll_interval_seconds: float = 1.0,
    ) -> IncrementExecution:
        """Run one planned session and return normalized evidence plus diagnosis."""

        session = self.sessions.get(session_id)
        if session.status is SessionStatus.PLANNED:
            session = self.sessions.start(session_id)
        elif session.status is not SessionStatus.RUNNING:
            raise ValueError(f"session must be planned or running, got {session.status.value}")
        outcome = self.sessions.wait(
            session_id,
            timeout_seconds=timeout_seconds,
            poll_interval_seconds=poll_interval_seconds,
        )
        if not isinstance(outcome, ExecutionOutcome):
            raise TypeError("execution harness returned a non-normalized result")
        current = self.sessions.get(session_id)
        if current.status is SessionStatus.CANCELLED and outcome.status is ExecutionStatus.CANCELLED:
            outcome = ExecutionOutcome(
                outcome.execution_id,
                outcome.harness,
                ExecutionStatus.TIMED_OUT,
                outcome.started_at,
                outcome.completed_at,
                outcome.exit_code,
                outcome.summary,
                outcome.evidence,
                outcome.usage,
                outcome.duration_seconds,
                {**outcome.metadata, "timeout_seconds": timeout_seconds},
            )
        report = self.diagnosis.diagnose(outcome)
        return IncrementExecution(current, outcome, report)

    def prepare_artifact_proposal(self, session_id: str, artifact: str, *, outcome: ExecutionOutcome) -> dict:
        """Validate a completed advisory result without writing to the workspace."""
        from .artifact_writer import prepare
        from pathlib import Path
        session = self.sessions.get(session_id)
        request = session.request
        if request.role != "implementation" or not request.policy.read_only:
            raise ValueError("artifact proposal requires an advisory author session")
        if outcome.status is not ExecutionStatus.SUCCEEDED or outcome.execution_id != session.harness_session_id:
            raise ValueError("proposal requires matching successful execution")
        # Read the result from the configured adapter; never trust a supplied summary alone.
        observed = self.sessions.execution_result(session_id)
        if not isinstance(observed, ExecutionOutcome) or observed.status is not ExecutionStatus.SUCCEEDED or observed.execution_id != outcome.execution_id or observed.summary != outcome.summary:
            raise ValueError("proposal differs from recorded execution")
        directory = request.metadata.get("feature_dir")
        if not isinstance(directory, str):
            raise ValueError("artifact proposal requires feature workspace")
        path = Path(directory)
        if path.parts[:2] != (".specjam", "work") or len(path.parts) != 3:
            raise ValueError("artifact proposal requires canonical workspace")
        return prepare(self.sessions.repository_root, path.name, request.metadata["graph"], request.metadata["stage"], artifact, observed.summary)

    def evaluate_harness_candidate(
        self,
        candidate: HarnessCandidate,
        baseline_metrics: HarnessMetrics,
        candidate_metrics: HarnessMetrics,
    ) -> EvolutionDecision:
        """Apply the configured promotion gate without mutating the accepted harness."""

        return self.evolution_gate.evaluate(
            candidate,
            baseline_metrics,
            candidate_metrics,
        )

    def _feedback_retrieval(
        self,
        session: SessionRecord,
        verdict: EvaluationVerdict,
        used_memory_ids: tuple[str, ...],
    ) -> None:
        if not used_memory_ids:
            return
        writer = getattr(self.memory, "record_retrieval_feedback", None)
        if writer is None:
            raise ValueError("configured memory store does not support retrieval feedback")
        selected = {
            str(item.metadata.get("memory_id")): item
            for item in session.request.context_items
            if item.metadata.get("memory_id")
        }
        unknown = set(used_memory_ids) - set(selected)
        if unknown:
            raise ValueError(f"session did not receive memories: {sorted(unknown)}")
        event_ids = {
            str(selected[record_id].metadata.get("retrieval_event_id"))
            for record_id in used_memory_ids
            if selected[record_id].metadata.get("retrieval_event_id")
        }
        if len(event_ids) != 1:
            raise ValueError("used memories must belong to one traced retrieval event")
        outcome = {
            EvaluationVerdict.ACCEPTED: 1.0,
            EvaluationVerdict.REJECTED: 0.0,
            EvaluationVerdict.INCONCLUSIVE: 0.5,
        }[verdict]
        writer(next(iter(event_ids)), used_ids=used_memory_ids, outcome_score=outcome)

    def _recall(
        self,
        graph_id: str,
        run_id: str,
        objective: str,
        project: str | None = None,
        repository: str | None = None,
        routing: MemoryRouting | None = None,
    ) -> tuple[MemoryMatch, ...]:
        policy = self.memory_policy
        if (
            not policy.enabled
            or (routing is not None and not routing.enabled)
            or self.memory is None
            or self.embedder is None
        ):
            return ()
        top_k = routing.top_k if routing is not None else policy.top_k
        min_score = routing.min_score if routing is not None else policy.min_score
        max_characters = (
            routing.max_context_characters
            if routing is not None
            else policy.max_context_characters
        )
        vector = tuple(float(value) for value in self.embedder.embed(objective))
        return self.memory.search(MemoryQuery(
            embedding=vector,
            text=objective,
            top_k=top_k,
            min_score=min_score,
            kinds=policy.kinds,
            graph_id=None if repository else graph_id,
            project=project,
            repository=repository,
            exclude_run_id=None if policy.include_current_run else run_id,
            max_context_characters=max_characters,
        ))
