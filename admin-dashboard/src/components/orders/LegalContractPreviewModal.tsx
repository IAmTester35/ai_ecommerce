import React from 'react';
import { Download, Printer, RefreshCw, ShieldCheck } from 'lucide-react';
import type { ContractDetail } from '../../types';
import { Modal } from '../ui/Modal';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { formatVND, formatDateTime } from '../../lib/utils';

interface LegalContractPreviewModalProps {
  isOpen: boolean;
  onClose: () => void;
  contract: ContractDetail | null;
  onRegeneratePdf?: () => Promise<void>;
  isRegenerating?: boolean;
}

export const LegalContractPreviewModal: React.FC<LegalContractPreviewModalProps> = ({
  isOpen,
  onClose,
  contract,
  onRegeneratePdf,
  isRegenerating = false,
}) => {
  if (!contract) return null;

  const statusBadge = () => {
    if (contract.status === 'active' || contract.status === 'completed') {
      return <Badge variant="success" size="sm" dot>Đã có hiệu lực pháp lý</Badge>;
    }
    if (contract.status === 'signed_pending_payment') {
      return <Badge variant="warning" size="sm" dot>Bên mua đã ký — Chờ thanh toán cọc</Badge>;
    }
    if (contract.status === 'cancelled') {
      return <Badge variant="danger" size="sm" dot>Đã hủy hợp đồng</Badge>;
    }
    return <Badge variant="info" size="sm" dot>Bản nháp</Badge>;
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Hợp Đồng Đặt Cọc Mua Bán Xe Ô Tô (Bản Pháp Lý)"
      description={`Số hiệu: ${contract.contract_number} • Phiên bản v${contract.version}`}
      maxWidth="4xl"
    >
      <div className="space-y-4 text-left">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-slate-100">
          <div className="flex items-center gap-2">
            {statusBadge()}
            {contract.is_custom_upload && (
              <Badge variant="neutral" size="sm">Tài liệu PDF tải lên thủ công</Badge>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {onRegeneratePdf && (
              <Button
                variant="outline"
                size="sm"
                leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
                isLoading={isRegenerating}
                onClick={onRegeneratePdf}
              >
                Tạo lại PDF mới nhất
              </Button>
            )}
            <Button
              variant="outline"
              size="sm"
              leftIcon={<Printer className="w-3.5 h-3.5" />}
              onClick={() => window.print()}
            >
              In Hợp Đồng
            </Button>
            {contract.pdf_url && (
              <a
                href={contract.pdf_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold transition-colors"
              >
                <Download className="w-3.5 h-3.5" />
                Tải PDF Pháp Lý
              </a>
            )}
          </div>
        </div>

        {/* A4 Legal Paper Surface */}
        <div className="border border-slate-300 rounded-2xl p-6 sm:p-8 bg-white text-slate-900 space-y-5 font-serif text-xs leading-relaxed shadow-xs">
          {/* Quốc hiệu & Tiêu ngữ */}
          <div className="text-center space-y-1">
            <h3 className="font-bold text-sm uppercase tracking-wide">
              CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
            </h3>
            <p className="font-bold text-xs">Độc lập - Tự do - Hạnh phúc</p>
            <div className="w-36 h-0.5 bg-slate-800 mx-auto" />
            <h4 className="font-bold text-base text-slate-900 pt-3">
              HỢP ĐỒNG ĐẶT CỌC MUA BÁN XE Ô TÔ
            </h4>
            <p className="font-semibold text-slate-600">Số: {contract.contract_number}</p>
          </div>

          {/* Căn cứ pháp lý */}
          <div className="space-y-1 italic text-slate-700 bg-slate-50 p-3 rounded-xl border border-slate-200">
            <p>- Căn cứ Bộ luật Dân sự số 91/2015/QH13 ngày 24/11/2015 (đặc biệt Điều 328 về Đặt cọc);</p>
            <p>- Căn cứ Luật Thương mại số 36/2005/QH11 ngày 14/06/2005;</p>
            <p>- Căn cứ Luật Giao dịch điện tử số 20/2023/QH15 ngày 22/06/2023;</p>
            <p>- Căn cứ thỏa thuận tự nguyện của hai bên trên hệ thống AutoMatch AI.</p>
          </div>

          {/* Bên A & Bên B */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
            <div className="p-3 rounded-xl border border-slate-200 space-y-1">
              <h5 className="font-bold text-slate-900 uppercase text-[11px]">
                BÊN A (BÊN BÁN / BÊN NHẬN ĐẶT CỌC)
              </h5>
              <p><span className="font-semibold">Đơn vị:</span> {contract.seller_name}</p>
              <p><span className="font-semibold">Showroom:</span> {contract.showroom_name}</p>
              <p><span className="font-semibold">Địa chỉ:</span> {contract.showroom_address}</p>
              <p><span className="font-semibold">Hotline:</span> {contract.showroom_phone}</p>
            </div>

            <div className="p-3 rounded-xl border border-slate-200 space-y-1">
              <h5 className="font-bold text-slate-900 uppercase text-[11px]">
                BÊN B (BÊN MUA / BÊN ĐẶT CỌC)
              </h5>
              <p><span className="font-semibold">Họ và tên:</span> {contract.buyer_name}</p>
              <p><span className="font-semibold">CCCD/CMND:</span> {contract.buyer_id_number || 'Bổ sung khi nhận xe'}</p>
              <p><span className="font-semibold">Điện thoại:</span> {contract.buyer_phone || 'Chưa cập nhật'} • <span className="font-semibold">Email:</span> {contract.buyer_email || 'Chưa cập nhật'}</p>
              <p><span className="font-semibold">Địa chỉ:</span> {contract.buyer_address || 'Theo hồ sơ khách hàng'}</p>
            </div>
          </div>

          {/* Bảng giá trị bằng số & bằng chữ */}
          <div className="p-3.5 rounded-xl bg-blue-50/70 border border-blue-200 space-y-1.5 font-sans">
            <div className="flex justify-between">
              <span className="text-slate-700">Tổng giá trị hợp đồng:</span>
              <span className="font-bold text-slate-900">{formatVND(contract.total_amount)}</span>
            </div>
            <p className="text-[11px] italic text-slate-600 text-right">({contract.total_amount_words})</p>
            <div className="flex justify-between pt-1 border-t border-blue-200/70">
              <span className="font-semibold text-blue-900">Tiền đặt cọc online (10%):</span>
              <span className="font-bold text-blue-700">{formatVND(contract.deposit_amount)}</span>
            </div>
            <p className="text-[11px] italic text-blue-800 text-right">({contract.deposit_amount_words})</p>
            <div className="flex justify-between pt-1 border-t border-blue-200/70">
              <span className="text-slate-700">Còn lại thanh toán tại Showroom (90%):</span>
              <span className="font-bold text-slate-900">{formatVND(contract.remaining_amount)}</span>
            </div>
            <p className="text-[11px] italic text-slate-600 text-right">({contract.remaining_amount_words})</p>
          </div>

          {/* Điều 1 -> Điều 8 */}
          <div className="space-y-3">
            {contract.clauses.map((clause, idx) => (
              <div key={idx} className="space-y-1">
                <h5 className="font-bold text-slate-900">{clause.title}</h5>
                {clause.paragraphs.map((p, pIdx) => (
                  <p key={pIdx} className="text-justify text-slate-800">{p}</p>
                ))}
              </div>
            ))}
          </div>

          {/* Khối xác thực điện tử */}
          <div className="p-3.5 rounded-xl bg-emerald-50/70 border border-emerald-200 font-sans space-y-1">
            <div className="flex items-center gap-1.5 font-bold text-emerald-900">
              <ShieldCheck className="w-4 h-4 text-emerald-600" />
              <span>XÁC THỰC CHỨNG TỪ ĐIỆN TỬ (SHA-256)</span>
            </div>
            <p className="text-[11px] text-slate-700">
              Trạng thái: <span className="font-bold">{contract.status_label}</span>
              {contract.app_trans_id ? ` • Mã ZaloPay: ${contract.app_trans_id}` : ''}
            </p>
            <p className="text-[11px] text-slate-700">
              Chữ ký Bên B:{' '}
              <span className="font-semibold">
                {contract.signed_by_buyer
                  ? `${contract.signature_text || contract.buyer_name} (${contract.signed_at ? formatDateTime(contract.signed_at) : 'Đã xác nhận'})`
                  : 'Chưa ký điện tử'}
              </span>
            </p>
            <p className="font-mono text-[10px] text-slate-600 break-all">
              SHA-256: {contract.document_hash}
            </p>
          </div>

          {/* Chữ ký 2 bên */}
          <div className="grid grid-cols-2 gap-6 pt-4 text-center">
            <div>
              <p className="font-bold uppercase">ĐẠI DIỆN BÊN A (BÊN BÁN)</p>
              <p className="text-[10px] text-slate-500 italic">(Xác thực điện tử hệ thống)</p>
              <div className="my-3 py-2 px-3 border border-blue-300 bg-blue-50/60 rounded-lg inline-block">
                <p className="font-bold text-blue-900 text-[11px]">AUTOMATCH AI VIỆT NAM</p>
                <p className="text-[10px] text-blue-700">{contract.showroom_name}</p>
              </div>
              <p className="font-bold text-[11px]">{contract.seller_name}</p>
            </div>
            <div>
              <p className="font-bold uppercase">ĐẠI DIỆN BÊN B (BÊN MUA)</p>
              <p className="text-[10px] text-slate-500 italic">(Ký điện tử, ghi rõ họ tên)</p>
              <div className="my-3 py-3 min-h-12 flex items-center justify-center">
                {contract.signed_by_buyer ? (
                  <p className="font-bold italic text-blue-900 text-sm">
                    {contract.signature_text || contract.buyer_name}
                  </p>
                ) : (
                  <p className="text-slate-400 italic text-[11px]">(Chờ Bên B ký xác nhận)</p>
                )}
              </div>
              <p className="font-bold text-[11px]">{contract.buyer_name}</p>
            </div>
          </div>
        </div>
      </div>
    </Modal>
  );
};
