from app.services.backtesting.service import BacktestingService


def test_round_trip_cost_bps_includes_entry_and_exit() -> None:
    service = BacktestingService.__new__(BacktestingService)

    assert service._round_trip_cost_bps(commission_bps=5.0, slippage_bps=10.0) == 30.0


def test_net_return_subtracts_round_trip_costs() -> None:
    service = BacktestingService.__new__(BacktestingService)

    assert service._net_return(0.10, commission_bps=5.0, slippage_bps=10.0) == 0.097
