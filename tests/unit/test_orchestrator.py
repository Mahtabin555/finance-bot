from financebot.agent import orchestrator


def test_demo_orchestrator_passes_optional_repository_to_agent(
    monkeypatch,
    capsys,
) -> None:
    repository_arguments = []
    runner_calls = []

    class Result:
        final_output = "demo result"

    monkeypatch.setattr(
        orchestrator,
        "build_finance_agent",
        lambda repository: repository_arguments.append(repository) or "agent",
    )
    monkeypatch.setattr(
        orchestrator.Runner,
        "run_sync",
        lambda agent, query: runner_calls.append((agent, query)) or Result(),
    )

    orchestrator.run_demo_queries()

    assert repository_arguments == [None]
    assert len(runner_calls) == 3
    assert "demo result" in capsys.readouterr().out
