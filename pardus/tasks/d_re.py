"""D_RE — domain pool (stubs registered; implemented in a later milestone)."""

from pardus.tasks.spec import stub

stub(task_id='D_RE_01_price_to_income', pool='D_RE',
     objective='Price-to-income by submarket; flag ratio > 15',
     component='pardusRankedTable', money_score=1, chapters=(3,))
stub(task_id='D_RE_02_peak_to_trough', pool='D_RE',
     objective='Peak/trough dates and percent decline per submarket',
     component='pardusBubbleScatter', money_score=2, chapters=(4, 9))
stub(task_id='D_RE_03_negative_equity_matrix', pool='D_RE',
     objective='Cohort x period remaining-equity matrix',
     component='pardusHeatmap', money_score=2, chapters=(5,))
stub(task_id='D_RE_04_threshold_curve', pool='D_RE',
     objective='Negative-equity share vs price-decline scenarios',
     component='pardusThresholdCurve', money_score=3, chapters=(6, 7))
stub(task_id='D_RE_05_scenario_six', pool='D_RE',
     objective='Six price scenarios quantified',
     component='table', money_score=2, chapters=(7,))
stub(task_id='D_RE_06_inventory_to_sales', pool='D_RE',
     objective='Inventory-to-sales ratio',
     component='pardusLineChart', money_score=1, chapters=(4,))
stub(task_id='D_RE_07_price_per_sqm_distribution', pool='D_RE',
     objective='Price-per-sqm distribution by submarket',
     component='pardusSmallMultiples', money_score=1, chapters=(3,))
stub(task_id='D_RE_08_listing_velocity', pool='D_RE',
     objective='Listing velocity',
     component='pardusLineChart', money_score=1, chapters=(4,))
stub(task_id='D_RE_09_buyer_segmentation', pool='D_RE',
     objective='Buyer segmentation',
     component='pardusRankedTable', money_score=1, chapters=(3,))
stub(task_id='D_RE_10_demographic_overlay', pool='D_RE',
     objective='Demographic overlay',
     component='pardusBubbleScatter', money_score=2, chapters=(9,))
stub(task_id='D_RE_11_yield_analysis', pool='D_RE',
     objective='Rental yield analysis',
     component='pardusRankedTable', money_score=1, chapters=(11,))
stub(task_id='D_RE_12_concentration_risk', pool='D_RE',
     objective='Concentration risk',
     component='pardusRankedTable', money_score=1, chapters=(11,))
