import { useState, useEffect, useMemo } from 'react';
import { Dialog, DialogTitle, DialogContent, DialogActions, Button, Select, MenuItem, FormControl, InputLabel, TextField, FormHelperText } from '@mui/material';
import { api, AnalystShift } from '../api';

interface AllocationDialogProps {
    open: boolean;
    onClose: () => void;
    onConfirm: (analyst: string, date: string, note?: string) => void;
    title?: string;
    showNote?: boolean;
}

export const AllocationDialog = ({ open, onClose, onConfirm, title = "Allocate Sample", showNote = false }: AllocationDialogProps) => {
    const [analyst, setAnalyst] = useState('');
    const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
    const [note, setNote] = useState('');
    const [shifts, setShifts] = useState<AnalystShift[]>([]);
    const [loading, setLoading] = useState(false);

    useEffect(() => {
        if (open) {
            fetchShifts();
            setAnalyst('');
            setNote('');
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

        return shifts.filter(s => {
            if (s.date !== date) return false;

            // Only show preparators in allocation dropdown (chromatographers should not appear here)
            const role = (s.role || '').trim().toLowerCase();
            if (role && !role.includes('preparator')) return false;
            
            const code = (s.shift_code || '').trim().toUpperCase();
            
            // Filter out unavailable analysts: Blank, L, OFF, or any Leave (WO, PL, SL, CL)
            if (!code || code === 'L' || code === 'OFF' || ['WO', 'PL', 'SL', 'CL'].includes(code)) {
                return false;
            }
            
            return true;
        }).sort((a, b) => a.analyst_name.localeCompare(b.analyst_name));
    }, [date, shifts]);

    const handleConfirm = () => {
        if (analyst && date) {
            onConfirm(analyst, date, showNote ? note : undefined);
            onClose();
        }
    };

    return (
        <Dialog open={open} onClose={onClose} maxWidth="xs" fullWidth>
            <DialogTitle>{title}</DialogTitle>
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
                                return (
                                    <MenuItem
                                        key={s.id}
                                        value={s.analyst_name}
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

                {showNote && (
                    <TextField
                        margin="dense"
                        label="Handover Notes (Optional)"
                        type="text"
                        fullWidth
                        multiline
                        rows={3}
                        value={note}
                        onChange={e => setNote(e.target.value)}
                        placeholder="Provide details about what is completed and what needs to be done..."
                        style={{ marginTop: 16 }}
                    />
                )}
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
