import { useState } from 'react';
import { Tabs, Tab, Box } from '@mui/material';
import './App.css';
import { PlannerTab } from './components/PlannerTab';
import { AllocationMatrixTab } from './components/AllocationMatrixTab';
import { AvailabilityTab } from './components/AvailabilityTab';
import { AnalyticsTab } from './components/AnalyticsTab';

function App() {
    const [tabIndex, setTabIndex] = useState(0);

    const handleTabChange = (_event: React.SyntheticEvent, newValue: number) => {
        setTabIndex(newValue);
    };

    return (
        <div className="container">
            <header style={{ marginBottom: 0 }}>
                <h1>QC Planner Web</h1>
            </header>

            <Box sx={{ borderBottom: 1, borderColor: 'divider', marginBottom: 2 }}>
                <Tabs value={tabIndex} onChange={handleTabChange} aria-label="planner tabs">
                    <Tab label="Planning dashboard" />
                    <Tab label="Allocation matrix" />
                    <Tab label="Analyst availability" />
                    <Tab label="Analytics" />
                </Tabs>
            </Box>

            {tabIndex === 0 && <PlannerTab />}
            {tabIndex === 1 && <AllocationMatrixTab />}
            {tabIndex === 2 && <AvailabilityTab />}
            {tabIndex === 3 && <AnalyticsTab />}
        </div>
    );
}

export default App;
