import React, { useEffect, useState } from 'react';
import { api, AnalystShift } from '../api';
import { Select, MenuItem, FormControl } from '@mui/material';
import '../App.css';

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
        if (code === 'G') return '#dcfce7'; // green
        if (code === '1') return '#e0f2fe'; // blue
        if (code === '2') return '#ffedd5'; // orange
        if (code === '3') return '#f3e8ff'; // purple
        if (code === 'WO') return '#fee2e2'; // red/pink
        return 'transparent';
    };

    return (
        <div style={{ padding: 20 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
                <div>
                    <h2>Analyst Availability</h2>
                    <p>Manage shift schedules. Upload standardized Excel file.</p>
                </div>
                <div style={{ display: 'flex', alignItems: 'center' }}>
                    <FormControl size="small" style={{ minWidth: 150, marginRight: 10, background: 'white', borderRadius: 4 }}>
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

                    <button onClick={loadData} style={{ marginRight: 10, background: '#64748b' }}>Refresh</button>
                    <label style={{
                        background: '#2563eb',
                        color: 'white',
                        padding: '8px 16px',
                        borderRadius: 6,
                        fontWeight: 600,
                        cursor: 'pointer',
                        display: 'inline-block'
                    }}>
                        {loading ? "Uploading..." : "Upload Schedule"}
                        <input
                            type="file"
                            accept=".xlsx, .xls"
                            onChange={handleUpload}
                            style={{ display: 'none' }}
                            disabled={loading}
                        />
                    </label>
                </div>
            </div>

            {shifts.length === 0 && !loading && <div style={{ padding: 20, textAlign: 'center', color: '#666' }}>No shift data found. Please upload a schedule.</div>}

            {shifts.length > 0 && (
                <div className="grid-container" style={{ overflowX: 'auto' }}>
                    <table>
                        <thead>
                            <tr>
                                <th style={{ position: 'sticky', left: 0, zIndex: 1, background: '#f8fafc', borderRight: '2px solid #e2e8f0' }}>Analyst</th>
                                {uniqueDates.map(d => (
                                    <th key={d} style={{ minWidth: 50, textAlign: 'center' }}>{d}</th>
                                ))}
                            </tr>
                        </thead>
                        <tbody>
                            {filteredAnalysts.map(analyst => (
                                <tr key={analyst}>
                                    <td style={{ position: 'sticky', left: 0, background: 'white', borderRight: '2px solid #e2e8f0', fontWeight: 500 }}>
                                        {analyst}
                                        {analystRoleMap.get(analyst) && <span style={{ fontSize: '0.75em', color: '#666', display: 'block', fontWeight: 'normal' }}>{analystRoleMap.get(analyst)}</span>}
                                    </td>
                                    {uniqueDates.map(date => {
                                        const code = shiftMap.get(`${analyst}|${date}`) || "";
                                        return (
                                            <td key={date} style={{
                                                textAlign: 'center',
                                                backgroundColor: getShiftColor(code),
                                                fontWeight: code ? 'bold' : 'normal'
                                            }}>
                                                {code}
                                            </td>
                                        );
                                    })}
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </div>
    );
};
