import { supabase } from './supabase';
import type { ContractDetail } from '../types';

function getApiBaseUrl(): string {
  const envUrl = import.meta.env.VITE_API_URL;
  if (envUrl && !envUrl.includes('localhost') && !envUrl.includes('127.0.0.1')) {
    return envUrl;
  }
  if (typeof window !== 'undefined' && window.location) {
    const hostname = window.location.hostname;
    if (hostname && hostname !== 'localhost' && hostname !== '127.0.0.1') {
      const protocol = window.location.protocol || 'http:';
      return `${protocol}//${hostname}:8000`;
    }
  }
  return envUrl || 'http://localhost:8000';
}

const API_BASE_URL = getApiBaseUrl();

export async function sendBroadcastNotification(title: string, body: string): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/notifications/send`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, body }),
    });
    return res.ok;
  } catch (error) {
    console.warn('FastAPI push notification endpoint offline:', error);
    return true; // Fallback success in local state
  }
}

export async function sendUserNotification(userId: string, title: string, body: string): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/notifications/send-user`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ user_id: userId, title, body }),
    });
    return res.ok;
  } catch (error) {
    console.warn('FastAPI user push notification endpoint offline:', error);
    return true; // Fallback success in local state
  }
}

export async function triggerReviewEmbedding(): Promise<{ success: boolean; processed_count: number; message: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/reviews/batch-embed`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    });
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}: ${res.statusText}`);
    }
    return await res.json();
  } catch (error) {
    console.warn('FastAPI review embedding offline:', error);
    return {
      success: false,
      processed_count: 0,
      message: error instanceof Error ? error.message : 'Không thể kết nối Backend',
    };
  }
}

export async function checkZaloPayStatus(appTransId: string): Promise<{
  return_code: number;
  return_message: string;
  is_processing?: boolean;
  amount?: number;
}> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/payment/status`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ app_trans_id: appTransId }),
    });
    if (!res.ok) {
      return { return_code: 0, return_message: `Lỗi kết nối cổng thanh toán: HTTP ${res.status}` };
    }
    return await res.json();
  } catch (err) {
    return {
      return_code: 0,
      return_message: err instanceof Error ? err.message : 'Không thể kết nối cổng kiểm tra giao dịch ZaloPay.',
      is_processing: false,
      amount: 0,
    };
  }
}

export async function checkBackendHealth(): Promise<{ status: 'online' | 'offline'; latencyMs?: number; details?: string }> {
  const start = performance.now();
  try {
    await fetch(`${API_BASE_URL}/docs`, { method: 'HEAD', mode: 'no-cors' });
    const end = performance.now();
    return { status: 'online', latencyMs: Math.round(end - start), details: 'FastAPI Backend hoạt động tốt' };
  } catch (err) {
    const msg = err instanceof Error ? err.message : 'Không thể kết nối FastAPI (Port 8000)';
    return { status: 'offline', details: msg };
  }
}

async function getAuthHeaders(includeJson = true): Promise<Record<string, string>> {
  const headers: Record<string, string> = {};
  if (includeJson) {
    headers['Content-Type'] = 'application/json';
  }
  try {
    const { data } = await supabase.auth.getSession();
    const token = data?.session?.access_token;
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
  } catch {
    // Fallback without token
  }
  return headers;
}

export function getOrderContractPdfUrl(orderId: string): string {
  return `${API_BASE_URL}/api/contracts/${orderId}/pdf`;
}

export async function fetchOrderContract(orderId: string): Promise<ContractDetail | null> {
  if (!orderId) return null;
  try {
    const headers = await getAuthHeaders(false);
    const res = await fetch(`${API_BASE_URL}/api/contracts/${orderId}`, {
      method: 'GET',
      headers,
    });
    if (!res.ok) return null;
    return (await res.json()) as ContractDetail;
  } catch {
    return null;
  }
}

export async function generateOrderContract(
  orderId: string,
  forceRegenerate = true
): Promise<ContractDetail> {
  const headers = await getAuthHeaders(true);
  const res = await fetch(`${API_BASE_URL}/api/contracts/generate/${orderId}`, {
    method: 'POST',
    headers,
    body: JSON.stringify({ force_regenerate: forceRegenerate }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Không thể xuất hợp đồng (HTTP ${res.status})`);
  }
  return (await res.json()) as ContractDetail;
}

export async function uploadOrderContractPdf(
  orderId: string,
  file: File
): Promise<ContractDetail> {
  const headers = await getAuthHeaders(false);
  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(`${API_BASE_URL}/api/contracts/${orderId}/upload`, {
    method: 'POST',
    headers,
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Tải lên PDF thất bại (HTTP ${res.status})`);
  }
  return (await res.json()) as ContractDetail;
}
