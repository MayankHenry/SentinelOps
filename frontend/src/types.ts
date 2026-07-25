export interface Incident {
  id: string;
  title: string;
  description?: string | null;
  service_name: string | null;
  severity: "medium" | "high" | "critical" | string;
  status:
    | "open"
    | "investigating"
    | "root_cause_identified"
    | "pending_approval"
    | "resolved"
    | "rejected"
    | "investigation_failed"
    | string;
  detected_metric: string | null;
  detected_value: number | null;
  baseline_value: number | null;
  root_cause_hypothesis?: string | null;
  confidence_score?: number | null;
  created_at: string;
  resolved_at?: string | null;
}

export interface WsMessage {
  type: "incident_created" | "incident_updated";
  incident: Incident;
}
