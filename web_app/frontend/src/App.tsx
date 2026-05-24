import { useState } from 'react';
import { Box, Typography, List, ListItem, ListItemButton, ListItemIcon, Divider, Avatar, IconButton } from '@mui/material';
import DashboardIcon from '@mui/icons-material/Dashboard';
import InventoryIcon from '@mui/icons-material/Inventory';
import GridViewIcon from '@mui/icons-material/GridView';
import AnalyticsIcon from '@mui/icons-material/Analytics';
import NotificationsIcon from '@mui/icons-material/Notifications';
import LogoutIcon from '@mui/icons-material/Logout';
import AdminPanelSettingsIcon from '@mui/icons-material/AdminPanelSettings';

import { useAuth } from './AuthContext';
import { LoginScreen } from './components/LoginScreen';
import { PlannerTab } from './components/PlannerTab';
import { AllocationMatrixTab } from './components/AllocationMatrixTab';
import { AvailabilityTab } from './components/AvailabilityTab';
import { AnalyticsTab } from './components/AnalyticsTab';
import { AdminTab } from './components/AdminTab';
import { KittingTab } from './components/KittingTab';
import { PrepGroupTab } from './components/PrepGroupTab';
import ScienceIcon from '@mui/icons-material/Science';
import CategoryIcon from '@mui/icons-material/Category';

const SIDEBAR_WIDTH = 64;

function App() {
    const { user, logout } = useAuth();
    const [tabIndex, setTabIndex] = useState(0);

    if (!user) {
        return <LoginScreen />;
    }

    const handleMenuClick = (index: number) => {
        setTabIndex(index);
    };

    // Determine available tabs based on role
    let tabs: any[] = [];
    if (user.role === 'Admin') {
        tabs = [
            { id: 0, text: 'User Management', icon: <AdminPanelSettingsIcon />, comp: <AdminTab /> }
        ];
    } else if (user.role === 'Planner') {
        tabs = [
            { id: 0, text: 'Dashboard', icon: <DashboardIcon />, comp: <PlannerTab /> },
            { id: 1, text: 'Matrix', icon: <GridViewIcon />, comp: <AllocationMatrixTab /> },
            { id: 2, text: 'Availability', icon: <InventoryIcon />, comp: <AvailabilityTab /> },
            { id: 3, text: 'Kitting', icon: <ScienceIcon />, comp: <KittingTab /> },
            { id: 4, text: 'Prep Group Master', icon: <CategoryIcon />, comp: <PrepGroupTab /> },
            { id: 5, text: 'Analytics', icon: <AnalyticsIcon />, comp: <AnalyticsTab /> }
        ];

    } else if (user.role === 'Analyst') {
        tabs = [
            { id: 0, text: 'My Allocations', icon: <GridViewIcon />, comp: <AllocationMatrixTab fixedAnalyst={user.username} /> },
            { id: 1, text: 'Analytics', icon: <AnalyticsIcon />, comp: <AnalyticsTab fixedAnalyst={user.username} /> }
        ];
    }

    // fallback bounds
    const safeTabIndex = tabs.length > 0 ? (tabIndex >= tabs.length ? 0 : tabIndex) : -1;
    const activeTab = safeTabIndex !== -1 ? tabs[safeTabIndex] : null;

    const getInitials = (name: string) => {
        if (!name) return '??';
        const parts = name.split(' ');
        if (parts.length === 1) return name.substring(0, 2).toUpperCase();
        return (parts[0][0] + (parts[1]?.[0] || '')).toUpperCase();
    };

    return (
        <Box sx={{ display: 'flex', minHeight: '100vh', backgroundColor: 'background.default' }}>
            <Box sx={{
                width: SIDEBAR_WIDTH,
                flexShrink: 0,
                backgroundColor: '#eff4ff',
                borderRight: '1px solid',
                borderColor: 'divider',
                display: 'flex',
                flexDirection: 'column',
                position: 'fixed',
                height: '100vh',
                zIndex: 1200,
                '@media print': { display: 'none' }
            }}>
                <Box sx={{ p: 2, mb: 2, textAlign: 'center' }}>
                    <Typography variant="h6" sx={{ fontWeight: 900, color: 'primary.main', fontSize: '1.2rem' }}>QC</Typography>
                </Box>
                <List sx={{ px: 2, flexGrow: 1 }}>
                    {tabs.map((item, index) => {
                        const active = safeTabIndex === index;
                        return (
                            <ListItem key={item.text} disablePadding sx={{ mb: 0.5 }}>
                                <ListItemButton
                                    onClick={() => handleMenuClick(index)}
                                    title={item.text}
                                    sx={{
                                        borderRadius: 2,
                                        backgroundColor: active ? '#e1e0ff' : 'transparent',
                                        color: active ? 'primary.main' : 'text.secondary',
                                        '&:hover': { backgroundColor: active ? '#e1e0ff' : 'rgba(0,0,0,0.04)' }
                                    }}
                                >
                                    <ListItemIcon sx={{ color: 'inherit', minWidth: 'auto', margin: '0 auto' }}>
                                        {item.icon}
                                    </ListItemIcon>
                                </ListItemButton>
                            </ListItem>
                        );
                    })}
                </List>
                <Divider />
                <Box sx={{ p: 2, textAlign: 'center' }}>
                    <Typography variant="caption" color="text.secondary" sx={{ fontSize: '0.6rem' }}>v2</Typography>
                </Box>
            </Box>

            <Box sx={{
                flexGrow: 1,
                ml: `${SIDEBAR_WIDTH}px`,
                display: 'flex',
                flexDirection: 'column',
                minHeight: '100vh',
                minWidth: 0,
                '@media print': { ml: 0 }
            }}>
                <Box sx={{
                    height: 52,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    px: 3,
                    backgroundColor: 'background.default',
                    position: 'sticky',
                    top: 0,
                    zIndex: 1100,
                    '@media print': { display: 'none' }
                }}>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
                        <Typography variant="h6" fontWeight="bold">
                            {activeTab?.text || 'QC Planner'}
                        </Typography>
                    </Box>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 3 }}>
                        <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, p: 1, border: '1px solid', borderColor: 'divider', borderRadius: 3, bgcolor: 'background.paper' }}>
                            <Box sx={{ textAlign: 'right' }}>
                                <Typography variant="caption" sx={{ display: 'block', fontWeight: 'bold' }}>{user.username}</Typography>
                                <Typography variant="caption" color="primary" sx={{ display: 'block', fontSize: '0.65rem', fontWeight: 900 }}>{user.role.toUpperCase()}</Typography>
                            </Box>
                            <Avatar sx={{ width: 32, height: 32, bgcolor: '#e1e0ff', color: 'primary.main', fontWeight: 'bold', fontSize: '0.875rem' }}>
                                {getInitials(user.username)}
                            </Avatar>
                        </Box>
                        <Box>
                            <IconButton title="Notifications"><NotificationsIcon /></IconButton>
                            <IconButton onClick={logout} color="error" title="Logout"><LogoutIcon /></IconButton>
                        </Box>
                    </Box>
                </Box>

                <Box sx={{ p: 2, flexGrow: 1, minWidth: 0, overflow: 'hidden' }}>
                    {activeTab ? activeTab.comp : (
                        <Box sx={{ p: 4, textAlign: 'center' }}>
                            <Typography color="text.secondary">No content available for your role.</Typography>
                        </Box>
                    )}
                </Box>
            </Box>
        </Box>
    );
}

export default App;
