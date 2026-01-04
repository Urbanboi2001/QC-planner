
import { useState, useEffect } from 'react';
import axios from 'axios';
import { Upload, RefreshCcw } from 'lucide-react';
import DashboardTable from './components/DashboardTable';
import AllocationModal from './components/AllocationModal';

// Define base URL
const API_URL = 'http://localhost:8000';

export type PlannerState = {
  data: any[][]; // Split orient: data
  columns: string[];
  test_columns: number[];
  row_count: number;
};

// Helper types
type Allocation = {
  cells: [number, number][]; // [row, col]
  analyst: string;
  date: string;
}

function App() {
  const [plannerData, setPlannerData] = useState<PlannerState | null>(null);
  const [loading, setLoading] = useState(false);
  const [allocations, setAllocations] = useState<Record<string, any>>({});

  // Modal State
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [selectedCells, setSelectedCells] = useState<[number, number][]>([]);

  // Context Menu State (Simple position)
  const [contextMenu, setContextMenu] = useState<{ x: number, y: number } | null>(null);

  const fetchState = async () => {
    setLoading(true);
    try {
      const res = await axios.get(`${API_URL}/state`);
      // Parse DF JSON
      const df = JSON.parse(res.data.df);

      setPlannerData({
        data: df.data || [],
        columns: df.columns || [],
        test_columns: res.data.test_columns,
        row_count: res.data.row_count
      });
      setAllocations(res.data.allocations || {});
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchState();
  }, []);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files?.[0]) return;
    const formData = new FormData();
    formData.append('file', e.target.files[0]);

    setLoading(true);
    try {
      await axios.post(`${API_URL}/upload`, formData);
      await fetchState();
    } catch (err) {
      alert("Upload failed");
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleAllocate = async (analyst: string, date: string) => {
    try {
      await axios.post(`${API_URL}/allocate`, {
        cells: selectedCells,
        analyst,
        date
      });
      setIsModalOpen(false);
      await fetchState();
    } catch (err) {
      alert("Allocation failed");
      console.error(err);
    }
  };

  const handleComplete = async () => {
    try {
      await axios.post(`${API_URL}/complete`, { cells: selectedCells });
      setContextMenu(null);
      await fetchState();
    } catch (err) {
      alert("Completion failed");
      console.error(err);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col" onClick={() => setContextMenu(null)}>
      {/* Context Menu */}
      {contextMenu && (
        <div
          className="fixed bg-white shadow-lg rounded-lg border border-gray-200 py-1 z-50 w-48"
          style={{ top: contextMenu.y, left: contextMenu.x }}
          onClick={e => e.stopPropagation()}
        >
          <button
            className="w-full text-left px-4 py-2 hover:bg-gray-50 text-sm text-gray-700"
            onClick={() => {
              setContextMenu(null);
              setIsModalOpen(true);
            }}
          >
            Allocate to...
          </button>
          <button
            className="w-full text-left px-4 py-2 hover:bg-gray-50 text-sm text-gray-700"
            onClick={handleComplete}
          >
            Mark Completed
          </button>
        </div>
      )}

      <AllocationModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onAllocate={handleAllocate}
      />
      {/* Header */}
      <header className="bg-white border-b border-gray-200 px-6 py-4 flex items-center justify-between shadow-sm z-10">
        <div className="flex items-center gap-3">
          <div className="bg-blue-600 w-8 h-8 rounded-lg flex items-center justify-center">
            <span className="text-white font-bold">QC</span>
          </div>
          <h1 className="text-xl font-bold text-gray-800 tracking-tight">QC Planner Dashboard</h1>
        </div>

        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 px-4 py-2 bg-white border border-gray-300 rounded-lg cursor-pointer hover:bg-gray-50 transition-colors text-sm font-medium text-gray-700 shadow-sm">
            <Upload size={16} />
            <span>Import Excel</span>
            <input type="file" className="hidden" accept=".xlsx,.xls" onChange={handleFileUpload} />
          </label>

          <button
            onClick={fetchState}
            className="p-2 text-gray-500 hover:text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
            title="Refresh"
          >
            <RefreshCcw size={18} />
          </button>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 p-6 overflow-hidden flex flex-col">
        {loading && !plannerData && (
          <div className="flex items-center justify-center h-full text-gray-400">Loading...</div>
        )}

        {!loading && !plannerData?.row_count && (
          <div className="flex flex-col items-center justify-center h-full text-gray-400 border-2 border-dashed border-gray-200 rounded-xl bg-white/50">
            <Upload size={48} className="mb-4 text-gray-300" />
            <p className="text-lg font-medium text-gray-500">No planning data loaded</p>
            <p className="text-sm">Import an Excel sheet to get started</p>
          </div>
        )}

        {plannerData && plannerData.row_count > 0 && (
          <div className="flex-1 bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden flex flex-col">
            <DashboardTable
              data={plannerData.data}
              columns={plannerData.columns}
              testColumns={new Set(plannerData.test_columns)}
              allocations={allocations}
            />
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
