import React, { useState, useEffect } from 'react';
import { Box, Typography, Card, Button, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Paper, TextField, Alert } from '@mui/material';
import { api } from '../api';
import CloudUploadIcon from '@mui/icons-material/CloudUpload';
import PrintIcon from '@mui/icons-material/Print';

export const KittingTab = () => {
    const [file, setFile] = useState<File | null>(null);
    const [uploading, setUploading] = useState(false);
    const [message, setMessage] = useState('');
    
    const [date, setDate] = useState(() => new Date().toISOString().split('T')[0]);

    const [breakdown, setBreakdown] = useState<any[]>([]);
    const [loadingReqs, setLoadingReqs] = useState(false);

    useEffect(() => {
        loadRequirements();
    }, [date]);

    const loadRequirements = async () => {
        try {
            setLoadingReqs(true);
            const data = await api.getDailyKitting(date);
            setBreakdown(data.breakdown || []);

        } catch (e) {
            console.error(e);
        } finally {
            setLoadingReqs(false);
        }
    };

    const handleUpload = async () => {
        if (!file) return;
        setUploading(true);
        setMessage('');
        const formData = new FormData();
        formData.append("file", file);
        formData.append("mode", "replace");

        try {
            const res = await api.importKitting(formData);
            setMessage(`Successfully imported ${res.data.imported} kitting records.`);
            setFile(null);
            loadRequirements();
        } catch (e: any) {
            setMessage(`Upload failed: ${e.response?.data?.detail || e.message}`);
        } finally {
            setUploading(false);
        }
    };

    return (
        <Box sx={{ p: 3 }}>
            <Typography variant="h5" fontWeight="bold" mb={3} color="primary.main">
                Glassware & Accessory Kitting
            </Typography>

            <Stack direction="row" spacing={3}>
                {/* Upload Section */}
                <Card sx={{ p: 3, flex: 1, '@media print': { display: 'none' } }}>
                    <Typography variant="h6" mb={2}>Master Data Upload</Typography>
                    <Typography variant="body2" color="text.secondary" mb={3}>
                        Upload the Master Kitting Excel file. It must contain a <strong>Code</strong> or <strong>Material Code</strong> column. All other columns will be treated as glassware/accessories and quantities.
                    </Typography>
                    
                    <Stack spacing={2}>
                        <Button
                            variant="outlined"
                            component="label"
                            startIcon={<CloudUploadIcon />}
                            fullWidth
                        >
                            {file ? file.name : "Select Master Excel File"}
                            <input
                                type="file"
                                hidden
                                accept=".xlsx,.xls"
                                onChange={(e) => setFile(e.target.files ? e.target.files[0] : null)}
                            />
                        </Button>
                        <Button 
                            variant="contained" 
                            color="primary" 
                            onClick={handleUpload} 
                            disabled={!file || uploading}
                            fullWidth
                        >
                            {uploading ? 'Uploading...' : 'Upload & Replace Data'}
                        </Button>
                        {message && <Alert severity={message.includes('failed') ? 'error' : 'success'}>{message}</Alert>}
                    </Stack>
                </Card>


            </Stack>

            {/* Daily Print Out */}
            <Card sx={{ p: 3, mt: 3, '@media print': { p: 0, mt: 0, boxShadow: 'none' } }}>
                <Stack direction="row" justifyContent="space-between" alignItems="center" mb={2}>
                    <Typography variant="h6">Daily Print Out</Typography>
                    <Stack direction="row" spacing={2} sx={{ '@media print': { display: 'none' } }}>
                        <TextField 
                            label="Target Date" 
                            type="date" 
                            size="small"
                            value={date}
                            onChange={(e) => setDate(e.target.value)}
                            InputLabelProps={{ shrink: true }}
                        />
                        <Button 
                            variant="outlined" 
                            startIcon={<PrintIcon />} 
                            onClick={() => window.print()}
                        >
                            Print
                        </Button>
                    </Stack>
                </Stack>
                <TableContainer component={Paper} variant="outlined" sx={{ maxHeight: 400, '@media print': { maxHeight: 'none', overflow: 'visible', border: 'none', boxShadow: 'none' } }}>
                    <Table stickyHeader size="small" sx={{ '@media print': { '& .MuiTableCell-root': { fontSize: '0.7rem', padding: '4px' } } }}>
                        <TableHead>
                            <TableRow>
                                <TableCell sx={{ fontWeight: 'bold', backgroundColor: '#f8fafc' }}>Analyst</TableCell>
                                <TableCell sx={{ fontWeight: 'bold', backgroundColor: '#f8fafc' }}>Product</TableCell>
                                <TableCell sx={{ fontWeight: 'bold', backgroundColor: '#f8fafc' }}>Test</TableCell>
                                <TableCell sx={{ fontWeight: 'bold', backgroundColor: '#f8fafc' }}>Batches</TableCell>
                                <TableCell sx={{ fontWeight: 'bold', backgroundColor: '#f8fafc' }}>Required Glassware / Accessories</TableCell>
                            </TableRow>
                        </TableHead>
                        <TableBody>
                            {breakdown.length === 0 ? (
                                <TableRow>
                                    <TableCell colSpan={5} align="center" sx={{ py: 3, color: 'text.secondary' }}>
                                        {loadingReqs ? "Loading..." : "No detailed allocations found."}
                                    </TableCell>
                                </TableRow>
                            ) : (
                                breakdown.map((row, idx) => (
                                    <TableRow key={idx} hover>
                                        <TableCell sx={{ fontWeight: 'bold', color: 'primary.main' }}>{row.analyst}</TableCell>
                                        <TableCell>{row.product_name}</TableCell>
                                        <TableCell>{row.test_name}</TableCell>
                                        <TableCell>{row.batch_count}</TableCell>
                                        <TableCell>
                                            <Stack spacing={0.5}>
                                                {Object.entries(row.items || {}).map(([item, qty]) => (
                                                    <Box key={item} sx={{ 
                                                        display: 'flex', 
                                                        justifyContent: 'space-between', 
                                                        bgcolor: '#f1f5f9', 
                                                        p: 0.5, 
                                                        px: 1, 
                                                        borderRadius: 1, 
                                                        fontSize: '0.8rem',
                                                        '@media print': { bgcolor: 'transparent', p: 0, px: 0, borderBottom: '1px solid #ccc', borderRadius: 0, fontSize: '0.65rem' } 
                                                    }}>
                                                        <span>{item}</span>
                                                        <strong>{qty as React.ReactNode}</strong>
                                                    </Box>
                                                ))}
                                            </Stack>
                                        </TableCell>
                                    </TableRow>
                                ))
                            )}
                        </TableBody>
                    </Table>
                </TableContainer>
            </Card>
        </Box>
    );
};
