import "../styles/globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Geophysics OS",
  description: "Geophysics OS — Supabase + Vercel — provenance-native investigations.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
