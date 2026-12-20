from financebot.main import main


def test_main_reports_scaffold_ready(capsys) -> None:
    main()

    assert capsys.readouterr().out == (
        "FinanceBot scaffold is ready. Application logic has not been migrated.\n"
    )
