import financebot.main


def test_main_reports_missing_api_key_without_running_agent(
    capsys,
    monkeypatch,
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    financebot.main.main()

    assert capsys.readouterr().out == (
        "OPENAI_API_KEY is not set. Set it in your environment "
        "before running the live FinanceBot demo.\n"
    )
