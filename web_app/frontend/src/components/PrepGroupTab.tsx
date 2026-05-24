import React, { useState, useEffect, useRef } from 'react';
import { 
    Box, Typography, Button, Table, TableBody, TableCell, TableContainer, 
    TableHead, TableRow, Paper, Dialog, DialogTitle, DialogContent, 
    DialogActions, TextField, Switch, FormControlLabel, IconButton 
} from '@mui/material';
import EditIcon from '@mui/icons-material/Edit';
import DeleteIcon from '@mui/icons-material/Delete';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import DownloadIcon from '@mui/icons-material/Download';
import AddIcon from '@mui/icons-material/Add';
import { api, PrepGroupMaster } from '../api';

export function PrepGroupTab() {
    const [groups, setGroups] = useState<PrepGroupMaster[]>([]);
    const [openDialog, setOpenDialog] = useState(false);
    const [editMode, setEditMode] = useState(false);
    const [formData, setFormData] = useState<Partial<PrepGroupMaster>>({});
    const fileInputRef = useRef<HTMLInputElement>(null);
    const [filterCode, setFilterCode] = useState('');
    const [filterName, setFilterName] = useState('');

    const loadGroups = async () => {
        try {
            const data = await api.getPrepGroups();
            setGroups(Array.isArray(data) ? data : []);
        } catch (err) {
            console.error("Failed to load prep groups", err);
            setGroups([]);
        }
    };

    useEffect(() => {
        loadGroups();
    }, []);

    const handleOpenDialog = (group?: PrepGroupMaster) => {
        if (group) {
            setFormData(group);
            setEditMode(true);
        } else {
            setFormData({ active_status: true });
            setEditMode(false);
        }
        setOpenDialog(true);
    };

    const handleSave = async () => {
        try {
            if (!formData.prep_group_id || !formData.product_code || !formData.test_name) {
                alert("Prep Group ID, Product Code, and Test Name are required.");
                return;
            }
            if (editMode && formData.id !== undefined) {
                await api.updatePrepGroup(formData.id, formData);
            } else {
                await api.createPrepGroup(formData);
            }
            setOpenDialog(false);
            loadGroups();
        } catch (err: any) {
            alert("Failed to save: " + (err.response?.data?.detail || err.message));
        }
    };

    const handleDelete = async (id: number) => {
        if (window.confirm("Are you sure you want to delete this prep group?")) {
            try {
                await api.deletePrepGroup(id);
                loadGroups();
            } catch (err) {
                alert("Failed to delete prep group");
            }
        }
    };

    const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
        if (!e.target.files || e.target.files.length === 0) return;
        const file = e.target.files[0];
        const formData = new FormData();
        formData.append("file", file);
        formData.append("mode", "replace");
        
        try {
            await api.importPrepGroup(formData);
            alert("Upload successful");
            loadGroups();
        } catch (err) {
            alert("Upload failed");
        }
        
        if (fileInputRef.current) {
            fileInputRef.current.value = "";
        }
    };

    const safeGroups = Array.isArray(groups) ? groups : [];
    const filteredGroups = safeGroups.filter(g => 
        (g.product_code || '').toLowerCase().includes(filterCode.toLowerCase()) &&
        (g.product_name || '').toLowerCase().includes(filterName.toLowerCase())
    );

    return (
        <Box sx={{ height: 'calc(100vh - 100px)', display: 'flex', flexDirection: 'column' }}>
            <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
                <Typography variant="h6">Prep Group Master</Typography>
                
                <Box sx={{ display: 'flex', gap: 2, alignItems: 'center' }}>
                    <TextField
                        size="small"
                        label="Filter by Code"
                        value={filterCode}
                        onChange={(e) => setFilterCode(e.target.value)}
                        sx={{ width: 150 }}
                    />
                    <TextField
                        size="small"
                        label="Filter by Product"
                        value={filterName}
                        onChange={(e) => setFilterName(e.target.value)}
                        sx={{ width: 200 }}
                    />
                    <Button 
                        variant="outlined" 
                        startIcon={<DownloadIcon />} 
                        onClick={async () => {
                            try {
                                await api.downloadPrepGroupTemplate();
                            } catch (e) {
                                alert("Failed to download template. Ensure backend is running.");
                            }
                        }}
                    >
                        Template
                    </Button>
                    <Button 
                        variant="contained" 
                        color="secondary" 
                        startIcon={<UploadFileIcon />} 
                        onClick={() => fileInputRef.current?.click()}
                    >
                        Bulk Upload
                    </Button>
                    <input 
                        type="file" 
                        ref={fileInputRef} 
                        style={{ display: 'none' }} 
                        accept=".xlsx, .xls"
                        onChange={handleFileUpload}
                    />
                    <Button 
                        variant="contained" 
                        startIcon={<AddIcon />} 
                        onClick={() => handleOpenDialog()}
                    >
                        Add New
                    </Button>
                </Box>
            </Box>

            <TableContainer component={Paper} sx={{ flexGrow: 1, overflow: 'auto' }}>
                <Table size="small" stickyHeader>
                    <TableHead>
                        <TableRow>
                            <TableCell sx={{ backgroundColor: 'background.default', fontWeight: 'bold' }}>Prep Group ID</TableCell>
                            <TableCell sx={{ backgroundColor: 'background.default', fontWeight: 'bold' }}>Product Code</TableCell>
                            <TableCell sx={{ backgroundColor: 'background.default', fontWeight: 'bold' }}>Product Name</TableCell>
                            <TableCell sx={{ backgroundColor: 'background.default', fontWeight: 'bold' }}>Test Name</TableCell>
                            <TableCell sx={{ backgroundColor: 'background.default', fontWeight: 'bold' }}>Status</TableCell>
                            <TableCell align="right" sx={{ backgroundColor: 'background.default', fontWeight: 'bold' }}>Actions</TableCell>
                        </TableRow>
                    </TableHead>
                    <TableBody>
                        {filteredGroups.map(g => (
                            <TableRow key={g.id || g.prep_group_id + g.test_name + Math.random().toString()}>
                                <TableCell>{g.prep_group_id}</TableCell>
                                <TableCell>{g.product_code}</TableCell>
                                <TableCell>{g.product_name}</TableCell>
                                <TableCell>{g.test_name}</TableCell>
                                <TableCell>{g.active_status ? 'Active' : 'Inactive'}</TableCell>
                                <TableCell align="right">
                                    <IconButton size="small" onClick={() => handleOpenDialog(g)}>
                                        <EditIcon fontSize="small" />
                                    </IconButton>
                                    <IconButton size="small" color="error" onClick={() => g.id !== undefined && handleDelete(g.id)}>
                                        <DeleteIcon fontSize="small" />
                                    </IconButton>
                                </TableCell>
                            </TableRow>
                        ))}
                        {filteredGroups.length === 0 && (
                            <TableRow>
                                <TableCell colSpan={6} align="center" sx={{ py: 3, color: 'text.secondary' }}>
                                    No prep groups match the criteria.
                                </TableCell>
                            </TableRow>
                        )}
                    </TableBody>
                </Table>
            </TableContainer>


            <Dialog open={openDialog} onClose={() => setOpenDialog(false)} maxWidth="sm" fullWidth>
                <DialogTitle>{editMode ? "Edit Prep Group" : "Add Prep Group"}</DialogTitle>
                <DialogContent>
                    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, mt: 1 }}>
                        <TextField 
                            label="Prep Group ID" 
                            size="small"
                            value={formData.prep_group_id || ''}
                            onChange={(e) => setFormData({...formData, prep_group_id: e.target.value})}
                            disabled={editMode}
                        />
                        <TextField 
                            label="Product Code" 
                            size="small"
                            value={formData.product_code || ''}
                            onChange={(e) => setFormData({...formData, product_code: e.target.value})}
                        />
                        <TextField 
                            label="Product Name" 
                            size="small"
                            value={formData.product_name || ''}
                            onChange={(e) => setFormData({...formData, product_name: e.target.value})}
                        />
                        <TextField 
                            label="Test Name" 
                            size="small"
                            value={formData.test_name || ''}
                            onChange={(e) => setFormData({...formData, test_name: e.target.value})}
                        />
                        <FormControlLabel 
                            control={<Switch checked={!!formData.active_status} onChange={(e) => setFormData({...formData, active_status: e.target.checked})} />} 
                            label="Active Status" 
                        />
                    </Box>
                </DialogContent>
                <DialogActions>
                    <Button onClick={() => setOpenDialog(false)}>Cancel</Button>
                    <Button variant="contained" onClick={handleSave}>Save</Button>
                </DialogActions>
            </Dialog>
        </Box>
    );
}
