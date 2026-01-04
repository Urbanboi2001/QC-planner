import { useState, useEffect, useMemo } from 'react';
import { Dialog, DialogTitle, DialogContent, DialogActions, Button, Select, MenuItem, FormControl, InputLabel, TextField, FormHelperText } from '@mui/material';
import { api, AnalystShift } from '../api';

interface AllocationDialogProps {
    open: boolean;
    onClose: () => void;
    onConfirm: (analyst: string, date: string) => void;
}

export const AllocationDialog = ({ open, onClose, onConfirm }: AllocationDialogProps) => {
    const [analyst, setAnalyst] = useState('');
    const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
    const [shifts, setShifts] = useState<AnalystShift[]>([]);
    const [loading, setLoading] = useState(false);

    useEffect(() => {
        if (open) {
            fetchShifts();
            setAnalyst('');
        }
    }, [open]);

    const fetchShifts = async () => {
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

    // Derived available analysts for the selected date
    const availableAnalysts = useMemo(() => {
        if (!date || shifts.length === 0) return [];

        // Filter shifts by date
        // Note: shift.date is "YYYY-MM-DD" string from backend
        return shifts.filter(s => s.date === date)
            .sort((a, b) => a.analyst_name.localeCompare(b.analyst_name));
    }, [date, shifts]);

    const handleConfirm = () => {
        if (analyst && date) {
            onConfirm(analyst, date);
            onClose();
        }
    };

    return (
        <Dialog open={open} onClose={onClose} maxWidth="xs" fullWidth>
            <DialogTitle>Allocate Sample</DialogTitle>
            <DialogContent>
                <TextField
                    margin="dense"
                    label="Planned Date"
                    type="date"
                    fullWidth
                    InputLabelProps={{ shrink: true }}
                    value={date}
                    onChange={e => {
                        setDate(e.target.value);
                        setAnalyst(''); // Reset analyst when date changes
                    }}
                    style={{ marginBottom: 16 }}
                />

                <FormControl fullWidth margin="dense" disabled={loading || availableAnalysts.length === 0}>
                    <InputLabel>Analyst (Shift)</InputLabel>
                    <Select
                        value={analyst}
                        label="Analyst (Shift)"
                        onChange={e => setAnalyst(e.target.value)}
                    >
                        {availableAnalysts.length === 0 ? (
                            <MenuItem disabled>No shifts found for this date</MenuItem>
                        ) : (
                            availableAnalysts.map(s => {
                                const isOff = ['WO', 'PL', 'SL', 'CL'].includes(s.shift_code);
                                return (
                                    <MenuItem
                                        key={s.id}
                                        value={s.analyst_name}
                                        disabled={isOff}
                                        style={{ color: isOff ? '#9ca3af' : 'inherit' }}
                                    >
                                        {s.analyst_name} ({s.shift_code})
                                    </MenuItem>
                                );
                            })
                        )}
                    </Select>
                    <FormHelperText>
                        {availableAnalysts.length > 0
                            ? "Select an analyst available on this date."
                            : "Upload shift schedule in Availability tab."}
                    </FormHelperText>
                </FormControl>
            </DialogContent>
            <DialogActions>
                <Button onClick={onClose}>Cancel</Button>
                <Button onClick={handleConfirm} variant="contained" color="primary" disabled={!analyst || !date}>
                    Allocate
                </Button>
            </DialogActions>
        </Dialog>
    );
};
