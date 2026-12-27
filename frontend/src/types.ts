export interface SimulationRequest {
  irradiance: number;
  panel_voltage: number;
  panel_current_at_full_irradiance: number;
  critical_load_w: number;
  noncritical_load_w: number;
  battery_soc_percent: number;
  battery_capacity_wh: number;
  timestep_hours: number;
}

export type OperatingStatus =
  | "load_shedding"
  | "battery_discharge"
  | "solar_surplus"
  | "balanced";

export interface SimulationResult {
  solar_power_w: number;
  total_load_w: number;
  served_critical_load_w: number;
  served_noncritical_load_w: number;
  shed_noncritical_load_w: number;
  battery_charge_wh: number;
  battery_discharge_wh: number;
  battery_soc_percent: number;
  operating_status: OperatingStatus;
  explanation: string;
}

export interface SimulationHistoryRecord {
  id: number;
  input: SimulationRequest;
  result: SimulationResult;
}
