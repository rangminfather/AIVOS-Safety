import type { ReactNode } from "react";
import Header from "./Header";
import Sidebar from "./Sidebar";

interface Props {
  title: string;
  description?: string;
  children: ReactNode;
}

export default function Layout({ title, description, children }: Props) {
  return (
    <div className="app-shell lg:grid lg:min-h-screen lg:grid-cols-[272px_minmax(0,1fr)]">
      <Sidebar />
      <div className="min-w-0">
        <Header />
        <main className="px-5 py-5 sm:px-8 sm:py-8">
          <section className="mb-6 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">
                AI Operations Center
              </p>
              <h1 className="mt-2 text-3xl font-semibold tracking-[-0.06em] text-slate-50 sm:text-4xl">
                {title}
              </h1>
            </div>
            {description ? (
              <p className="max-w-3xl text-sm leading-7 text-slate-400 sm:text-[15px]">{description}</p>
            ) : null}
          </section>
          {children}
        </main>
      </div>
    </div>
  );
}
