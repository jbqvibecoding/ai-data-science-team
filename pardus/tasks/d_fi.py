"""D_FI — domain pool (stubs registered; implemented in a later milestone)."""

from pardus.tasks.spec import stub

stub(task_id='D_FI_01_return_distribution', pool='D_FI',
     objective='Return distribution + skew/kurtosis',
     component='pardusSmallMultiples', money_score=2, chapters=(3,))
stub(task_id='D_FI_02_volatility_regimes', pool='D_FI',
     objective='Rolling volatility regimes',
     component='pardusLineChart', money_score=2, chapters=(4,))
stub(task_id='D_FI_03_drawdown', pool='D_FI',
     objective='Maximum drawdown curve',
     component='pardusLineChart', money_score=3, chapters=(4, 6))
stub(task_id='D_FI_04_factor_decomposition', pool='D_FI',
     objective='Factor decomposition',
     component='pardusRankedTable', money_score=1, chapters=(11,))
stub(task_id='D_FI_05_correlation_regimes', pool='D_FI',
     objective='Correlation regimes',
     component='pardusHeatmap', money_score=2, chapters=(5,))
stub(task_id='D_FI_06_tail_risk', pool='D_FI',
     objective='Tail risk (VaR/ES)',
     component='table', money_score=2, chapters=(7,))
stub(task_id='D_FI_07_lead_lag', pool='D_FI',
     objective='Lead-lag relationships',
     component='pardusHeatmap', money_score=1, chapters=(5,))
stub(task_id='D_FI_08_event_studies', pool='D_FI',
     objective='Event studies',
     component='pardusLineChart', money_score=1, chapters=(4,))
stub(task_id='D_FI_09_seasonality', pool='D_FI',
     objective='Return seasonality',
     component='pardusHeatmap', money_score=1, chapters=(5,))
stub(task_id='D_FI_10_pair_trade_candidates', pool='D_FI',
     objective='Pair-trade candidates',
     component='pardusRankedTable', money_score=1, chapters=(11,))
