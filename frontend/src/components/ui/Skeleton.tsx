export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`skeleton ${className}`} aria-hidden="true" />;
}

export function CardSkeleton() {
  return (
    <div className="card p-5">
      <Skeleton className="h-3 w-20" />
      <Skeleton className="mt-4 h-8 w-16" />
    </div>
  );
}

export function PageSkeleton() {
  return (
    <div className="space-y-5" aria-busy="true" aria-label="Loading">
      <div className="space-y-2">
        <Skeleton className="h-3 w-24" />
        <Skeleton className="h-8 w-64" />
      </div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[0, 1, 2, 3].map((item) => <CardSkeleton key={item} />)}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card p-5"><Skeleton className="h-4 w-32" /><Skeleton className="mt-4 h-56 w-full" /></div>
        <div className="card p-5"><Skeleton className="h-4 w-32" /><Skeleton className="mt-4 h-56 w-full" /></div>
      </div>
    </div>
  );
}
