"""Tests for the register probe. No council site is contacted."""

from leads import register_probe


def test_reads_the_register_addresses_from_the_council_files():
    found = dict(register_probe.registers())
    assert set(found) >= {"manchester", "salford"}
    assert all(url.startswith("https://") for url in found.values())


def test_the_user_agent_names_the_project(monkeypatch):
    monkeypatch.setenv("UKPOPS_CONTACT_EMAIL", "someone@example.invalid")
    agent = register_probe.probe_user_agent()
    assert agent.startswith("UK-POPS-register-probe/")
    assert "https://github.com/MCRDavid/UK-POPS" in agent
    assert "someone@example.invalid" in agent


def test_names_of_people_are_removed_before_anything_is_saved():
    text = (
        "Application type\t Full \nApplicant\t A Person \nAgent\t Another Person \nStatus\t Final"
    )
    cleaned = register_probe.redact({"text": text, "links": [{"text": "Officer\t Someone"}]})
    assert "Person" not in str(cleaned) and "Someone" not in str(cleaned)
    assert "Applicant [removed]" in cleaned["text"]
    assert "Status\t Final" in cleaned["text"]
