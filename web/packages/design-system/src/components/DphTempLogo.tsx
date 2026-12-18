import React from "react";
import { DPH_BRAND } from "../tokens";

export interface DphTempLogoProps {
  variant?: "full" | "icon";
  surface?: "light" | "dark";
  showPlaceholderTag?: boolean;
}

/**
 * Clearly identified temporary geometric placeholder mark (`DPH_TEMP_LOGO`)
 * combining an architectural bridge/pillar motif with a protective shield outline
 * in Deep Navy (#102B50) and Premium Gold (#D6A84F) until official brand assets arrive.
 */
export function DphTempLogo({
  variant = "full",
  surface = "dark",
  showPlaceholderTag = true,
}: DphTempLogoProps) {
  const titleColor = surface === "dark" ? "#FFFFFF" : "#102B50";
  const subtitleColor = surface === "dark" ? "#D6A84F" : "#526277";

  return (
    <div
      className="inline-flex items-center gap-3 select-none"
      aria-label={`${DPH_BRAND.name} (Temporary Logo Placeholder)`}
      data-logo-status={DPH_BRAND.logoStatus}
    >
      <svg
        width="38"
        height="38"
        viewBox="0 0 40 40"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        role="img"
        aria-hidden="true"
      >
        <rect
          x="1.5"
          y="1.5"
          width="37"
          height="37"
          rx="9"
          fill="#102B50"
          stroke="#D6A84F"
          strokeWidth="1.75"
        />
        <path
          d="M11 28V16.5L20 11L29 16.5V28"
          stroke="#FFFFFF"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M16 28V20.5H24V28"
          stroke="#D6A84F"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx="20" cy="15.5" r="1.75" fill="#D6A84F" />
      </svg>

      {variant === "full" && (
        <div className="flex flex-col leading-tight">
          <div className="flex items-center gap-2">
            <span
              className="text-base font-semibold tracking-tight"
              style={{ color: titleColor }}
            >
              {DPH_BRAND.name}
            </span>
            {showPlaceholderTag && (
              <span
                className="rounded px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wider"
                style={{
                  backgroundColor: surface === "dark" ? "rgba(214, 168, 79, 0.18)" : "#FAF3E3",
                  color: surface === "dark" ? "#E2BC72" : "#B88B36",
                }}
                title="Temporary brand mark pending official logo assets"
              >
                Temp Logo
              </span>
            )}
          </div>
          <span className="text-[11px] font-medium" style={{ color: subtitleColor }}>
            {DPH_BRAND.tagline}
          </span>
        </div>
      )}
    </div>
  );
}
