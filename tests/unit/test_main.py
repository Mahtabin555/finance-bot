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


def test_main_loads_dotenv_before_checking_api_key(
    monkeypatch,
) -> None:
    loaded = []

    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setattr(financebot.main, "load_dotenv", lambda: loaded.append(True))

    financebot.main.main()

    assert loaded == [True]
