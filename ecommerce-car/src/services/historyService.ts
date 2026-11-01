import { supabase } from '../api/supabaseClient';
import { ChatSessionMessage, ChatSessionSummary, SearchHistoryItem, ViewedCar } from '../types';

export const historyService = {
  logViewedCar: async (userId: string | undefined, carId: string): Promise<ViewedCar> => {
    const record: Record<string, any> = { car_id: carId };
    if (userId) {
      record['user_id'] = userId;
    }

    const { data, error } = await supabase
      .from('viewed_cars')
      .insert([record])
      .select('*, car:cars(*)')
      .single();

    if (error) throw error;
    return data as ViewedCar;
  },

  getRecentlyViewed: async (userId?: string, limit = 10): Promise<ViewedCar[]> => {
    let query = supabase
      .from('viewed_cars')
      .select('*, car:cars(*)')
      .order('viewed_at', { ascending: false })
      .limit(limit);

    if (userId) {
      query = query.eq('user_id', userId);
    }

    const { data, error } = await query;
    if (error) throw error;
    return data as ViewedCar[];
  },

  saveSearchQuery: async (userId: string | undefined, queryText: string): Promise<SearchHistoryItem> => {
    const record: Record<string, any> = { query_text: queryText };
    if (userId) {
      record['user_id'] = userId;
    }

    const { data, error } = await supabase
      .from('search_history')
      .insert([record])
      .select()
      .single();

    if (error) throw error;
    return data as SearchHistoryItem;
  },

  getSearchHistory: async (userId?: string, limit = 10): Promise<SearchHistoryItem[]> => {
    let query = supabase
      .from('search_history')
      .select('*')
      .order('created_at', { ascending: false })
      .limit(limit);

    if (userId) {
      query = query.eq('user_id', userId);
    }

    const { data, error } = await query;
    if (error) throw error;
    return data as SearchHistoryItem[];
  },

  getUserChatSessions: async (userId: string): Promise<ChatSessionSummary[]> => {
    const { data, error } = await supabase
      .from('chat_sessions')
      .select('id, session_id, role, content, created_at')
      .eq('user_id', userId)
      .order('created_at', { ascending: false });

    if (error) throw error;
    if (!data || data.length === 0) return [];

    interface SessionAccumulator {
      sessionId: string;
      firstUserPrompt?: string;
      latestMessage: string;
      createdAt: string;
      updatedAt: string;
      messageCount: number;
    }

    const sessionsMap = new Map<string, SessionAccumulator>();

    for (const item of data) {
      const cleaned = (item.content || '').replace(/\s+/g, ' ').trim();
      const existing = sessionsMap.get(item.session_id);

      if (!existing) {
        sessionsMap.set(item.session_id, {
          sessionId: item.session_id,
          firstUserPrompt: item.role === 'user' && cleaned ? cleaned : undefined,
          latestMessage: cleaned,
          createdAt: item.created_at,
          updatedAt: item.created_at,
          messageCount: 1,
        });
      } else {
        existing.messageCount += 1;
        // Đang duyệt lùi dần về quá khứ (DESC), item sau cùng sẽ là mốc bắt đầu
        existing.createdAt = item.created_at;
        // Luôn gán để tin nhắn user sớm nhất (cũ nhất) trở thành tiêu đề đại diện
        if (item.role === 'user' && cleaned) {
          existing.firstUserPrompt = cleaned;
        }
      }
    }

    return Array.from(sessionsMap.values())
      .map((item) => {
        const rawTitle = item.firstUserPrompt || item.latestMessage || 'Đoạn trò chuyện';
        const title = rawTitle.length > 55 ? rawTitle.slice(0, 52) + '...' : rawTitle;

        return {
          sessionId: item.sessionId,
          title,
          lastMessage: item.latestMessage,
          createdAt: item.createdAt,
          updatedAt: item.updatedAt,
          messageCount: item.messageCount,
        };
      })
      .sort((a, b) => new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime());
  },

  getChatHistory: async (sessionId: string): Promise<ChatSessionMessage[]> => {
    const { data, error } = await supabase
      .from('chat_sessions')
      .select('*')
      .eq('session_id', sessionId)
      .order('created_at', { ascending: true });

    if (error) throw error;
    return data as ChatSessionMessage[];
  },

  deleteChatSession: async (sessionId: string, userId?: string): Promise<void> => {
    let query = supabase.from('chat_sessions').delete().eq('session_id', sessionId);
    if (userId) {
      query = query.eq('user_id', userId);
    }
    const { error } = await query;
    if (error) throw error;
  },

  clearAllChatSessions: async (userId: string): Promise<void> => {
    const { error } = await supabase.from('chat_sessions').delete().eq('user_id', userId);
    if (error) throw error;
  },
};
