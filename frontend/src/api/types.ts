// API response types (hand-written to match the DRF serializers).
// drf-spectacular publishes the OpenAPI schema at /api/schema/ if we later
// want to generate these instead.

export type Status = "available" | "on_loan" | "in_service" | "faulty" | "retired";

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface User {
  id: number;
  username: string;
  is_staff: boolean;
}

export interface Category {
  id: number;
  name: string;
  parent: number | null;
}

export type TrackingMode = "serialized" | "bulk";

export interface AssetType {
  id: number;
  name: string;
  number: number | null;
  category: number | null;
  category_name: string | null;
  manufacturer: string;
  model_number: string;
  description: string;
  tracking_mode: TrackingMode;
  quantity_total: number;
  quantity_available: number;
  quantity_on_loan: number;
  location: number | null;
  spot: number | null;
  unit_count: number;
  available_count: number;
  on_loan_count: number;
  faulty_count: number;
}

export interface StockAdjustment {
  id: number;
  delta: number;
  reason: string;
  reason_display: string;
  note: string;
  quantity_after: number;
  created_at: string;
  created_by: string;
}

export interface AssetTypeDetail extends AssetType {
  custom_values: CustomValue[];
  stock_adjustments: StockAdjustment[];
}

export interface CustomValue {
  definition: number;
  definition_name: string;
  field_type: string;
  value: string;
}

export interface Asset {
  id: number;
  asset_tag: string;
  number: number | null;
  asset_type: number;
  asset_type_name: string;
  serial_number: string;
  status: Status;
  status_display: string;
  location: number | null;
  spot: number | null;
  container: number | null;
  purchase_date: string | null;
  purchase_price: string | null;
  supplier: string;
  warranty_until: string | null;
  notes: string;
  effective_location_name: string | null;
  custom_values: CustomValue[];
  images: AssetImage[];
  attachments: AssetAttachment[];
}

export interface AssetImage {
  id: number;
  image: string;
  caption: string;
  uploaded_at: string;
}

export interface AssetAttachment {
  id: number;
  file: string;
  name: string;
  uploaded_at: string;
}

export interface HistoryItem {
  timestamp: string;
  type: string;
  description: string;
}

export interface PackLine {
  label: string;
  expected: number;
  present: number;
  missing: number;
}

export interface AssetSummary {
  id: number;
  asset_tag: string;
  number: number | null;
  asset_type_name: string;
  status: Status;
  status_display: string;
}

export interface Container {
  id: number;
  code: string;
  number: number | null;
  name: string;
  kind: string;
  kind_display: string;
  status: Status;
  status_display: string;
  location: number | null;
  spot: number | null;
  notes: string;
  item_count: number;
  contents?: AssetSummary[];
  packlist?: {
    is_complete: boolean;
    missing_count: number;
    lines: PackLine[];
    extras: AssetSummary[];
  };
}

export interface LoanLine {
  id: number;
  asset_type: number | null;
  asset_type_name: string | null;
  tracking_mode: TrackingMode | null;
  quantity: number;
  asset: number | null;
  asset_number: number | null;
  container: number | null;
  container_code: number | null;
  allocated_numbers: number[];
}

export interface Loan {
  id: number;
  code: string;
  number: number | null;
  kind: string;
  kind_display: string;
  customer: number | null;
  customer_name: string | null;
  job_reference: string;
  notes: string;
  checked_out_at: string | null;
  due_at: string | null;
  returned_at: string | null;
  status: string;
  status_display: string;
  is_overdue: boolean;
  lines: LoanLine[];
}

export interface FaultReport {
  id: number;
  asset: number;
  asset_tag: string;
  reported_at: string;
  reported_by: string;
  description: string;
  severity: string;
  severity_display: string;
  status: string;
  status_display: string;
  resolved_at: string | null;
  resolution: string;
}

export interface ServiceRecord {
  id: number;
  asset: number;
  asset_tag: string;
  date: string;
  record_type: string;
  record_type_display: string;
  description: string;
  performed_by: string;
  cost: string | null;
}

export interface CustomFieldDefinition {
  id: number;
  name: string;
  field_type: "text" | "number" | "date" | "bool" | "select";
  options: string;
  options_list: string[];
  required: boolean;
  applies_to: string;
  target_asset_type: number | null;
}

export interface PickListLine {
  id: number;
  asset_type: number | null;
  asset: number | null;
  container: number | null;
  quantity: number;
  picked: boolean;
}

export interface PickList {
  id: number;
  code: string;
  number: number | null;
  kind: string;
  kind_display: string;
  title: string;
  status: string;
  status_display: string;
  linked_container: number | null;
  linked_loan: number | null;
  created_at: string;
  created_by: string;
  lines: PickListLine[];
}

export interface Location {
  id: number;
  name: string;
  description: string;
}

export interface Spot {
  id: number;
  location: number;
  location_name: string;
  name: string;
  description: string;
}

export interface Customer {
  id: number;
  name: string;
  contact: string;
  notes: string;
}

export interface ResolveResult {
  type: string;
  id: number;
  url: string;
}
