import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { Box, Card, Typography, CircularProgress, Button, Grid, Chip, Stack, TextField, Table, TableBody, TableCell, TableContainer, TableHead, TableRow } from '@mui/material';
import PlayArrowIcon from '@mui/icons-material/PlayArrow';
import PauseIcon from '@mui/icons-material/Pause';
import ReplyIcon from '@mui/icons-material/Reply';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import { AllocationDialog } from './AllocationDialog';

import ArrowBackIcon from '@mui/icons-material/ArrowBack';

const AnalystCardView = ({ fixedAnalyst, readOnly = false, onBack }: { fixedAnalyst: string, readOnly?: boolean, onBack?: () => void }) => {
    const [allocations, setAllocations] = useState<any[]>([]);
    const [samples, setSamples] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);

    const loadData = async () => {
        try {
            setLoading(true);
            const data = await api.getAnalytics(fixedAnalyst);
            setAllocations(data.allocations || []);
            setSamples(data.samples || []);
        } catch (e) {
            console.error(e);
            alert("Failed to load analyst dashboard.");
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        loadData();
    }, []);

    const activeTests = allocations.filter(a => a.status === 'allocated' || a.status === 'in_progress' || a.status === 'paused');

    // Group active tests by (product_name, test_name, planned_date)
    const groupedActiveTests: Record<string, { tests: any[], sample: any, samples: any[], status: string, total_time: number }> = {};
    activeTests.forEach(test => {
        const sample = samples.find(s => s.id === test.sample_id);
        const prod = sample?.product_name || "Unknown";
        const planned = test.planned_date || "Not set";
        const key = `${prod}|${test.test_name}|${planned}`;
        
        if (!groupedActiveTests[key]) {
            groupedActiveTests[key] = { tests: [], sample, samples: [], status: test.status, total_time: 0 };
        }
        groupedActiveTests[key].tests.push(test);
        groupedActiveTests[key].samples.push(sample);
        groupedActiveTests[key].total_time += test.total_time_seconds || 0;
        
        // If any test in the group is running, the group is considered running
        if (test.status === 'in_progress') groupedActiveTests[key].status = 'in_progress';
        else if (test.status === 'paused' && groupedActiveTests[key].status !== 'in_progress') groupedActiveTests[key].status = 'paused';
    });

    const groupedArray = Object.values(groupedActiveTests);

    const performGroupAction = async (testIds: number[], action: 'start' | 'pause' | 'handover') => {
        try {
            // Sequential API calls to avoid spamming the DB too heavily
            for (const id of testIds) {
                await api.performTestAction(id, action);
            }
            await loadData();
        } catch (e: any) {
            alert(e.response?.data?.detail || `Failed to ${action} test`);
        }
    };

    const handleGroupComplete = async (testIds: number[]) => {
        try {
            await api.completeTests(testIds);
            await loadData();
        } catch (e: any) {
            alert(e.response?.data?.detail || "Failed to complete test");
        }
    };

    const [handoverDialogOpen, setHandoverDialogOpen] = useState(false);
    const [handoverTestIds, setHandoverTestIds] = useState<number[]>([]);

    const handleHandoverClick = (testIds: number[]) => {
        setHandoverTestIds(testIds);
        setHandoverDialogOpen(true);
    };

    const handleHandoverConfirm = async (analyst: string, date: string, note?: string) => {
        try {
            for (const id of handoverTestIds) {
                await api.performTestAction(id, 'handover', analyst, date, note);
            }
            await loadData();
            setHandoverDialogOpen(false);
        } catch (e: any) {
            alert(e.response?.data?.detail || "Failed to handover test");
        }
    };

    return (
        <Box sx={{ p: 3 }}>
            <AllocationDialog 
                open={handoverDialogOpen} 
                onClose={() => setHandoverDialogOpen(false)} 
                onConfirm={handleHandoverConfirm} 
                title="Handover Tests"
                showNote={true}
            />
            <Box sx={{ display: 'flex', alignItems: 'center', mb: 3 }}>
                {onBack && (
                    <Button startIcon={<ArrowBackIcon />} onClick={onBack} sx={{ mr: 2 }}>
                        Back to Matrix
                    </Button>
                )}
                <Typography variant="h5" fontWeight="bold" color="primary.main">
                    {readOnly ? `Live Progress: ${fixedAnalyst}` : `My Allocations: ${fixedAnalyst}`}
                </Typography>
            </Box>

            {loading ? (
                <CircularProgress />
            ) : groupedArray.length === 0 ? (
                <Typography color="text.secondary">No active work allocated to you right now.</Typography>
            ) : (
                <Grid container spacing={3}>
                    {groupedArray.map((group, idx) => {
                        const { sample, samples: grpSamples, tests, status, total_time } = group;
                        const isRunning = status === 'in_progress';
                        const testIds = tests.map(t => t.id);
                        const testName = tests[0].test_name;
                        let plannedDate = tests[0].planned_date || "Not set";
                        if (/^\d{4}-\d{2}-\d{2}$/.test(plannedDate)) {
                            const [y, m, d] = plannedDate.split('-');
                            plannedDate = `${d}-${m}-${y.slice(-2)}`;
                        }

                        const batchCount = tests.length;
                        const batchText = batchCount === 1 ? "batch" : "batches";
                        const batchesList = Array.from(new Set(grpSamples.map(s => s?.batch_no).filter(Boolean))).join(", ") || "Unknown";
                        const arList = Array.from(new Set(grpSamples.map(s => s?.ar_number).filter(Boolean))).join(", ") || "Unknown";
                        const sampleType = sample?.sample_type || "Unknown";
                        const handoverNotes = tests[0].handover_notes;

                        return (
                            <Grid item xs={12} md={6} lg={4} key={idx}>
                                <Card sx={{ p: 3, borderLeft: '6px solid', borderColor: isRunning ? 'success.main' : (status === 'paused' ? 'warning.main' : 'primary.main'), boxShadow: 4, display: 'flex', flexDirection: 'column', gap: 2 }}>

                                    <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                        <Typography variant="h6" fontWeight="bold">{testName} ({batchCount} {batchText})</Typography>
                                        <Chip
                                            label={status.toUpperCase()}
                                            color={isRunning ? "success" : (status === 'paused' ? "warning" : "primary")}
                                            size="small"
                                            variant={isRunning ? "filled" : "outlined"}
                                        />
                                    </Box>

                                    <Typography variant="body2" color="text.secondary">
                                        <strong>Product:</strong> {sample?.product_name || "Unknown"} <br />
                                        <strong>Sample Type:</strong> {sampleType} <br />
                                        <strong>Batch No:</strong> {batchesList} <br />
                                        <strong>AR No:</strong> {arList} <br />
                                        <strong>Planned Date:</strong> {plannedDate}
                                    </Typography>

                                    {handoverNotes && (
                                        <Box sx={{ bgcolor: 'grey.100', p: 1, borderRadius: 1, borderLeft: '3px solid', borderColor: 'grey.400' }}>
                                            <Typography variant="caption" color="text.secondary" fontWeight="bold">Handover Notes:</Typography>
                                            <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap', fontSize: '0.8rem' }}>
                                                {handoverNotes}
                                            </Typography>
                                        </Box>
                                    )}

                                    {total_time > 0 && (
                                        <Typography variant="body2" color="warning.dark" sx={{ bgcolor: 'warning.light', p: 1, borderRadius: 1 }}>
                                            <strong>Accumulated Time:</strong> {Math.floor(total_time / 60)} minutes
                                        </Typography>
                                    )}

                                    {!readOnly && (
                                        <Stack direction="row" spacing={1} mt="auto" pt={2} borderTop="1px solid #eee">
                                            {!isRunning && (
                                                <Button variant="contained" color="success" size="small" startIcon={<PlayArrowIcon />} onClick={() => performGroupAction(testIds, 'start')} fullWidth>
                                                    Start
                                                </Button>
                                            )}
                                            {isRunning && (
                                                <Button variant="contained" color="warning" size="small" startIcon={<PauseIcon />} onClick={() => performGroupAction(testIds, 'pause')} fullWidth>
                                                    Pause
                                                </Button>
                                            )}
                                            {isRunning && (
                                                <Button variant="outlined" color="primary" size="small" startIcon={<CheckCircleIcon />} onClick={() => handleGroupComplete(testIds)} fullWidth>
                                                    Complete
                                                </Button>
                                            )}
                                            {(status === 'paused' || isRunning) && (
                                                <Button variant="outlined" color="error" size="small" startIcon={<ReplyIcon />} onClick={() => handleHandoverClick(testIds)} fullWidth>
                                                    Handover
                                                </Button>
                                            )}
                                        </Stack>
                                    )}
                                </Card>
                            </Grid>
                        );
                    })}
                </Grid>
            )}
        </Box>
    );
};

const PlannerMatrixView = () => {
    const [columns, setColumns] = useState<string[]>([]);
    const [rows, setRows] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);

    const [selectedAnalyst, setSelectedAnalyst] = useState<string | null>(null);

    const [startDate, setStartDate] = useState(() => {
        const d = new Date();
        d.setDate(d.getDate() - 7);
        return d.toISOString().split('T')[0];
    });

    const [endDate, setEndDate] = useState(() => {
        const d = new Date();
        d.setDate(d.getDate() + 7);
        return d.toISOString().split('T')[0];
    });

    const loadData = async () => {
        try {
            setLoading(true);
            const data = await api.getAllocationMatrix(startDate, endDate);
            setColumns(data.columns || []);
            setRows(data.rows || []);
        } catch (e) {
            console.error(e);
            alert("Failed to load allocation matrix");
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        loadData();
    }, []);

    const exportExcelMock = () => {
        alert("Export to Excel placeholder (use the standard Export button from Planner Tab)");
    };

    if (selectedAnalyst) {
        return <AnalystCardView fixedAnalyst={selectedAnalyst} readOnly={true} onBack={() => setSelectedAnalyst(null)} />;
    }

    return (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
            <Card sx={{ p: 2, display: 'flex', alignItems: 'center', gap: 2, flexWrap: 'wrap' }}>
                <TextField label="From" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} size="small" InputLabelProps={{ shrink: true }} />
                <TextField label="To" type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} size="small" InputLabelProps={{ shrink: true }} />
                <Button variant="contained" onClick={loadData}>Show allocation</Button>
                <Box sx={{ flexGrow: 1 }} />
                <Button variant="outlined" onClick={exportExcelMock}>Export to Excel</Button>
            </Card>

            <Card sx={{ width: '100%', overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
                {loading ? (
                    <Box sx={{ display: 'flex', justifyContent: 'center', p: 8 }}><CircularProgress /></Box>
                ) : columns.length === 0 ? (
                    <Box sx={{ p: 4, textAlign: 'center' }}><Typography color="text.secondary">No allocations found in this date range.</Typography></Box>
                ) : (
                    <TableContainer sx={{ maxHeight: 'calc(100vh - 200px)' }}>
                        <Table stickyHeader size="small" sx={{ minWidth: 650 }}>
                            <TableHead>
                                <TableRow>
                                    <TableCell sx={{ fontWeight: 'bold', minWidth: 150, backgroundColor: '#f8fafc', borderRight: '1px solid #e2e8f0', position: 'sticky', left: 0, zIndex: 3 }}>Analyst</TableCell>
                                    {columns.map(col => {
                                        let displayCol = col;
                                        if (/^\d{4}-\d{2}-\d{2}$/.test(col)) {
                                            const [y, m, d] = col.split('-');
                                            displayCol = `${d}-${m}-${y.slice(-2)}`;
                                        }
                                        return (
                                        <TableCell key={col} sx={{ fontWeight: 'bold', minWidth: 200, backgroundColor: '#f8fafc', borderRight: '1px solid #e2e8f0', textAlign: 'center' }}>
                                            {displayCol}
                                        </TableCell>
                                    )})}
                                </TableRow>
                            </TableHead>
                            <TableBody>
                                {rows.map((row, idx) => (
                                    <TableRow key={idx} hover sx={{ '&:last-child td, &:last-child th': { border: 0 } }}>
                                        <TableCell component="th" scope="row" sx={{ fontWeight: 'bold', borderRight: '1px solid #e2e8f0', position: 'sticky', left: 0, zIndex: 1, backgroundColor: '#fff' }}>
                                            <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                                                <span>{row.analyst}</span>
                                                <Button size="small" variant="outlined" onClick={() => setSelectedAnalyst(row.analyst)} sx={{ minWidth: 0, p: '2px 6px', fontSize: '0.65rem', ml: 1 }}>
                                                    Live Dash
                                                </Button>
                                            </Box>
                                        </TableCell>
                                        {columns.map(col => {
                                            const cellText = row.dates[col] || "";
                                            const items = cellText.split('\n').filter((item: string) => item.trim() !== '');
                                            return (
                                                <TableCell key={col} sx={{ verticalAlign: 'top', borderRight: '1px solid #e2e8f0' }}>
                                                    <Stack spacing={0.5}>
                                                        {items.map((item: string, i: number) => {
                                                            let bgcolor = '#f8fafc';
                                                            let color = 'text.primary';
                                                            let border = '1px solid #e2e8f0';
                                                            
                                                            if (item.includes('[RUNNING]')) {
                                                                bgcolor = '#dcfce7'; // green
                                                                color = '#166534';
                                                                border = '1px solid #bbf7d0';
                                                            } else if (item.includes('[PAUSED]')) {
                                                                bgcolor = '#fef9c3'; // yellow
                                                                color = '#854d0e';
                                                                border = '1px solid #fef08a';
                                                            } else if (item.includes('[COMPLETED]')) {
                                                                bgcolor = '#e0f2fe'; // blue
                                                                color = '#075985';
                                                                border = '1px solid #bae6fd';
                                                            }

                                                            return (
                                                                <Box key={i} sx={{ 
                                                                    p: 0.5, 
                                                                    borderRadius: 1, 
                                                                    fontSize: '0.75rem', 
                                                                    bgcolor, 
                                                                    color, 
                                                                    border,
                                                                    whiteSpace: 'normal',
                                                                    wordBreak: 'break-word',
                                                                    lineHeight: 1.2
                                                                }}>
                                                                    {item}
                                                                </Box>
                                                            );
                                                        })}
                                                    </Stack>
                                                </TableCell>
                                            );
                                        })}
                                    </TableRow>
                                ))}
                            </TableBody>
                        </Table>
                    </TableContainer>
                )}
            </Card>
        </Box>
    );
};

export const AllocationMatrixTab: React.FC<{ fixedAnalyst?: string }> = ({ fixedAnalyst }) => {
    if (fixedAnalyst) {
        return <AnalystCardView fixedAnalyst={fixedAnalyst} />;
    }
    return <PlannerMatrixView />;
};
