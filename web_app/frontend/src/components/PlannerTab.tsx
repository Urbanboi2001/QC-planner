import React, { useEffect, useState } from 'react';
import { api, GridRow, GridResponse, Sample } from '../api';
import { ContextMenu } from './ContextMenu';
import { AllocationDialog } from './AllocationDialog';
import { EditDialog } from './EditDialog';
import '../App.css';

export const PlannerTab = () => {
    const [gridData, setGridData] = useState<GridResponse | null>(null);
    const [loading, setLoading] = useState(true);

    // Context Menu State
    const [menuPos, setMenuPos] = useState<{ mouseX: number; mouseY: number } | null>(null);
    const [selectedRow, setSelectedRow] = useState<GridRow | null>(null);
    const [allocDialogOpen, setAllocDialogOpen] = useState(false);
    const [editDialogOpen, setEditDialogOpen] = useState(false);

    useEffect(() => {
        loadData();
    }, []);

    const loadData = async () => {
        try {
            setLoading(true);
            const data = await api.getGridData();
            setGridData(data);
        } catch (e) {
            console.error(e);
        } finally {
            setLoading(false);
        }
    };

    const handleImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
        if (!e.target.files || e.target.files.length === 0) return;
        const file = e.target.files[0];
        const formData = new FormData();
        formData.append("file", file);
        try {
            setLoading(true);
            await api.uploadFile(formData);
            await loadData();
            alert("Import Successful!");
        } catch (err: any) {
            const msg = err.response?.data?.detail || err.message || "Unknown error";
            alert("Failed to import file:\n" + msg);
        } finally {
            setLoading(false);
        }
    };

    const handleContextMenu = (event: React.MouseEvent, row: GridRow) => {
        event.preventDefault();
        setSelectedRow(row);
        setMenuPos({
            mouseX: event.clientX + 2,
            mouseY: event.clientY - 6,
        });
    };

    const handleAllocate = async (analyst: string, date: string) => {
        if (!selectedRow) return;

        // Use the tests array attached to the row
        const testIds = selectedRow.tests
            .filter(t => t.status === "unallocated")
            .map(t => t.id);

        if (testIds.length === 0) {
            alert("No unallocated tests found for this sample." || "All tests allocated.");
            return;
        }

        try {
            await api.allocateTests(testIds, analyst, date);
            await loadData();
        } catch (e) {
            console.error(e);
            alert("Allocation failed");
        }
    };

    // Helper to adapt GridRow to Sample for EditDialog
    const getSelectedSampleForEdit = (): Sample | null => {
        if (!selectedRow) return null;
        // Construct a partial Sample object from row.data
        return {
            id: selectedRow.id,
            ar_number: (selectedRow.data["AR No."]?.value || "") as string,
            product_name: (selectedRow.data["Product"]?.value || "") as string,
            batch_no: (selectedRow.data["Batch No"]?.value || "") as string,
            received_on: (selectedRow.data["Received"]?.value || "") as string,
            tests: selectedRow.tests, // Keep the relation
            // defaults
            sample_key: "", tentative_receive_date: "", released_on: "", status: ""
        } as Sample;
    };

    const handleSaveEdit = async (id: number, updates: Partial<Sample>) => {
        try {
            await api.updateSample(id, updates);
            await loadData();
        } catch (e) {
            console.error(e);
            alert("Update failed");
        }
    };

    const handleFlag = async (type: string) => {
        if (!selectedRow) return;
        const testIds = selectedRow.tests.map(t => t.id);
        try {
            await api.flagTests(testIds, type);
            await loadData();
        } catch (e) {
            console.error(e);
            alert("Flagging failed");
        }
    };

    return (
        <div className="planner-tab">
            <div className="toolbar" style={{ marginBottom: 10 }}>
                <label htmlFor="file-upload" className="import-btn">
                    Import Excel
                </label>
                <input
                    id="file-upload"
                    type="file"
                    accept=".xlsx, .xls"
                    onChange={handleImport}
                    style={{ display: 'none' }}
                />
                <button onClick={loadData}>Reload</button>
            </div>

            {loading ? (
                <div>Loading Data...</div>
            ) : !gridData ? (
                <div>No data loaded. Please import an Excel file.</div>
            ) : (
                <div className="grid-container" style={{ overflowX: 'auto' }}>
                    <table>
                        <thead>
                            <tr>
                                {gridData.columns.map(col => (
                                    <th key={col} style={{ whiteSpace: 'nowrap', padding: '8px 12px' }}>{col}</th>
                                ))}
                            </tr>
                        </thead>
                        <tbody>
                            {gridData.rows.map(row => (
                                <tr
                                    key={row.id}
                                    onContextMenu={(e) => handleContextMenu(e, row)}
                                    className={selectedRow?.id === row.id ? 'selected-row' : ''}
                                >
                                    {gridData.columns.map(col => {
                                        const cell = row.data[col];
                                        const meta = cell?.meta;
                                        // Visual Logic
                                        const isFlagged = meta?.flag;
                                        const isAllocated = meta?.status === 'allocated';

                                        return (
                                            <td key={col} title={meta?.analyst ? `Allocated to: ${meta.analyst}` : undefined} style={{
                                                color: isFlagged === 'OOS' ? 'red' : isFlagged === 'OOT' ? 'orange' : 'inherit',
                                                fontWeight: isFlagged ? 'bold' : 'normal',
                                                backgroundColor: isAllocated ? '#e6fffa' : 'inherit',
                                                padding: '8px 12px',
                                                borderRight: '1px solid #eee'
                                            }}>
                                                {cell?.value || ""}
                                            </td>
                                        );
                                    })}
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}

            <ContextMenu
                position={menuPos}
                onClose={() => setMenuPos(null)}
                // ... props
                onAllocate={() => {
                    setMenuPos(null);
                    setAllocDialogOpen(true);
                }}
                onEdit={() => {
                    setMenuPos(null);
                    setEditDialogOpen(true);
                }}
                onComplete={() => { setMenuPos(null); alert("Mark Complete not implemented yet"); }}
                onFlag={(type) => { setMenuPos(null); handleFlag(type); }}
            />

            <AllocationDialog
                open={allocDialogOpen}
                onClose={() => setAllocDialogOpen(false)}
                onConfirm={handleAllocate}
            />

            <EditDialog
                open={editDialogOpen}
                sample={getSelectedSampleForEdit()}
                onClose={() => setEditDialogOpen(false)}
                onConfirm={handleSaveEdit}
            />
        </div>
    );
};
