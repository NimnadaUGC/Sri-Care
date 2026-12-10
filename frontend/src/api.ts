export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch('/api' + path, {
    method, credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = typeof data.detail === 'string' ? data.detail : response.status === 422 ? 'Please check the values you entered.' : 'The service is unavailable. Please try again.';
    throw new ApiError(response.status, message);
  }
  return data;
}

export const money = (cents: number) => new Intl.NumberFormat('en-LK', { style: 'currency', currency: 'LKR' }).format(cents / 100);
export const date = (value: string) => new Intl.DateTimeFormat('en-LK', { day: 'numeric', month: 'short', year: 'numeric' }).format(new Date(value + 'T00:00:00'));
export const timestamp = (value: number) => new Intl.DateTimeFormat('en-LK', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }).format(value * 1000);

export interface Customer { id: string; name: string; phone: string; email: string; account_number: string }
export interface Bill { id: string; period: string; amount_cents: number; due_date: string; status: string; payment_id: string | null }
export interface Payment { id: string; bill_id: string; amount_cents: number; status: string; message: string; gateway_reference: string | null; attempts: number; created_at: number }
export interface Service { code: string; name: string; category: string; price_cents: number; allowance: string; description: string; status: string; target: string | null; message: string }
export interface Notice { id: string; topic: string; title: string; body: string; read: boolean; created_at: number; deliveries: { channel: string; status: string; attempts: number }[] }
export interface Preferences { email: boolean; sms: boolean; push: boolean }
