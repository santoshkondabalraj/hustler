export function SkeletonCard() {
  return (
    <div className="card" style={{ animation: "pulse 1.5s ease-in-out infinite" }}>
      <div
        style={{
          height: 20,
          width: "60%",
          background: "var(--border)",
          borderRadius: 4,
          marginBottom: 12,
        }}
      />
      <div
        style={{
          height: 14,
          width: "100%",
          background: "var(--border)",
          borderRadius: 4,
          marginBottom: 8,
        }}
      />
      <div
        style={{
          height: 14,
          width: "85%",
          background: "var(--border)",
          borderRadius: 4,
          marginBottom: 8,
        }}
      />
      <div
        style={{
          height: 14,
          width: "70%",
          background: "var(--border)",
          borderRadius: 4,
        }}
      />
      <style jsx>{`
        @keyframes pulse {
          0%,
          100% {
            opacity: 1;
          }
          50% {
            opacity: 0.5;
          }
        }
      `}</style>
    </div>
  );
}

export function SkeletonList({ count = 3 }: { count?: number }) {
  return (
    <>
      {Array.from({ length: count }).map((_, i) => (
        <SkeletonCard key={i} />
      ))}
    </>
  );
}
