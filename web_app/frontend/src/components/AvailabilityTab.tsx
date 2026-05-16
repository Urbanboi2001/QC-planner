import React, { useEffect, useState } from 'react';
import { api, AnalystShift } from '../api';
import { Select, MenuItem, FormControl, Box, Typography, Button, Card, TableContainer, Table, TableHead, TableBody, TableRow, TableCell, CircularProgress } from '@mui/material';
import UploadIcon from '@mui/icons-material/Upload';
import RefreshIcon from '@mui/icons-material/Refresh';
import DeleteIcon from '@mui/icons-material/Delete';

export const AvailabilityTab = () => {
    const [shifts, setShifts] = useState<AnalystShift[]>([]);
    const [loading, setLoading] = useState(false);

    useEffect(() => {
        loadData();
    }, []);

    const loadData = async () => {
        try {
            setLoading(true);
            const data = await api.getShifts();
            setShifts(data);
        } catch (e) {
            console.error(e);
        } finally {
            setLoading(false);
        }
    };

    const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
        if (!e.target.files || e.target.files.length === 0) return;
        const file = e.target.files[0];
        const formData = new FormData();
        formData.append("file", file);

        try {
            setLoading(true);
            const res = await api.uploadShifts(formData);
            alert(`Success! Imported ${res.imported} shift records.`);
            loadData(); // Refresh grid
        } catch (e: any) {
            console.error(e);
            alert("Upload failed: " + (e.response?.data?.detail || e.message));
        } finally {
            setLoading(false);
        }
    };

    const handleClearShifts = async () => {
        if (!window.confirm("Are you sure you want to clear all shift data?")) return;
        try {
            setLoading(true);
            await api.clearShifts();
            alert("All shifts cleared successfully.");
            loadData();
        } catch (e: any) {
            console.error(e);
            alert("Clear failed: " + (e.response?.data?.detail || e.message));
        } finally {
            setLoading(false);
        }
    };

    // Pivot Data
    // 1. Get unique Dates
    const uniqueDates = Array.from(new Set(shifts.map(s => s.date))).sort();

    // 2. Map for quick lookup: "analyst|date" -> shift_code and Name -> Role
    const shiftMap = new Map<string, string>();
    const analystRoleMap = new Map<string, string>();
    const uniqueAnalystsSet = new Set<string>();

    shifts.forEach(s => {
        shiftMap.set(`${s.analyst_name}|${s.date}`, s.shift_code);
        uniqueAnalystsSet.add(s.analyst_name);
        if (s.role) analystRoleMap.set(s.analyst_name, s.role);
    });

    const uniqueAnalysts = Array.from(uniqueAnalystsSet).sort();
    const uniqueRoles = Array.from(new Set(Array.from(analystRoleMap.values()))).filter(Boolean).sort();

    const [filterRole, setFilterRole] = useState("All");

    // Filtered Analysts
    const filteredAnalysts = uniqueAnalysts.filter(name => {
        if (filterRole === "All") return true;
        const role = analystRoleMap.get(name);
        if (!role) return false;
        // Case insensitive match
        return role.toLowerCase().includes(filterRole.toLowerCase());
    });

    const getShiftColor = (code: string) => {
        if (code === 'A') return '#bbf7d0'; // light green
        if (code === 'B') return '#bfdbfe'; // light blue
        if (code === 'C') return '#e9d5ff'; // light purple
        if (code === 'G') return '#a5f3fc'; // light teal
        if (code === 'OFF' || code === 'X') return '#e5e7eb'; // light gray
        if (code === 'L') return '#fef3c7'; // light yellow
        if (code === 'H') return '#fed7aa'; // light orange
        return 'transparent';
    };

    return (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
            <Card sx={{ p: 3, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 2 }}>
                <Box>
                    <Typography variant="body2" color="text.secondary">Manage shift schedules. Upload standardized Excel file.</Typography>
                </Box>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, flexWrap: 'wrap' }}>
                    <FormControl size="small" sx={{ minWidth: 150, bgcolor: 'background.paper' }}>
                        <Select
                            value={filterRole}
                            onChange={(e) => setFilterRole(e.target.value)}
                            displayEmpty
                            inputProps={{ 'aria-label': 'Without label' }}
                        >
                            <MenuItem value="All">All Roles</MenuItem>
                            {uniqueRoles.map(r => (
                                <MenuItem key={r} value={r}>{r}</MenuItem>
                            ))}
                        </Select>
                    </FormControl>

                    <Button
                        variant="outlined"
                        onClick={loadData}
                        startIcon={<RefreshIcon />}
                        sx={{ color: 'text.secondary', borderColor: 'divider' }}
                    >
                        Refresh
                    </Button>
                    <Button
                        variant="outlined"
                        color="error"
                        onClick={handleClearShifts}
                        startIcon={<DeleteIcon />}
                        disabled={loading || shifts.length === 0}
                    >
                        Clear All
                    </Button>
                    <Button
                        variant="contained"
                        component="label"
                        startIcon={<UploadIcon />}
                        disabled={loading}
                    >
                        {loading ? "Uploading..." : "Upload Schedule"}
                        <input
                            type="file"
                            accept=".xlsx, .xls"
                            onChange={handleUpload}
                            style={{ display: 'none' }}
                            disabled={loading}
                        />
                    </Button>
                </Box>
            </Card>

            {shifts.length === 0 && !loading && (
                <Box sx={{ p: 4, textAlign: 'center' }}>
                    <Typography color="text.secondary">No shift data found. Please upload a schedule.</Typography>
                </Box>
            )}

            {loading && shifts.length === 0 && (
                <Box sx={{ display: 'flex', justifyContent: 'center', p: 8 }}>
                    <CircularProgress />
                </Box>
            )}

            {shifts.length > 0 && (
                <Card sx={{ width: '100%', overflow: 'hidden' }}>
                    <TableContainer sx={{ maxHeight: 'calc(100vh - 280px)' }}>
                        <Table stickyHeader size="small">
                            <TableHead>
                                <TableRow>
                                    <TableCell
                                        sx={{
                                            position: 'sticky',
                                            left: 0,
                                            zIndex: 10,
                                            backgroundColor: 'background.paper',
                                            borderRight: '2px solid',
                                            borderColor: 'divider',
                                        }}
                                    >
                                        Analyst
                                    </TableCell>
                                    {uniqueDates.map(d => {
                                        const parts = d.split('-');
                                        let displayDate: React.ReactNode = d;
                                        if (parts.length === 3) {
                                            const [y, m, day] = parts;
                                            const shortY = y.slice(-2);
                                            const dateObj = new Date(parseInt(y), parseInt(m) - 1, parseInt(day));
                                            const days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
                                            const ddd = days[dateObj.getDay()];
                                            displayDate = (
                                                <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center', lineHeight: 1.1 }}>
                                                    <Typography sx={{ fontWeight: 'bold', fontSize: '0.75rem', whiteSpace: 'nowrap' }}>{`${day}-${m}-${shortY}`}</Typography>
                                                    <Typography sx={{ color: 'text.secondary', fontSize: '0.65rem', whiteSpace: 'nowrap' }}>{ddd}</Typography>
                                                </Box>
                                            );
                                        }
                                        return (
                                            <TableCell key={d} sx={{ minWidth: 60, textAlign: 'center', padding: '6px 4px' }}>
                                                {displayDate}
                                            </TableCell>
                                        );
                                    })}
                                </TableRow>
                            </TableHead>
                            <TableBody>
                                {filteredAnalysts.map(analyst => (
                                    <TableRow key={analyst} hover>
                                        <TableCell
                                            sx={{
                                                position: 'sticky',
                                                left: 0,
                                                zIndex: 1,
                                                backgroundColor: 'background.paper',
                                                borderRight: '2px solid',
                                                borderColor: 'divider',
                                                fontWeight: 500
                                            }}
                                        >
                                            <Typography variant="body2" fontWeight="bold">{analyst}</Typography>
                                            {analystRoleMap.get(analyst) && (
                                                <Typography variant="caption" color="text.secondary" display="block">
                                                    {analystRoleMap.get(analyst)}
                                                </Typography>
                                            )}
                                        </TableCell>
                                        {uniqueDates.map(date => {
                                            const code = shiftMap.get(`${analyst}|${date}`) || "";
                                            return (
                                                <TableCell
                                                    key={date}
                                                    sx={{
                                                        textAlign: 'center',
                                                        backgroundColor: getShiftColor(code),
                                                        fontWeight: code ? 'bold' : 'normal',
                                                        borderBottom: '1px solid #f1f5f9'
                                                    }}
                                                >
                                                    {code}
                                                </TableCell>
                                            );
                                        })}
                                    </TableRow>
                                ))}
                            </TableBody>
                        </Table>
                    </TableContainer>
                </Card>
            )}
        </Box>
    );
};
