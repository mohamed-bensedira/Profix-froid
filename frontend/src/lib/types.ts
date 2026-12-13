export type Role = 'admin' | 'manager' | 'technician'
export type EquipmentStatus = 'active' | 'out_of_service' | 'retired'
export type ContractStatus = 'draft' | 'active' | 'paused' | 'expired' | 'cancelled'
export type InterventionStatus = 'requested' | 'scheduled' | 'in_progress' | 'completed' | 'cancelled'
export type Priority = 'low' | 'normal' | 'high' | 'urgent'

export interface Branch { id: number; name: string; code: string; city: string; address: string | null; phone: string | null; is_active: boolean; created_at: string; updated_at: string }

export interface User {
  id: number
  email: string
  full_name: string
  role: Role
  is_active: boolean
  created_at: string
  branch_id: number | null
  mfa_enabled?: boolean
  locked_until?: string | null
}
export interface Page<T> { items: T[]; total: number; page: number; page_size: number; pages: number }
export interface Customer {
  id: number; company_name: string; contact_name: string; phone: string; email: string | null; branch_id: number | null
  address: string; city: string; notes: string | null; nif?: string | null; rc_number?: string | null; nis?: string | null; tax_article?: string | null; is_active: boolean; created_at: string; updated_at: string
}
export interface Equipment {
  id: number; customer_id: number; label: string; category: string; brand: string | null; model: string | null
  serial_number: string | null; location: string | null; installation_date: string | null; status: EquipmentStatus
  last_maintenance_at: string | null; next_maintenance_at: string | null; temp_min_c: string | null; temp_max_c: string | null; has_ingest_key: boolean; created_at: string; updated_at: string
}
export interface Contract {
  id: number; customer_id: number; reference: string; plan_name: string; start_date: string; end_date: string
  monthly_fee: string; visit_frequency_months: number; status: ContractStatus; terms: string | null
}
export interface InterventionLog {
  id: number; actor_user_id: number; from_status: InterventionStatus | null; to_status: InterventionStatus; note: string | null; created_at: string
}
export interface Intervention {
  id: number; reference: string; customer_id: number; equipment_id: number | null; assigned_to_user_id: number | null
  created_by_user_id: number; title: string; description: string | null; priority: Priority; status: InterventionStatus
  scheduled_at: string | null; started_at: string | null; completed_at: string | null; diagnosis: string | null
  work_performed: string | null; amount: string | null; created_at: string; updated_at: string; logs: InterventionLog[]; contract_id: number | null; maintenance_due_date: string | null; auto_source?: string | null
}
export interface Part {
  id: number; branch_id: number | null; sku: string; name: string; category: string; unit: string
  unit_price: string; stock_quantity: string; reorder_level: string; is_active: boolean; created_at: string; updated_at: string
}
export interface PartUsage { id: number; part_id: number; sku: string; name: string; quantity: string; unit: string; unit_price: string; line_total: string }
export interface Attachment { id: number; intervention_id: number; original_filename: string; content_type: string; size_bytes: number; created_at: string }
export interface StockMovement { id: number; part_id: number; user_id: number; intervention_id: number | null; movement_type: string; quantity: string; note: string; created_at: string }

export interface DashboardSummary {
  customers_total: number; equipment_total: number; active_contracts: number; open_interventions: number
  urgent_interventions: number; scheduled_today: number
  invoiced_month?: string; outstanding_total?: string; overdue_invoices?: number; low_stock_parts?: number
}

export type QuoteStatus = 'draft' | 'sent' | 'accepted' | 'rejected' | 'expired' | 'invoiced'
export type InvoiceStatus = 'draft' | 'issued' | 'partially_paid' | 'paid' | 'cancelled'
export type PaymentMethod = 'cash' | 'bank_transfer' | 'cheque' | 'card' | 'other'
export interface DocLine { id: number; position: number; description: string; quantity: string; unit_price: string; line_total: string }
export interface LineInput { description: string; quantity: string; unit_price: string }
export interface Quote {
  id: number; number: string; customer_id: number; customer_name: string; status: QuoteStatus; issue_date: string; valid_until: string
  tva_rate: string; subtotal_ht: string; tva_amount: string; total_ttc: string; notes: string | null; invoice_id: number | null
  lines: DocLine[]; created_at: string; updated_at: string
}
export interface Payment { id: number; amount: string; method: PaymentMethod; paid_on: string; reference: string | null; recorded_by_user_id: number; created_at: string }
export interface InvoiceSummary {
  id: number; number: string | null; status: InvoiceStatus; customer_id: number; customer_name: string; intervention_id: number | null
  contract_id?: number | null; period_start?: string | null; period_end?: string | null
  issue_date: string | null; due_date: string | null; total_ttc: string; amount_paid: string; balance_due: string; overdue: boolean
}
export interface Invoice extends InvoiceSummary {
  tva_rate: string; subtotal_ht: string; tva_amount: string; notes: string | null; quote_id: number | null
  bill_to_name: string | null; bill_to_address: string | null; bill_to_nif: string | null; bill_to_rc: string | null; bill_to_nis: string | null; bill_to_ai: string | null
  cancel_reason: string | null; lines: DocLine[]; payments: Payment[]; created_at: string; updated_at: string
}
export interface AuditLog {
  id: number; created_at: string; actor_user_id: number | null; actor_email: string | null; action: string
  entity_type: string | null; entity_id: number | null; branch_id: number | null; ip_address: string | null; detail: string | null
}
export interface MfaSetup { secret: string; otpauth_uri: string; qr_svg: string }

export interface Reading { id: number; equipment_id: number; value_c: string; recorded_at: string; source: string; out_of_range: boolean }
export interface ReadingResult { reading: Reading; out_of_range: boolean; alert_intervention_id: number | null; alert_created: boolean }
export interface IngestKey { equipment_id: number; key: string }
export interface MonitoringItem {
  equipment_id: number; label: string; customer_id: number; location: string | null
  temp_min_c: string | null; temp_max_c: string | null; last_value_c: string | null; last_at: string | null
  state: 'ok' | 'alert' | 'no_data' | 'stale'; open_alert_intervention_id: number | null
}
