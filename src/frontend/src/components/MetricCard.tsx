interface MetricCardProps {
  label: string;
  value: string;
  icon?: React.ReactNode;
}

export function MetricCard({ label, value, icon }: MetricCardProps) {
  return (
    <div className="p-4 rounded-xl bg-surface-900/50 border border-surface-800">
      <div className="flex items-center gap-2 text-surface-400 text-sm mb-1">
        {icon}
        <span>{label}</span>
      </div>
      <p className="text-xl font-semibold text-white font-mono">{value}</p>
    </div>
  );
}
