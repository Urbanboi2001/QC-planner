import { Menu, MenuItem, Divider, ListItemIcon, ListItemText } from '@mui/material';
import EditIcon from '@mui/icons-material/Edit';
import PersonAddIcon from '@mui/icons-material/PersonAdd';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import FlagIcon from '@mui/icons-material/Flag';

interface ContextMenuProps {
    position: { mouseX: number; mouseY: number } | null;
    onClose: () => void;
    onAllocate: () => void;
    onEdit: () => void;
    onComplete: () => void;
    onFlag: (type: string) => void;
    onOutsideLab: () => void;
    onStage?: (type: 'hypo' | 'retest') => void;
    isAllocated: boolean;
    hasFlag?: boolean;
    hypoCount?: number;
    retestCount?: number;
    disableEdit?: boolean;
}

export const ContextMenu = ({ position, onClose, onAllocate, onEdit, onComplete, onFlag, onOutsideLab, onStage, isAllocated, hasFlag, hypoCount, retestCount, disableEdit }: ContextMenuProps) => {
    return (
        <Menu
            open={position !== null}
            onClose={onClose}
            anchorReference="anchorPosition"
            anchorPosition={
                position !== null
                    ? { top: position.mouseY, left: position.mouseX }
                    : undefined
            }
            PaperProps={{ sx: { width: 220 } }}
        >
            <MenuItem onClick={onEdit} disabled={disableEdit}>
                <ListItemIcon><EditIcon fontSize="small" /></ListItemIcon>
                <ListItemText>Edit value...</ListItemText>
            </MenuItem>
            <Divider />
            {!isAllocated ? (
                <>
                    <MenuItem onClick={onAllocate}>
                        <ListItemIcon><PersonAddIcon fontSize="small" /></ListItemIcon>
                        <ListItemText>Allocate to analyst...</ListItemText>
                    </MenuItem>
                    <MenuItem onClick={onOutsideLab}>
                        <ListItemIcon><FlagIcon color="primary" fontSize="small" /></ListItemIcon>
                        <ListItemText>Send to Outside Lab</ListItemText>
                    </MenuItem>
                </>
            ) : hasFlag ? (
                <>
                    <MenuItem onClick={() => onStage?.('hypo')}>
                        <ListItemIcon><PersonAddIcon color="secondary" fontSize="small" /></ListItemIcon>
                        <ListItemText>Add Hypothesis ({hypoCount || 0})...</ListItemText>
                    </MenuItem>
                    <MenuItem onClick={() => onStage?.('retest')}>
                        <ListItemIcon><PersonAddIcon color="primary" fontSize="small" /></ListItemIcon>
                        <ListItemText>Add Retest ({retestCount || 0})...</ListItemText>
                    </MenuItem>
                    <Divider />
                    <MenuItem onClick={onComplete}>
                        <ListItemIcon><CheckCircleIcon fontSize="small" color="success" /></ListItemIcon>
                        <ListItemText>Mark completed</ListItemText>
                    </MenuItem>
                </>
            ) : (
                <>
                    <MenuItem onClick={onAllocate}>
                        <ListItemIcon><PersonAddIcon fontSize="small" /></ListItemIcon>
                        <ListItemText>Re-allocate analyst...</ListItemText>
                    </MenuItem>
                    <Divider />
                    <MenuItem onClick={onComplete}>
                        <ListItemIcon><CheckCircleIcon fontSize="small" color="success" /></ListItemIcon>
                        <ListItemText>Mark completed</ListItemText>
                    </MenuItem>
                    <Divider />
                    <MenuItem onClick={() => onFlag("OOS")}>
                        <ListItemIcon><FlagIcon color="error" fontSize="small" /></ListItemIcon>
                        <ListItemText>Flag as OOS</ListItemText>
                    </MenuItem>
                    <MenuItem onClick={() => onFlag("OOT")}>
                        <ListItemIcon><FlagIcon color="warning" fontSize="small" /></ListItemIcon>
                        <ListItemText>Flag as OOT</ListItemText>
                    </MenuItem>
                    <MenuItem onClick={() => onFlag("DEV")}>
                        <ListItemIcon><FlagIcon color="secondary" fontSize="small" /></ListItemIcon>
                        <ListItemText>Flag as DEV</ListItemText>
                    </MenuItem>
                    <Divider />
                    <MenuItem onClick={onOutsideLab}>
                        <ListItemIcon><FlagIcon color="primary" fontSize="small" /></ListItemIcon>
                        <ListItemText>Send to Outside Lab</ListItemText>
                    </MenuItem>
                </>
            )}
        </Menu>
    );
};
