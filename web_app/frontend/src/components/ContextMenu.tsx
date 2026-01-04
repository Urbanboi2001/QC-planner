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
}

export const ContextMenu = ({ position, onClose, onAllocate, onEdit, onComplete, onFlag }: ContextMenuProps) => {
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
            <MenuItem onClick={onAllocate}>
                <ListItemIcon><PersonAddIcon fontSize="small" /></ListItemIcon>
                <ListItemText>Allocate to analyst...</ListItemText>
            </MenuItem>
            <MenuItem onClick={onEdit}>
                <ListItemIcon><EditIcon fontSize="small" /></ListItemIcon>
                <ListItemText>Edit value...</ListItemText>
            </MenuItem>
            <Divider />
            <MenuItem onClick={onComplete}>
                <ListItemIcon><CheckCircleIcon fontSize="small" /></ListItemIcon>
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
        </Menu>
    );
};
