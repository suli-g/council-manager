from council_manager.core.registry import agent_registry
from council_manager.db import Team, db_manager


def test_registry_get_teams():
    with db_manager.session_scope("reg_proj") as session:
        session.add_all(
            [
                Team(id="A", name="Team A", vote_weight=10, paradigm_specialty="Functional"),
                Team(id="B", name="Team B", vote_weight=5, paradigm_specialty="OOP"),
            ]
        )

    teams = agent_registry.get_teams("reg_proj")
    assert len(teams) == 2
    assert {t.id for t in teams} == {"A", "B"}

    team_a = agent_registry.get_team("reg_proj", "A")
    assert team_a is not None
    assert team_a.paradigm_specialty == "Functional"


def test_registry_empty_and_missing():
    assert agent_registry.get_teams("empty_reg_proj") == []
    assert agent_registry.get_team("empty_reg_proj", "NON_EXISTENT") is None
