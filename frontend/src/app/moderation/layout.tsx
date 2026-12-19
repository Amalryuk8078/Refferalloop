export default function Layout({ children }: { children: React.ReactNode }) {
  return <div className="max-w-4xl flex flex-col gap-4">{children}</div>;
}
