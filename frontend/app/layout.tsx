import type { Metadata } from "next";
import { Suspense } from "react";
import { Afacad_Flux, Instrument_Sans, Source_Code_Pro } from "next/font/google";
import AppShell from "@/components/AppShell";
import "./globals.css";

const afacad = Afacad_Flux({ subsets: ["latin"], variable: "--font-afacad", weight: ["500", "600", "700"] });
const instrument = Instrument_Sans({ subsets: ["latin"], variable: "--font-instrument" });
const sourceCode = Source_Code_Pro({ subsets: ["latin"], variable: "--font-source-code" });

export const metadata: Metadata = { title: "JobPilot AI", description: "AI job search & application assistant" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${afacad.variable} ${instrument.variable} ${sourceCode.variable} h-full antialiased`}>
      <head>
        {/* eslint-disable-next-line @next/next/no-page-custom-font */}
        <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:opsz,wght,FILL,GRAD@20..48,100..700,0..1,-50..200&display=swap" />
      </head>
      <body className="min-h-full"><Suspense><AppShell>{children}</AppShell></Suspense></body>
    </html>
  );
}
