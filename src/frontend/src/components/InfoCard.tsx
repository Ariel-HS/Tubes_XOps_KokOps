interface InfoCardProps {
  icon: React.ReactNode;
  title: string;
  description: string;
}

export function InfoCard({ icon, title, description }: InfoCardProps) {
  return (
    <div className="p-6 rounded-2xl bg-surface-800/50 border border-surface-700 hover:border-surface-600 transition-colors">
      <div className="w-14 h-14 rounded-xl bg-primary-500/10 flex items-center justify-center text-primary-400 mb-4">
        {icon}
      </div>
      <h3 className="text-lg font-semibold text-white mb-2">{title}</h3>
      <p className="text-surface-400 text-sm">{description}</p>
    </div>
  );
}
