export default function Layout({ children }: { children: React.ReactNode }) {
  return <div className="max-w-3xl flex flex-col gap-4">{children}</div>;
}
