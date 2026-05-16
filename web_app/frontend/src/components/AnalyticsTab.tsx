import { useEffect, useState, useMemo } from 'react';
import { api } from '../api';
import { 
    Box, Card, Typography, CircularProgress, Divider, Grid, 
    Paper, Tabs, Tab, Table, TableBody, TableCell, TableContainer, 
    TableHead, TableRow, useTheme
} from '@mui/material';
import { 
    PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, 
    CartesianGrid, Tooltip, Legend, ResponsiveContainer 
} from 'recharts';

interface AnalyticsTabProps {
    fixedAnalyst?: string;
}

export const AnalyticsTab: React.FC<AnalyticsTabProps> = ({ fixedAnalyst }) => {
    const [data, setData] = useState<any>(null);
    const [predData, setPredData] = useState<any>(null);
    const [reportTab, setReportTab] = useState(0);
    const [month, setMonth] = useState('');
    const [sampleType, setSampleType] = useState('');
    const [availableTypes, setAvailableTypes] = useState<string[]>([]);
    const theme = useTheme();

    useEffect(() => {
        // Fetch unique sample types for filter
        api.getSamples().then(samples => {
            const types = Array.from(new Set(samples.map(s => s.sample_type).filter(Boolean))) as string[];
            setAvailableTypes(types.sort());
        });
    }, []);

    useEffect(() => {
        api.getAnalytics(fixedAnalyst, month, sampleType).then(setData).catch(console.error);
        api.getCompletionPrediction().then(setPredData).catch(console.error);
    }, [fixedAnalyst, month, sampleType]);

    const COLORS = [theme.palette.primary.main, theme.palette.secondary.main, theme.palette.success.main, theme.palette.warning.main, theme.palette.error.main, '#8884d8', '#82ca9d', '#ffc658'];

    const statusData = useMemo(() => {
        if (!data) return [];
        return Object.entries(data.status_counts).map(([name, value]) => ({ name, value }));
    }, [data]);

    const workloadData = useMemo(() => {
        if (!data) return [];
        return Object.entries(data.workload).map(([name, value]) => ({ name, value }));
    }, [data]);

    const avgTimeTestData = useMemo(() => {
        if (!data) return [];
        return Object.entries(data.avg_time_by_test).map(([name, value]) => ({ 
            name, 
            value: Number((value as number).toFixed(2)) 
        })).sort((a, b) => b.value - a.value).slice(0, 10); // Top 10 longest tests
    }, [data]);

    const eventData = useMemo(() => {
        if (!data) return [];
        return Object.entries(data.event_counts).map(([name, value]) => ({ name, value: value as number })).filter(d => d.value > 0);
    }, [data]);

    if (!data) return (
        <Box sx={{ display: 'flex', justifyContent: 'center', p: 8 }}>
            <CircularProgress />
        </Box>
    );

    return (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 4, p: 1 }}>
            {/* Filters Bar */}
            <Paper sx={{ p: 2, display: 'flex', gap: 2, alignItems: 'center', flexWrap: 'wrap' }}>
                <Typography variant="subtitle2" fontWeight="bold">Filters:</Typography>
                <input 
                    type="month" 
                    value={month} 
                    onChange={(e) => setMonth(e.target.value)}
                    style={{ 
                        padding: '8px', 
                        borderRadius: '4px', 
                        border: `1px solid ${theme.palette.divider}`,
                        fontFamily: 'inherit'
                    }}
                />
                <select 
                    value={sampleType} 
                    onChange={(e) => setSampleType(e.target.value)}
                    style={{ 
                        padding: '8px', 
                        borderRadius: '4px', 
                        border: `1px solid ${theme.palette.divider}`,
                        fontFamily: 'inherit',
                        minWidth: '150px'
                    }}
                >
                    <option value="">All Sample Types</option>
                    {availableTypes.map(t => (
                        <option key={t} value={t}>{t}</option>
                    ))}
                </select>
                {(month || sampleType) && (
                    <Typography 
                        variant="caption" 
                        color="primary" 
                        sx={{ cursor: 'pointer', textDecoration: 'underline' }}
                        onClick={() => { setMonth(''); setSampleType(''); }}
                    >
                        Clear Filters
                    </Typography>
                )}
            </Paper>

            {/* Top KPIs */}
            <Grid container spacing={3}>
                <Grid item xs={12} sm={6} md={3}>
                    <Card sx={{ p: 2, textAlign: 'center', background: `linear-gradient(135deg, ${theme.palette.primary.light} 0%, ${theme.palette.primary.main} 100%)`, color: 'white' }}>
                        <Typography variant="overline" sx={{ opacity: 0.8, fontWeight: 'bold' }}>Total Samples</Typography>
                        <Typography variant="h3" sx={{ fontWeight: 900 }}>{data.total_samples}</Typography>
                    </Card>
                </Grid>
                <Grid item xs={12} sm={6} md={3}>
                    <Card sx={{ p: 2, textAlign: 'center', border: `1px solid ${theme.palette.success.main}` }}>
                        <Typography variant="overline" color="text.secondary" sx={{ fontWeight: 'bold' }}>OTIF Hits</Typography>
                        <Typography variant="h3" color="success.main" sx={{ fontWeight: 900 }}>{data.otif.HIT}</Typography>
                        <Typography variant="caption" color="text.secondary">{(data.otif.HIT + data.otif.MISS) > 0 ? ((data.otif.HIT / (data.otif.HIT + data.otif.MISS)) * 100).toFixed(1) : 0}% Success Rate</Typography>
                    </Card>
                </Grid>
                <Grid item xs={12} sm={6} md={3}>
                    <Card sx={{ p: 2, textAlign: 'center', border: `1px solid ${theme.palette.error.main}` }}>
                        <Typography variant="overline" color="text.secondary" sx={{ fontWeight: 'bold' }}>OTIF Misses</Typography>
                        <Typography variant="h3" color="error.main" sx={{ fontWeight: 900 }}>{data.otif.MISS}</Typography>
                    </Card>
                </Grid>
                <Grid item xs={12} sm={6} md={3}>
                    <Card sx={{ p: 2, textAlign: 'center', border: `1px solid ${theme.palette.warning.main}` }}>
                        <Typography variant="overline" color="text.secondary" sx={{ fontWeight: 'bold' }}>Total Events (OOS/OOT)</Typography>
                        <Typography variant="h3" color="warning.main" sx={{ fontWeight: 900 }}>{data.event_counts.OOS + data.event_counts.OOT + data.event_counts.DEV}</Typography>
                    </Card>
                </Grid>
            </Grid>

            {/* Charts Row 1 */}
            <Grid container spacing={3}>
                <Grid item xs={12} md={6}>
                    <Paper sx={{ p: 3, height: 400 }}>
                        <Typography variant="h6" fontWeight="bold" gutterBottom>Sample Status Distribution</Typography>
                        <Divider sx={{ mb: 2 }} />
                        <ResponsiveContainer width="100%" height="90%">
                            <PieChart>
                                <Pie
                                    data={statusData}
                                    cx="50%"
                                    cy="50%"
                                    innerRadius={60}
                                    outerRadius={100}
                                    paddingAngle={5}
                                    dataKey="value"
                                    label={({ name, percent }) => `${name} ${(percent ? percent * 100 : 0).toFixed(0)}%`}
                                >
                                    {statusData.map((_entry, index) => (
                                        <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                                    ))}
                                </Pie>
                                <Tooltip />
                                <Legend />
                            </PieChart>
                        </ResponsiveContainer>
                    </Paper>
                </Grid>
                <Grid item xs={12} md={6}>
                    <Paper sx={{ p: 3, height: 400 }}>
                        <Typography variant="h6" fontWeight="bold" gutterBottom>Workload by Analyst (Pending)</Typography>
                        <Divider sx={{ mb: 2 }} />
                        <ResponsiveContainer width="100%" height="90%">
                            <BarChart data={workloadData} layout="vertical" margin={{ left: 20, right: 30, bottom: 20 }}>
                                <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                                <XAxis type="number" label={{ value: 'Number of Allocations', position: 'insideBottom', offset: -10 }} />
                                <YAxis dataKey="name" type="category" width={100} />
                                <Tooltip />
                                <Bar dataKey="value" name="Allocations" fill={theme.palette.primary.main} radius={[0, 4, 4, 0]} />
                            </BarChart>
                        </ResponsiveContainer>
                    </Paper>
                </Grid>
            </Grid>


            {/* Charts Row 2 */}
            <Grid container spacing={3}>
                <Grid item xs={12} md={8}>
                    <Paper sx={{ p: 3, height: 450 }}>
                        <Typography variant="h6" fontWeight="bold" gutterBottom>Avg. Analysis Time by Test (Hours)</Typography>
                        <Divider sx={{ mb: 2 }} />
                        <ResponsiveContainer width="100%" height="90%">
                            <BarChart data={avgTimeTestData}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                <XAxis dataKey="name" angle={-45} textAnchor="end" height={100} interval={0} fontSize={10} />
                                <YAxis label={{ value: 'Hours', angle: -90, position: 'insideLeft' }} />
                                <Tooltip formatter={(value) => `${value} hrs`} />
                                <Bar dataKey="value" name="Avg Time" fill={theme.palette.secondary.main} radius={[4, 4, 0, 0]} />
                            </BarChart>
                        </ResponsiveContainer>
                    </Paper>
                </Grid>
                <Grid item xs={12} md={4}>
                    <Paper sx={{ p: 3, height: 450 }}>
                        <Typography variant="h6" fontWeight="bold" gutterBottom>Event Summary</Typography>
                        <Divider sx={{ mb: 2 }} />
                        {eventData.length > 0 ? (
                            <ResponsiveContainer width="100%" height="90%">
                                <PieChart>
                                    <Pie
                                        data={eventData}
                                        cx="50%"
                                        cy="50%"
                                        outerRadius={80}
                                        dataKey="value"
                                        label
                                    >
                                        {eventData.map((entry, index) => (
                                            <Cell key={`cell-${index}`} fill={entry.name === 'OOS' ? theme.palette.error.main : entry.name === 'OOT' ? theme.palette.warning.main : theme.palette.info.main} />
                                        ))}
                                    </Pie>
                                    <Tooltip />
                                    <Legend />
                                </PieChart>
                            </ResponsiveContainer>
                        ) : (
                            <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%' }}>
                                <Typography color="text.secondary">No events recorded</Typography>
                            </Box>
                        )}
                    </Paper>
                </Grid>
            </Grid>

            {/* Predictive Analytics Section */}
            {predData && predData.predictions_by_category && (
                <Paper sx={{ p: 3, mt: 2 }}>
                    <Typography variant="h6" fontWeight="bold" gutterBottom>Predictive Completion Rate</Typography>
                    <Divider sx={{ mb: 2 }} />
                    <Grid container spacing={3}>
                        <Grid item xs={12} md={6}>
                            <ResponsiveContainer width="100%" height={300}>
                                <BarChart data={predData.predictions_by_category}>
                                    <CartesianGrid strokeDasharray="3 3" />
                                    <XAxis dataKey="category" />
                                    <YAxis label={{ value: 'Hours', angle: -90, position: 'insideLeft' }} />
                                    <Tooltip />
                                    <Legend />
                                    <Bar dataKey="required_hours" name="Required (Pending)" fill={theme.palette.error.main} />
                                    <Bar dataKey="available_hours_until_deadline" name="Available Capacity" fill={theme.palette.success.main} />
                                </BarChart>
                            </ResponsiveContainer>
                        </Grid>
                        <Grid item xs={12} md={6}>
                            <TableContainer sx={{ maxHeight: 300 }}>
                                <Table size="small" stickyHeader>
                                    <TableHead>
                                        <TableRow>
                                            <TableCell sx={{ fontWeight: 'bold', bgcolor: 'action.hover' }}>Category</TableCell>
                                            <TableCell sx={{ fontWeight: 'bold', bgcolor: 'action.hover' }}>Deadline</TableCell>
                                            <TableCell sx={{ fontWeight: 'bold', bgcolor: 'action.hover' }}>Status</TableCell>
                                            <TableCell align="right" sx={{ fontWeight: 'bold', bgcolor: 'action.hover' }}>At Risk</TableCell>
                                        </TableRow>
                                    </TableHead>
                                    <TableBody>
                                        {predData.predictions_by_category.map((cat: any) => (
                                            <TableRow key={cat.category}>
                                                <TableCell>{cat.category}</TableCell>
                                                <TableCell>{cat.deadline}</TableCell>
                                                <TableCell>
                                                    <Typography variant="body2" sx={{ color: cat.status === 'On Track' ? 'success.main' : 'error.main', fontWeight: 'bold' }}>
                                                        {cat.status}
                                                    </Typography>
                                                </TableCell>
                                                <TableCell align="right">{cat.at_risk_samples}</TableCell>
                                            </TableRow>
                                        ))}
                                    </TableBody>
                                </Table>
                            </TableContainer>
                        </Grid>
                    </Grid>
                    
                    {predData.high_risk_samples && predData.high_risk_samples.length > 0 && (
                        <Box sx={{ mt: 3 }}>
                            <Typography variant="subtitle1" fontWeight="bold" color="error.main" gutterBottom>High Risk Samples (Cannot be completed with current capacity)</Typography>
                            <TableContainer sx={{ maxHeight: 250 }}>
                                <Table size="small" stickyHeader>
                                    <TableHead>
                                        <TableRow>
                                            <TableCell sx={{ fontWeight: 'bold', bgcolor: '#fee2e2' }}>AR Number</TableCell>
                                            <TableCell sx={{ fontWeight: 'bold', bgcolor: '#fee2e2' }}>Product</TableCell>
                                            <TableCell sx={{ fontWeight: 'bold', bgcolor: '#fee2e2' }}>Type</TableCell>
                                            <TableCell sx={{ fontWeight: 'bold', bgcolor: '#fee2e2' }}>Deadline</TableCell>
                                            <TableCell align="right" sx={{ fontWeight: 'bold', bgcolor: '#fee2e2' }}>Required Hrs</TableCell>
                                        </TableRow>
                                    </TableHead>
                                    <TableBody>
                                        {predData.high_risk_samples.map((s: any, i: number) => (
                                            <TableRow key={i} hover>
                                                <TableCell>{s.ar_number}</TableCell>
                                                <TableCell>{s.product_name}</TableCell>
                                                <TableCell>{s.sample_type}</TableCell>
                                                <TableCell>{s.deadline}</TableCell>
                                                <TableCell align="right">{s.required_hours}</TableCell>
                                            </TableRow>
                                        ))}
                                    </TableBody>
                                </Table>
                            </TableContainer>
                        </Box>
                    )}
                </Paper>
            )}

            {/* Detailed Reports Section */}
            <Paper sx={{ width: '100%' }}>
                <Box sx={{ borderBottom: 1, borderColor: 'divider', px: 2, pt: 2 }}>
                    <Typography variant="h6" fontWeight="bold">Detailed Reports</Typography>
                    <Tabs value={reportTab} onChange={(_, v) => setReportTab(v)} sx={{ mt: 1 }}>
                        <Tab label="By Product" />
                        <Tab label="By Analyst Performance" />
                        <Tab label="Events Log" />
                    </Tabs>
                </Box>
                
                <Box sx={{ p: 2 }}>
                    {reportTab === 0 && (
                        <TableContainer>
                            <Table size="small">
                                <TableHead sx={{ bgcolor: 'action.hover' }}>
                                    <TableRow>
                                        <TableCell sx={{ fontWeight: 'bold' }}>Product Name</TableCell>
                                        <TableCell align="right" sx={{ fontWeight: 'bold' }}>Total Samples</TableCell>
                                    </TableRow>
                                </TableHead>
                                <TableBody>
                                    {Object.entries(data.product_counts).sort((a: any, b: any) => b[1] - a[1]).map(([name, count]) => (
                                        <TableRow key={name} hover>
                                            <TableCell>{name as string}</TableCell>
                                            <TableCell align="right">{count as number}</TableCell>
                                        </TableRow>
                                    ))}
                                </TableBody>
                            </Table>
                        </TableContainer>
                    )}

                    {reportTab === 1 && (
                        <TableContainer>
                            <Table size="small">
                                <TableHead sx={{ bgcolor: 'action.hover' }}>
                                    <TableRow>
                                        <TableCell sx={{ fontWeight: 'bold' }}>Analyst</TableCell>
                                        <TableCell align="right" sx={{ fontWeight: 'bold' }}>Avg Time / Test (Hrs)</TableCell>
                                    </TableRow>
                                </TableHead>
                                <TableBody>
                                    {Object.entries(data.avg_time_by_analyst).sort((a: any, b: any) => a[1] - b[1]).map(([name, time]) => (
                                        <TableRow key={name} hover>
                                            <TableCell>{name as string}</TableCell>
                                            <TableCell align="right">{(time as number).toFixed(2)}</TableCell>
                                        </TableRow>
                                    ))}
                                </TableBody>
                            </Table>
                        </TableContainer>
                    )}

                    {reportTab === 2 && (
                        <TableContainer>
                            <Table size="small">
                                <TableHead sx={{ bgcolor: 'action.hover' }}>
                                    <TableRow>
                                        <TableCell sx={{ fontWeight: 'bold' }}>Sample Key</TableCell>
                                        <TableCell sx={{ fontWeight: 'bold' }}>Test Name</TableCell>
                                        <TableCell sx={{ fontWeight: 'bold' }}>Analyst</TableCell>
                                        <TableCell sx={{ fontWeight: 'bold' }}>Event Type</TableCell>
                                        <TableCell sx={{ fontWeight: 'bold' }}>Status</TableCell>
                                    </TableRow>
                                </TableHead>
                                <TableBody>
                                    {data.allocations.filter((a: any) => a.flag).map((a: any) => (
                                        <TableRow key={a.id} hover>
                                            <TableCell>{a.sample_id}</TableCell>
                                            <TableCell>{a.test_name}</TableCell>
                                            <TableCell>{a.analyst}</TableCell>
                                            <TableCell>
                                                <Typography variant="body2" sx={{ 
                                                    color: a.flag === 'OOS' ? 'error.main' : a.flag === 'OOT' ? 'warning.main' : 'info.main',
                                                    fontWeight: 'bold'
                                                }}>
                                                    {a.flag}
                                                </Typography>
                                            </TableCell>
                                            <TableCell>{a.status}</TableCell>
                                        </TableRow>
                                    ))}
                                    {data.allocations.filter((a: any) => a.flag).length === 0 && (
                                        <TableRow>
                                            <TableCell colSpan={5} align="center" sx={{ py: 3, color: 'text.secondary' }}>No events recorded</TableCell>
                                        </TableRow>
                                    )}
                                </TableBody>
                            </Table>
                        </TableContainer>
                    )}
                </Box>
            </Paper>
        </Box>
    );
};

