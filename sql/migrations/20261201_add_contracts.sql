-- Migration: Add contracts table and contracts storage bucket for Legal Electronic Vehicle Contracts
-- Date: 2026-12-01

CREATE TABLE IF NOT EXISTS public.contracts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID UNIQUE NOT NULL REFERENCES public.orders(id) ON DELETE CASCADE,
    contract_number TEXT UNIQUE NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'signed_pending_payment', 'active', 'completed', 'cancelled', 'superseded')),
    buyer_name TEXT NOT NULL,
    buyer_phone TEXT,
    buyer_email TEXT,
    buyer_id_number TEXT,
    buyer_address TEXT,
    signed_by_buyer BOOLEAN NOT NULL DEFAULT FALSE,
    signed_at TIMESTAMPTZ,
    signature_text TEXT,
    signature_ip TEXT,
    document_hash TEXT,
    pdf_url TEXT,
    version INT NOT NULL DEFAULT 1,
    is_custom_upload BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_contracts_order_id ON public.contracts(order_id);
CREATE INDEX IF NOT EXISTS idx_contracts_contract_number ON public.contracts(contract_number);

ALTER TABLE public.contracts ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Contracts select policy" ON public.contracts;
CREATE POLICY "Contracts select policy" ON public.contracts
  FOR SELECT USING (
    EXISTS (
      SELECT 1 FROM public.orders
      WHERE orders.id = contracts.order_id
      AND orders.user_id = auth.uid()
    )
    OR public.get_my_role() IN ('manager', 'owner')
  );

DROP POLICY IF EXISTS "Contracts buyer insert policy" ON public.contracts;
CREATE POLICY "Contracts buyer insert policy" ON public.contracts
  FOR INSERT WITH CHECK (
    EXISTS (
      SELECT 1 FROM public.orders
      WHERE orders.id = contracts.order_id
      AND orders.user_id = auth.uid()
    )
    OR public.get_my_role() IN ('manager', 'owner')
  );

DROP POLICY IF EXISTS "Contracts buyer update policy" ON public.contracts;
CREATE POLICY "Contracts buyer update policy" ON public.contracts
  FOR UPDATE USING (
    EXISTS (
      SELECT 1 FROM public.orders
      WHERE orders.id = contracts.order_id
      AND orders.user_id = auth.uid()
    )
    OR public.get_my_role() IN ('manager', 'owner')
  );

DROP POLICY IF EXISTS "Contracts admin full access" ON public.contracts;
CREATE POLICY "Contracts admin full access" ON public.contracts
  FOR ALL USING (public.get_my_role() IN ('manager', 'owner'));

-- Storage bucket for generated & uploaded legal PDF contracts
INSERT INTO storage.buckets (id, name, public)
VALUES ('contracts', 'contracts', true)
ON CONFLICT (id) DO NOTHING;

DROP POLICY IF EXISTS "Contracts bucket public read" ON storage.objects;
CREATE POLICY "Contracts bucket public read" ON storage.objects
  FOR SELECT USING (bucket_id = 'contracts');

DROP POLICY IF EXISTS "Contracts bucket admin write" ON storage.objects;
CREATE POLICY "Contracts bucket admin write" ON storage.objects
  FOR ALL USING (bucket_id = 'contracts' AND public.get_my_role() IN ('manager', 'owner'));
