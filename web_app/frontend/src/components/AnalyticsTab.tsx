export const AnalyticsTab = () => {
    return (
        <div style={{ padding: 20 }}>
            <h2>Analytics Dashboard</h2>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
                <div style={{ background: '#fff', height: 200, padding: 20, borderRadius: 8 }}>
                    <h3>Samples by Status</h3>
                    <p>Chart coming soon...</p>
                </div>
                <div style={{ background: '#fff', height: 200, padding: 20, borderRadius: 8 }}>
                    <h3>Workload by Analyst</h3>
                    <p>Chart coming soon...</p>
                </div>
            </div>
        </div>
    );
};
