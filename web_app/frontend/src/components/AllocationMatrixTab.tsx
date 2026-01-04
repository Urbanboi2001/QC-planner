import { useEffect, useState } from 'react';
import { api } from '../api';

export const AllocationMatrixTab = () => {
    const [matrix, setMatrix] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        const load = async () => {
            try {
                const data = await api.getAllocationMatrix();
                setMatrix(data);
            } catch (e) {
                console.error(e);
            } finally {
                setLoading(false);
            }
        };
        load();
    }, []);

    if (loading) return <div>Loading Matrix...</div>;

    return (
        <div style={{ padding: 20 }}>
            <h2>Allocation Matrix</h2>
            <div style={{ display: 'flex', gap: 20, flexWrap: 'wrap' }}>
                {matrix.map((item: any) => (
                    <div key={item.analyst} style={{
                        background: '#fff',
                        padding: 16,
                        borderRadius: 8,
                        border: '1px solid #ddd',
                        minWidth: 250,
                        maxWidth: 300
                    }}>
                        <h3 style={{ marginTop: 0, borderBottom: '1px solid #eee', paddingBottom: 8 }}>{item.analyst}</h3>
                        <ul style={{ paddingLeft: 20, margin: 0 }}>
                            {item.allocations.map((alloc: any, idx: number) => (
                                <li key={idx} style={{ marginBottom: 8, fontSize: '0.9em' }}>
                                    <strong>{alloc.sample_label}</strong>
                                    <br />
                                    <span style={{ color: '#666' }}>{alloc.tests.join(", ")}</span>
                                </li>
                            ))}
                        </ul>
                        {item.allocations.length === 0 && <span style={{ color: '#999' }}>No allocations</span>}
                    </div>
                ))}
            </div>
            {matrix.length === 0 && <p>No allocations found yet.</p>}
        </div>
    );
};
