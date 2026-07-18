"""D_HC_LAB — domain pool (stubs registered; implemented in a later milestone)."""

from pardus.tasks.spec import stub

stub(task_id='D_HC_LAB_01_ref_range_compliance', pool='D_HC_LAB',
     objective='Share of results outside reference ranges',
     component='pardusRankedTable', money_score=2, chapters=(3,))
stub(task_id='D_HC_LAB_02_panel_correlations', pool='D_HC_LAB',
     objective='Within-panel lab correlations',
     component='pardusHeatmap', money_score=2, chapters=(5,))
stub(task_id='D_HC_LAB_03_disease_signature', pool='D_HC_LAB',
     objective='Multivariate disease signature',
     component='pardusRankedTable', money_score=3, chapters=(6, 11))
stub(task_id='D_HC_LAB_04_temporal_drift', pool='D_HC_LAB',
     objective='Lab value temporal drift',
     component='pardusRankedTable', money_score=1, chapters=(4,))
stub(task_id='D_HC_LAB_05_outlier_audit', pool='D_HC_LAB',
     objective='Physiologically implausible values',
     component='pardusRankedTable', money_score=1, chapters=(2,))
stub(task_id='D_HC_LAB_06_imputation_quality', pool='D_HC_LAB',
     objective='Imputation quality audit',
     component='table', money_score=1, chapters=(2,))
stub(task_id='D_HC_LAB_07_lab_to_outcome', pool='D_HC_LAB',
     objective='Lab-to-outcome associations',
     component='pardusRankedTable', money_score=2, chapters=(11,))
stub(task_id='D_HC_LAB_08_demographic_stratification', pool='D_HC_LAB',
     objective='Demographic stratification',
     component='pardusHeatmap', money_score=1, chapters=(5,))
