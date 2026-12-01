import React, { useEffect, useState } from 'react';
import {
  Linking,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { colors, radii, spacing, typography } from '../../theme';
import { ContractData } from '../../types';
import { formatVnd } from '../../utils/currency';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { ModalSheet } from '../ui/ModalSheet';

interface LegalContractModalProps {
  visible: boolean;
  onClose: () => void;
  contract: ContractData | null;
  mode: 'checkout' | 'view';
  initialSignature?: string;
  onConfirmSign?: (signatureText: string) => void;
  onGeneratePdf?: () => void;
  isGeneratingPdf?: boolean;
}

export const LegalContractModal: React.FC<LegalContractModalProps> = ({
  visible,
  onClose,
  contract,
  mode,
  initialSignature = '',
  onConfirmSign,
  onGeneratePdf,
  isGeneratingPdf = false,
}) => {
  const [signatureInput, setSignatureInput] = useState(initialSignature);

  useEffect(() => {
    if (visible) {
      setSignatureInput(contract?.signature_text || initialSignature || contract?.buyer_name || '');
    }
  }, [visible, initialSignature, contract?.signature_text, contract?.buyer_name]);

  if (!contract) {
    return null;
  }

  const getStatusBadge = () => {
    switch (contract.status) {
      case 'active':
      case 'completed':
        return <Badge label="ĐÃ CÓ HIỆU LỰC PHÁP LÝ" variant="success" size="xs" dot />;
      case 'signed_pending_payment':
        return <Badge label="ĐÃ KÝ — CHỜ CỌC 10%" variant="warning" size="xs" dot />;
      case 'cancelled':
        return <Badge label="ĐÃ HỦY HỢP ĐỒNG" variant="danger" size="xs" dot />;
      default:
        return <Badge label="BẢN XEM TRƯỚC PHÁP LÝ" variant="primary" size="xs" dot />;
    }
  };

  const formattedSignedAt = contract.signed_at
    ? new Date(contract.signed_at).toLocaleString('vi-VN', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
      })
    : null;

  return (
    <ModalSheet
      visible={visible}
      onClose={onClose}
      title="Hợp Đồng Đặt Cọc Mua Bán Xe Ô Tô"
      subtitle={`Số hiệu: ${contract.contract_number}`}
    >
      <View style={styles.container}>
        <View style={styles.statusHeader}>
          {getStatusBadge()}
          <Text style={styles.versionTag}>v{contract.version}</Text>
        </View>

        <ScrollView style={styles.paperScroll} showsVerticalScrollIndicator>
          <View style={styles.paper}>
            {/* Quốc hiệu & Tiêu ngữ */}
            <Text style={styles.quocHieu}>CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM</Text>
            <Text style={styles.tieuNgu}>Độc lập - Tự do - Hạnh phúc</Text>
            <View style={styles.tieuNguLine} />

            <Text style={styles.docTitle}>HỢP ĐỒNG ĐẶT CỌC MUA BÁN XE Ô TÔ</Text>
            <Text style={styles.docNumber}>Số: {contract.contract_number}</Text>

            {/* Căn cứ pháp lý */}
            <View style={styles.basisBox}>
              <Text style={styles.basisText}>
                - Căn cứ Bộ luật Dân sự số 91/2015/QH13 ngày 24/11/2015 (Điều 328 về Đặt cọc);
              </Text>
              <Text style={styles.basisText}>
                - Căn cứ Luật Thương mại số 36/2005/QH11 ngày 14/06/2005;
              </Text>
              <Text style={styles.basisText}>
                - Căn cứ Luật Giao dịch điện tử số 20/2023/QH15 ngày 22/06/2023;
              </Text>
              <Text style={styles.basisText}>
                - Căn cứ thỏa thuận tự nguyện giữa hai bên trên nền tảng AutoMatch AI.
              </Text>
            </View>

            {/* Bên A & Bên B */}
            <View style={styles.partyBlock}>
              <Text style={styles.partyTitle}>BÊN A (BÊN BÁN / BÊN NHẬN ĐẶT CỌC):</Text>
              <Text style={styles.partyLine}>Đơn vị: {contract.seller_name}</Text>
              <Text style={styles.partyLine}>Showroom: {contract.showroom_name}</Text>
              <Text style={styles.partyLine}>Địa chỉ: {contract.showroom_address}</Text>
              <Text style={styles.partyLine}>Hotline: {contract.showroom_phone}</Text>
            </View>

            <View style={styles.partyBlock}>
              <Text style={styles.partyTitle}>BÊN B (BÊN MUA / BÊN ĐẶT CỌC):</Text>
              <Text style={styles.partyLine}>Họ và tên: {contract.buyer_name}</Text>
              <Text style={styles.partyLine}>
                CCCD/CMND: {contract.buyer_id_number || 'Bổ sung khi nhận xe'}
              </Text>
              <Text style={styles.partyLine}>
                Điện thoại: {contract.buyer_phone || 'Chưa cập nhật'} • Email:{' '}
                {contract.buyer_email || 'Chưa cập nhật'}
              </Text>
              <Text style={styles.partyLine}>
                Địa chỉ: {contract.buyer_address || 'Theo hồ sơ khách hàng'}
              </Text>
            </View>

            {/* Tóm tắt tài chính bằng số & bằng chữ */}
            <View style={styles.summaryBox}>
              <Text style={styles.summaryTitle}>TÓM TẮT GIÁ TRỊ PHÁP LÝ</Text>
              <Text style={styles.summaryLine}>
                • Tổng giá trị xe: {formatVnd(contract.total_amount)} ({contract.total_amount_words})
              </Text>
              <Text style={styles.summaryLineHighlight}>
                • Tiền đặt cọc (10%): {formatVnd(contract.deposit_amount)} ({contract.deposit_amount_words})
              </Text>
              <Text style={styles.summaryLine}>
                • Còn lại thanh toán tại Showroom (90%): {formatVnd(contract.remaining_amount)} (
                {contract.remaining_amount_words})
              </Text>
            </View>

            {/* 8 Điều khoản pháp lý */}
            {contract.clauses.map((clause, idx) => (
              <View key={idx} style={styles.clauseBlock}>
                <Text style={styles.clauseTitle}>{clause.title}</Text>
                {clause.paragraphs.map((p, pIdx) => (
                  <Text key={pIdx} style={styles.clauseBody}>
                    {p}
                  </Text>
                ))}
              </View>
            ))}

            {/* Khối xác thực điện tử & Chữ ký 2 bên */}
            <View style={styles.authStampBox}>
              <Text style={styles.authStampTitle}>XÁC THỰC CHỨNG TỪ ĐIỆN TỬ</Text>
              <Text style={styles.authStampLine}>Trạng thái: {contract.status_label}</Text>
              <Text style={styles.authStampLine}>
                Bên B ký điện tử:{' '}
                {contract.signed_by_buyer
                  ? `${contract.signature_text || contract.buyer_name} (${formattedSignedAt || 'Đã xác nhận'})`
                  : 'Chưa xác nhận ký'}
              </Text>
              {contract.app_trans_id && (
                <Text style={styles.authStampLine}>Mã ZaloPay: {contract.app_trans_id}</Text>
              )}
              <Text style={styles.authHash} numberOfLines={2}>
                SHA-256: {contract.document_hash}
              </Text>
            </View>
          </View>
        </ScrollView>

        {/* Footer actions */}
        {mode === 'checkout' ? (
          <View style={styles.footerCheckout}>
            <Text style={styles.sigInputLabel}>Chữ ký điện tử Bên B (Nhập họ và tên):</Text>
            <TextInput
              style={styles.sigInput}
              value={signatureInput}
              onChangeText={setSignatureInput}
              placeholder="Ví dụ: Nguyễn Văn A"
              placeholderTextColor={colors.textMuted}
            />
            <View style={styles.footerButtons}>
              <Button title="Đóng" variant="outline" size="sm" onPress={onClose} style={{ flex: 1 }} />
              <Button
                title="Xác nhận đã đọc & Ký điện tử"
                variant="primary"
                size="sm"
                onPress={() => {
                  const clean = signatureInput.trim() || contract.buyer_name;
                  onConfirmSign?.(clean);
                  onClose();
                }}
                icon={<Ionicons name="checkmark-done-outline" size={14} color="#FFFFFF" />}
                style={{ flex: 2 }}
              />
            </View>
          </View>
        ) : (
          <View style={styles.footerButtons}>
            <Button title="Đóng" variant="outline" size="sm" onPress={onClose} style={{ flex: 1 }} />
            {contract.pdf_url ? (
              <Button
                title="Tải / Mở PDF Hợp Đồng"
                variant="primary"
                size="sm"
                onPress={() => Linking.openURL(contract.pdf_url!)}
                icon={<Ionicons name="download-outline" size={14} color="#FFFFFF" />}
                style={{ flex: 2 }}
              />
            ) : onGeneratePdf ? (
              <Button
                title="Xuất bản PDF Hợp Đồng"
                variant="primary"
                size="sm"
                loading={isGeneratingPdf}
                disabled={isGeneratingPdf}
                onPress={onGeneratePdf}
                icon={<Ionicons name="document-text-outline" size={14} color="#FFFFFF" />}
                style={{ flex: 2 }}
              />
            ) : null}
          </View>
        )}
      </View>
    </ModalSheet>
  );
};

const styles = StyleSheet.create({
  container: {
    gap: spacing.sm,
  },
  statusHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  versionTag: {
    color: colors.textMuted,
    fontSize: 10,
    fontWeight: typography.weights.semibold,
  },
  paperScroll: {
    maxHeight: 380,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: '#CBD5E1',
    backgroundColor: '#FFFFFF',
  },
  paper: {
    padding: spacing.md,
    backgroundColor: '#FFFFFF',
    gap: 8,
  },
  quocHieu: {
    color: '#0F172A',
    fontSize: 11,
    fontWeight: typography.weights.bold,
    textAlign: 'center',
  },
  tieuNgu: {
    color: '#0F172A',
    fontSize: 10.5,
    fontWeight: typography.weights.semibold,
    textAlign: 'center',
  },
  tieuNguLine: {
    width: 110,
    height: 1,
    backgroundColor: '#0F172A',
    alignSelf: 'center',
    marginBottom: 6,
  },
  docTitle: {
    color: '#0F2942',
    fontSize: 13,
    fontWeight: typography.weights.bold,
    textAlign: 'center',
  },
  docNumber: {
    color: '#475569',
    fontSize: 10,
    fontWeight: typography.weights.semibold,
    textAlign: 'center',
    marginBottom: 4,
  },
  basisBox: {
    backgroundColor: '#F8FAFC',
    borderRadius: radii.xs,
    padding: 8,
    gap: 2,
  },
  basisText: {
    color: '#334155',
    fontSize: 9.5,
    fontStyle: 'italic',
    lineHeight: 13,
  },
  partyBlock: {
    borderTopWidth: 1,
    borderTopColor: '#E2E8F0',
    paddingTop: 6,
    gap: 2,
  },
  partyTitle: {
    color: '#0F2942',
    fontSize: 10.5,
    fontWeight: typography.weights.bold,
  },
  partyLine: {
    color: '#1E293B',
    fontSize: 10,
    lineHeight: 14,
  },
  summaryBox: {
    backgroundColor: '#EFF6FF',
    borderWidth: 1,
    borderColor: '#BFDBFE',
    borderRadius: radii.xs,
    padding: 8,
    gap: 3,
  },
  summaryTitle: {
    color: '#1E3A8A',
    fontSize: 10,
    fontWeight: typography.weights.bold,
  },
  summaryLine: {
    color: '#1E293B',
    fontSize: 9.8,
    lineHeight: 14,
  },
  summaryLineHighlight: {
    color: '#1D4ED8',
    fontSize: 10,
    fontWeight: typography.weights.bold,
    lineHeight: 14,
  },
  clauseBlock: {
    gap: 3,
    marginTop: 4,
  },
  clauseTitle: {
    color: '#0F2942',
    fontSize: 10.5,
    fontWeight: typography.weights.bold,
  },
  clauseBody: {
    color: '#1E293B',
    fontSize: 9.8,
    lineHeight: 14.5,
  },
  authStampBox: {
    backgroundColor: '#F0FDF4',
    borderWidth: 1,
    borderColor: '#BBF7D0',
    borderRadius: radii.xs,
    padding: 8,
    gap: 2,
    marginTop: 6,
  },
  authStampTitle: {
    color: '#166534',
    fontSize: 10,
    fontWeight: typography.weights.bold,
  },
  authStampLine: {
    color: '#1E293B',
    fontSize: 9.5,
    lineHeight: 13,
  },
  authHash: {
    color: '#475569',
    fontSize: 8.5,
    fontFamily: 'monospace',
    marginTop: 2,
  },
  footerCheckout: {
    gap: 6,
    paddingTop: 4,
  },
  sigInputLabel: {
    color: colors.textSecondary,
    fontSize: 11,
    fontWeight: typography.weights.medium,
  },
  sigInput: {
    backgroundColor: colors.background,
    borderRadius: radii.sm,
    paddingHorizontal: spacing.md,
    height: 38,
    color: colors.text,
    fontSize: typography.sizes.xs,
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.1)',
  },
  footerButtons: {
    flexDirection: 'row',
    gap: spacing.sm,
    marginTop: 4,
  },
});
