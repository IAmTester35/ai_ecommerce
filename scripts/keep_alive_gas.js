/**
 * Google Apps Script (GAS) Keep-Alive cho Supabase
 * Hướng dẫn:
 * 1. Mở https://script.google.com -> Tạo New Project
 * 2. Dán đoạn code này vào file Code.gs (hoặc đổi tên file tùy ý)
 * 3. Vào menu Triggers (biểu tượng đồng hồ) -> Add Trigger:
 *    - Function: keepAliveSupabase
 *    - Event source: Time-driven
 *    - Type: Day timer (chọn 1 ngày 1 lần hoặc chạy khung giờ tùy thích)
 */

const SUPABASE_CONFIG = {
  url: 'https://vafxrjhzgzihjiphvhms.supabase.co',
  anonKey: 'sb_publishable_DjAOlK1l0azyNgfzA9Gv3Q_43bQNxgi'
};

function keepAliveSupabase() {
  // Query bảng showrooms (RLS public read, dung lượng cực nhẹ ~47 bytes)
  const endpoint = `${SUPABASE_CONFIG.url}/rest/v1/showrooms?select=id&limit=1`;

  const options = {
    method: 'get',
    headers: {
      'apikey': SUPABASE_CONFIG.anonKey,
      'Authorization': `Bearer ${SUPABASE_CONFIG.anonKey}`
    },
    muteHttpExceptions: true
  };

  try {
    const startTime = new Date().getTime();
    const response = UrlFetchApp.fetch(endpoint, options);
    const duration = new Date().getTime() - startTime;
    const statusCode = response.getResponseCode();
    const content = response.getContentText();

    if (statusCode === 200) {
      Logger.log(`[SUCCESS] Ping Supabase (${duration}ms): ${content}`);
    } else {
      Logger.log(`[ERROR ${statusCode}] Response: ${content}`);
    }
  } catch (error) {
    Logger.log(`[EXCEPTION] ${error.toString()}`);
  }
}
