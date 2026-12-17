import React from 'react';

interface BrandLogoProps {
  className?: string;
  showWordmark?: boolean;
}

export const BrandLogo: React.FC<BrandLogoProps> = ({ className = 'h-9 w-9', showWordmark = true }) => {
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <svg
        viewBox="0 0 64 64"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className={className}
        aria-hidden="true"
      >
        <defs>
          <linearGradient id="fbGrad" x1="8" y1="6" x2="56" y2="58" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#22D3EE" />
            <stop offset="100%" stopColor="#8B5CF6" />
          </linearGradient>
        </defs>
        {/* Outer Security Shield */}
        <path
          d="M32 4L10 13.5V30.5C10 44.8 19.4 56.8 32 60C44.6 56.8 54 44.8 54 30.5V13.5L32 4Z"
          fill="rgba(17, 24, 39, 0.85)"
          stroke="url(#fbGrad)"
          strokeWidth="3"
        />
        {/* Inner Location Marker Pin */}
        <path
          d="M32 14C24.8 14 19 19.8 19 27C19 36.2 32 49 32 49C32 49 45 36.2 45 27C45 19.8 39.2 14 32 14Z"
          fill="rgba(34, 211, 238, 0.16)"
          stroke="#22D3EE"
          strokeWidth="2.4"
        />
        {/* Magnifying Glass Lens & Handle inside Pin */}
        <circle cx="31" cy="26" r="5.5" stroke="#F8FAFC" strokeWidth="2.3" />
        <path d="M35 30L39.5 34.5" stroke="#8B5CF6" strokeWidth="2.6" strokeLinecap="round" />
      </svg>
      {showWordmark && (
        <div className="flex flex-col leading-none">
          <span className="font-bold tracking-tight text-lg text-slate-900 dark:text-white">
            FindBack <span className="text-cyan-400">AI</span>
          </span>
          <span className="text-[10px] uppercase tracking-widest text-slate-500 dark:text-slate-400">
            Verify Privately
          </span>
        </div>
      )}
    </div>
  );
};
