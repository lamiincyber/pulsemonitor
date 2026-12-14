import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

export function Skeleton({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      className={cn(
        "animate-shimmer rounded-md bg-[linear-gradient(90deg,#151923_0%,#1f2532_50%,#151923_100%)] bg-[length:200%_100%]",
        className,
      )}
      {...props}
    />
  );
}
