import { useState, type FormEvent } from "react";

interface SimulationRequest {
  irradiance: number;
  panel_voltage: number;
  panel_current_at_full_irradiance: number;
  critical_load_w: number;
  noncritical_load_w: number;
  battery_soc_percent: number;
  battery_capacity_wh: number;
  timestep_hours: number;
}

type OperatingStatus =
  | "load_shedding"
  | "battery_discharge"
  | "solar_surplus"
  | "balanced";

interface SimulationResult {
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

type RequestField = keyof SimulationRequest;

const fields: {
  name: RequestField;
  label: string;
  unit: string;
  min: number;
  max?: number;
  step: number;
}[] = [
  {
    name: "irradiance",
    label: "Irradiance",
    unit: "0-1",
    min: 0,
    max: 1,
    step: 0.01,
  },
  {
    name: "panel_voltage",
    label: "Panel voltage",
    unit: "V",
    min: 0,
    step: 0.1,
  },
  {
    name: "panel_current_at_full_irradiance",
    label: "Panel current at full irradiance",
    unit: "A",
    min: 0,
    step: 0.1,
  },
  {
    name: "critical_load_w",
    label: "Critical load",
    unit: "W",
    min: 0,
    step: 1,
  },
  {
    name: "noncritical_load_w",
    label: "Non-critical load",
    unit: "W",
    min: 0,
    step: 1,
  },
  {
    name: "battery_soc_percent",
    label: "Battery state of charge",
    unit: "%",
    min: 0,
    max: 100,
    step: 1,
  },
  {
    name: "battery_capacity_wh",
    label: "Battery capacity",
    unit: "Wh",
    min: Number.MIN_VALUE,
    step: 1,
  },
  {
    name: "timestep_hours",
    label: "Time step",
    unit: "hours",
    min: Number.MIN_VALUE,
    step: 0.1,
  },
];

const initialForm: Record<RequestField, string> = {
  irradiance: "0.75",
  panel_voltage: "24",
  panel_current_at_full_irradiance: "10",
  critical_load_w: "100",
  noncritical_load_w: "50",
  battery_soc_percent: "50",
  battery_capacity_wh: "1000",
  timestep_hours: "1",
};

const apiBaseUrl = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000")
  .trim()
  .replace(/\/+$/, "");

const numberFormatter = new Intl.NumberFormat(undefined, {
  maximumFractionDigits: 2,
});

const statusLabels: Record<OperatingStatus, string> = {
  load_shedding: "Load shedding",
  battery_discharge: "Battery discharge",
  solar_surplus: "Solar surplus",
  balanced: "Balanced",
};

function validateForm(
  values: Record<RequestField, string>,
): { request?: SimulationRequest; errors: Partial<Record<RequestField, string>> } {
  const errors: Partial<Record<RequestField, string>> = {};
  const parsed = {} as SimulationRequest;

  for (const field of fields) {
    const rawValue = values[field.name].trim();
    const value = Number(rawValue);
    if (rawValue === "" || !Number.isFinite(value)) {
      errors[field.name] = "Enter a valid number.";
      continue;
    }

    if (field.max !== undefined && value > field.max) {
      errors[field.name] = `Must be ${field.max} or less.`;
    } else if (
      field.name === "battery_capacity_wh" ||
      field.name === "timestep_hours"
    ) {
      if (value <= 0) errors[field.name] = "Must be greater than zero.";
    } else if (value < 0) {
      errors[field.name] = "Must be zero or greater.";
    }

    parsed[field.name] = value;
  }

  return Object.keys(errors).length > 0 ? { errors } : { request: parsed, errors };
}

function isSimulationResult(value: unknown): value is SimulationResult {
  if (typeof value !== "object" || value === null) return false;
  const result = value as Record<string, unknown>;
  const statuses: OperatingStatus[] = [
    "load_shedding",
    "battery_discharge",
    "solar_surplus",
    "balanced",
  ];
  const numericFields: (keyof SimulationResult)[] = [
    "solar_power_w",
    "total_load_w",
    "served_critical_load_w",
    "served_noncritical_load_w",
    "shed_noncritical_load_w",
    "battery_charge_wh",
    "battery_discharge_wh",
    "battery_soc_percent",
  ];

  return (
    numericFields.every(
      (field) => typeof result[field] === "number" && Number.isFinite(result[field]),
    ) &&
    typeof result.operating_status === "string" &&
    statuses.includes(result.operating_status as OperatingStatus) &&
    typeof result.explanation === "string"
  );
}

function getApiErrorMessage(payload: unknown): string {
  if (typeof payload !== "object" || payload === null) {
    return "The API rejected the request.";
  }
  const detail = (payload as { detail?: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item !== "object" || item === null) return String(item);
        const issue = item as { loc?: unknown; msg?: unknown };
        const location = Array.isArray(issue.loc)
          ? issue.loc.filter((part) => part !== "body").join(".")
          : "";
        return [location, typeof issue.msg === "string" ? issue.msg : "Invalid value"]
          .filter(Boolean)
          .join(": ");
      })
      .join(" ");
  }
  return "The API rejected the request.";
}

function App() {
  const [form, setForm] = useState(initialForm);
  const [fieldErrors, setFieldErrors] = useState<
    Partial<Record<RequestField, string>>
  >({});
  const [result, setResult] = useState<SimulationResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{
    kind: "network" | "api";
    message: string;
  } | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setResult(null);
    setError(null);

    const validation = validateForm(form);
    setFieldErrors(validation.errors);
    if (!validation.request) return;

    setLoading(true);
    let response: Response;
    try {
      response = await fetch(`${apiBaseUrl}/api/v1/simulation/step`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(validation.request),
      });
    } catch {
      setError({
        kind: "network",
        message: `Could not reach the API at ${apiBaseUrl}. Check that the backend is running and the API URL is correct.`,
      });
      setLoading(false);
      return;
    }

    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      setError({
        kind: "api",
        message: `The API returned an unreadable response (HTTP ${response.status}).`,
      });
      setLoading(false);
      return;
    }

    if (!response.ok) {
      setError({
        kind: "api",
        message: `API error (HTTP ${response.status}): ${getApiErrorMessage(payload)}`,
      });
      setLoading(false);
      return;
    }

    if (!isSimulationResult(payload)) {
      setError({
        kind: "api",
        message: "The API response did not match the expected simulation result.",
      });
      setLoading(false);
      return;
    }

    setResult(payload);
    setLoading(false);
  }

  function updateField(name: RequestField, value: string) {
    setForm((current) => ({ ...current, [name]: value }));
    setFieldErrors((current) => ({ ...current, [name]: undefined }));
    setError(null);
  }

  const batteryFlow =
    result?.battery_charge_wh
      ? `Charging ${numberFormatter.format(result.battery_charge_wh)} Wh`
      : result?.battery_discharge_wh
        ? `Discharging ${numberFormatter.format(result.battery_discharge_wh)} Wh`
        : "No charge or discharge";

  return (
    <main className="page-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Solar Microgrid dashboard home">
          <span className="brand-mark" aria-hidden="true">
            S
          </span>
          <span>FIELDNOTES <span className="brand-divider">/</span> ENERGY</span>
        </a>
        <span className="environment-tag">
          <span className="status-dot" />
          SIMULATION ENVIRONMENT
        </span>
      </header>

      <section className="intro">
        <p className="eyebrow">MICROGRID LAB <span>—</span> INTERACTIVE MODEL</p>
        <h1>Balance the grid.</h1>
        <p className="intro-copy">
          Explore how changing solar conditions, loads, and battery capacity
          affect one simulated time step.
        </p>
      </section>

      <div className="dashboard-grid">
        <section className="panel input-panel" aria-labelledby="inputs-title">
          <div className="panel-heading">
            <div>
              <p className="section-index">01 <span>/ INPUTS</span></p>
              <h2 id="inputs-title">System conditions</h2>
            </div>
            <span className="panel-icon" aria-hidden="true">↗</span>
          </div>

          <form onSubmit={handleSubmit} noValidate>
            <div className="field-grid">
              {fields.map((field) => (
                <label className="field" key={field.name}>
                  <span className="field-label">{field.label}</span>
                  <span className="input-wrap">
                    <input
                      type="number"
                      name={field.name}
                      value={form[field.name]}
                      min={field.min}
                      max={field.max}
                      step={field.step}
                      inputMode="decimal"
                      aria-invalid={Boolean(fieldErrors[field.name])}
                      aria-describedby={
                        fieldErrors[field.name] ? `${field.name}-error` : undefined
                      }
                      onChange={(event) =>
                        updateField(field.name, event.currentTarget.value)
                      }
                    />
                    <span className="unit">{field.unit}</span>
                  </span>
                  {fieldErrors[field.name] && (
                    <span className="field-error" id={`${field.name}-error`}>
                      {fieldErrors[field.name]}
                    </span>
                  )}
                </label>
              ))}
            </div>

            {error && (
              <div
                className={`message message-${error.kind}`}
                role="alert"
                aria-live="polite"
              >
                <span className="message-symbol" aria-hidden="true">
                  {error.kind === "network" ? "↯" : "!"}
                </span>
                <span>
                  <strong>{error.kind === "network" ? "Connection issue" : "Request failed"}</strong>
                  {error.message}
                </span>
              </div>
            )}

            <button className="submit-button" type="submit" disabled={loading}>
              <span>{loading ? "Running simulation…" : "Run simulation"}</span>
              <span className="button-arrow" aria-hidden="true">{loading ? "…" : "→"}</span>
            </button>
            <p className="form-footnote">
              Each run is calculated by the microgrid simulation API.
            </p>
          </form>
        </section>

        <section className="panel results-panel" aria-labelledby="results-title">
          <div className="panel-heading">
            <div>
              <p className="section-index">02 <span>/ OUTPUT</span></p>
              <h2 id="results-title">Simulation result</h2>
            </div>
            {result && (
              <span className={`status-badge status-${result.operating_status}`}>
                <span className="status-dot" />
                {statusLabels[result.operating_status]}
              </span>
            )}
          </div>

          {!result && (
            <div className={`empty-state${loading ? " empty-loading" : ""}`} aria-live="polite">
              <div className="empty-orbit" aria-hidden="true">
                <span />
                <span />
                <span />
              </div>
              <p className="empty-title">
                {loading ? "Balancing energy flows…" : "Ready when you are"}
              </p>
              <p>
                {loading
                  ? "The backend is calculating this time step."
                  : "Set your system conditions and run a simulation to see the result."}
              </p>
            </div>
          )}

          {result && (
            <>
              <div className="primary-metric">
                <span className="metric-label">SOLAR POWER</span>
                <strong>{numberFormatter.format(result.solar_power_w)}</strong>
                <span className="metric-unit">watts <span>W</span></span>
                <span className="solar-sun" aria-hidden="true">☼</span>
              </div>

              <div className="metrics-grid">
                <Metric label="Total load" value={result.total_load_w} unit="W" />
                <Metric
                  label="Battery state of charge"
                  value={result.battery_soc_percent}
                  unit="%"
                  accent
                />
                <Metric label="Critical load served" value={result.served_critical_load_w} unit="W" />
                <Metric
                  label="Non-critical load served"
                  value={result.served_noncritical_load_w}
                  unit="W"
                />
                <Metric
                  label="Non-critical load shed"
                  value={result.shed_noncritical_load_w}
                  unit="W"
                  warning={result.shed_noncritical_load_w > 0}
                />
                <div className="metric-card battery-card">
                  <span className="metric-label">BATTERY FLOW</span>
                  <strong className="metric-value-text">{batteryFlow}</strong>
                  <span className="metric-unit">this time step</span>
                </div>
              </div>

              <div className="explanation">
                <span className="explanation-mark" aria-hidden="true">i</span>
                <p>{result.explanation}</p>
              </div>
            </>
          )}
        </section>
      </div>

      <footer className="safety-note">
        <span className="safety-mark" aria-hidden="true">!</span>
        <p>
          <strong>Simulation only.</strong> These values are model outputs, not
          real sensor measurements. This simplified demonstration is not an
          electrical-control system and must not be used for operational or
          safety-critical decisions.
        </p>
      </footer>

      <div className="page-footer">
        <span>SMART SOLAR MICROGRID <span>·</span> PORTFOLIO PROJECT</span>
        <span>LOCAL SIMULATION</span>
      </div>
    </main>
  );
}

function Metric({
  label,
  value,
  unit,
  accent = false,
  warning = false,
}: {
  label: string;
  value: number;
  unit: string;
  accent?: boolean;
  warning?: boolean;
}) {
  const className = [
    "metric-card",
    accent ? "metric-card-accent" : "",
    warning ? "metric-card-warning" : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div className={className}>
      <span className="metric-label">{label}</span>
      <strong>{numberFormatter.format(value)}</strong>
      <span className="metric-unit">{unit}</span>
    </div>
  );
}

export default App;
