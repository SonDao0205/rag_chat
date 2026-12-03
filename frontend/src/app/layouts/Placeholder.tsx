// Chỗ gắn tính năng, hiển thị cho tới khi P1–P3 thay bằng màn hình thật.
export function Placeholder({ title }: { title: string }) {
  return <p>{title} sẽ được nhóm tính năng triển khai ở phase sau.</p>;
}
