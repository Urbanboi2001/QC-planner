import React, { useEffect, useState, useMemo, useRef } from 'react';
import { api, GridResponse, Sample } from '../api';
import { ContextMenu } from './ContextMenu';
import { AllocationDialog } from './AllocationDialog';
import { EditDialog } from './EditDialog';
import { Card, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Button, Box, Typography, CircularProgress, Menu, MenuItem, Checkbox, ListItemText, IconButton, Dialog, DialogTitle, DialogContent, DialogActions, ToggleButton, ToggleButtonGroup } from '@mui/material';
import UploadIcon from '@mui/icons-material/Upload';
import RefreshIcon from '@mui/icons-material/Refresh';
import DownloadIcon from '@mui/icons-material/Download';
import ViewColumnIcon from '@mui/icons-material/ViewColumn';
import ZoomInIcon from '@mui/icons-material/ZoomIn';
import ZoomOutIcon from '@mui/icons-material/ZoomOut';
import FilterAltOffIcon from '@mui/icons-material/FilterAltOff';
import AddCircleOutlineIcon from '@mui/icons-material/AddCircleOutline';
import RemoveCircleOutlineIcon from '@mui/icons-material/RemoveCircleOutline';
import FilterListIcon from '@mui/icons-material/FilterList';
export const PlannerTab = () => {
    const [gridData, setGridData] = useState<GridResponse | null>(null);
    const [loading, setLoading] = useState(true);
    const [viewMode, setViewMode] = useState<'pending' | 'completed'>('pending');

    // Columns State
    const [visibleColumns, setVisibleColumns] = useState<Record<string, boolean>>({});
    const [colMenuAnchor, setColMenuAnchor] = useState<null | HTMLElement>(null);
    const tableRef = useRef<HTMLTableElement>(null);
    const containerRef = useRef<HTMLDivElement>(null);
    const [zoomLevel, setZoomLevel] = useState(1);

    // Column Width State
    const colWidths: Record<string, number> = {
        "Completion Due": 105,
        "OTIF / Due date": 95,
        "Year": 73,
        "Week": 80,
        "Month": 90,
        "Sample Key": 93,
        "Sample Type": 100,
        "AR No.": 113,
        "Tentative Receive Date": 104,
        "Received": 95,
        "Released On": 104,
        "Material code": 97,
        "OTIF Status": 93,
        "Stability condition": 106,
        "Test8": 83
    };



    // Filters State
    const [filters, setFilters] = useState<Record<string, string>>({});
    const [multiFilters, setMultiFilters] = useState<Record<string, string[]>>({});
    const [headerFilterAnchor, setHeaderFilterAnchor] = useState<{ element: HTMLElement, column: string } | null>(null);

    // Grouping State
    const [collapsedGroups, setCollapsedGroups] = useState<Record<string, boolean>>({});

    // Context Menu State
    const [menuPos, setMenuPos] = useState<{ mouseX: number; mouseY: number } | null>(null);
    const [baseSelectedCells, setBaseSelectedCells] = useState<Set<string>>(new Set());
    const [dragSelection, setDragSelection] = useState<Set<string>>(new Set());
    const [allocDialogOpen, setAllocDialogOpen] = useState(false);
    const [editDialogOpen, setEditDialogOpen] = useState(false);

    // Stage (Hypothesis/Retest) State
    const [stageDialogOpen, setStageDialogOpen] = useState(false);
    const [stageDialogType, setStageDialogType] = useState<'hypo' | 'retest'>('hypo');

    // Import Results State
    const [importResult, setImportResult] = useState<{ open: boolean, newCount: number, updatedCount: number }>({ open: false, newCount: 0, updatedCount: 0 });

    // Drag-to-select refs
    const isDragging = useRef(false);
    const dragToggleMode = useRef(true); // true = selecting, false = deselecting
    const dragStartCoords = useRef<{ rIdx: number, cIdx: number } | null>(null);
    const dragSelectionRef = useRef<Set<string>>(new Set());

    useEffect(() => { dragSelectionRef.current = dragSelection; }, [dragSelection]);

    // The effective selection rendered
    const selectedCellSet = useMemo(() => {
        if (dragSelection.size === 0) return baseSelectedCells;
        const combined = new Set(baseSelectedCells);
        dragSelection.forEach(key => {
            if (dragToggleMode.current) combined.add(key);
            else combined.delete(key);
        });
        return combined;
    }, [baseSelectedCells, dragSelection]);

    useEffect(() => {
        loadData();
    }, []);

    // Trackpad pinch-to-zoom support
    useEffect(() => {
        const container = containerRef.current;
        if (!container) return;

        const handleWheel = (e: WheelEvent) => {
            if (e.ctrlKey) {
                e.preventDefault();
                // deltaY is negative when pinching out (zoom in), positive when pinching in (zoom out)
                const zoomAmount = e.deltaY * -0.005;
                setZoomLevel(z => Math.min(1.5, Math.max(0.5, z + zoomAmount)));
            }
        };

        // passive: false is required to ensure preventDefault() works to block native page zoom
        container.addEventListener('wheel', handleWheel, { passive: false });

        const handleGlobalMouseUp = () => {
            if (isDragging.current) {
                setBaseSelectedCells(prev => {
                    const combined = new Set(prev);
                    dragSelectionRef.current.forEach(k => {
                        if (dragToggleMode.current) combined.add(k);
                        else combined.delete(k);
                    });
                    return combined;
                });
                setDragSelection(new Set());
                isDragging.current = false;
                dragStartCoords.current = null;
            }
        };
        window.addEventListener('mouseup', handleGlobalMouseUp);

        return () => {
            container.removeEventListener('wheel', handleWheel);
            window.removeEventListener('mouseup', handleGlobalMouseUp);
        };
    }, []);

    // Initialize visible columns when grid data loads for the first time
    useEffect(() => {
        if (gridData && Object.keys(visibleColumns).length === 0) {
            const initialVis: Record<string, boolean> = {};
            gridData.columns.forEach(c => initialVis[c] = true);
            setVisibleColumns(initialVis);
        }
    }, [gridData]);



    const loadData = async () => {
        try {
            setLoading(true);
            const data = await api.getGridData();
            setGridData(data);
        } catch (e) {
            console.error(e);
        } finally {
            setLoading(false);
        }
    };

    const handleImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
        if (!e.target.files || e.target.files.length === 0) return;
        const file = e.target.files[0];
        const formData = new FormData();
        formData.append("file", file);
        try {
            setLoading(true);
            const resData = await api.uploadFile(formData);
            await loadData();

            const newCount = resData?.data?.new ?? 0;
            const updatedCount = resData?.data?.updated ?? 0;
            setImportResult({ open: true, newCount, updatedCount });
        } catch (err: any) {
            const msg = err.response?.data?.detail || err.message || "Unknown error";
            alert("Failed to import file:\n" + msg);
        } finally {
            setLoading(false);
        }
    };

    const handleCellMouseDown = (e: React.MouseEvent, rowId: number, col: string) => {
        if (e.button !== 0) return; // Only left click
        const key = `${rowId}::${col}`;
        const rIdx = filteredRows.findIndex(r => r.id === rowId);
        const cIdx = renderedColumns.indexOf(col);

        isDragging.current = true;
        dragStartCoords.current = { rIdx, cIdx };
        setDragSelection(new Set([key]));

        if (e.ctrlKey || e.metaKey) {
            dragToggleMode.current = !baseSelectedCells.has(key);
        } else {
            setBaseSelectedCells(new Set());
            dragToggleMode.current = true;
        }
    };

    const handleCellMouseEnter = (e: React.MouseEvent, rowId: number, col: string) => {
        if (!isDragging.current || !dragStartCoords.current) return;

        if (e.buttons !== 1) {
            // If the left mouse button is not actively held down, clear dragging state
            isDragging.current = false;
            dragStartCoords.current = null;
            setDragSelection(new Set());
            return;
        }

        const rIdx2 = filteredRows.findIndex(r => r.id === rowId);
        const cIdx2 = renderedColumns.indexOf(col);

        const rStart = Math.min(dragStartCoords.current.rIdx, rIdx2);
        const rEnd = Math.max(dragStartCoords.current.rIdx, rIdx2);
        const cStart = Math.min(dragStartCoords.current.cIdx, cIdx2);
        const cEnd = Math.max(dragStartCoords.current.cIdx, cIdx2);

        const newDragSet = new Set<string>();
        for (let r = rStart; r <= rEnd; r++) {
            const row = filteredRows[r];
            if (!row) continue;
            for (let c = cStart; c <= cEnd; c++) {
                const colName = renderedColumns[c];
                if (row.data[colName]?.meta) {
                    newDragSet.add(`${row.id}::${colName}`);
                }
            }
        }
        setDragSelection(newDragSet);
    };

    const getSelectedTests = () => {
        if (!gridData) return [];
        const tests: import('../api').TestAllocation[] = [];
        selectedCellSet.forEach(key => {
            const [rowIdStr, col] = key.split('::');
            const rowId = parseInt(rowIdStr, 10);
            const row = gridData.rows.find(r => r.id === rowId);
            if (row && row.data[col]?.meta) {
                const meta = row.data[col].meta;
                const test = row.tests.find(t => t.id === meta!.id);
                if (test) tests.push(test);
            }
        });
        return tests;
    };

    const getSelectedSampleIds = () => {
        const ids = new Set<number>();
        selectedCellSet.forEach(key => {
            const rowIdStr = key.split('::')[0];
            ids.add(parseInt(rowIdStr, 10));
        });
        return Array.from(ids);
    };

    const handleContextMenu = (event: React.MouseEvent, rowId: number, col: string) => {
        event.preventDefault();
        const key = `${rowId}::${col}`;
        if (!selectedCellSet.has(key)) {
            setBaseSelectedCells(new Set([key]));
            setDragSelection(new Set());
        }
        setMenuPos({
            mouseX: event.clientX + 2,
            mouseY: event.clientY - 6,
        });
    };

    const handleAllocate = async (analyst: string, date: string) => {
        const tests = getSelectedTests();
        if (tests.length === 0) return;

        const testIds = tests.filter(t => t.status !== "completed").map(t => t.id);

        if (testIds.length === 0) {
            alert("No available tests found to allocate (completed tests cannot be re-allocated).");
            return;
        }

        try {
            await api.allocateTests(testIds, analyst, date);
            await loadData();
            setBaseSelectedCells(new Set());
            setDragSelection(new Set());
        } catch (e) {
            console.error(e);
            alert("Allocation failed");
        }
    };

    const handleStageConfirm = async (analyst: string, date: string) => {
        const tests = getSelectedTests();
        if (tests.length === 0) return;
        const testIds = tests.map(t => t.id);

        try {
            await api.stageTests(testIds, stageDialogType, analyst, date);
            await loadData();
            setBaseSelectedCells(new Set());
            setDragSelection(new Set());
            setStageDialogOpen(false);
        } catch (e) {
            console.error(e);
            alert("Staging failed");
        }
    };

    const getSelectedSampleForEdit = (): Sample | null => {
        const sampleIds = getSelectedSampleIds();
        if (sampleIds.length !== 1 || !gridData) return null;
        const row = gridData.rows.find(r => r.id === sampleIds[0]);
        if (!row) return null;
        return {
            id: row.id,
            ar_number: (row.data["AR No."]?.value || "") as string,
            product_name: (row.data["Product"]?.value || "") as string,
            batch_no: (row.data["Batch No"]?.value || "") as string,
            received_on: (row.data["Received"]?.value || "") as string,
            tests: row.tests,
            sample_key: "", tentative_receive_date: "", released_on: "", status: ""
        } as Sample;
    };

    const handleSaveEdit = async (id: number, updates: Partial<Sample>) => {
        try {
            await api.updateSample(id, updates);
            await loadData();
        } catch (e) {
            console.error(e);
            alert("Update failed");
        }
    };

    const handleFlag = async (type: string) => {
        const tests = getSelectedTests();
        if (tests.length === 0) return;
        const testIds = tests.map(t => t.id);
        try {
            await api.flagTests(testIds, type);
            await loadData();
        } catch (e) {
            console.error(e);
            alert("Flagging failed");
        }
    };

    const handleComplete = async () => {
        const tests = getSelectedTests();
        if (tests.length === 0) return;
        const testIds = tests.map(t => t.id);
        try {
            await api.completeTests(testIds);
            await loadData();
            setBaseSelectedCells(new Set());
            setDragSelection(new Set());
        } catch (e) {
            console.error(e);
            alert("Completion failed");
        }
    };

    const handleOutsideLab = async () => {
        const tests = getSelectedTests();
        if (tests.length === 0) return;
        const testIds = tests.map(t => t.id);
        try {
            await api.outsideLab(testIds);
            await loadData();
            setBaseSelectedCells(new Set());
            setDragSelection(new Set());
        } catch (e) {
            console.error(e);
            alert("Send to outside lab failed");
        }
    };

    const handleExport = async () => {
        try {
            const blob = await api.exportGrid();
            const url = window.URL.createObjectURL(new Blob([blob]));
            const link = document.createElement('a');
            link.href = url;
            link.setAttribute('download', 'QC_Planner_Export.xlsx');
            document.body.appendChild(link);
            link.click();
            if (link.parentNode) link.parentNode.removeChild(link);
        } catch (e) {
            console.error(e);
            alert("Export failed");
        }
    };

    // Column Organization Logic
    const orderedColumns = useMemo(() => {
        if (!gridData) return [];
        let cols = [...gridData.columns];

        const extract = (name: string) => {
            const idx = cols.indexOf(name);
            if (idx !== -1) {
                cols.splice(idx, 1);
                return [name];
            }
            return [];
        };

        const yearCol = extract("Year");
        const weekCol = extract("Week");
        const monthCol = extract("Month");

        // Push Year, Week, Month to the start
        const finalOrder = [...yearCol, ...weekCol, ...monthCol, ...cols];

        return finalOrder.filter(c => visibleColumns[c] !== false);
    }, [gridData, visibleColumns]);

    const { groupedColumns, renderedColumns } = useMemo(() => {
        const groups: { id: string, name: string, columns: string[], visibleCols: string[] }[] = [
            { id: 'Sample Info', name: 'Sample Info', columns: [], visibleCols: [] },
            { id: 'Test Info', name: 'Test Info', columns: [], visibleCols: [] }
        ];

        orderedColumns.forEach(c => {
            if (c.startsWith('Test')) {
                groups[1].columns.push(c);
            } else {
                groups[0].columns.push(c);
            }
        });

        const rCols: string[] = [];
        const alwaysVisibleInSampleInfo = new Set(['Sample Type', 'Product', 'Batch No', 'Status', 'Week', 'Completion Due', 'OTIF / Due date']);

        groups.forEach(g => {
            if (g.columns.length === 0) return;
            if (collapsedGroups[g.id]) {
                if (g.id === 'Sample Info') {
                    g.visibleCols = g.columns.filter(c => alwaysVisibleInSampleInfo.has(c));
                    if (g.visibleCols.length === 0) g.visibleCols = [g.columns[0]];
                    rCols.push(...g.visibleCols);
                } else {
                    g.visibleCols = [g.columns[0]];
                    rCols.push(g.columns[0]);
                }
            } else {
                g.visibleCols = [...g.columns];
                rCols.push(...g.columns);
            }
        });

        return { groupedColumns: groups.filter(g => g.columns.length > 0), renderedColumns: rCols };
    }, [orderedColumns, collapsedGroups]);

    // Derived Filtered Rows
    const filteredRows = useMemo(() => {
        if (!gridData) return [];
        return gridData.rows.filter(row => {
            const textMatch = Object.entries(filters).every(([col, term]) => {
                if (!term) return true;
                const cellVal = String(row.data[col]?.value || "").toLowerCase();
                return cellVal.includes(term.toLowerCase());
            });
            if (!textMatch) return false;

            const multiMatch = Object.entries(multiFilters).every(([col, selectedItems]) => {
                if (!selectedItems || selectedItems.length === 0) return true;
                const cellVal = String(row.data[col]?.value || "");
                return selectedItems.includes(cellVal);
            });
            if (!multiMatch) return false;

            // View Mode Filter
            const status = String(row.data["Status"]?.value || "").toLowerCase();
            if (viewMode === 'completed') {
                return status === "completed";
            } else {
                return status === "pending" || status === "under analysis" || status === "";
            }
        });
    }, [gridData, filters, multiFilters, viewMode]);

    // Unique values for the active header multi-filter
    const uniqueValuesForActiveColumn = useMemo(() => {
        if (!gridData || !headerFilterAnchor) return [];
        const col = headerFilterAnchor.column;
        const vals = new Set<string>();
        gridData.rows.forEach(r => vals.add(String(r.data[col]?.value || "")));
        return Array.from(vals).filter(v => v !== "").sort();
    }, [gridData, headerFilterAnchor]);

    const toggleMultiFilter = (col: string, val: string) => {
        setMultiFilters(prev => {
            const current = prev[col] || [];
            if (current.includes(val)) {
                return { ...prev, [col]: current.filter(v => v !== val) };
            } else {
                return { ...prev, [col]: [...current, val] };
            }
        });
    };

    const getColumnGroup = (colName: string) => {
        if (groupedColumns.find(g => g.id === 'Sample Info')?.columns.includes(colName)) return 'Sample Info';
        if (groupedColumns.find(g => g.id === 'Test Info')?.columns.includes(colName)) return 'Test Info';
        return '';
    };

    const getCellStyles = (col: string, isHeader: boolean, rowBg: string = 'inherit'): any => {
        const group = getColumnGroup(col);
        const isTestColumn = group === 'Test Info';
        const colWidth = colWidths[col] !== undefined && !isTestColumn ? colWidths[col] : undefined;
        const baseStyles = {
            py: 0.5 * zoomLevel,
            px: 1.5 * zoomLevel,
            fontSize: isHeader ? `${0.65 * zoomLevel}rem` : `${0.75 * zoomLevel}rem`,
            fontFamily: isHeader ? `'Inter Condensed', 'Roboto Condensed', 'Arial Narrow', sans-serif` : undefined,
            whiteSpace: (isHeader && !isTestColumn) ? 'normal' : 'nowrap',
            wordBreak: (isHeader && !isTestColumn) ? 'break-word' : 'normal',
            width: isTestColumn ? 'max-content' : (colWidth !== undefined ? colWidth : 'auto'),
            minWidth: isTestColumn ? 'max-content' : (colWidth !== undefined ? colWidth : 60),
            maxWidth: isTestColumn ? 'none' : (colWidth !== undefined ? colWidth : 'none'),
            overflow: 'hidden'
        };

        let bgCol = '#ffffff';
        if (isHeader) {
            bgCol = group === 'Sample Info' ? '#e2e8f0' : '#f8fafc'; // Header: Slate 200 vs Slate 50
        } else if (rowBg !== 'inherit') {
            bgCol = rowBg;
        } else {
            bgCol = group === 'Sample Info' ? '#f1f5f9' : '#ffffff'; // Body: Slate 100 vs White
        }

        return {
            ...baseStyles,
            backgroundColor: bgCol
        };
    };

    // Sticky Columns Logic
    useEffect(() => {
        const applySticky = () => {
            if (!tableRef.current) return;
            
            const thead = tableRef.current.querySelector('thead');
            const tbody = tableRef.current.querySelector('tbody');
            if (!thead || !tbody) return;

            const headerRows = thead.querySelectorAll('tr');
            if (headerRows.length < 2) return;

            const groupHeaderRow = headerRows[0];
            const colHeaderRow = headerRows[1];
            
            const groupHeaders = groupHeaderRow.querySelectorAll('th');
            let sampleInfoGroupHeader: HTMLElement | null = null;
            let sampleInfoColSpan = 0;

            for (let i = 0; i < groupHeaders.length; i++) {
                const th = groupHeaders[i] as HTMLElement;
                if (th.textContent?.includes('Sample Info')) {
                    sampleInfoGroupHeader = th;
                    sampleInfoColSpan = parseInt(th.getAttribute('colspan') || '0', 10);
                    break;
                }
            }

            // Function to clear all sticky inline styles
            const clearSticky = () => {
                if (sampleInfoGroupHeader) {
                    sampleInfoGroupHeader.style.position = '';
                    sampleInfoGroupHeader.style.left = '';
                    sampleInfoGroupHeader.style.zIndex = '';
                }
                colHeaderRow.querySelectorAll('th').forEach(th => {
                    (th as HTMLElement).style.position = '';
                    (th as HTMLElement).style.left = '';
                    (th as HTMLElement).style.zIndex = '';
                    (th as HTMLElement).style.boxShadow = '';
                });
                tbody.querySelectorAll('tr').forEach(tr => {
                    tr.querySelectorAll('td').forEach(td => {
                        (td as HTMLElement).style.position = '';
                        (td as HTMLElement).style.left = '';
                        (td as HTMLElement).style.zIndex = '';
                        (td as HTMLElement).style.boxShadow = '';
                    });
                });
            };

            // Always clear old styles first
            clearSticky();

            if (!sampleInfoGroupHeader || sampleInfoColSpan === 0) return;

            // Only make Sample Info sticky when it is collapsed.
            // If expanded, it contains too many columns and will cover the entire screen, preventing scrolling.
            if (!collapsedGroups['Sample Info']) return;

            const colHeaders = colHeaderRow.querySelectorAll('th');
            let currentLeft = 0;
            const leftOffsets: number[] = [];

            for (let i = 0; i < sampleInfoColSpan; i++) {
                leftOffsets.push(currentLeft);
                const th = colHeaders[i] as HTMLElement;
                if (th) {
                    currentLeft += th.offsetWidth;
                }
            }

            for (let i = 0; i < sampleInfoColSpan; i++) {
                const th = colHeaders[i] as HTMLElement;
                if (!th) continue;
                th.style.position = 'sticky';
                th.style.left = `${leftOffsets[i]}px`;
                th.style.zIndex = '11';
                if (i === sampleInfoColSpan - 1) {
                    th.style.boxShadow = 'inset -2px 0 4px -2px rgba(0,0,0,0.1)';
                } else {
                    th.style.boxShadow = 'none';
                }
            }

            sampleInfoGroupHeader.style.position = 'sticky';
            sampleInfoGroupHeader.style.left = '0px';
            sampleInfoGroupHeader.style.zIndex = '12';

            const trs = tbody.querySelectorAll('tr');
            trs.forEach(tr => {
                const tds = tr.querySelectorAll('td');
                for (let i = 0; i < sampleInfoColSpan; i++) {
                    if (tds[i]) {
                        const td = tds[i] as HTMLElement;
                        td.style.position = 'sticky';
                        td.style.left = `${leftOffsets[i]}px`;
                        td.style.zIndex = '2';
                        if (i === sampleInfoColSpan - 1) {
                            td.style.boxShadow = 'inset -2px 0 4px -2px rgba(0,0,0,0.1)';
                        } else {
                            td.style.boxShadow = 'none';
                        }
                    }
                }
            });
        };

        const timer = setTimeout(applySticky, 50);
        window.addEventListener('resize', applySticky);
        return () => {
            clearTimeout(timer);
            window.removeEventListener('resize', applySticky);
        };
    }, [renderedColumns, gridData, zoomLevel, collapsedGroups, filters, multiFilters, viewMode]);

    return (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
            {/* Unified Toolbar & Filter Card */}
            <Card sx={{ p: 1, display: 'flex', flexDirection: 'column', gap: 1 }}>
                {/* Actions Row */}
                <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 1 }}>
                    <Box sx={{ display: 'flex', alignItems: 'center', bgcolor: 'background.paper', border: '1px solid', borderColor: 'divider', borderRadius: 1 }}>
                        <IconButton size="small" onClick={() => setZoomLevel(z => Math.max(0.5, z - 0.1))}><ZoomOutIcon fontSize="small" /></IconButton>
                        <Typography variant="body2" sx={{ minWidth: 40, textAlign: 'center', fontWeight: 'bold' }}>{Math.round(zoomLevel * 100)}%</Typography>
                        <IconButton size="small" onClick={() => setZoomLevel(z => Math.min(1.5, z + 0.1))}><ZoomInIcon fontSize="small" /></IconButton>
                    </Box>

                    <ToggleButtonGroup
                        value={viewMode}
                        exclusive
                        onChange={(_, val) => val && setViewMode(val)}
                        size="small"
                        sx={{ height: 32 }}
                    >
                        <ToggleButton value="pending" sx={{ textTransform: 'none', px: 2, fontSize: '0.75rem', fontWeight: 'bold' }}>
                            Pending Samples
                        </ToggleButton>
                        <ToggleButton value="completed" sx={{ textTransform: 'none', px: 2, fontSize: '0.75rem', fontWeight: 'bold' }}>
                            Completed Samples
                        </ToggleButton>
                    </ToggleButtonGroup>

                    <Box sx={{ display: 'flex', gap: 1.5 }}>
                        <Button
                            variant="outlined"
                            onClick={() => { setFilters({}); setMultiFilters({}); }}
                            startIcon={<FilterAltOffIcon fontSize="small" />}
                            sx={{ color: 'text.secondary', borderColor: 'divider', textTransform: 'none', py: 0.25, fontSize: '0.75rem' }}
                            size="small"
                        >
                            Clear
                        </Button>
                        <Button
                            variant="outlined"
                            onClick={(e) => setColMenuAnchor(e.currentTarget)}
                            startIcon={<ViewColumnIcon fontSize="small" />}
                            sx={{ color: 'text.secondary', borderColor: 'divider', textTransform: 'none', py: 0.25, fontSize: '0.75rem' }}
                            size="small"
                        >
                            Columns
                        </Button>
                        <Menu
                            anchorEl={colMenuAnchor}
                            open={Boolean(colMenuAnchor)}
                            onClose={() => setColMenuAnchor(null)}
                            PaperProps={{ style: { maxHeight: 400 } }}
                        >
                            {gridData?.columns.map(col => (
                                <MenuItem key={col} onClick={() => setVisibleColumns(p => ({ ...p, [col]: p[col] === false ? true : false }))} sx={{ py: 0 }}>
                                    <Checkbox size="small" checked={visibleColumns[col] !== false} />
                                    <ListItemText primary={col} primaryTypographyProps={{ fontSize: '0.85rem' }} />
                                </MenuItem>
                            ))}
                        </Menu>


                        <Button
                            variant="outlined"
                            onClick={async () => {
                                try {
                                    await api.downloadSampleTemplate();
                                } catch (e) {
                                    alert("Failed to download template.");
                                }
                            }}
                            startIcon={<DownloadIcon fontSize="small" />}
                            sx={{ color: 'text.secondary', borderColor: 'divider', textTransform: 'none', py: 0.25, fontSize: '0.75rem' }}
                            size="small"
                        >
                            Template
                        </Button>
                        <Button
                            variant="contained"
                            component="label"
                            startIcon={<UploadIcon fontSize="small" />}
                            size="small"
                            sx={{ textTransform: 'none', py: 0.25, fontSize: '0.75rem' }}
                        >
                            Import
                            <input
                                type="file"
                                accept=".xlsx, .xls"
                                onChange={handleImport}
                                style={{ display: 'none' }}
                            />
                        </Button>
                        <Button
                            variant="outlined"
                            onClick={loadData}
                            startIcon={<RefreshIcon fontSize="small" />}
                            sx={{ color: 'text.secondary', borderColor: 'divider', textTransform: 'none', py: 0.25, fontSize: '0.75rem' }}
                            size="small"
                        >
                            Refresh
                        </Button>
                        <Button
                            variant="outlined"
                            onClick={handleExport}
                            startIcon={<DownloadIcon fontSize="small" />}
                            sx={{ color: 'text.secondary', borderColor: 'divider', textTransform: 'none', py: 0.25, fontSize: '0.75rem' }}
                            size="small"
                        >
                            Export
                        </Button>
                    </Box>
                </Box>

                {/* Filters Row */}
                <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center' }}>
                    <Typography variant="caption" fontWeight="bold" color="text.secondary">Filters:</Typography>
                    {['Year', 'Month', 'Week', 'Sample Type', 'AR No.', 'Product', 'Batch No', 'Status'].map(col => {
                        // Only render the filter if the column exists in the current grid data
                        if (!gridData?.columns.includes(col)) return null;
                        return (
                            <Box key={col} sx={{ display: 'flex', flexDirection: 'row', alignItems: 'center', gap: 0.5 }}>
                                <Typography variant="caption" color="text.secondary" sx={{ fontSize: '0.65rem' }}>{col}:</Typography>
                                <input
                                    title={`Filter ${col}`}
                                    type="text"
                                    placeholder={`...`}
                                    value={filters[col] || ""}
                                    onChange={(e) => setFilters(prev => ({ ...prev, [col]: e.target.value }))}
                                    style={{
                                        width: '80px',
                                        padding: '2px 4px',
                                        fontSize: '0.75rem',
                                        border: '1px solid #cbd5e1',
                                        borderRadius: '3px',
                                        backgroundColor: '#ffffff'
                                    }}
                                />
                            </Box>
                        );
                    })}
                </Box>
            </Card>

            {/* Status Legend */}
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, px: 1.5, py: 0.5, flexWrap: 'wrap', borderTop: '1px solid', borderColor: 'divider' }}>
                <Typography variant="caption" fontWeight="bold" color="text.secondary" sx={{ mr: 0.5 }}>Legend:</Typography>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                    <Box sx={{ width: 12, height: 12, borderRadius: '2px', bgcolor: '#2563eb' }} />
                    <Typography variant="caption" sx={{ fontSize: '0.65rem' }}>Allocated</Typography>
                </Box>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                    <Box sx={{ width: 12, height: 12, borderRadius: '2px', bgcolor: '#16a34a' }} />
                    <Typography variant="caption" sx={{ fontSize: '0.65rem' }}>Completed</Typography>
                </Box>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                    <Box sx={{ width: 12, height: 12, borderRadius: '2px', bgcolor: '#dc2626' }} />
                    <Typography variant="caption" sx={{ fontSize: '0.65rem' }}>OOS / OOT / DEV</Typography>
                </Box>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                    <Box sx={{ width: 12, height: 12, borderRadius: '2px', bgcolor: '#fef9c3', border: '1px solid #e5d78a' }} />
                    <Typography variant="caption" sx={{ fontSize: '0.65rem' }}>Under Analysis</Typography>
                </Box>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                    <Box sx={{ width: 12, height: 12, borderRadius: '2px', bgcolor: '#dcfce7', border: '1px solid #86efac' }} />
                    <Typography variant="caption" sx={{ fontSize: '0.65rem' }}>Sample Completed</Typography>
                </Box>
            </Box>

            {/* Main Table Card */}
            <Card sx={{ width: '100%', overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
                {loading ? (
                    <Box sx={{ display: 'flex', justifyContent: 'center', p: 4 }}>
                        <CircularProgress size={30} />
                    </Box>
                ) : (!gridData || gridData.rows.length === 0) ? (
                    <Box sx={{ p: 2, textAlign: 'center' }}>
                        <Typography color="text.secondary" variant="body2">No data loaded.</Typography>
                    </Box>
                ) : (
                    <TableContainer ref={containerRef} sx={{ maxHeight: 'calc(100vh - 160px)' }}>
                        <Table ref={tableRef} size="small">
                            <TableHead sx={{ position: 'sticky', top: 0, zIndex: 10, bgcolor: 'background.paper', boxShadow: '0 2px 4px rgba(0,0,0,0.1)' }}>
                                <TableRow>
                                    {groupedColumns.map(g => {
                                        const isCollapsed = collapsedGroups[g.id];

                                        return (
                                            <TableCell
                                                key={g.id}
                                                colSpan={g.visibleCols.length}
                                                sx={{
                                                    backgroundColor: '#f8fafc',
                                                    textAlign: 'center',
                                                    borderBottom: '1px solid #cbd5e1',
                                                    borderRight: '1px solid #cbd5e1',
                                                    py: 0.5 * zoomLevel,
                                                    verticalAlign: 'middle'
                                                }}
                                            >
                                                <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'center', p: 0.5 }}>
                                                    <IconButton
                                                        size="small"
                                                        onClick={() => setCollapsedGroups(p => ({ ...p, [g.id]: !p[g.id] }))}
                                                        sx={{ p: 0.5, mr: 0.5 }}
                                                    >
                                                        {isCollapsed ? <AddCircleOutlineIcon fontSize="small" /> : <RemoveCircleOutlineIcon fontSize="small" />}
                                                    </IconButton>
                                                    <Typography variant="body2" sx={{ fontWeight: 'bold', fontSize: '0.75rem', fontFamily: `'Inter Condensed', 'Roboto Condensed', 'Arial Narrow', sans-serif`, letterSpacing: '-0.02em' }}>
                                                        {g.name}
                                                    </Typography>
                                                </Box>
                                            </TableCell>
                                        );
                                    })}
                                </TableRow>
                                <TableRow>
                                    {renderedColumns.map(col => {
                                        const isFilterActive = (multiFilters[col] || []).length > 0;
                                        return (
                                            <TableCell
                                                key={col}
                                                sx={{ ...getCellStyles(col, true), position: 'relative', verticalAlign: 'middle', borderRight: '1px solid #e2e8f0' }}
                                            >
                                                <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', pr: 1 }}>
                                                    <Box sx={{ fontWeight: 'bold', lineHeight: 1.15, letterSpacing: '-0.02em' }}>{col}</Box>
                                                    <IconButton
                                                        size="small"
                                                        sx={{ p: 0.1, color: isFilterActive ? 'primary.main' : 'action.active' }}
                                                        onClick={(e) => setHeaderFilterAnchor({ element: e.currentTarget, column: col })}
                                                    >
                                                        <FilterListIcon sx={{ fontSize: '0.85rem' }} />
                                                    </IconButton>
                                                </Box>

                                            </TableCell>
                                        )
                                    })}
                                </TableRow>
                            </TableHead>
                            <TableBody>
                                {filteredRows.map(row => {
                                    const rowStatus = row.data["Status"]?.value;
                                    let rowBg = 'inherit';
                                    if (rowStatus === 'Under analysis') rowBg = '#fef9c3'; // Yellow (darker)
                                    if (rowStatus === 'Completed') rowBg = '#dcfce7'; // Green (darker)


                                    return (
                                        <TableRow
                                            hover
                                            key={row.id}
                                            sx={{
                                                backgroundColor: rowBg,
                                                '&:hover': { backgroundColor: `${rowBg === 'inherit' ? '' : rowBg} !important`, filter: rowBg !== 'inherit' ? 'brightness(0.95)' : 'none' }
                                            }}
                                        >
                                            {renderedColumns.map(col => {
                                                const cell = row.data[col];
                                                const meta = cell?.meta;
                                                const isFlagged = meta?.flag;

                                                let cellColor = 'inherit';
                                                if (isFlagged === 'OOS' || isFlagged === 'OOT' || isFlagged === 'DEV') cellColor = '#dc2626'; // Red
                                                else if (meta?.status === 'completed') cellColor = '#16a34a'; // Green
                                                else if (meta?.status === 'allocated') cellColor = '#2563eb'; // Blue

                                                const isCellSelected = selectedCellSet.has(`${row.id}::${col}`);

                                                let displayValue = cell?.value || "";
                                                if (displayValue && typeof displayValue === 'string' && /^\d{4}-\d{2}-\d{2}(T.*)?$/.test(displayValue)) {
                                                    const datePart = displayValue.split('T')[0];
                                                    const [year, month, day] = datePart.split('-');
                                                    displayValue = `${day}-${month}-${year.substring(2)}`;
                                                }

                                                return (
                                                    <TableCell
                                                        key={col}
                                                        title={meta?.analyst ? `Allocated to: ${meta.analyst}` : undefined}
                                                        onMouseDown={meta ? (e) => handleCellMouseDown(e, row.id, col) : undefined}
                                                        onMouseEnter={meta ? (e) => handleCellMouseEnter(e, row.id, col) : undefined}
                                                        onContextMenu={meta ? (e) => handleContextMenu(e, row.id, col) : undefined}
                                                        sx={{
                                                            ...getCellStyles(col, false, rowBg),
                                                            color: cellColor,
                                                            fontWeight: isFlagged ? 700 : (cellColor !== 'inherit' ? 600 : 400),
                                                            cursor: meta ? 'cell' : 'default',
                                                            backgroundColor: isCellSelected ? '#e0e7ff' : getCellStyles(col, false, rowBg).backgroundColor,
                                                            transition: 'background-color 0.1s',
                                                            userSelect: 'none'
                                                        }}
                                                    >
                                                        {displayValue}
                                                    </TableCell>
                                                );
                                            })}
                                        </TableRow>
                                    );
                                })}
                            </TableBody>
                        </Table>
                    </TableContainer>
                )}
            </Card>



            <ContextMenu
                position={menuPos}
                onClose={() => setMenuPos(null)}
                isAllocated={getSelectedTests().some(t => t.status !== "unallocated")}
                hasFlag={getSelectedTests().some(t => !!t.flag)}
                hypoCount={getSelectedTests()[0]?.hypo_count ?? 0}
                retestCount={getSelectedTests()[0]?.retest_count ?? 0}
                disableEdit={getSelectedSampleIds().length !== 1}
                onAllocate={() => {
                    setMenuPos(null);
                    setAllocDialogOpen(true);
                }}
                onEdit={() => {
                    setMenuPos(null);
                    setEditDialogOpen(true);
                }}
                onStage={(type) => {
                    setMenuPos(null);
                    setStageDialogType(type);
                    setStageDialogOpen(true);
                }}
                onComplete={() => { setMenuPos(null); handleComplete(); }}
                onFlag={(type) => { setMenuPos(null); handleFlag(type); }}
                onOutsideLab={() => { setMenuPos(null); handleOutsideLab(); }}
            />

            <AllocationDialog
                open={allocDialogOpen}
                onClose={() => setAllocDialogOpen(false)}
                onConfirm={handleAllocate}
            />

            <AllocationDialog
                open={stageDialogOpen}
                onClose={() => setStageDialogOpen(false)}
                onConfirm={handleStageConfirm}
                title={stageDialogType === 'hypo' ? 'Add Hypothesis' : 'Add Retest'}
            />

            <EditDialog
                open={editDialogOpen}
                sample={getSelectedSampleForEdit()}
                onClose={() => setEditDialogOpen(false)}
                onConfirm={handleSaveEdit}
            />

            <Dialog open={importResult.open} onClose={() => setImportResult(prev => ({ ...prev, open: false }))} maxWidth="xs" fullWidth>
                <DialogTitle>Import Successful</DialogTitle>
                <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
                    <Typography><strong>new samples appended:</strong> {importResult.newCount}</Typography>
                    <Typography><strong>existing samples updated:</strong> {importResult.updatedCount}</Typography>
                </DialogContent>
                <DialogActions>
                    <Button onClick={() => setImportResult(prev => ({ ...prev, open: false }))} variant="contained" size="small">OK</Button>
                </DialogActions>
            </Dialog>

            <Menu
                anchorEl={headerFilterAnchor?.element}
                open={Boolean(headerFilterAnchor)}
                onClose={() => setHeaderFilterAnchor(null)}
                PaperProps={{ style: { maxHeight: 300, width: 220 } }}
            >
                <Box sx={{ p: 1, borderBottom: '1px solid #e0e0e0', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <Typography variant="caption" fontWeight="bold">Filter {headerFilterAnchor?.column}</Typography>
                    <Button size="small" sx={{ fontSize: '0.7rem' }} onClick={() => {
                        if (headerFilterAnchor) {
                            setMultiFilters(p => ({ ...p, [headerFilterAnchor.column]: [] }));
                        }
                    }}>Clear</Button>
                </Box>
                {uniqueValuesForActiveColumn.map(val => (
                    <MenuItem key={val} sx={{ py: 0 }} onClick={() => toggleMultiFilter(headerFilterAnchor!.column, val)}>
                        <Checkbox size="small" checked={(multiFilters[headerFilterAnchor!.column] || []).includes(val)} />
                        <ListItemText primary={val} primaryTypographyProps={{ fontSize: '0.8rem', noWrap: true }} />
                    </MenuItem>
                ))}
            </Menu>
        </Box>
    );
};
