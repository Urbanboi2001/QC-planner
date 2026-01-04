import { useState, useEffect } from 'react';
import { Dialog, DialogTitle, DialogContent, DialogActions, Button, TextField } from '@mui/material';
import { Sample } from '../api';

interface EditDialogProps {
    open: boolean;
    sample: Sample | null;
    onClose: () => void;
    onConfirm: (id: number, updates: Partial<Sample>) => void;
}

export const EditDialog = ({ open, sample, onClose, onConfirm }: EditDialogProps) => {
    const [formData, setFormData] = useState<Partial<Sample>>({});

    useEffect(() => {
        if (sample) {
            setFormData({
                product_name: sample.product_name,
                batch_no: sample.batch_no,
                received_on: sample.received_on, // String YYYY-MM-DD
            });
        }
    }, [sample]);

    const handleChange = (field: keyof Sample, value: string) => {
        setFormData(prev => ({ ...prev, [field]: value }));
    };

    const handleConfirm = () => {
        if (sample) {
            onConfirm(sample.id, formData);
            onClose();
        }
    };

    return (
        <Dialog open={open} onClose={onClose} maxWidth="xs" fullWidth>
            <DialogTitle>Edit Sample</DialogTitle>
            <DialogContent>
                <TextField
                    margin="dense"
                    label="Product Name"
                    fullWidth
                    value={formData.product_name || ''}
                    onChange={e => handleChange('product_name', e.target.value)}
                />
                <TextField
                    margin="dense"
                    label="Batch No"
                    fullWidth
                    value={formData.batch_no || ''}
                    onChange={e => handleChange('batch_no', e.target.value)}
                />
                <TextField
                    margin="dense"
                    label="Received On"
                    type="date"
                    fullWidth
                    InputLabelProps={{ shrink: true }}
                    value={formData.received_on || ''}
                    onChange={e => handleChange('received_on', e.target.value)}
                />
            </DialogContent>
            <DialogActions>
                <Button onClick={onClose}>Cancel</Button>
                <Button onClick={handleConfirm} variant="contained">Save</Button>
            </DialogActions>
        </Dialog>
    );
};
