import { contractService } from '../../services/contractService';
import { supabase } from '../../api/supabaseClient';
import { ContractPreviewRequest, ContractSignRequest } from '../../types';

jest.mock('../../api/supabaseClient', () => ({
  supabase: {
    auth: {
      getSession: jest.fn(),
    },
  },
}));

describe('ContractService Suite - Legal Electronic Vehicle Contracts', () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    globalThis.fetch = jest.fn();
    (supabase.auth.getSession as jest.Mock).mockResolvedValue({
      data: { session: { access_token: 'jwt-test-token' } },
    });
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    jest.clearAllMocks();
  });

  it('previews legal contract with authorization header', async () => {
    const req: ContractPreviewRequest = {
      buyer_name: 'Nguyễn Văn A',
      buyer_phone: '0901234567',
      buyer_email: 'a@test.com',
      buyer_id_number: '001095001234',
      buyer_address: 'Hà Nội',
      items: [{ car_id: 'c1', make: 'Toyota', model: 'Camry', year: 2024, price: 1200000000, quantity: 1 }],
      total_amount: 1200000000,
      deposit_amount: 120000000,
      remaining_amount: 1080000000,
    };

    (globalThis.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: jest.fn().mockResolvedValueOnce({
        order_id: 'PREVIEW',
        contract_number: 'HĐĐC-20261201-PREVIEW/AUTOMATCH',
        status: 'draft',
        clauses: [{ title: 'ĐIỀU 1. ĐỐI TƯỢNG CỦA HỢP ĐỒNG', paragraphs: ['...'] }],
      }),
    });

    const res = await contractService.previewContract(req);
    expect(res.contract_number).toContain('HĐĐC-');
    expect(globalThis.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/api/contracts/preview'),
      expect.objectContaining({
        method: 'POST',
        headers: expect.objectContaining({
          'Content-Type': 'application/json',
          Authorization: 'Bearer jwt-test-token',
        }),
      })
    );
  });

  it('signs contract and returns signed response', async () => {
    const req: ContractSignRequest = {
      order_id: 'order-uuid-1',
      buyer_name: 'Nguyễn Văn A',
      signature_text: 'Nguyễn Văn A',
      agreed_terms: true,
    };

    (globalThis.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: jest.fn().mockResolvedValueOnce({
        order_id: 'order-uuid-1',
        status: 'signed_pending_payment',
        signed_by_buyer: true,
        pdf_url: 'https://storage.example/contract.pdf',
      }),
    });

    const res = await contractService.signContract(req);
    expect(res.signed_by_buyer).toBe(true);
    expect(res.pdf_url).toBe('https://storage.example/contract.pdf');
  });

  it('returns null when getContract receives 404', async () => {
    (globalThis.fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      status: 404,
      json: jest.fn().mockResolvedValueOnce({ detail: 'Not found' }),
    });

    const res = await contractService.getContract('missing-order');
    expect(res).toBeNull();
  });

  it('throws error message when generateContract fails', async () => {
    (globalThis.fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      status: 500,
      json: jest.fn().mockResolvedValueOnce({ detail: 'Lỗi xuất PDF' }),
    });

    await expect(contractService.generateContract('order-1', true)).rejects.toThrow('Lỗi xuất PDF');
  });

  it('builds contract PDF download url', () => {
    const url = contractService.getContractPdfUrl('order-99');
    expect(url).toContain('/api/contracts/order-99/pdf');
  });
});
