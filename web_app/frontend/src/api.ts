import axios from 'axios';

const API_URL = import.meta.env.DEV ? 'http://localhost:8000' : '';

axios.interceptors.request.use((config) => {
    const token = localStorage.getItem('qc_token');
    if (token) {
        config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
});

export interface Sample {
    id: number;
    sample_key: string;
    ar_number: string;
    product_name: string;
    sample_type: string | null;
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
    hypo_count: number;
    retest_count: number;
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

    getAllocationMatrix: async (startDate?: string, endDate?: string, fixedAnalyst?: string) => {
        let url = `${API_URL}/matrix`;
        const params = new URLSearchParams();
        if (startDate) params.append('start_date', startDate);
        if (endDate) params.append('end_date', endDate);
        if (fixedAnalyst) params.append('fixed_analyst', fixedAnalyst);
        if (params.toString()) url += `?${params.toString()}`;

        const res = await axios.get(url);
        return res.data;
    },

    allocateTests: async (testIds: number[], analyst: string, date: string) => {
        const res = await axios.post(`${API_URL}/allocate`, { test_ids: testIds, analyst, date });
        return res.data;
    },

    stageTests: async (testIds: number[], stageType: string, analyst: string, date: string) => {
        const res = await axios.post(`${API_URL}/stage`, { test_ids: testIds, stage_type: stageType, analyst, date });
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

    clearShifts: async () => {
        const res = await axios.delete(`${API_URL}/shifts`);
        return res.data;
    },

    getGridData: async () => {
        const res = await axios.get<GridResponse>(`${API_URL}/grid-data`);
        return res.data;
    },

    completeTests: async (testIds: number[]) => {
        const res = await axios.post(`${API_URL}/complete`, { test_ids: testIds });
        return res.data;
    },
    performTestAction: async (testId: number, action: 'start' | 'pause' | 'handover', newAnalyst?: string, newDate?: string, handoverNote?: string) => {
        const res = await axios.post(`${API_URL}/tests/${testId}/action`, { action, new_analyst: newAnalyst, new_date: newDate, handover_note: handoverNote });
        return res.data;
    },
    markOutsideLab: async (testIds: number[]) => {
        const res = await axios.post(`${API_URL}/outside-lab`, { test_ids: testIds, action: "send" });
        return res.data;
    },
    outsideLab: async (testIds: number[]) => {
        const res = await axios.post(`${API_URL}/outside-lab`, { test_ids: testIds, action: "send" });
        return res.data;
    },

    getAnalytics: async (fixedAnalyst?: string, month?: string, sampleType?: string) => {
        let url = `${API_URL}/analytics`;
        const params = new URLSearchParams();
        if (fixedAnalyst) params.append('fixed_analyst', fixedAnalyst);
        if (month) params.append('month', month);
        if (sampleType) params.append('sample_type', sampleType);
        
        if (params.toString()) url += `?${params.toString()}`;
        const res = await axios.get(url);
        return res.data;
    },

    exportGrid: async () => {
        const res = await axios.get(`${API_URL}/export`, { responseType: 'blob' });
        return res.data;
    },

    getSetting: async (key: string) => {
        const res = await axios.get(`${API_URL}/settings/${key}`);
        return res.data;
    },

    updateSetting: async (key: string, value: any) => {
        const res = await axios.post(`${API_URL}/settings/`, { key, value });
        return res.data;
    },

    getHPLCInstruments: async () => {
        const res = await axios.get(`${API_URL}/hplc/instruments`);
        return res.data;
    },
    getHPLCQueue: async () => {
        const res = await axios.get(`${API_URL}/hplc/queue`);
        return res.data;
    },
    getActiveHPLCAllocations: async () => {
        const res = await axios.get(`${API_URL}/hplc/active_allocations`);
        return res.data;
    },
    allocateHPLC: async (testAllocationId: number, hplcId: number) => {
        const res = await axios.post(`${API_URL}/hplc/allocate`, { test_allocation_id: testAllocationId, hplc_id: hplcId });
        return res.data;
    },
    updateHPLCStatus: async (allocId: number, status: string) => {
        const res = await axios.post(`${API_URL}/hplc/allocation/${allocId}/status`, { status });
        return res.data;
    },

    importKitting: async (formData: FormData) => {
        const res = await axios.post(`${API_URL}/import/kitting`, formData, {
            headers: { 'Content-Type': 'multipart/form-data' }
        });
        return res.data;
    },

    getDailyKitting: async (date: string) => {
        const res = await axios.get(`${API_URL}/kitting/daily`, { params: { date } });
        return res.data;
    },

    getKittingMaster: async () => {
        const res = await axios.get(`${API_URL}/kitting/master`);
        return res.data;
    },
    
    getPrepGroups: async () => {
        const res = await axios.get<PrepGroupMaster[]>(`${API_URL}/prep-group-master`);
        return res.data;
    },
    createPrepGroup: async (data: Partial<PrepGroupMaster>) => {
        const res = await axios.post(`${API_URL}/prep-group-master`, data);
        return res.data;
    },
    updatePrepGroup: async (id: number, data: Partial<PrepGroupMaster>) => {
        const res = await axios.put(`${API_URL}/prep-group-master/${id}`, data);
        return res.data;
    },
    deletePrepGroup: async (id: number) => {
        const res = await axios.delete(`${API_URL}/prep-group-master/${id}`);
        return res.data;
    },
    importPrepGroup: async (formData: FormData) => {
        const res = await axios.post(`${API_URL}/import/prep-group`, formData, {
            headers: { 'Content-Type': 'multipart/form-data' }
        });
        return res.data;
    },
    downloadPrepGroupTemplate: async () => {
        const res = await axios.get(`${API_URL}/export/prep-group-template`, { responseType: 'blob' });
        if (res.data.type && res.data.type.includes('text/html')) {
            alert("Error: The server returned a web page instead of an Excel file. This usually means the new API endpoint is not active yet. Please fully close and restart the Python backend server (run.py).");
            return;
        }
        const url = window.URL.createObjectURL(new Blob([res.data]));
        const link = document.createElement('a');
        link.href = url;
        link.setAttribute('download', 'Prep_Group_Template.xlsx');
        document.body.appendChild(link);
        link.click();
        link.remove();
    },
    downloadSampleTemplate: async () => {
        const res = await axios.get(`${API_URL}/export/sample-template`, { responseType: 'blob' });
        if (res.data.type && res.data.type.includes('text/html')) {
            alert("Error: The server returned a web page instead of an Excel file. This usually means the new API endpoint is not active yet. Please fully close and restart the Python backend server (run.py).");
            return;
        }
        const url = window.URL.createObjectURL(new Blob([res.data]));
        const link = document.createElement('a');
        link.href = url;
        link.setAttribute('download', 'Sample_Template.xlsx');
        document.body.appendChild(link);
        link.click();
        link.remove();
    },

    getCompletionPrediction: async (): Promise<PredictionResponse> => {
        const res = await axios.get(`${API_URL}/analytics/completion-prediction`);
        return res.data;
    }

};

export const authApi = {
    login: async (params: URLSearchParams) => {
        const res = await axios.post(`${API_URL}/token`, params, {
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded'
            }
        });
        return res.data;
    },
    getUsers: async () => {
        const res = await axios.get(`${API_URL}/users`);
        return res.data;
    },
    createUser: async (user: any) => {
        const res = await axios.post(`${API_URL}/users`, user);
        return res.data;
    },
    deleteUser: async (id: number) => {
        const res = await axios.delete(`${API_URL}/users/${id}`);
        return res.data;
    },
    forgotPassword: async (email: string) => {
        const res = await axios.post(`${API_URL}/forgot-password`, { email });
        return res.data;
    },
    resetPassword: async (token: string, new_password: string) => {
        const res = await axios.post(`${API_URL}/reset-password`, { token, new_password });
        return res.data;
    },
    adminResetPassword: async (userId: number, newPassword: string) => {
        const res = await axios.post(`${API_URL}/admin/reset-password`, { user_id: userId, new_password: newPassword });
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
        hypo_count?: number;
        retest_count?: number;
    };
}

export interface PredictionSummary {
    total_pending_samples: number;
    total_required_hours: number;
    total_available_hours: number;
}

export interface CategoryPrediction {
    category: string;
    deadline: string;
    required_hours: number;
    available_hours_until_deadline: number;
    status: string;
    at_risk_samples: number;
}

export interface HighRiskSample {
    ar_number: string;
    product_name: string;
    sample_type: string;
    deadline: string;
    required_hours: number;
}

export interface PredictionResponse {
    summary: PredictionSummary;
    predictions_by_category: CategoryPrediction[];
    high_risk_samples: HighRiskSample[];
}

export interface PrepGroupMaster {
    id?: number;
    prep_group_id: string;
    product_code: string;
    product_name: string | null;
    test_name: string;
    active_status: boolean;
}
