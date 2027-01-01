import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "@fontsource-variable/hanken-grotesk/index.css";
import "@fontsource-variable/atkinson-hyperlegible-next/index.css";
import "@fontsource-variable/literata/standard.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "John Crossword",
  description: "Follow three news readers through the same crossword. Inspect the clues and learn from their plays.",
  icons: { icon: "/john.svg" },
  robots: { index: false, follow: false },
};

export const viewport: Viewport = { themeColor: "#f8f7f2" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
