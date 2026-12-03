import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

// Pill buttons from the design system: `btn` is filled ink, `outline` a hairline, `ghost` and
// `icon` are bare until hovered.
const buttonVariants = cva("gap-2 disabled:pointer-events-none", {
  variants: {
    variant: {
      default: "btn",
      outline: "btn outline",
      ghost: "btn border-transparent bg-transparent text-ink hover:border-transparent hover:bg-fill-2",
    },
    size: { default: "", icon: "w-11 px-0" },
  },
  defaultVariants: { variant: "default", size: "default" },
});

export function Button({
  className,
  variant,
  size,
  asChild = false,
  ...props
}: ComponentProps<"button"> & VariantProps<typeof buttonVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot : "button";
  return <Comp className={cn(buttonVariants({ variant, size }), className)} {...props} />;
}
