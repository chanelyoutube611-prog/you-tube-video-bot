export interface BarDatum {
  label: string;
  value: number;
  max?: number;
  color?: string;
  suffix?: string;
}

export function HorizontalBarChart({ items }: { items: BarDatum[] }) {
  if (items.length === 0) {
    return <p className="muted">No data points recorded yet.</p>;
  }
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      {items.map((item, idx) => {
        const cap = item.max ?? 100;
        const pct = cap > 0 ? Math.max(0, Math.min(100, (item.value / cap) * 100)) : 0;
        const fill = item.color ?? "#38bdf8";
        return (
          <div key={idx}>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                fontSize: "0.8rem",
                marginBottom: 3,
              }}
            >
              <span>{item.label}</span>
              <strong style={{ color: fill }}>
                {typeof item.value === "number" ? item.value.toFixed(2).replace(/\.00$/, "") : item.value}
                {item.suffix ?? ""}
              </strong>
            </div>
            <svg width="100%" height="10" role="img" aria-label={item.label}>
              <rect x="0" y="0" width="100%" height="10" rx="5" fill="#0a0f17" />
              <rect x="0" y="0" width={`${pct}%`} height="10" rx="5" fill={fill} />
            </svg>
          </div>
        );
      })}
    </div>
  );
}

export function BudgetGauge({
  used,
  budget,
  warnPct,
}: {
  used: number;
  budget: number;
  warnPct: number;
}) {
  const pct = budget > 0 ? Math.min(100, (used / budget) * 100) : 0;
  const color = pct >= 100 ? "#ef4444" : pct >= warnPct ? "#f59e0b" : "#38bdf8";
  return (
    <div style={{ margin: "10px 0" }}>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.82rem" }}>
        <span>Estimated Monthly Unit Utilization</span>
        <strong style={{ color }}>
          {used.toFixed(2)} / {budget.toFixed(0)} units ({pct.toFixed(1)}%)
        </strong>
      </div>
      <svg width="100%" height="14" style={{ marginTop: 4 }}>
        <rect x="0" y="0" width="100%" height="14" rx="7" fill="#0a0f17" stroke="#1e293b" />
        <rect x="0" y="0" width={`${pct}%`} height="14" rx="7" fill={color} />
      </svg>
    </div>
  );
}
