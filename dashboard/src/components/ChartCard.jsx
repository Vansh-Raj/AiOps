export default function ChartCard({ title, children, className = "" }) {
  return (
    <div className={`bg-card border border-border rounded-xl p-4 flex flex-col gap-3 ${className}`}>
      <h3 className="text-sm font-semibold text-slate-300 uppercase tracking-wider">
        {title}
      </h3>
      {children}
    </div>
  );
}
