export interface Profile {
  id: string;
  email: string;
  full_name?: string | null;
  phone?: string | null;
  avatar_url?: string | null;
  role: 'user' | 'manager' | 'owner';
  created_at: string;
  updated_at: string;
}

export interface Showroom {
  id: string;
  name: string;
  code: string;
  address: string;
  city: string;
  phone?: string | null;
  email?: string | null;
  image_url?: string | null;
  opening_hours?: string;
  is_active: boolean;
  created_at: string;
  updated_at?: string;
}

export interface Voucher {
  id: string;
  code: string;
  title: string;
  description?: string | null;
  discount_type: 'fixed' | 'percentage';
  discount_value: number;
  max_discount_amount?: number | null;
  min_order_value: number;
  applies_to: 'deposit' | 'total';
  usage_limit?: number | null;
  used_count: number;
  start_date?: string | null;
  end_date?: string | null;
  is_active: boolean;
  created_at?: string;
}

export interface Car {
  id: string;
  make: string;
  model: string;
  year: number;
  engine_hp?: number | null;
  price?: number | null;
  showroom_id?: string | null;
  showroom?: Showroom | null;
  metadata?: {
    transmission?: string;
    fuel_type?: string;
    engine_fuel_type?: string;
    body_type?: string;
    seating_capacity?: number;
    acceleration_0_100?: string;
    top_speed?: string;
    torque?: string;
    fuel_economy?: string;
    color_options?: string[];
    features?: string[];
    gallery?: string[];
    dimensions?: string;
    airbags?: number;
    warranty?: string;
    review?: string;
    [key: string]: any;
  } | null;
  image_url?: string | null;
  stock_quantity: number;
  is_active: boolean;
  created_at: string;
}

export interface SavedCar {
  id: string;
  user_id: string;
  car_id: string;
  created_at: string;
  car?: Car;
}

export type TestDriveStatus = 'pending' | 'confirmed' | 'completed' | 'cancelled';

export interface TestDrive {
  id: string;
  user_id: string;
  car_id: string;
  showroom_id?: string | null;
  scheduled_date: string;
  status: TestDriveStatus;
  notes?: string | null;
  created_at: string;
  car?: Car;
  showroom?: Showroom | null;
}

export type OrderStatus = 'pending' | 'deposit_paid' | 'preparing_car' | 'ready_for_pickup' | 'completed' | 'cancelled';
export type PaymentStatus = 'unpaid' | 'paid' | 'refunded';
export type DepositStatus = 'unpaid' | 'paid' | 'refunded';

export interface Order {
  id: string;
  user_id: string;
  showroom_id?: string | null;
  voucher_id?: string | null;
  total_amount: number;
  deposit_amount: number;
  remaining_amount: number;
  discount_amount: number;
  status: OrderStatus;
  payment_method?: string | null;
  payment_status: PaymentStatus;
  deposit_status: DepositStatus;
  contract_url?: string | null;
  app_trans_id?: string | null;
  phone?: string | null;
  customer_name?: string | null;
  note?: string | null;
  created_at: string;
  updated_at: string;
  order_items?: OrderItem[];
  showroom?: Showroom | null;
  voucher?: Voucher | null;
}

export interface OrderItem {
  id: string;
  order_id: string;
  car_id?: string | null;
  price: number;
  quantity: number;
  created_at: string;
  car?: Car;
}

export interface PaymentItem {
  id: string;
  name: string;
  price: number;
  itemCount: number;
}

export interface PaymentCreateRequest {
  order_id: string;
  items: PaymentItem[];
  email: string;
  address: string;
  name: string;
  phone: string;
  note?: string;
  userid: string;
}

export interface PaymentCreateResponse {
  return_code: number;
  return_message: string;
  order_url?: string;
  zp_trans_token?: string;
  app_trans_id?: string;
}

export interface PaymentStatusRequest {
  app_trans_id: string;
}

export interface PaymentStatusResponse {
  return_code: number;
  return_message: string;
  sub_return_code?: number;
  sub_return_message?: string;
  friendly_message?: string;
  is_waiting_payment?: boolean;
  is_processing?: boolean;
  amount?: number;
  zp_trans_id?: string;
  contract_url?: string;
}

export type ContractStatus =
  | 'draft'
  | 'signed_pending_payment'
  | 'active'
  | 'completed'
  | 'cancelled';

export interface ContractPreviewItem {
  car_id?: string | null;
  make: string;
  model: string;
  year?: number | null;
  price: number;
  quantity: number;
  engine_hp?: number | null;
  fuel_type?: string | null;
  transmission?: string | null;
}

export interface ContractClause {
  title: string;
  paragraphs: string[];
}

export interface ContractData {
  order_id: string;
  contract_number: string;
  status: ContractStatus;
  status_label: string;
  pdf_url?: string | null;
  document_hash: string;
  version: number;
  signed_by_buyer: boolean;
  signed_at?: string | null;
  signature_text?: string | null;
  buyer_name: string;
  buyer_phone: string;
  buyer_email: string;
  buyer_id_number: string;
  buyer_address: string;
  seller_name: string;
  showroom_name: string;
  showroom_address: string;
  showroom_phone: string;
  total_amount: number;
  total_amount_words: string;
  deposit_amount: number;
  deposit_amount_words: string;
  remaining_amount: number;
  remaining_amount_words: string;
  discount_amount: number;
  app_trans_id?: string | null;
  is_custom_upload: boolean;
  generated_at: string;
  items: ContractPreviewItem[];
  clauses: ContractClause[];
}

export interface ContractPreviewRequest {
  buyer_name: string;
  buyer_phone?: string;
  buyer_email?: string;
  buyer_id_number?: string;
  buyer_address?: string;
  showroom_id?: string;
  showroom_name?: string;
  showroom_address?: string;
  showroom_phone?: string;
  items: ContractPreviewItem[];
  total_amount: number;
  deposit_amount: number;
  remaining_amount: number;
  discount_amount?: number;
  voucher_code?: string;
  note?: string;
}

export interface ContractSignRequest {
  order_id: string;
  buyer_name: string;
  buyer_phone?: string;
  buyer_email?: string;
  buyer_id_number?: string;
  buyer_address?: string;
  signature_text: string;
  agreed_terms: boolean;
}

export interface BroadcastNotificationRequest {
  title: string;
  body: string;
}

export interface UserNotificationRequest {
  user_id: string;
  token?: string;
  title: string;
  body: string;
}

export interface Review {
  id: string;
  user_id?: string | null;
  car_id: string;
  rating?: number | null;
  comment?: string | null;
  source?: string | null;
  embedding?: number[] | null;
  created_at: string;
  profiles?: Profile;
}

export interface CarQA {
  id: string;
  car_id: string;
  user_id: string;
  question: string;
  answer?: string | null;
  answered_by?: string | null;
  created_at: string;
  updated_at: string;
  responder?: {
    full_name?: string | null;
    avatar_url?: string | null;
  } | null;
  asker?: {
    full_name?: string | null;
    avatar_url?: string | null;
  } | null;
}

export interface ViewedCar {
  id: string;
  user_id: string;
  car_id: string;
  viewed_at: string;
  car?: Car;
}

export interface SearchHistoryItem {
  id: string;
  user_id: string;
  query_text: string;
  created_at: string;
}

export interface ChatSessionMessage {
  id: string;
  session_id: string;
  user_id?: string | null;
  role: 'user' | 'assistant' | 'system';
  content: string;
  created_at: string;
}

export interface ChatSessionSummary {
  sessionId: string;
  title: string;
  lastMessage: string;
  createdAt: string;
  updatedAt: string;
  messageCount: number;
}

export interface NotificationItem {
  id: string;
  user_id: string;
  title: string;
  content: string;
  type?: 'order' | 'promo' | 'system' | 'test_drive' | null;
  is_read: boolean;
  created_at: string;
}

export interface CartItem {
  id: string;
  user_id: string;
  car_id: string;
  quantity: number;
  created_at: string;
  car?: Car;
}

export type CarSortOption = 'recommended' | 'price_asc' | 'price_desc' | 'hp_desc' | 'year_desc';

export interface CarFilterParams {
  query?: string;
  make?: string;
  bodyType?: string;
  minPrice?: number;
  maxPrice?: number;
  targetYear?: number;
  minHp?: number;
  fuelType?: string;
  transmission?: string;
  showroom_id?: string;
  city?: string;
  sortBy?: CarSortOption;
  limit?: number;
  offset?: number;
}

export interface ExtractedConstraints {
  max_price?: number;
  min_hp?: number;
  make?: string;
  target_year?: number;
  fuel_type?: string;
  is_out_of_scope: boolean;
  soft_intent: string;
}

export interface CarResponse {
  id: string;
  make?: string;
  model?: string;
  year?: number;
  engine_hp?: number | null;
  price?: number | null;
  showroom_id?: string | null;
  showroom?: Showroom | null;
  metadata?: Record<string, any> | null;
  review?: string | null;
  similarity?: number | null;
  rerank_score?: number | null;
  image_url?: string | null;
  stock_quantity?: number;
  is_active?: boolean;
}

export interface SearchProgressEvent {
  stage: 'analyzing' | 'searching' | 'enriching' | 'generating' | 'completed' | 'error';
  step: number;
  total_steps: number;
  label: string;
  detail?: string;
}

export interface SearchDataEvent {
  original_query: string;
  constraints: ExtractedConstraints;
  results: CarResponse[];
  conflict_detected: boolean;
  relaxed_terms?: string[];
}

export interface SearchResponse extends SearchDataEvent {
  ai_message: string;
}

export interface QueryRequest {
  query: string;
  session_id: string;
}
