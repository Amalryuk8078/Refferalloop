export default function Layout({ children }: { children: React.ReactNode }) {
  return <div className="max-w-md mx-auto w-full flex flex-col gap-4">{children}</div>;
}
