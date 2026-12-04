import pytest
from council_manager.core.gatekeeper import GatekeeperMiddleware, GatekeeperViolationError
from council_manager.core.service import council_service


def test_gatekeeper_blocks_unauthorized_ratification():
    middleware = GatekeeperMiddleware(strict_mode=True)
    with pytest.raises(GatekeeperViolationError, match=r"\[GATEKEEPER BLOCKED\]"):
        middleware.verify_ratification_authority(
            "DEC-100", human_ratified=False, verification_token=None
        )


def test_gatekeeper_allows_human_ratification():
    middleware = GatekeeperMiddleware(strict_mode=True)
    assert middleware.verify_ratification_authority("DEC-100", human_ratified=True) is True


def test_gatekeeper_allows_valid_token():
    middleware = GatekeeperMiddleware(strict_mode=True)
    assert (
        middleware.verify_ratification_authority(
            "DEC-100", human_ratified=False, verification_token="TOKEN-RATIFIED-12345"
        )
        is True
    )


def test_gatekeeper_environment_bypass(monkeypatch):
    monkeypatch.setenv("COUNCIL_GATEKEEPER_BYPASS", "1")
    middleware = GatekeeperMiddleware(strict_mode=True)
    assert middleware.verify_ratification_authority("DEC-100", human_ratified=False) is True


def test_service_ratify_proposal_gatekeeper_interception():
    council_service.init_project("gk_proj", template="software")
    prop = council_service.create_proposal(
        project_name="gk_proj",
        topic="Test Gatekeeper",
        description="Testing gatekeeper interception",
        options=["Option A", "Option B"],
        proposal_id="DEC-999",
    )

    with pytest.raises(GatekeeperViolationError):
        council_service.ratify_proposal(
            project_name="gk_proj",
            proposal_id=prop["id"],
            decision_option="Option A",
            human_ratified=False,
        )

    result = council_service.ratify_proposal(
        project_name="gk_proj",
        proposal_id=prop["id"],
        decision_option="Option A",
        human_ratified=True,
    )
    assert result["status"] == "RATIFIED"
    assert council_service.get_proposal("gk_proj", "DEC-999")["status"] == "RATIFIED"
