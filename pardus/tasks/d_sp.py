"""D_SP — domain pool (stubs registered; implemented in a later milestone)."""

from pardus.tasks.spec import stub

stub(task_id='D_SP_01_elo', pool='D_SP',
     objective='Elo rating history',
     component='pardusLineChart', money_score=2, chapters=(4,))
stub(task_id='D_SP_02_winprob_curve', pool='D_SP',
     objective='Score-differential win-probability curve',
     component='pardusThresholdCurve', money_score=3, chapters=(6,))
stub(task_id='D_SP_03_age_pipeline', pool='D_SP',
     objective='Talent pipeline age structure',
     component='pardusSmallMultiples', money_score=1, chapters=(3,))
stub(task_id='D_SP_04_home_advantage', pool='D_SP',
     objective='Home advantage quantification',
     component='table', money_score=1, chapters=(3,))
stub(task_id='D_SP_05_clutch_metrics', pool='D_SP',
     objective='Clutch performance metrics',
     component='pardusRankedTable', money_score=1, chapters=(11,))
stub(task_id='D_SP_06_injury_load', pool='D_SP',
     objective='Injury load analysis',
     component='pardusLineChart', money_score=1, chapters=(4,))
stub(task_id='D_SP_07_player_similarity', pool='D_SP',
     objective='Player similarity map',
     component='pardusBubbleScatter', money_score=1, chapters=(9,))
stub(task_id='D_SP_08_draft_value', pool='D_SP',
     objective='Draft-slot expected value curve',
     component='pardusScatter', money_score=2, chapters=(6,))
