# Graph Report - QC_planner_antigravity-2  (2026-05-16)

## Corpus Check
- 43 files · ~3,843,949 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 404 nodes · 676 edges · 18 communities detected
- Extraction: 99% EXTRACTED · 1% INFERRED · 0% AMBIGUOUS · INFERRED: 6 edges (avg confidence: 0.75)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- [[_COMMUNITY_Community 0|Community 0]]
- [[_COMMUNITY_Community 1|Community 1]]
- [[_COMMUNITY_Community 2|Community 2]]
- [[_COMMUNITY_Community 3|Community 3]]
- [[_COMMUNITY_Community 4|Community 4]]
- [[_COMMUNITY_Community 5|Community 5]]
- [[_COMMUNITY_Community 6|Community 6]]
- [[_COMMUNITY_Community 7|Community 7]]
- [[_COMMUNITY_Community 8|Community 8]]
- [[_COMMUNITY_Community 9|Community 9]]
- [[_COMMUNITY_Community 10|Community 10]]
- [[_COMMUNITY_Community 12|Community 12]]
- [[_COMMUNITY_Community 13|Community 13]]
- [[_COMMUNITY_Community 14|Community 14]]
- [[_COMMUNITY_Community 15|Community 15]]
- [[_COMMUNITY_Community 21|Community 21]]
- [[_COMMUNITY_Community 33|Community 33]]
- [[_COMMUNITY_Community 34|Community 34]]

## God Nodes (most connected - your core abstractions)
1. `DataFrameModel` - 41 edges
2. `PlannerTab` - 29 edges
3. `AnalyticsTab` - 20 edges
4. `SimpleDFModel` - 13 edges
5. `FilterDropdown` - 10 edges
6. `MultiFilterProxyModel` - 9 edges
7. `AllocationMatrixTab` - 9 edges
8. `AllocationDialog` - 8 edges
9. `KittingTab` - 8 edges
10. `loadData()` - 8 edges

## Surprising Connections (you probably didn't know these)
- `# IMPORTANT: The fix relies on model knowing which columns are tests.` --uses--> `DataFrameModel`  [INFERRED]
  python_app\verify_row_completion.py → python_app\qc_alloc_club_productstrength.py
- `verify()` --calls--> `DataFrameModel`  [INFERRED]
  python_app\verify_dashboard_logic.py → python_app\qc_alloc_club_productstrength.py
- `verify()` --calls--> `DataFrameModel`  [INFERRED]
  python_app\verify_row_completion.py → python_app\qc_alloc_club_productstrength.py
- `measure_performance()` --calls--> `DataFrameModel`  [INFERRED]
  supporting_documents\measure_perf.py → python_app\qc_alloc_club_productstrength.py
- `upload_import_file()` --calls--> `import_data()`  [INFERRED]
  web_app\backend\main.py → web_app\backend\import_data.py

## Communities

### Community 0 - "Community 0"
Cohesion: 0.05
Nodes (24): AllocationMatrixTab, AvailabilityTab, build_shift_matrix_df(), format_display_value(), KittingTab, load_shift_state(), main(), MainWindow (+16 more)

### Community 1 - "Community 1"
Cohesion: 0.04
Nodes (17): allocate_tests(), complete_tests(), export_grid(), get_available_chromatographers(), _get_db_path_display(), get_grid_data(), health_check(), outside_lab() (+9 more)

### Community 2 - "Community 2"
Cohesion: 0.09
Nodes (9): DataFrameModel, Check if any test column in this row has a flagged status., Flag cells as OOS/OOT/DEV.         This forces the text color to red., Update the 'Events' column to reflect flags in the row., stage_type: "hypo" or "retest"         Increments counter and updates label., verify(), # IMPORTANT: The fix relies on model knowing which columns are tests., verify() (+1 more)

### Community 3 - "Community 3"
Cohesion: 0.11
Nodes (13): ChangeReviewDialog, _clean_vlookup_zeros(), find_sample_key_column(), _format_dates(), _is_filterable_header(), Calculates diff between existing data and new_df.         Returns:, Sorts the view by Sample Key in Descending order (Latest first)., Checks if the DataFrame has duplicate Sample Keys.         If found, shows a Cr (+5 more)

### Community 4 - "Community 4"
Cohesion: 0.13
Nodes (28): AdminResetPasswordRequest, AllocateRequest, CategoryPrediction, CompleteRequest, Config, FlagRequest, ForgotPasswordRequest, GridResponse (+20 more)

### Community 5 - "Community 5"
Cohesion: 0.15
Nodes (6): AllocationDialog, ColumnSelectionDialog, get_available_analysts(), is_analyst_available(), PlannerTab, QDialog

### Community 6 - "Community 6"
Cohesion: 0.15
Nodes (13): getCellStyles(), getColumnGroup(), getSelectedSampleForEdit(), getSelectedSampleIds(), getSelectedTests(), handleAllocate(), handleComplete(), handleFlag() (+5 more)

### Community 7 - "Community 7"
Cohesion: 0.25
Nodes (2): AnalyticsTab, QWidget

### Community 8 - "Community 8"
Cohesion: 0.18
Nodes (4): FilterDropdown, Returns a set of unique values for target_column, considering ALL OTHER filters., Header label + small dropdown menu with checkable actions (All + values).     o, Updates the dropdown items dynamically while preserving selection state if possi

### Community 9 - "Community 9"
Cohesion: 0.33
Nodes (10): AnalystShift, AppSetting, HPLCAllocation, HPLCInstrument, KittingMaster, Sample, TestAllocation, TestSessionLog (+2 more)

### Community 10 - "Community 10"
Cohesion: 0.36
Nodes (7): clean_column_name(), get_sfg_due_date(), import_data(), import_kitting_data_excel(), parse_date(), upload_import_file(), upload_kitting_file()

### Community 12 - "Community 12"
Cohesion: 0.43
Nodes (4): handleGroupComplete(), handleHandoverConfirm(), loadData(), performGroupAction()

### Community 13 - "Community 13"
Cohesion: 0.6
Nodes (3): handleCreate(), handleDelete(), loadUsers()

### Community 14 - "Community 14"
Cohesion: 0.6
Nodes (3): handleClearShifts(), handleUpload(), loadData()

### Community 15 - "Community 15"
Cohesion: 0.5
Nodes (2): Api, main()

### Community 21 - "Community 21"
Cohesion: 1.0
Nodes (2): handleUpload(), loadRequirements()

### Community 33 - "Community 33"
Cohesion: 1.0
Nodes (1): Static helper to find the Sample Key column name.         Priority: "sample key

### Community 34 - "Community 34"
Cohesion: 1.0
Nodes (1): Cleans '0' values in test columns which usually result from vlookup errors/empti

## Knowledge Gaps
- **19 isolated node(s):** `Identifies columns that represent Tests.         Stores indices in self.test_co`, `Static helper to find the Sample Key column name.         Priority: "sample key`, `Dynamically find the index of the Sample Key column.`, `Check if any test column in this row has a flagged status.`, `Flag cells as OOS/OOT/DEV.         This forces the text color to red.` (+14 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **Thin community `Community 7`** (19 nodes): `AnalyticsTab`, `._calculate_days_available()`, `._fill_table()`, `._find_col()`, `._get_filtered_df()`, `.__init__()`, `._init_overview_ui()`, `._init_performance_ui()`, `._is_date_in_filter()`, `.populate_year_month()`, `.refresh_all()`, `.refresh_analysts_available()`, `.refresh_performance_stats()`, `.refresh_plan_progress()`, `.refresh_status_by_type()`, `.refresh_status_by_week()`, `.refresh_summary_counters()`, `.refresh_tat_stats()`, `QWidget`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 15`** (5 nodes): `Api`, `.close()`, `.__init__()`, `main()`, `main.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 21`** (3 nodes): `handleUpload()`, `loadRequirements()`, `KittingTab.tsx`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 33`** (1 nodes): `Static helper to find the Sample Key column name.         Priority: "sample key`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 34`** (1 nodes): `Cleans '0' values in test columns which usually result from vlookup errors/empti`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `DataFrameModel` connect `Community 2` to `Community 0`, `Community 3`?**
  _High betweenness centrality (0.079) - this node is a cross-community bridge._
- **Why does `PlannerTab` connect `Community 5` to `Community 0`, `Community 8`, `Community 3`, `Community 7`?**
  _High betweenness centrality (0.037) - this node is a cross-community bridge._
- **Why does `AnalyticsTab` connect `Community 7` to `Community 0`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `DataFrameModel` (e.g. with `# IMPORTANT: The fix relies on model knowing which columns are tests.` and `verify()`) actually correct?**
  _`DataFrameModel` has 4 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Identifies columns that represent Tests.         Stores indices in self.test_co`, `Static helper to find the Sample Key column name.         Priority: "sample key`, `Dynamically find the index of the Sample Key column.` to the rest of the system?**
  _19 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.05 - nodes in this community are weakly interconnected._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.04 - nodes in this community are weakly interconnected._