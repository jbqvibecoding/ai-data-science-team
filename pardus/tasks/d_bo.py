"""D_BO — domain pool (stubs registered; implemented in a later milestone)."""

from pardus.tasks.spec import stub

stub(task_id='D_BO_01_genre_era_matrix', pool='D_BO',
     objective='Genre x era gross matrix',
     component='pardusHeatmap', money_score=3, chapters=(5,))
stub(task_id='D_BO_02_marketing_elasticity', pool='D_BO',
     objective='Budget-to-gross elasticity',
     component='pardusScatter', money_score=2, chapters=(6,))
stub(task_id='D_BO_03_release_window_survival', pool='D_BO',
     objective='Release-window survival',
     component='pardusLineChart', money_score=2, chapters=(4,))
stub(task_id='D_BO_04_franchise_lift', pool='D_BO',
     objective='Franchise lift',
     component='pardusRankedTable', money_score=1, chapters=(11,))
stub(task_id='D_BO_05_runtime_optimization', pool='D_BO',
     objective='Runtime sweet spot',
     component='pardusThresholdCurve', money_score=2, chapters=(6,))
stub(task_id='D_BO_06_seasonality_window', pool='D_BO',
     objective='Release-month seasonality',
     component='pardusHeatmap', money_score=1, chapters=(5,))
stub(task_id='D_BO_07_critic_audience_gap', pool='D_BO',
     objective='Critic vs audience gap',
     component='pardusScatter', money_score=1, chapters=(9,))
stub(task_id='D_BO_08_breakeven_calculator', pool='D_BO',
     objective='Breakeven multiplier',
     component='pardusRankedTable', money_score=2, chapters=(11,))
