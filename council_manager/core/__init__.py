"""
Core Governance Package.

Exposes the agent registry, context compaction pipeline, gatekeeper
middleware, and deterministic council service.
"""

from council_manager.core.context_pipeline import (
    BaseContextFilter,
    ContextPipeline,
    DecisionsFilter,
    RoadmapFilter,
    StandardsFilter,
    TeamsFilter,
)
from council_manager.core.gatekeeper import (
    GatekeeperMiddleware,
    GatekeeperViolationError,
    gatekeeper,
)
from council_manager.core.registry import AgentRegistry, agent_registry
from council_manager.core.service import CouncilService, council_service

__all__ = [
    "agent_registry",
    "AgentRegistry",
    "BaseContextFilter",
    "ContextPipeline",
    "DecisionsFilter",
    "RoadmapFilter",
    "StandardsFilter",
    "TeamsFilter",
    "GatekeeperMiddleware",
    "GatekeeperViolationError",
    "gatekeeper",
    "CouncilService",
    "council_service",
]
