import axios from 'axios';

const API_URL = 'http://localhost:8000';

export interface Sample {
    id: number;
    sample_key: string;
    ar_number: string;
    product_name: string;
    batch_no: string;
    tentative_receive_date: string;
    received_on: string;
    released_on: string;
    status: string;
    tests: TestAllocation[];
}

export interface TestAllocation {
    id: number;
    test_name: string;
    status: string; // unallocated, allocated, completed
    analyst: string | null;
    planned_date: string | null;
    flag: string | null; // OOS, OOT, DEV
    history: any[];
}

export const api = {
    getSamples: async () => {
        const res = await axios.get<Sample[]>(`${API_URL}/samples`);
        return res.data;
    },

    updateSample: async (id: number, updates: Partial<Sample>) => {
        const res = await axios.patch(`${API_URL}/samples/${id}`, updates);
        return res.data;
    },

    getAllocationMatrix: async () => {
        const res = await axios.get(`${API_URL}/matrix`);
        return res.data;
    },

    allocateTests: async (testIds: number[], analyst: string, date: string) => {
        const res = await axios.post(`${API_URL}/allocate`, { test_ids: testIds, analyst, date });
        return res.data;
    },

    flagTests: async (testIds: number[], flagType: string) => {
        const res = await axios.post(`${API_URL}/flag`, { test_ids: testIds, flag_type: flagType });
        return res.data;
    },

    uploadFile: async (formData: FormData) => {
        const res = await axios.post(`${API_URL}/import`, formData, {
            headers: { 'Content-Type': 'multipart/form-data' }
        });
        return res.data;
    },

    uploadShifts: async (formData: FormData) => {
        const res = await axios.post(`${API_URL}/upload-shifts`, formData, {
            headers: { 'Content-Type': 'multipart/form-data' }
        });
        return res.data;
    },

    getShifts: async () => {
        const res = await axios.get<AnalystShift[]>(`${API_URL}/shifts`);
        return res.data;
    },

    getGridData: async () => {
        const res = await axios.get<GridResponse>(`${API_URL}/grid-data`);
        return res.data;
    }
};

export interface AnalystShift {
    id: number;
    analyst_name: string;
    role?: string;
    date: string;
    shift_code: string;
}

export interface GridResponse {
    columns: string[];
    rows: GridRow[];
}

export interface GridRow {
    id: number;
    data: Record<string, CellData>;
    tests: TestAllocation[]; // for context menu reference
}

interface CellData {
    value: string;
    meta?: {
        id: number;
        status: string;
        flag?: string;
        analyst?: string;
    };
}
