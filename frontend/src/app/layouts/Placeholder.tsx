// Chỗ gắn tính năng, hiển thị cho tới khi P2–P3 thay bằng màn hình thật.
export function Placeholder({ title }: { title: string }) {
  return (
    <div className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-gutter-xl">
      <h1 className="font-headline text-headline-md text-light-on-surface">{title}</h1>
      <p className="font-body text-body-md text-light-on-surface-variant mt-gutter-xs">
        Màn hình này sẽ được nhóm tính năng triển khai ở phase sau.
      </p>
    </div>
  );
}
