export function QueryExplanation({ explanation }: { explanation: string | null }) {
  if (!explanation?.trim()) {
    return <p className="text-sm text-muted-foreground">No explanation was returned for this query.</p>;
  }
  return (
    <div className="max-w-prose space-y-3 text-[15px] leading-7 text-foreground/90">
      {explanation
        .split(/\n{2,}/)
        .map((para, i) => (
          <p key={i} className="whitespace-pre-line">
            {para.trim()}
          </p>
        ))}
    </div>
  );
}
