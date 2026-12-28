import React from "react";
import { ArrowRight } from "lucide-react";
import { cn } from "@/lib/utils";

interface InteractiveHoverButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  text?: string;
}

const InteractiveHoverButton = React.forwardRef<
  HTMLButtonElement,
  InteractiveHoverButtonProps
>(({ text, children, className, disabled, ...props }, ref) => {
  const label = text ?? (typeof children === "string" ? children : undefined);
  return (
    <button
      ref={ref}
      disabled={disabled}
      className={cn(
        "group relative inline-flex min-w-36 w-auto cursor-pointer items-center justify-center overflow-hidden rounded-full border border-transparent px-6 py-2.5 text-center text-[13px] font-semibold text-white transition-all disabled:cursor-default disabled:opacity-55",
        className
      )}
      {...props}
    >
      <span
        className={cn(
          "relative z-10 inline-flex items-center justify-center gap-2 transition-all duration-300",
          !disabled && "group-hover:translate-x-8 group-hover:opacity-0"
        )}
      >
        {label ?? children}
      </span>
      <div
        className={cn(
          "pointer-events-none absolute inset-0 z-10 flex h-full w-full -translate-x-8 items-center justify-center gap-2 text-white opacity-0 transition-all duration-300",
          !disabled && "group-hover:translate-x-0 group-hover:opacity-100"
        )}
      >
        <span>{label ?? children}</span>
        <ArrowRight className="h-4 w-4 shrink-0" aria-hidden="true" />
      </div>
      <div
        className={cn(
          "pointer-events-none absolute inset-0 bg-white/0 transition-colors duration-300",
          !disabled && "group-hover:bg-white/15"
        )}
      />
    </button>
  );
});

InteractiveHoverButton.displayName = "InteractiveHoverButton";

export { InteractiveHoverButton };
