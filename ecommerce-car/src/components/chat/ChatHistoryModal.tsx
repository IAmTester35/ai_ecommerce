import React, { useState, useEffect, useCallback } from 'react';
import {
  View,
  Text,
  StyleSheet,
  Modal,
  TouchableOpacity,
  FlatList,
  ActivityIndicator,
  TextInput,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { colors, radii, spacing, typography } from '../../theme';
import { ChatSessionSummary } from '../../types';
import { historyService } from '../../services/historyService';
import { useAuthStore } from '../../store/useAuthStore';
import { globalAlert } from '../../store/useDialogStore';

interface ChatHistoryModalProps {
  visible: boolean;
  onClose: () => void;
  currentSessionId: string;
  onSelectSession: (sessionId: string) => void;
  onNewChat: () => void;
}

const formatSessionTime = (isoString: string): string => {
  try {
    const d = new Date(isoString);
    if (isNaN(d.getTime())) return isoString;
    const now = new Date();
    const diffMs = now.getTime() - d.getTime();
    const diffMin = Math.floor(diffMs / (1000 * 60));
    const diffHours = Math.floor(diffMin / 60);
    const diffDays = Math.floor(diffHours / 24);

    if (diffMin < 1) return 'Vừa xong';
    if (diffMin < 60) return `${diffMin} phút trước`;
    if (diffHours < 24) return `${diffHours} giờ trước`;
    if (diffDays === 1) return 'Hôm qua';
    if (diffDays < 7) return `${diffDays} ngày trước`;

    return d.toLocaleDateString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
    });
  } catch {
    return isoString;
  }
};

export const ChatHistoryModal: React.FC<ChatHistoryModalProps> = ({
  visible,
  onClose,
  currentSessionId,
  onSelectSession,
  onNewChat,
}) => {
  const insets = useSafeAreaInsets();
  const { user } = useAuthStore();
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const loadSessions = useCallback(
    async (isRefresh = false) => {
      if (!user?.id) return;
      if (isRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setLoadError(null);
      try {
        const data = await historyService.getUserChatSessions(user.id);
        setSessions(data);
      } catch (err: any) {
        console.error('[ChatHistoryModal] Failed to load sessions:', err);
        setLoadError(err.message || 'Không thể tải lịch sử trò chuyện.');
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [user?.id]
  );

  useEffect(() => {
    if (visible && user?.id) {
      loadSessions();
    }
    if (!visible) {
      setSearchQuery('');
    }
  }, [visible, user?.id, loadSessions]);

  const handleDeleteSession = (session: ChatSessionSummary) => {
    globalAlert(
      'Xóa đoạn chat',
      `Bạn có chắc chắn muốn xóa đoạn trò chuyện "${session.title}"?`,
      [
        { text: 'Hủy', style: 'cancel' },
        {
          text: 'Xóa',
          style: 'destructive',
          onPress: async () => {
            try {
              setDeletingId(session.sessionId);
              await historyService.deleteChatSession(session.sessionId, user?.id);
              setSessions((prev) => prev.filter((s) => s.sessionId !== session.sessionId));
              if (session.sessionId === currentSessionId) {
                onNewChat();
              }
            } catch (err: any) {
              globalAlert('Lỗi', err.message || 'Không thể xóa đoạn trò chuyện.');
            } finally {
              setDeletingId(null);
            }
          },
        },
      ]
    );
  };

  const handleClearAll = () => {
    if (!user?.id || sessions.length === 0) return;
    globalAlert(
      'Xóa toàn bộ lịch sử',
      'Tất cả lịch sử các đoạn trò chuyện với AI sẽ bị xóa vĩnh viễn. Bạn có chắc chắn muốn xóa?',
      [
        { text: 'Hủy', style: 'cancel' },
        {
          text: 'Xóa tất cả',
          style: 'destructive',
          onPress: async () => {
            try {
              setLoading(true);
              await historyService.clearAllChatSessions(user.id);
              setSessions([]);
              onNewChat();
            } catch (err: any) {
              globalAlert('Lỗi', err.message || 'Không thể xóa lịch sử.');
            } finally {
              setLoading(false);
            }
          },
        },
      ]
    );
  };

  const filteredSessions = sessions.filter((s) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    const title = (s.title || '').toLowerCase();
    const lastMsg = (s.lastMessage || '').toLowerCase();
    return title.includes(q) || lastMsg.includes(q);
  });

  return (
    <Modal
      visible={visible}
      animationType="fade"
      transparent
      onRequestClose={onClose}
    >
      <View style={styles.modalOverlay}>
        <TouchableOpacity
          style={styles.backdropTouch}
          activeOpacity={1}
          onPress={onClose}
        />

        <View style={[styles.modalCard, { paddingBottom: Math.max(insets.bottom, 16) }]}>
          {/* Header */}
          <View style={styles.header}>
            <View style={styles.headerTitleRow}>
              <View style={styles.headerIconBox}>
                <Ionicons name="time" size={16} color={colors.primaryHover} />
              </View>
              <View>
                <Text style={styles.headerTitle}>Lịch sử tư vấn AI</Text>
                {user && sessions.length > 0 && (
                  <Text style={styles.headerSubtitle}>{sessions.length} đoạn trò chuyện đã lưu</Text>
                )}
              </View>
            </View>

            <View style={styles.headerActionRow}>
              {user && sessions.length > 0 && (
                <TouchableOpacity
                  activeOpacity={0.7}
                  style={styles.clearAllBtn}
                  onPress={handleClearAll}
                >
                  <Ionicons name="trash-bin-outline" size={14} color={colors.danger} />
                  <Text style={styles.clearAllText}>Xóa hết</Text>
                </TouchableOpacity>
              )}
              <TouchableOpacity
                activeOpacity={0.7}
                style={styles.closeBtn}
                onPress={onClose}
              >
                <Ionicons name="close" size={20} color={colors.textSecondary} />
              </TouchableOpacity>
            </View>
          </View>

          {/* Search bar if multiple sessions */}
          {user && sessions.length > 3 && (
            <View style={styles.searchBar}>
              <Ionicons name="search-outline" size={14} color={colors.textMuted} style={{ marginRight: 6 }} />
              <TextInput
                style={styles.searchInput}
                placeholder="Tìm kiếm trong lịch sử..."
                placeholderTextColor={colors.textMuted}
                value={searchQuery}
                onChangeText={setSearchQuery}
              />
              {searchQuery.length > 0 && (
                <TouchableOpacity onPress={() => setSearchQuery('')}>
                  <Ionicons name="close-circle" size={14} color={colors.textMuted} />
                </TouchableOpacity>
              )}
            </View>
          )}

          {/* Body Content */}
          <View style={styles.body}>
            {loadError ? (
              <View style={styles.errorContainer}>
                <Ionicons name="alert-circle-outline" size={32} color={colors.danger} />
                <Text style={styles.errorTitle}>Không thể tải lịch sử</Text>
                <Text style={styles.errorDesc}>{loadError}</Text>
                <TouchableOpacity
                  style={styles.retryBtn}
                  activeOpacity={0.8}
                  onPress={() => loadSessions()}
                >
                  <Ionicons name="refresh-outline" size={14} color="#FFFFFF" style={{ marginRight: 6 }} />
                  <Text style={styles.retryBtnText}>Thử lại</Text>
                </TouchableOpacity>
              </View>
            ) : !user ? (
              <View style={styles.guestContainer}>
                <View style={styles.guestIconBox}>
                  <Ionicons name="cloud-offline-outline" size={32} color={colors.primaryHover} />
                </View>
                <Text style={styles.guestTitle}>Đăng nhập để xem lịch sử</Text>
                <Text style={styles.guestDesc}>
                  Các cuộc trò chuyện tư vấn xe với AI sẽ được lưu trữ và đồng bộ hóa tự động khi bạn đăng nhập tài khoản AutoMatch.
                </Text>
                <TouchableOpacity
                  style={styles.loginBtn}
                  activeOpacity={0.8}
                  onPress={() => {
                    onClose();
                    router.push('/(auth)/login' as any);
                  }}
                >
                  <Ionicons name="log-in-outline" size={16} color="#FFFFFF" style={{ marginRight: 6 }} />
                  <Text style={styles.loginBtnText}>Đăng nhập ngay</Text>
                </TouchableOpacity>
              </View>
            ) : loading ? (
              <View style={styles.loadingContainer}>
                <ActivityIndicator size="small" color={colors.primaryHover} />
                <Text style={styles.loadingText}>Đang tải lịch sử trò chuyện...</Text>
              </View>
            ) : filteredSessions.length === 0 ? (
              <View style={styles.emptyContainer}>
                <View style={styles.emptyIconBox}>
                  <Ionicons name="chatbubbles-outline" size={32} color={colors.textMuted} />
                </View>
                <Text style={styles.emptyTitle}>
                  {searchQuery ? 'Không tìm thấy kết quả phù hợp' : 'Chưa có đoạn chat nào'}
                </Text>
                <Text style={styles.emptyDesc}>
                  {searchQuery
                    ? 'Hãy thử tìm kiếm với từ khóa khác.'
                    : 'Các phiên tư vấn tìm xe với AI AutoMatch sẽ được tự động lưu trữ tại đây.'}
                </Text>
              </View>
            ) : (
              <FlatList
                data={filteredSessions}
                keyExtractor={(item) => item.sessionId}
                keyboardShouldPersistTaps="handled"
                refreshing={refreshing}
                onRefresh={() => loadSessions(true)}
                showsVerticalScrollIndicator={false}
                contentContainerStyle={styles.listContent}
                renderItem={({ item }) => {
                  const isActive = item.sessionId === currentSessionId;
                  const isDeleting = deletingId === item.sessionId;

                  return (
                    <TouchableOpacity
                      activeOpacity={0.7}
                      style={[styles.sessionCard, isActive && styles.sessionCardActive]}
                      onPress={() => {
                        onSelectSession(item.sessionId);
                        onClose();
                      }}
                    >
                      <View style={styles.sessionHeaderRow}>
                        <View style={styles.sessionIconBox}>
                          <Ionicons
                            name={isActive ? 'chatbubble-ellipses' : 'chatbubble-outline'}
                            size={14}
                            color={isActive ? colors.primaryHover : colors.textMuted}
                          />
                        </View>
                        <View style={styles.sessionTitleWrapper}>
                          <Text
                            style={[styles.sessionTitle, isActive && styles.sessionTitleActive]}
                            numberOfLines={1}
                          >
                            {item.title}
                          </Text>
                        </View>
                        {isActive && (
                          <View style={styles.activePill}>
                            <View style={styles.activeDot} />
                            <Text style={styles.activePillText}>Đang mở</Text>
                          </View>
                        )}
                      </View>

                      {item.lastMessage ? (
                        <Text style={styles.sessionSnippet} numberOfLines={2}>
                          {item.lastMessage}
                        </Text>
                      ) : null}

                      <View style={styles.sessionFooterRow}>
                        <View style={styles.timeWrapper}>
                          <Ionicons name="time-outline" size={11} color={colors.textMuted} style={{ marginRight: 4 }} />
                          <Text style={styles.timeText}>{formatSessionTime(item.updatedAt)}</Text>
                        </View>

                        <View style={styles.footerRight}>
                          <View style={styles.countBadge}>
                            <Text style={styles.countBadgeText}>{item.messageCount} tin nhắn</Text>
                          </View>
                          <TouchableOpacity
                            activeOpacity={0.7}
                            style={styles.deleteBtn}
                            disabled={isDeleting}
                            onPress={() => handleDeleteSession(item)}
                          >
                            {isDeleting ? (
                              <ActivityIndicator size="small" color={colors.danger} />
                            ) : (
                              <Ionicons name="trash-outline" size={14} color={colors.textMuted} />
                            )}
                          </TouchableOpacity>
                        </View>
                      </View>
                    </TouchableOpacity>
                  );
                }}
              />
            )}
          </View>

          {/* Footer Action */}
          <View style={styles.footer}>
            <TouchableOpacity
              activeOpacity={0.8}
              style={styles.startNewChatBtn}
              onPress={() => {
                onNewChat();
                onClose();
              }}
            >
              <Ionicons name="add" size={16} color="#FFFFFF" style={{ marginRight: 6 }} />
              <Text style={styles.startNewChatText}>Tạo đoạn hội thoại mới</Text>
            </TouchableOpacity>
          </View>
        </View>
      </View>
    </Modal>
  );
};

const styles = StyleSheet.create({
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.72)',
    justifyContent: 'flex-end',
    alignItems: 'center',
  },
  backdropTouch: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
  },
  modalCard: {
    width: '100%',
    maxWidth: 600,
    maxHeight: '85%',
    minHeight: 420,
    backgroundColor: colors.surface,
    borderTopLeftRadius: radii.xl,
    borderTopRightRadius: radii.xl,
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.1)',
    overflow: 'hidden',
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
    borderBottomWidth: 1,
    borderBottomColor: 'rgba(255, 255, 255, 0.06)',
  },
  headerTitleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
  },
  headerIconBox: {
    width: 32,
    height: 32,
    borderRadius: radii.md,
    backgroundColor: 'rgba(235, 10, 40, 0.12)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  headerTitle: {
    color: colors.text,
    fontSize: typography.sizes.sm + 1,
    fontWeight: typography.weights.bold,
  },
  headerSubtitle: {
    color: colors.textSecondary,
    fontSize: 11,
    marginTop: 1,
  },
  headerActionRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
  },
  clearAllBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: radii.sm,
    backgroundColor: 'rgba(239, 68, 68, 0.1)',
  },
  clearAllText: {
    color: colors.danger,
    fontSize: 11,
    fontWeight: typography.weights.medium,
  },
  closeBtn: {
    width: 32,
    height: 32,
    borderRadius: radii.full,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'rgba(255, 255, 255, 0.05)',
  },
  searchBar: {
    flexDirection: 'row',
    alignItems: 'center',
    marginHorizontal: spacing.lg,
    marginTop: spacing.sm,
    backgroundColor: colors.surfaceElevated,
    borderRadius: radii.md,
    paddingHorizontal: spacing.md,
    height: 36,
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.06)',
  },
  searchInput: {
    flex: 1,
    color: colors.text,
    fontSize: typography.sizes.xs,
    paddingVertical: 0,
  },
  body: {
    flex: 1,
    paddingHorizontal: spacing.md,
  },
  listContent: {
    paddingVertical: spacing.sm,
    gap: spacing.xs + 2,
  },
  sessionCard: {
    backgroundColor: colors.surfaceElevated,
    borderRadius: radii.md,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.05)',
  },
  sessionCardActive: {
    borderColor: 'rgba(235, 10, 40, 0.4)',
    backgroundColor: 'rgba(235, 10, 40, 0.05)',
  },
  sessionHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.xs,
  },
  sessionIconBox: {
    width: 22,
    height: 22,
    borderRadius: 6,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'rgba(255, 255, 255, 0.04)',
  },
  sessionTitleWrapper: {
    flex: 1,
    marginLeft: 6,
  },
  sessionTitle: {
    color: colors.text,
    fontSize: typography.sizes.xs + 1,
    fontWeight: typography.weights.semibold,
  },
  sessionTitleActive: {
    color: colors.primaryHover,
  },
  activePill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: 'rgba(235, 10, 40, 0.15)',
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: radii.full,
  },
  activeDot: {
    width: 5,
    height: 5,
    borderRadius: 3,
    backgroundColor: colors.primaryHover,
  },
  activePillText: {
    color: colors.primaryHover,
    fontSize: 9.5,
    fontWeight: typography.weights.bold,
  },
  sessionSnippet: {
    color: colors.textSecondary,
    fontSize: typography.sizes.xs - 0.5,
    lineHeight: 16,
    marginTop: 6,
  },
  sessionFooterRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginTop: spacing.sm,
    paddingTop: spacing.xs,
    borderTopWidth: 1,
    borderTopColor: 'rgba(255, 255, 255, 0.04)',
  },
  timeWrapper: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  timeText: {
    color: colors.textMuted,
    fontSize: 10,
  },
  footerRight: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
  },
  countBadge: {
    backgroundColor: 'rgba(255, 255, 255, 0.05)',
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: radii.sm,
  },
  countBadgeText: {
    color: colors.textSecondary,
    fontSize: 9.5,
  },
  deleteBtn: {
    padding: 4,
    borderRadius: radii.sm,
  },
  guestContainer: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: spacing.xl,
    paddingVertical: spacing.xxl,
  },
  guestIconBox: {
    width: 60,
    height: 60,
    borderRadius: 30,
    backgroundColor: 'rgba(235, 10, 40, 0.1)',
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.md,
  },
  guestTitle: {
    color: colors.text,
    fontSize: typography.sizes.sm + 1,
    fontWeight: typography.weights.bold,
    textAlign: 'center',
    marginBottom: spacing.xs,
  },
  guestDesc: {
    color: colors.textSecondary,
    fontSize: typography.sizes.xs,
    textAlign: 'center',
    lineHeight: 18,
    marginBottom: spacing.lg,
  },
  loginBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.primary,
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.sm + 2,
    borderRadius: radii.full,
  },
  loginBtnText: {
    color: '#FFFFFF',
    fontSize: typography.sizes.xs + 1,
    fontWeight: typography.weights.semibold,
  },
  loadingContainer: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: spacing.xxl,
    gap: spacing.sm,
  },
  loadingText: {
    color: colors.textSecondary,
    fontSize: typography.sizes.xs,
  },
  emptyContainer: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: spacing.xl,
    paddingVertical: spacing.xxl,
  },
  emptyIconBox: {
    width: 60,
    height: 60,
    borderRadius: 30,
    backgroundColor: 'rgba(255, 255, 255, 0.04)',
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.md,
  },
  emptyTitle: {
    color: colors.text,
    fontSize: typography.sizes.sm,
    fontWeight: typography.weights.semibold,
    textAlign: 'center',
    marginBottom: spacing.xs,
  },
  emptyDesc: {
    color: colors.textSecondary,
    fontSize: typography.sizes.xs,
    textAlign: 'center',
    lineHeight: 18,
    marginBottom: spacing.lg,
  },
  errorContainer: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: spacing.xl,
    paddingVertical: spacing.xxl,
    gap: spacing.xs,
  },
  errorTitle: {
    color: colors.text,
    fontSize: typography.sizes.sm,
    fontWeight: typography.weights.semibold,
    textAlign: 'center',
    marginTop: spacing.xs,
  },
  errorDesc: {
    color: colors.textSecondary,
    fontSize: typography.sizes.xs,
    textAlign: 'center',
    marginBottom: spacing.md,
  },
  retryBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.primary,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.xs + 4,
    borderRadius: radii.full,
  },
  retryBtnText: {
    color: '#FFFFFF',
    fontSize: typography.sizes.xs,
    fontWeight: typography.weights.medium,
  },
  footer: {
    paddingHorizontal: spacing.lg,
    paddingTop: spacing.sm,
    borderTopWidth: 1,
    borderTopColor: 'rgba(255, 255, 255, 0.06)',
  },
  startNewChatBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.primary,
    height: 40,
    borderRadius: radii.full,
  },
  startNewChatText: {
    color: '#FFFFFF',
    fontSize: typography.sizes.xs + 1,
    fontWeight: typography.weights.semibold,
  },
});
