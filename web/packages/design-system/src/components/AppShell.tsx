import React from "react";
import { DphTempLogo } from "./DphTempLogo";
import { StatusBadge } from "./Primitives";

export interface NavItem {
  label: string;
  href: string;
  active?: boolean;
  badge?: string;
}

export type PortalVariant = "investor" | "professional" | "admin";

const PORTAL_META: Record<
  PortalVariant,
  {
    portalTitle: string;
    sidebarBg: string;
    accentBorder: string;
    rolePill: string;
  }
> = {
  investor: {
    portalTitle: "Diaspora Investor Portal",
    sidebarBg: "bg-[#102B50]",
    accentBorder: "border-[#D6A84F]",
    rolePill: "Investor Workspace",
  },
  professional: {
    portalTitle: "Professional & Project Management Portal",
    sidebarBg: "bg-[#0F2442]",
    accentBorder: "border-[#2F6DB5]",
    rolePill: "Execution & Inspection Workspace",
  },
  admin: {
    portalTitle: "Administration & Operations Command Centre",
    sidebarBg: "bg-[#0A1C36]",
    accentBorder: "border-[#D6A84F]",
    rolePill: "Governance & Compliance",
  },
};

export function AppShell({
  portal,
  navItems,
  operatingCountry = "Nigeria (NG)",
  environmentMode = "SANDBOX — NON-CUSTODIAL",
  headerActions,
  children,
}: {
  portal: PortalVariant;
  navItems: readonly NavItem[];
  operatingCountry?: string;
  environmentMode?: string;
  headerActions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const meta = PORTAL_META[portal];

  return (
    <div className="min-h-screen bg-[#E9EEF4] text-[#253447] lg:flex">
      <aside
        className={`w-full shrink-0 text-white lg:w-72 lg:min-h-screen ${meta.sidebarBg} flex flex-col justify-between border-b lg:border-b-0 lg:border-r border-[#183B6B]`}
      >
        <div className="p-6">
          <DphTempLogo variant="full" surface="dark" />
          <div className={`mt-5 border-l-2 pl-3 ${meta.accentBorder}`}>
            <p className="text-xs font-semibold uppercase tracking-wider text-[#D6A84F]">
              {meta.rolePill}
            </p>
            <p className="text-xs text-slate-300">{meta.portalTitle}</p>
          </div>

          <nav aria-label="Primary navigation" className="mt-6 space-y-1">
            {navItems.map((item) => (
              <a
                key={item.href}
                href={item.href}
                className={`flex items-center justify-between rounded-[8px] px-3.5 py-2.5 text-sm font-medium transition-colors ${
                  item.active
                    ? "bg-[#183B6B] text-white border-l-2 border-[#D6A84F]"
                    : "text-slate-200 hover:bg-[#183B6B]/60 hover:text-white"
                }`}
              >
                <span>{item.label}</span>
                {item.badge && (
                  <span className="rounded-full bg-[#D6A84F]/20 px-2 py-0.5 text-[11px] font-semibold text-[#E2BC72]">
                    {item.badge}
                  </span>
                )}
              </a>
            ))}
          </nav>
        </div>

        <div className="border-t border-[#183B6B] p-5 text-xs text-slate-300">
          <div className="flex items-center justify-between">
            <span>Market</span>
            <span className="font-semibold text-white">{operatingCountry}</span>
          </div>
          <p className="mt-2 text-[11px] leading-relaxed text-slate-400">
            Funds are processed exclusively by licensed financial partners. DPH does not hold
            unregulated deposits.
          </p>
        </div>
      </aside>

      <div className="flex flex-1 flex-col">
        <header className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-4 border-b border-[#D3DCE6] bg-white px-6 py-4">
          <div className="flex items-center gap-3">
            <h1 className="text-lg font-semibold text-[#102B50]">{meta.portalTitle}</h1>
            <StatusBadge label={environmentMode} tone="gold" />
          </div>
          <div className="flex items-center gap-3">{headerActions}</div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-6">{children}</main>
      </div>
    </div>
  );
}
