import { supabase } from '../api/supabaseClient';
import { getApiBaseUrl } from '../config/api';
import {
  ContractData,
  ContractPreviewRequest,
  ContractSignRequest,
} from '../types';

async function getHeaders(): Promise<Record<string, string>> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  try {
    const { data } = await supabase.auth.getSession();
    const token = data?.session?.access_token;
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
  } catch {
    // Fallback without auth header if session unavailable
  }
  return headers;
}

export const contractService = {
  previewContract: async (payload: ContractPreviewRequest): Promise<ContractData> => {
    const baseUrl = getApiBaseUrl();
    const headers = await getHeaders();
    const response = await fetch(`${baseUrl}/api/contracts/preview`, {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || errData.message || 'Không thể tải bản xem trước hợp đồng');
    }

    return (await response.json()) as ContractData;
  },

  signContract: async (payload: ContractSignRequest): Promise<ContractData> => {
    const baseUrl = getApiBaseUrl();
    const headers = await getHeaders();
    const response = await fetch(`${baseUrl}/api/contracts/sign`, {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || errData.message || 'Không thể ký hợp đồng điện tử');
    }

    return (await response.json()) as ContractData;
  },

  getContract: async (orderId: string, autoGenerate = false): Promise<ContractData | null> => {
    if (!orderId) return null;
    const baseUrl = getApiBaseUrl();
    const headers = await getHeaders();
    const qs = autoGenerate ? '?auto_generate=true' : '';
    const response = await fetch(`${baseUrl}/api/contracts/${orderId}${qs}`, {
      method: 'GET',
      headers,
    });

    if (!response.ok) {
      if (response.status === 404) return null;
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || errData.message || 'Không thể tải thông tin hợp đồng');
    }

    return (await response.json()) as ContractData;
  },

  generateContract: async (orderId: string, forceRegenerate = false): Promise<ContractData> => {
    const baseUrl = getApiBaseUrl();
    const headers = await getHeaders();
    const response = await fetch(`${baseUrl}/api/contracts/generate/${orderId}`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ force_regenerate: forceRegenerate }),
    });

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || errData.message || 'Không thể xuất file PDF hợp đồng');
    }

    return (await response.json()) as ContractData;
  },

  getContractPdfUrl: (orderId: string): string => {
    return `${getApiBaseUrl()}/api/contracts/${orderId}/pdf`;
  },
};
